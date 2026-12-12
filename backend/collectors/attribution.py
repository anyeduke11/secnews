"""跨 collector 同条目归属裁决 (DEV-0534)。

背景
----
同一篇文章可能被**多个 collector 同时抓到**, 落到同一 ``hotspots.id``:

- Hacker News 讨论页: TECH 的 ``HNCollector`` (Firebase topstories)、TECH 的
  ``TechCollector`` (hnrss frontpage)、AI 的 ``AICollector`` (hnrss newest)
  都会产出 ``hn:item:{sid}`` 原生 ID, 且外链 URL 相同。
- 论文类: arXiv 与 OpenAlex/S2 等对同一 preprint 可能给出同一 landing URL。

``HotspotRepository.upsert_many`` 对冲突行是 **latest-wins** (整列覆盖),
而 ``collection_service`` 用 ``asyncio.gather`` 并发跑所有 collector —— 谁
最后写库取决于网络快慢, 于是同一篇文章的 ``category``/``source`` 每轮都在
TECH 与 AI 之间随机漂移。用户在工作台按分类筛选时看到的是"这篇一会儿在科技
一会儿在 AI", 且收藏/统计口径随分类分叉。

裁决规则
--------
**显式优先级 + 确定性 tie-break**, 不依赖抓取顺序:

1. 选 ``category`` 优先级最高者 (见 :data:`CATEGORY_PRIORITY`)。依据是
   「这个条目最贴哪个域」—— HN 首页/热榜的主体是科技工程内容, 因此 TECH
   优先于 AI; AI 优先于更宽泛的 STARTUP。
2. 同优先级时选 ``score`` 高者 (collector 对该源的置信度)。
3. 仍相同时选 ``source`` 名字典序靠前者 —— 保证「同样的输入集合 → 同样的
   输出」, 不受 ``asyncio.gather`` 完成顺序影响。

为什么放在写入前 (而不是 SQL 里)
------------------------------
SQLite 的 ``ON CONFLICT DO UPDATE`` 只能看到「当前行 vs 新行」, 看不到
同一批里的全部候选。把裁决放在 ``upsert_many`` 之前对整批做一次归并, 才能
在并发采集下得到稳定结果; 且不影响 ``url`` 去重 (id 已统一) 与历史行的
``is_hidden`` / ``intel_domain`` 保护逻辑。
"""
from __future__ import annotations

from backend.domain.enums import CATEGORY_PRIORITY as CATEGORY_PRIORITY
from backend.domain.models import HotspotItem

# 分类归属优先级单一真源在 ``backend.domain.enums`` — 因为写库层的归属单调
# 守卫 (hotspot_repo.upsert_many) 也要用同一张表。两处各写一份会静默漂移
# (批次内选 TECH、写库层却认为 AI 不低, 于是又把 AI 写回去)。这里只做一次
# 再导出, 既有导入点 (collection_service / 测试) 无需改动。


def attribution_key(item: HotspotItem) -> tuple[int, int, tuple[int, ...], str]:
    """排序键: 越大越优先 (category 优先级 → score → source 稳定性 tie-break)。

    最后一位用 ``source`` 做**字典序** tie-break, 保证「同一输入集合 →
    同一赢家」, 与 collector 的完成顺序彻底解耦。
    """
    return (
        CATEGORY_PRIORITY.get(item.category, 0),
        int(item.score or 0),
        _descending_name(item.source),
        item.id,
    )


def _descending_name(name: str) -> tuple[int, ...]:
    """把名字映射成「字典序越小越优先」的码点元组, 供 ``max`` 使用。

    做法: 逐字符取 ``-ord(ch)``。元组按位比较, ``-ord`` 让「字典序更小」的
    名字得到「更大的键」, 于是 ``max`` 选出的就是原名字典序**最小**的那个。

    DEV-0534 复核 P1-N2: 旧实现用 ``chr(0xFFFF - ord(ch))`` 构造反转字符串,
    对 BMP 外字符 (emoji / CJK 扩展, 码点 > 0xFFFF) 会抛 ``ValueError`` 并炸掉
    整个 ``run_once``。改用整数元组后对任意 Unicode 码点都安全, 且比较语义
    与「字典序最小」严格一致 (元组逐位比 code point; 前缀更短者更小, 与
    字符串字典序的前缀规则相同)。
    """
    # 尾部 0 哨兵: 所有 ``-ord`` 都 ≤ -1, 故 0 恒大于任意字符位。这样
    # ("A") → (-65, 0) 会大于 ("AB") → (-65, -66, 0), 复原「短前缀更小」
    # 的字符串字典序语义 (否则元组比较会让短前缀排在前, 选错赢家)。
    return tuple(-ord(ch) for ch in (name or "")) + (0,)


def resolve_attribution(items: list[HotspotItem]) -> list[HotspotItem]:
    """对同一 ``id`` 的多条候选按 :func:`attribution_key` 选出唯一赢家。

    - 输入顺序无关 (纯 ``max`` 归并), 输出顺序按各 id **首次出现**的位置
      保持稳定, 便于日志/测试比对。
    - 非冲突条目原样保留 (顺序不变)。
    - 返回的赢家保留其自身全部字段 (title/summary/score/category/source...);
      不做字段拼接 —— 拼接会制造"既像 A 又像 B"的杂交行, 反而更难审计。
    """
    if not items:
        return items

    winners: dict[str, HotspotItem] = {}
    order: list[str] = []
    for item in items:
        cur = winners.get(item.id)
        if cur is None:
            winners[item.id] = item
            order.append(item.id)
            continue
        if attribution_key(item) > attribution_key(cur):
            winners[item.id] = item

    return [winners[i] for i in order]


__all__ = [
    "CATEGORY_PRIORITY",
    "attribution_key",
    "resolve_attribution",
]
