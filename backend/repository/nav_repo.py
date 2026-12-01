"""v0.8.11 B3 导航埋点仓储 — nav_events 单表 (migration 144 schema)。

设计 (V0.8.11_PLAN §7):
  - 连接经 ``backend.repository.db.get_connection`` (thread-local), 或由调用方
    注入 (单测 temp_db) — 与 intel_repo 同风格。
  - 写方法**自行 commit** (批量埋点整批提交, 无跨表事务)。
  - 读聚合: 时间窗内一次取行 + Python 聚合 (route PV / 各 event 分布 /
    menu/chip 分布 / 路径数 / CTR)。单用户遥测量级小, 避免依赖 SQLite json1
    扩展, 聚合口径可测、可控。
  - event 四类 (page_view / chip_click / tab_click / card_click) 由
    migration 144 CHECK 约束; layer / target(chip) 落 meta JSON。
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.repository.db import get_connection

# 点击类事件 (用于 CTR 分子 / chip / menu 分布口径)
CLICK_EVENTS = frozenset({"chip_click", "tab_click", "card_click"})
# 埋点统计关心的四类事件 (固定顺序输出, 缺类计 0)
EVENT_ORDER = ("page_view", "chip_click", "tab_click", "card_click")


def _meta_layer(meta: Any) -> str:
    if isinstance(meta, dict):
        return str(meta.get("layer") or "")
    return ""


def _meta_target(meta: Any) -> str:
    if isinstance(meta, dict):
        return str(meta.get("target") or meta.get("chip") or "")
    return ""


class NavRepository:
    """nav_events 单表仓储 (批量写 + 时间窗聚合)。"""

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    # ------------------------------------------------------------------
    # 写
    # ------------------------------------------------------------------
    def record_events(self, events: list[dict[str, Any]]) -> int:
        """批量写入 nav_events。

        每条 event 需含: event / ts (由 service 计算 ISO UTC), 可选
        path / ref_path / meta (dict → json.dumps)。返回实际写入条数。
        """
        if not events:
            return 0
        conn = self._c()
        rows = [
            (
                e["event"],
                e.get("path") or None,
                e.get("ref_path") or None,
                json.dumps(e.get("meta") or {}, ensure_ascii=False),
                e["ts"],
            )
            for e in events
        ]
        conn.executemany(
            "INSERT INTO nav_events (event, path, ref_path, meta, ts) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()
        return len(rows)

    # ------------------------------------------------------------------
    # 读 (聚合)
    # ------------------------------------------------------------------
    def _window_rows(self, cutoff_iso: str) -> list[sqlite3.Row]:
        return self._c().execute(
            "SELECT event, path, ref_path, meta, ts FROM nav_events "
            "WHERE ts >= ? ORDER BY ts",
            (cutoff_iso,),
        ).fetchall()

    def stats(self, cutoff_iso: str, *, top_paths: int = 12) -> dict[str, Any]:
        """时间窗 (ts >= cutoff) 内的导航效率聚合。

        返回:
          - total_events / page_views / clicks / unique_paths
          - by_event: 四类事件计数 (固定顺序)
          - event_buckets: [{key, count}] 同 by_event (前端条形直渲)
          - menu_buckets: 点击类按 meta.layer 分布 (菜单/层)
          - chip_buckets: 点击类按 meta.target/chip 分布 (chip)
          - top_paths: [{path, pv, clicks}] PV 前 N
          - ctr: clicks / page_views (page_views=0 → 0.0)
        """
        rows = self._window_rows(cutoff_iso)

        by_event: dict[str, int] = dict.fromkeys(EVENT_ORDER, 0)
        path_pv: dict[str, int] = {}
        path_clicks: dict[str, int] = {}
        menu_counts: dict[str, int] = {}
        chip_counts: dict[str, int] = {}
        page_views = 0
        clicks = 0

        for row in rows:
            event = row["event"]
            if event in by_event:
                by_event[event] += 1
            path = row["path"] or ""
            try:
                meta = json.loads(row["meta"]) if row["meta"] else {}
            except (ValueError, TypeError):
                meta = {}

            if event == "page_view":
                page_views += 1
                path_pv[path] = path_pv.get(path, 0) + 1
            elif event in CLICK_EVENTS:
                clicks += 1
                path_clicks[path] = path_clicks.get(path, 0) + 1
                layer = _meta_layer(meta)
                if layer:
                    menu_counts[layer] = menu_counts.get(layer, 0) + 1
                target = _meta_target(meta)
                if target:
                    chip_counts[target] = chip_counts.get(target, 0) + 1

        top = sorted(
            (
                {"path": p, "pv": pv, "clicks": path_clicks.get(p, 0)}
                for p, pv in path_pv.items()
            ),
            key=lambda d: d["pv"],
            reverse=True,
        )[:top_paths]

        return {
            "total_events": len(rows),
            "page_views": page_views,
            "clicks": clicks,
            "unique_paths": len(path_pv),
            "by_event": by_event,
            "event_buckets": [
                {"key": ev, "count": by_event[ev]} for ev in EVENT_ORDER
            ],
            "menu_buckets": _sorted_buckets(menu_counts),
            "chip_buckets": _sorted_buckets(chip_counts),
            "top_paths": top,
            "ctr": round(clicks / page_views, 4) if page_views else 0.0,
        }


def _sorted_buckets(counts: dict[str, int], *, limit: int = 12) -> list[dict[str, Any]]:
    items = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return [{"key": k, "count": v} for k, v in items]


nav_repo = NavRepository()
