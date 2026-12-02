"""v1.7 Phase 3/4 — 简报 (Digest) 服务.

Phase 3 (读取状态):
- ``has_unread_digest()`` — 判断当日是否有未读简报
- ``mark_digest_read(read_at)`` — 标记简报已读

Phase 4 (简报生成):
- ``generate_daily_digest()`` — 生成昨日简报, 写入 digests 表
- ``create_digest(...)`` — 通用简报创建 (兼容 Phase 3 测试)

设计决策
---------
- "未读" 定义: digests 表中存在 created_at >= 今日 00:00 (Shanghai) 的简报,
  且 digests.last_read_at < 该简报的 created_at (或 last_read_at 为 NULL)。
- 时区: 使用 Asia/Shanghai (与 RecencyGate / TimeRange 对齐, Phase 48)。
- Phase 4 简报: 取昨日 [yesterday_00:00, today_00:00) Shanghai 的 hotspots,
  按 score DESC 取 Top 3, 摘要 + item_ids 写入 digests 表。
- ID 格式: ``digest-YYYY-MM-DD`` (Shanghai 日期), 同日重复生成覆盖。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.repository.db import get_connection
from backend.repository.digest_repo import DigestRepository, digest_repo

# 时区: Asia/Shanghai (UTC+8)
_SHANGHAI_TZ = timezone(timedelta(hours=8))


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _today_start_shanghai_utc() -> datetime:
    """返回上海时区今日 00:00 对应的 UTC datetime。

    例: 上海 2026-07-23 15:38 → 今日 00:00 上海 = 2026-07-22 16:00 UTC。
    """
    now_shanghai = datetime.now(_SHANGHAI_TZ)
    today_start_shanghai = now_shanghai.replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return today_start_shanghai.astimezone(timezone.utc)


def has_unread_digest() -> bool:
    """判断当日是否有未读简报。

    Returns
    -------
    bool
        True 如果 digests 表中存在 created_at >= 今日上海 00:00 的简报,
        且用户尚未标记已读 (digests.last_read_at < 简报 created_at)。
    """
    today_start = _today_start_shanghai_utc().isoformat()
    conn = get_connection()

    # 查找今日创建的简报
    row = conn.execute(
        "SELECT MAX(created_at) AS latest FROM digests WHERE created_at >= ?",
        (today_start,),
    ).fetchone()

    latest_digest_at = row["latest"] if row else None
    if not latest_digest_at:
        return False  # 今日无简报

    # 查找用户最后标记已读的时间
    read_row = conn.execute(
        "SELECT MAX(last_read_at) AS value FROM digests",
    ).fetchone()

    last_read_at = read_row["value"] if read_row else None
    if not last_read_at:
        return True  # 从未标记已读 → 有未读

    # 如果最后读取时间 < 最新简报创建时间 → 未读
    return last_read_at < latest_digest_at


def mark_digest_read(read_at: datetime | None = None) -> None:
    """标记简报已读, 写入 digests.last_read_at。

    Parameters
    ----------
    read_at:
        标记读取的时间戳, 默认当前 UTC 时间。
    """
    ts = (read_at or _now_utc()).isoformat()
    conn = get_connection()
    conn.execute(
        """
        UPDATE digests
        SET last_read_at = ?
        WHERE id = (SELECT id FROM digests ORDER BY created_at DESC LIMIT 1)
        """,
        (ts,),
    )


def create_digest(
    digest_id: str,
    period: str = "daily",
    summary: str = "",
    item_ids: list[str] | None = None,
) -> dict:
    """创建一条简报记录 (兼容 Phase 3 测试, 内部委托给 DigestRepository).

    Returns
    -------
    dict
        创建的简报记录 (含解析后的 ``item_ids`` list).
    """
    return DigestRepository().add(
        digest_id=digest_id,
        period=period,
        summary=summary,
        item_ids=item_ids,
    )


def _summarize_with_llm(top_items: list, count: int) -> tuple[str, str]:
    """Phase 5 / V4-3: 用 LLM 生成 Markdown 叙事摘要, 并回报降级原因。

    Args:
        top_items: Top N HotspotItem (已有 title/summary/score).
        count: 窗口内文章总数.

    Returns:
        ``(markdown, mode)`` — mode ∈ ``llm`` (成功) / ``no_input`` (无条目) /
        ``llm_unavailable`` (ai_hub 不可导入) / ``llm_failed`` (调用异常或返回空)。
        前端按 mode 显示具体降级原因 (PRD §3.6 #3), 不再只有笼统
        "LLM 叙事未生成"。
    """
    if not top_items:
        return "", "no_input"

    try:
        from backend.services.ai_hub import llm_service
    except Exception:
        return "", "llm_unavailable"

    chunks = []
    for i, item in enumerate(top_items, 1):
        title = getattr(item, "title", "")
        sm = getattr(item, "summary", None) or ""
        score = getattr(item, "score", None)
        score_str = f" (score={score})" if score is not None else ""
        chunks.append(f"{i}. {title}{score_str}\n   {sm}".strip())

    prompt = (
        f"昨日共收录 {count} 篇文章。以下是 Top {len(top_items)} 要点:\n\n"
        + "\n\n".join(chunks)
        + "\n\n请用 2-4 句中文 Markdown 总结核心趋势, "
        + "便于读者快速理解昨日要点。直接给 Markdown 内容, 不要前缀。"
    )

    try:
        import asyncio

        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(llm_service.summarize([prompt]))
        finally:
            loop.close()
        return (result or ""), ("llm" if result else "llm_failed")
    except Exception:
        return "", "llm_failed"


# ---------------------------------------------------------------------------
# Phase 4: 简报生成
# ---------------------------------------------------------------------------
def _yesterday_window_shanghai(now: datetime | None = None) -> tuple[datetime, datetime, str]:
    """返回昨日简报时间窗口 (Shanghai 时区).

    Parameters
    ----------
    now:
        可注入当前时间 (Shanghai aware datetime); None 走真实时钟。
        测试用冻结时钟根治跨零点 (23:59→00:00) 边界 flake。

    Returns
    -------
    tuple
        ``(yesterday_start_utc, today_start_utc, yesterday_date_str)``
        - ``yesterday_start_utc``: 昨日 00:00 Shanghai 对应的 UTC datetime
        - ``today_start_utc``: 今日 00:00 Shanghai 对应的 UTC datetime
        - ``yesterday_date_str``: 昨日 Shanghai 日期 ``"YYYY-MM-DD"``
    """
    now_shanghai = now or datetime.now(_SHANGHAI_TZ)
    if now_shanghai.tzinfo is None:
        now_shanghai = now_shanghai.replace(tzinfo=_SHANGHAI_TZ)
    else:
        now_shanghai = now_shanghai.astimezone(_SHANGHAI_TZ)
    today_start_shanghai = now_shanghai.replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    yesterday_start_shanghai = today_start_shanghai - timedelta(days=1)
    return (
        yesterday_start_shanghai.astimezone(timezone.utc),
        today_start_shanghai.astimezone(timezone.utc),
        yesterday_start_shanghai.strftime("%Y-%m-%d"),
    )


def _interest_multiplier_map() -> dict[str, float]:
    """R2: 兴趣引擎排序乘子表; gate 关 / 引擎异常 → {} (退回纯 score)。"""
    try:
        from backend.extensions import is_extension_enabled

        if not is_extension_enabled("interest_engine"):
            return {}
        from backend.services.interest_engine_service import InterestEngineService

        return InterestEngineService().get_boost_map()
    except Exception as e:
        from backend.logging_config import logger

        logger.warning(f"digest composite: interest multiplier unavailable: {e}")
        return {}


def _sort_by_composite(items: list) -> list:
    """R2: composite = score × m(practice_domain) DESC; 乘子表空 → 纯 score DESC。

    域归因复用 classify_practice_domain(title) (与信号写入同一归因函数);
    未归因条目乘子按 1.0 — 温和降权不删, 摘要同样只重排不剔除。
    """
    mult = _interest_multiplier_map()
    if not mult:
        return sorted(items, key=lambda x: x.score or 0, reverse=True)

    from backend.services.auto_classifier import classify_practice_domain

    def _composite(item) -> float:
        base = item.score or 0
        domain = classify_practice_domain([], title=getattr(item, "title", "") or "")
        return base * mult.get(domain or "", 1.0)

    return sorted(items, key=_composite, reverse=True)


def generate_daily_digest(
    top_n: int = 3,
    repo: DigestRepository | None = None,
    now: datetime | None = None,
) -> dict:
    """生成昨日 (Shanghai) 简报, 写入 digests 表.

    流程
    -----
    1. 计算 [昨日 00:00, 今日 00:00) Shanghai 时间窗口
    2. 查询窗口内 hotspots (复用 HotspotRepository.query_in_range)
    3. 按 score DESC 取 Top N (默认 3)
    4. 生成摘要文本 + item_ids
    5. 用 ``digest-YYYY-MM-DD`` 作为 ID upsert 到 digests 表

    Parameters
    ----------
    top_n:
        Top N 文章数, 默认 3.
    repo:
        可选 DigestRepository 注入 (测试用).
    now:
        可注入当前时间 (测试冻结时钟, 根治跨零点边界 flake)。

    Returns
    -------
    dict
        生成的简报记录: ``{id, period, summary, item_ids, created_at, summary_mode, count}``
        - ``count``: 窗口内文章总数 (供前端 "昨日共 N 篇" 显示)
        - ``summary_mode``: 叙事摘要降级原因 (V4-3)

    验收 4: "每日 08:00 生成简报"
      → 调度器 (scheduler) 每天 08:00 Shanghai 调用本函数;
        本函数本身不依赖时间触发, 只保证被调用时正确生成昨日简报。
    """
    from backend.repository.hotspot_repo import HotspotRepository

    effective_top_n = max(1, min(top_n, 10))
    yesterday_start, today_start, yesterday_str = _yesterday_window_shanghai(now)

    # 查询昨日 hotspots (limit 留余量以拿到 Top N)
    hotspot_repo = HotspotRepository()
    items, _ = hotspot_repo.query_in_range(
        start=yesterday_start,
        end=today_start,
        limit=50,
    )

    # R2 (DEV-0183): 兴趣引擎 composite 排序 — score × m(practice_domain)。
    # gate 关 / 引擎不可用 / 乘子表空 → 纯 score DESC (与现状逐序一致)。
    sorted_items = _sort_by_composite(items)
    top = sorted_items[:effective_top_n]
    top_titles = ", ".join(i.title for i in top) if top else "(无)"
    summary = (
        f"昨日共 {len(items)} 篇文章，Top {len(top)}: {top_titles}"
    )

    # Phase 5 commit 2: LLM 生成 Markdown 叙事摘要.
    # V4-3: 同时落 summary_mode, 让「降级原因」在首页可见 (PRD §3.6 #3).
    summary_md, summary_mode = _summarize_with_llm(top, len(items))

    digest_id = f"digest-{yesterday_str}"
    item_ids = [i.id for i in top]
    repository = repo or digest_repo
    record = repository.add(
        digest_id=digest_id,
        period="daily",
        summary=summary,
        item_ids=item_ids,
        summary_md=summary_md,
        summary_mode=summary_mode,
    )
    # 补充 count 字段 (前端展示用)
    record["count"] = len(items)
    return record


__all__ = [
    "create_digest",
    "generate_daily_digest",
    "has_unread_digest",
    "mark_digest_read",
]
