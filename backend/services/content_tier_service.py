"""v0.9.0 R2 · C-3 (D6 批次外独立项) — 知识条目内容完整性三级标识。

口径 (与审计 ``FULLSITE_AUDIT_2026-12-05.md`` §PRD-3 K-1 同源):
- 真源 = ``llm-wiki-2.0/items/*.md`` **文件字节数** (含 frontmatter);
- ``full``    ≥ 1024 B — 可支撑深读/沉淀的全文;
- ``summary`` 200–1023 B — 有摘要无全文;
- ``stub``    < 200 B — 仅元数据 (标题/URL/frontmatter), **不进深读/知识沉淀**。

不落投影表 (wiki-first): hub-stats 单次 scandir 复算; 单条条目一次 stat。
独立复算 (与 ``tier_counts()`` 同口径, 用于验收对照)::

    find llm-wiki-2.0/items -name '*.md' -printf '%s\\n'  # Linux
    find llm-wiki-2.0/items -name '*.md' -exec stat -f%z {} +  # macOS
"""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

FULL_MIN_BYTES = 1024
SUMMARY_MIN_BYTES = 200

TIERS: tuple[str, ...] = ("full", "summary", "stub")


def classify_size(size_bytes: int) -> str:
    """文件字节数 → 三级标识 (阈值见模块 docstring)。"""
    if size_bytes >= FULL_MIN_BYTES:
        return "full"
    if size_bytes >= SUMMARY_MIN_BYTES:
        return "summary"
    return "stub"


def _items_dir() -> Path:
    from backend.wiki_fs.root import resolve_wiki_root

    return Path(resolve_wiki_root()) / "items"


def _item_path(item_id: str) -> Path | None:
    """item_id → md 路径; 拒绝路径穿越与绝对路径 (失真 id 返回 None)。"""
    if not item_id or item_id.startswith(("/", "\\")) or ".." in Path(item_id).parts:
        return None
    return _items_dir() / f"{item_id}.md"


def item_tier(item_id: str) -> str | None:
    """单条条目的三级标识; md 文件缺失 → None (未知, 不臆断)。"""
    path = _item_path(item_id)
    if path is None:
        return None
    try:
        return classify_size(path.stat().st_size)
    except OSError:
        return None


def item_tiers(item_ids: Iterable[str]) -> dict[str, str | None]:
    """批量条目 → {id: tier|None} (逐条 stat, 单页 ≤200 条可接受)。"""
    return {iid: item_tier(iid) for iid in item_ids}


def tier_counts() -> dict[str, Any]:
    """全库三级计数 + 占比 (单次 scandir, 与 hub-stats 的主线扫描同量级)。"""
    counts = {"full": 0, "summary": 0, "stub": 0}
    items_dir = _items_dir()
    try:
        entries = list(items_dir.rglob("*.md"))
    except OSError:
        entries = []
    for p in entries:
        try:
            size = p.stat().st_size
        except OSError:
            continue
        counts[classify_size(size)] += 1
    total = sum(counts.values())
    return {
        **counts,
        "total": total,
        "full_ratio": round(counts["full"] / total, 4) if total else None,
    }


__all__ = [
    "FULL_MIN_BYTES",
    "SUMMARY_MIN_BYTES",
    "TIERS",
    "classify_size",
    "item_tier",
    "item_tiers",
    "tier_counts",
]
