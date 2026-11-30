"""v0.8.10 P5 SLA 跟踪仓储 — workflow_slas 表 (migration 143 schema)。

设计:
  - 锚点 = 唯一索引 (tracked_ref, sla_type): 同一对象同一类 SLA 只有一行;
    sync 先查 ``find_by_key`` 再决定 insert / update, DB UNIQUE 兜底。
  - remind_policy 为 JSON 文本, 序列化在 repo 层完成 (与 advice_repo 同风格)。
  - status: active | reminded | overdue | closed; 状态迁移只走 service。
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


class WorkflowSlaRepository:
    """workflow_slas 单表仓储。"""

    _COLUMNS = (
        "id, tracked_ref, ref_type, sla_type, title, due_at, status, "
        "remind_policy, last_reminded_at, created_at, updated_at"
    )

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    # ------------------------------------------------------------------
    # 读
    # ------------------------------------------------------------------
    def get(self, sla_id: str) -> sqlite3.Row | None:
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM workflow_slas WHERE id = ?", (sla_id,)
        ).fetchone()

    def find_by_key(self, *, tracked_ref: str, sla_type: str) -> sqlite3.Row | None:
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM workflow_slas "
            "WHERE tracked_ref = ? AND sla_type = ?",
            (tracked_ref, sla_type),
        ).fetchone()

    def list_slas(
        self,
        *,
        status: str | None = None,
        sla_type: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[sqlite3.Row]:
        sql = f"SELECT {self._COLUMNS} FROM workflow_slas WHERE 1 = 1"
        params: list[Any] = []
        if status:
            sql += " AND status = ?"
            params.append(status)
        if sla_type:
            sql += " AND sla_type = ?"
            params.append(sla_type)
        sql += " ORDER BY due_at ASC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        return self._c().execute(sql, params).fetchall()

    def count_by_status(self) -> list[sqlite3.Row]:
        return self._c().execute(
            "SELECT sla_type, status, COUNT(*) AS cnt FROM workflow_slas "
            "GROUP BY sla_type, status"
        ).fetchall()

    # ------------------------------------------------------------------
    # 写
    # ------------------------------------------------------------------
    def insert(self, sla: dict[str, Any]) -> None:
        now = _utcnow_iso()
        self._c().execute(
            "INSERT INTO workflow_slas (id, tracked_ref, ref_type, sla_type, title, "
            "due_at, status, remind_policy, last_reminded_at, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sla["id"],
                sla["tracked_ref"],
                sla["ref_type"],
                sla["sla_type"],
                sla["title"],
                sla["due_at"],
                sla.get("status") or "active",
                _dumps(sla.get("remind_policy") or {"lead_hours": 24}),
                sla.get("last_reminded_at"),
                sla.get("created_at") or now,
                now,
            ),
        )
        self._c().commit()

    def update_schedule(self, sla_id: str, *, due_at: str, title: str) -> int:
        cur = self._c().execute(
            "UPDATE workflow_slas SET due_at = ?, title = ?, updated_at = ? WHERE id = ?",
            (due_at, title, _utcnow_iso(), sla_id),
        )
        self._c().commit()
        return cur.rowcount

    def mark_reminded(self, sla_id: str) -> int:
        now = _utcnow_iso()
        cur = self._c().execute(
            "UPDATE workflow_slas SET status = 'reminded', last_reminded_at = ?, "
            "updated_at = ? WHERE id = ?",
            (now, now, sla_id),
        )
        self._c().commit()
        return cur.rowcount

    def set_status(self, sla_id: str, status: str) -> int:
        cur = self._c().execute(
            "UPDATE workflow_slas SET status = ?, updated_at = ? WHERE id = ?",
            (status, _utcnow_iso(), sla_id),
        )
        self._c().commit()
        return cur.rowcount