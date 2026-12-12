"""``hotspots`` 写入 SQL 与归属单调守卫 (从 ``hotspot_repo`` 拆出)。

拆分原因: ``hotspot_repo.py`` 已登记在 ``test_large_file_guard`` 的行数基线
上 (只减不增), 而归属守卫需要一段带注释的 UPSERT 语句。把「写 SQL + 写前
计划」整块搬到这里, 宿主文件净减, 守卫仍有唯一落点。

**归属单调守卫 (DEV-0536)**: 同一 ``id`` 会被多个 collector 反复重采 (典型
Hacker News 三链路: TECH 的 HNCollector / TechCollector, AI 的 AICollector)。
批次内已由 ``resolve_attribution`` 选唯一赢家, 但**单源调度** (source_scheduler
→ run_one_source) 与部分采集失败会把同一 id 拆成多次写入, SQL 的 latest-wins
就把高优先级归属降级写回。2026-12-09 生产库实测: 同一 ``source='HackerNews'``
同时存在 ``tech`` 23 条 / ``ai`` 18 条 —— 用户在工作台看到同一篇 HN 一会儿
在科技一会儿在 AI。

守卫语义: 重采只允许把 ``category`` 往**更高**优先级走, 不允许降级; 其余
列仍保持 latest-wins。优先级表单一真源在 ``backend.domain.enums``
(与 ``collectors.attribution`` 共用, 有守卫测试锁死)。
"""
from __future__ import annotations

import sqlite3

from backend.domain.enums import category_priority
from backend.domain.models import HotspotItem

# UPSERT 语句尾部有 4 个 ``?`` 是归属守卫的占位, 顺序固定:
# (新值优先级, 当前行优先级) ×2 —— 第一组给 ``is_hidden``, 第二组给 ``category``。
# 参数顺序由 :func:`priority_params` 保证, 与 ``_item_to_params`` 的 17 列
# 严格对应 (17 列参数 + 4 个守卫参数 = 21)。
UPSERT_SQL = """
    INSERT INTO hotspots (
        id, title, summary, source, url, category,
        published_at, score, fetched_at, is_fallback,
        quality_score, quality_flags, quality_checked_at, url_check_status,
        ingested_at, is_hidden, intel_domain
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(id) DO UPDATE SET
        title            = excluded.title,
        summary          = excluded.summary,
        source           = excluded.source,
        url              = excluded.url,
        published_at     = excluded.published_at,
        score            = excluded.score,
        fetched_at       = excluded.fetched_at,
        is_fallback      = excluded.is_fallback,
        quality_score    = excluded.quality_score,
        quality_flags    = excluded.quality_flags,
        quality_checked_at = excluded.quality_checked_at,
        url_check_status = excluded.url_check_status,
        -- P2-7: 不刷新 ingested_at (保留首次入库时间, 不虚增新增计数)。
        -- v0.5 + DEV-0532 (§1b): 重采不得复活闸门 rejected / 语义门
        -- semantic_reject 判定的隐藏条目, 否则「隐藏失效 + 永不重判」。
        -- DEV-0539 复核 P2: 落败候选 (优先级更低) 的质量判定不得覆盖赢家。
        -- 否则 TECH 行 + AI 候选的 semantic_reject 会把 TECH 行隐藏。
        is_hidden = CASE
            WHEN hotspots.gate_status = 'rejected' THEN 1
            WHEN hotspots.quality_flags LIKE '%semantic_reject%' THEN 1
            WHEN ? < ? THEN hotspots.is_hidden
            ELSE excluded.is_hidden END,
        -- v0.8.10 P1: 重采命中新规则时刷新归域; 'other' 不覆盖已有定域
        intel_domain     = CASE
            WHEN excluded.intel_domain = 'other' THEN hotspots.intel_domain
            ELSE excluded.intel_domain END,
        -- DEV-0536: 归属单调守卫 (跨批防漂移), 只升不降。
        -- 未知分类记 0, 因此任何已登记分类都不会被未知分类覆盖。
        category         = CASE
            WHEN ? >= ? THEN excluded.category
            ELSE hotspots.category END
"""


def build_url_to_id(
    conn: sqlite3.Connection, items: list[HotspotItem]
) -> dict[str, str]:
    """按 url 预查已有行的 id (B-3 同 URL 收敛)。

    item_builder 已改 ``id = URL 规范化哈希``, 但历史行的旧 id
    (``{collector}_{source}_{hash}``) 与新哈希 id 不同。同 URL 重采时若直接
    INSERT, 会新建同 URL 重复行, 摧毁 152 存量去重结果 (url 硬唯一索引有意
    未建, 见 152 头注 DEVIATION)。命中已有 id 后复用 → ``ON CONFLICT(id)``
    合并到原行, 保留其 favorites / tags 等关联。
    """
    url_to_id: dict[str, str] = {}
    batch_urls = [str(i.url) for i in items if i.url]
    if not batch_urls:
        return url_to_id
    ph = ",".join("?" * len(batch_urls))
    for r in conn.execute(
        "SELECT url, id FROM hotspots "
        f"WHERE url IN ({ph}) AND url IS NOT NULL AND url <> ''",
        batch_urls,
    ).fetchall():
        url_to_id[str(r[0])] = str(r[1])
    return url_to_id


def load_existing_priority(
    conn: sqlite3.Connection, target_ids: set[str]
) -> dict[str, int]:
    """一次性预取本批可能命中的既有行优先级 (避免逐条 SELECT 的读放大)。"""
    existing: dict[str, int] = {}
    if not target_ids:
        return existing
    id_list = list(target_ids)
    ph = ",".join("?" * len(id_list))
    for r in conn.execute(
        "SELECT id, category FROM hotspots "
        f"WHERE id IN ({ph})",
        id_list,
    ).fetchall():
        existing[str(r[0])] = category_priority(r[1])
    return existing


def priority_params(
    item: HotspotItem, row_id: str, existing_priority: dict[str, int]
) -> tuple[int, int, int, int]:
    """返回 UPSERT 尾部 4 个守卫参数: (新, 当前) ×2, 依次给 is_hidden / category。

    当前行优先级取 ``existing_priority`` —— 它同时承接「库内既有」与
    「本批已写入」两种来源 (调用方在每次成功写入后更新), 因此同一批里
    「先高后低」两个同 id 候选不会让后写者拿**批前**优先级把自己放行成降级。
    新行 (既有为 0) 恒放行。
    """
    new_prio = category_priority(item.category.value)
    cur_prio = existing_priority.get(row_id, 0)
    return (new_prio, cur_prio, new_prio, cur_prio)


__all__ = [
    "UPSERT_SQL",
    "build_url_to_id",
    "load_existing_priority",
    "priority_params",
]
