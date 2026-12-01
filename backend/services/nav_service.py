"""v0.8.11 B3 导航埋点服务 — API 面与 nav_repo 之间的薄编排层。

职责 (api/AGENTS.md 硬约束 #3: router 不直接 import repository):
  - 校验 / 归一批量埋点事件 (event 四类 / 批量上限 / 字段截断),
    把 layer / target(chip) 折叠进 meta JSON (表无对应列, 见 §7)。
  - 时间窗换算: days → cutoff ISO (UTC), 交由 nav_repo.stats 聚合。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from backend.repository.nav_repo import nav_repo

VALID_EVENTS = frozenset({"page_view", "chip_click", "tab_click", "card_click"})
# 单批接收上限 (防前端/脚本灌爆; 超限 API 直接拒绝)
MAX_BATCH = 50
_PATH_MAX = 512
_DAYS_MIN, _DAYS_MAX = 1, 365


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp(value: str | None, limit: int) -> str | None:
    if value is None:
        return None
    return value[:limit]


def _build_row(raw: dict[str, Any], ts: str) -> dict[str, Any] | None:
    """归一一条埋点: 丢弃非法 event, layer/target 折叠进 meta。"""
    event = raw.get("event")
    if event not in VALID_EVENTS:
        return None
    meta: dict[str, Any] = dict(raw.get("meta") or {})
    layer = raw.get("layer")
    target = raw.get("target")
    if layer and "layer" not in meta:
        meta["layer"] = layer
    if target and "target" not in meta:
        meta["target"] = target
    return {
        "event": event,
        "path": _clamp(raw.get("path"), _PATH_MAX),
        "ref_path": _clamp(raw.get("ref_path"), _PATH_MAX),
        "meta": meta,
        "ts": raw.get("ts") or ts,
    }


def record_events(events: list[dict[str, Any]]) -> int:
    """批量写入导航埋点 (非法 event 丢弃)。返回实际落库条数。"""
    ts = _now_iso()
    rows = [row for row in (_build_row(e, ts) for e in events) if row is not None]
    return nav_repo.record_events(rows)


def stats(days: int = 30) -> dict[str, Any]:
    """导航效率聚合: days (clamp 1..365) → 时间窗 → nav_repo.stats。"""
    try:
        days = int(days)
    except (TypeError, ValueError):
        days = 30
    days = max(_DAYS_MIN, min(_DAYS_MAX, days))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    result = nav_repo.stats(cutoff)
    result["days"] = days
    return result
