"""v0.8.10 P4 建议仓储 — advice_drafts 表 (migration 142 schema)。

设计:
  - 幂等锚点 = 部分唯一索引 (intel_ref, profile_ref, advice_type)
    WHERE status != 'dismissed'; insert 冲突由 service 先查
    ``find_active_anchor`` 判定, DB UNIQUE 兜底。
  - JSON 列 (knowledge_refs / body) 在 repo 层序列化, 读回交给 service 反序列化。
  - 写方法自行 commit (与 intel_repo 同风格)。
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


class AdviceRepository:
    """advice_drafts 单表仓储。"""

    _COLUMNS = (
        "id, profile_ref, intel_ref, knowledge_refs_json, advice_type, body_json, "
        "match_score, low_relevance, provider, status, case_id, created_at, updated_at"
    )

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    # ------------------------------------------------------------------
    # 读
    # ------------------------------------------------------------------
    def get(self, advice_id: str) -> sqlite3.Row | None:
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM advice_drafts WHERE id = ?", (advice_id,)
        ).fetchone()

    def find_active_anchor(
        self, *, intel_ref: str, profile_ref: str, advice_type: str
    ) -> sqlite3.Row | None:
        """幂等查询 — dismissed 不算命中 (与部分唯一索引对齐)。"""
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM advice_drafts "
            "WHERE intel_ref = ? AND profile_ref = ? AND advice_type = ? "
            "AND status != 'dismissed' LIMIT 1",
            (intel_ref, profile_ref, advice_type),
        ).fetchone()

    def list_drafts(
        self,
        *,
        status: str | None = None,
        advice_type: str | None = None,
        profile_ref: str | None = None,
        intel_ref: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[sqlite3.Row]:
        sql = f"SELECT {self._COLUMNS} FROM advice_drafts WHERE 1 = 1"
        params: list[Any] = []
        if status:
            sql += " AND status = ?"
            params.append(status)
        if advice_type:
            sql += " AND advice_type = ?"
            params.append(advice_type)
        if profile_ref:
            sql += " AND profile_ref = ?"
            params.append(profile_ref)
        if intel_ref:
            sql += " AND intel_ref = ?"
            params.append(intel_ref)
        sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        return self._c().execute(sql, params).fetchall()

    def count_by_status_type(self) -> list[sqlite3.Row]:
        return self._c().execute(
            "SELECT status, advice_type, COUNT(*) AS cnt FROM advice_drafts "
            "GROUP BY status, advice_type"
        ).fetchall()

    # ------------------------------------------------------------------
    # 写
    # ------------------------------------------------------------------
    def insert(self, draft: dict[str, Any]) -> None:
        """插入一条建议草稿; 调用方负责 id 与 JSON 字段序列化。"""
        now = _utcnow_iso()
        self._c().execute(
            "INSERT INTO advice_drafts (id, profile_ref, intel_ref, knowledge_refs_json, "
            "advice_type, body_json, match_score, low_relevance, provider, status, case_id, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                draft["id"],
                draft["profile_ref"],
                draft["intel_ref"],
                _dumps(draft.get("knowledge_refs") or []),
                draft["advice_type"],
                _dumps(draft.get("body") or {}),
                float(draft.get("match_score") or 0.0),
                int(draft.get("low_relevance") or 0),
                draft.get("provider"),
                draft.get("status") or "draft",
                draft.get("case_id"),
                draft.get("created_at") or now,
                now,
            ),
        )
        self._c().commit()

    def set_status(self, advice_id: str, status: str) -> int:
        cur = self._c().execute(
            "UPDATE advice_drafts SET status = ?, updated_at = ? WHERE id = ?",
            (status, _utcnow_iso(), advice_id),
        )
        self._c().commit()
        return cur.rowcount

    def write_qa(self, advice_id: str, qa: dict) -> int:
        """v0.11.0 FR-12: 质检结果合入 ``body_json["qa"]`` (沿用 dismiss 留痕先例,
        不新增列; PRD §5.4 改动边界)。行不存在 → 0。"""
        conn = self._c()
        row = conn.execute(
            "SELECT body_json FROM advice_drafts WHERE id = ?", (advice_id,)
        ).fetchone()
        if row is None:
            return 0
        try:
            body = json.loads(row["body_json"] or "{}")
        except ValueError:
            body = {}
        if not isinstance(body, dict):
            body = {}
        body["qa"] = qa
        cur = conn.execute(
            "UPDATE advice_drafts SET body_json = ?, updated_at = ? WHERE id = ?",
            (_dumps(body), _utcnow_iso(), advice_id),
        )
        conn.commit()
        return cur.rowcount

    def dismiss_open_by_intel(self, intel_ref: str, *, reason: str, note: str) -> list[str]:
        """v0.8.12 FR-P0-08 联动: 引用该情报的**非 dismissed** 建议全部转 dismissed。

        留痕写在既有 ``body_json`` 内 (``dismiss_reason`` / ``dismiss_note``),
        不新增列 (PRD §5.4 改动边界)。``WHERE status != 'dismissed'`` 守卫保证
        已驳回历史行不被改写 (不覆盖其既有理由链路)。返回被改判的建议 id 列表。
        """
        conn = self._c()
        rows = conn.execute(
            "SELECT id, body_json FROM advice_drafts "
            "WHERE intel_ref = ? AND status != 'dismissed' ORDER BY created_at",
            (intel_ref,),
        ).fetchall()
        now, changed = _utcnow_iso(), []
        for row in rows:
            try:
                body = json.loads(row["body_json"] or "{}")
            except ValueError:
                body = {}
            if not isinstance(body, dict):
                body = {}
            body["dismiss_reason"], body["dismiss_note"] = reason, note
            cur = conn.execute(
                "UPDATE advice_drafts SET status = 'dismissed', body_json = ?, "
                "updated_at = ? WHERE id = ? AND status != 'dismissed'",
                (_dumps(body), now, row["id"]),
            )
            if cur.rowcount:
                changed.append(row["id"])
        conn.commit()
        return changed

    def dismiss_manual(self, advice_id: str, *, reason: str | None = None) -> int:
        """v0.8.12 B3.1 人工驳回 (AC-07 入口): 转 dismissed, 可选理由留痕 body_json。

        与 ``dismiss_open_by_intel`` 同留痕模式 (dismiss_reason/dismiss_note, 不加列);
        ``WHERE status != 'dismissed'`` 守卫防覆盖历史驳回行。
        """
        conn = self._c()
        row = conn.execute(
            "SELECT body_json FROM advice_drafts WHERE id = ? AND status != 'dismissed'",
            (advice_id,),
        ).fetchone()
        if row is None:
            return 0
        try:
            body = json.loads(row["body_json"] or "{}")
        except ValueError:
            body = {}
        if not isinstance(body, dict):
            body = {}
        if reason:
            body["dismiss_reason"], body["dismiss_note"] = "manual", reason[:500]
        cur = conn.execute(
            "UPDATE advice_drafts SET status = 'dismissed', body_json = ?, "
            "updated_at = ? WHERE id = ? AND status != 'dismissed'",
            (_dumps(body), _utcnow_iso(), advice_id),
        )
        conn.commit()
        return cur.rowcount

    def set_case_id(self, advice_id: str, case_id: str) -> int:
        cur = self._c().execute(
            "UPDATE advice_drafts SET case_id = ?, updated_at = ? WHERE id = ?",
            (case_id, _utcnow_iso(), advice_id),
        )
        self._c().commit()
        return cur.rowcount