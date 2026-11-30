"""v0.8.10 P5 Watchdog 简报仓储 — workflow_briefs 表 (migration 143 schema)。

设计:
  - 幂等锚点 = 唯一索引 brief_date + period_no (一天一期, 期号单调)。
  - stats_json 在 repo 层序列化/反序列化, 正文 body_md 原样存取。
  - 写方法自行 commit (与 intel_repo / advice_repo 同风格)。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.repository.db import get_connection


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def row_to_brief(row: sqlite3.Row) -> dict[str, Any]:
    """行 → dict; stats_json 反序列化, 解析失败回退空 dict。"""
    data = dict(row)
    raw = data.pop("stats_json", "{}")
    try:
        data["stats"] = json.loads(raw or "{}")
    except (TypeError, ValueError):
        data["stats"] = {}
    return data


class WorkflowBriefRepository:
    """workflow_briefs 单表仓储。"""

    _COLUMNS = (
        "id, brief_date, period_no, body_md, stats_json, status, source, created_at"
    )

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    # ------------------------------------------------------------------
    # 读
    # ------------------------------------------------------------------
    def get(self, brief_id: str) -> sqlite3.Row | None:
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM workflow_briefs WHERE id = ?", (brief_id,)
        ).fetchone()

    def get_by_date(self, brief_date: str) -> sqlite3.Row | None:
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM workflow_briefs WHERE brief_date = ?",
            (brief_date,),
        ).fetchone()

    def next_period(self) -> int:
        row = self._c().execute(
            "SELECT COALESCE(MAX(period_no), 0) AS p FROM workflow_briefs"
        ).fetchone()
        return int(row["p"] if row else 0) + 1

    def earliest_date(self) -> str | None:
        row = self._c().execute(
            "SELECT MIN(brief_date) AS d FROM workflow_briefs"
        ).fetchone()
        return row["d"] if row and row["d"] else None

    def list_briefs(self, *, limit: int = 10, offset: int = 0) -> list[sqlite3.Row]:
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM workflow_briefs "
            "ORDER BY brief_date DESC, period_no DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()

    # ------------------------------------------------------------------
    # 写
    # ------------------------------------------------------------------
    def insert(self, brief: dict[str, Any]) -> None:
        self._c().execute(
            "INSERT INTO workflow_briefs (id, brief_date, period_no, body_md, "
            "stats_json, status, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                brief["id"],
                brief["brief_date"],
                int(brief["period_no"]),
                brief["body_md"],
                _dumps(brief.get("stats") or {}),
                brief.get("status") or "published",
                brief.get("source") or "watchdog",
                brief.get("created_at") or _utcnow_iso(),
            ),
        )
        self._c().commit()