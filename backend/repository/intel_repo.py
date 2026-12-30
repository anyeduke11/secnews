"""v0.8.10 P2 情报链仓储 — intel_items 表 (migration 140 schema)。

设计:
  - 连接经 ``backend.repository.db.get_connection`` (thread-local), 或由调用方
    注入 (单测 temp_db)。
  - 写方法**自行 commit** — 与 judgment_repo 同风格: 情报写入每条独立,
    不需要跨表事务 (与 v1_evidence_repo "事务归调用方" 不同)。
  - JSON 列 (hotspot_ids / payload / match_reasons) 在 repo 层统一
    ``json.dumps(ensure_ascii=False)``, 读回时交给 service 反序列化。
  - ``anchor_hotspot_id`` UNIQUE 是幂等锚点; insert 冲突由 service 先查
    ``exists_for_anchor`` 判定, DB UNIQUE 兜底。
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


class IntelRepository:
    """intel_items 单表仓储。"""

    _COLUMNS = (
        "id, intel_domain, item_type, anchor_hotspot_id, hotspot_ids, signal_ref, "
        "payload, confidence, match_score, match_reasons, status, created_by, "
        "reject_reason, status_source, created_at, updated_at"
    )

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    # ------------------------------------------------------------------
    # 读
    # ------------------------------------------------------------------
    def get(self, item_id: str) -> sqlite3.Row | None:
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM intel_items WHERE id = ?", (item_id,)
        ).fetchone()

    def exists_for_anchor(self, anchor_hotspot_id: str) -> bool:
        row = self._c().execute(
            "SELECT 1 FROM intel_items WHERE anchor_hotspot_id = ? LIMIT 1",
            (anchor_hotspot_id,),
        ).fetchone()
        return row is not None

    def list_items(
        self,
        *,
        status: str | None = None,
        intel_domain: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[sqlite3.Row]:
        sql = f"SELECT {self._COLUMNS} FROM intel_items WHERE 1 = 1"
        params: list[Any] = []
        if status:
            sql += " AND status = ?"
            params.append(status)
        if intel_domain:
            sql += " AND intel_domain = ?"
            params.append(intel_domain)
        sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        return self._c().execute(sql, params).fetchall()

    def count_by_status_domain(self) -> list[sqlite3.Row]:
        """按 (status, intel_domain) 聚合计数, 供右栏汇总与域计数。"""
        return self._c().execute(
            "SELECT status, intel_domain, COUNT(*) AS cnt FROM intel_items "
            "GROUP BY status, intel_domain"
        ).fetchall()

    def list_hotspot_candidates(self, since_iso: str, limit: int) -> list[sqlite3.Row]:
        """近窗口内属于四域、闸门放行且尚无情报草案的资讯 (提取 job 输入)。

        v0.11.0 Item #34: 仅 ``gate_status='allowed'`` 的锚点进入候选；
        ``pending`` / ``error`` / ``rejected`` / 未知或缺失状态一律拒绝（此前只
        排除 ``rejected``，未过闸的 pending/error 热点会被提取并自动确认）。
        SELECT 带出 ``gate_status`` 供消费方（自动确认前）做 gate 硬闸判定。
        """
        return self._c().execute(
            "SELECT h.id, h.title, h.summary, h.source, h.url, h.intel_domain, h.gate_status "
            "FROM hotspots h "
            "WHERE h.intel_domain != 'other' "
            "AND h.gate_status = 'allowed' "
            "AND h.ingested_at >= ? "
            "AND NOT EXISTS (SELECT 1 FROM intel_items i WHERE i.anchor_hotspot_id = h.id) "
            "ORDER BY h.ingested_at DESC LIMIT ?",
            (since_iso, limit),
        ).fetchall()

    # ------------------------------------------------------------------
    # 写
    # ------------------------------------------------------------------
    def insert(self, item: dict[str, Any]) -> None:
        """插入一条情报; 调用方负责 id / 时间戳 / JSON 已序列化字段之外的值。"""
        now = _utcnow_iso()
        conn = self._c()
        conn.execute(
            "INSERT INTO intel_items (id, intel_domain, item_type, anchor_hotspot_id, "
            "hotspot_ids, signal_ref, payload, confidence, match_score, match_reasons, "
            "status, created_by, reject_reason, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                item["id"],
                item["intel_domain"],
                item["item_type"],
                item["anchor_hotspot_id"],
                _dumps(item.get("hotspot_ids", [])),
                item.get("signal_ref"),
                _dumps(item.get("payload", {})),
                float(item.get("confidence", 0.0)),
                float(item.get("match_score", 0.0)),
                _dumps(item.get("match_reasons", [])),
                item.get("status", "draft"),
                item.get("created_by", "agent"),
                item.get("reject_reason"),
                item.get("created_at", now),
                now,
            ),
        )
        conn.commit()

    def update_status(
        self, item_id: str, status: str, reject_reason: str | None = None,
        status_source: str | None = None,
    ) -> bool:
        """状态迁移; 返回是否命中一行 (False = 不存在)。

        v0.11.0 FR-4: ``status_source`` 显式传入才覆写 (None = 保留原值,
        存量回填不被无关迁移冲掉)。
        """
        conn = self._c()
        sets = "status = ?, reject_reason = ?, updated_at = ?"
        params: list[Any] = [status, reject_reason, _utcnow_iso()]
        if status_source is not None:
            sets += ", status_source = ?"
            params.append(status_source)
        cur = conn.execute(
            f"UPDATE intel_items SET {sets} WHERE id = ?", (*params, item_id),
        )
        conn.commit()
        return cur.rowcount > 0

    def update_payload(
        self,
        item_id: str,
        payload: dict[str, Any],
        *,
        confidence: float | None = None,
        match_reasons: list[str] | None = None,
    ) -> bool:
        """修正草案 payload (仅 draft, 由 service 校验状态); 返回是否命中。"""
        sets = ["payload = ?", "updated_at = ?"]
        params: list[Any] = [_dumps(payload), _utcnow_iso()]
        if confidence is not None:
            sets.append("confidence = ?")
            params.append(float(confidence))
        if match_reasons is not None:
            sets.append("match_reasons = ?")
            params.append(_dumps(match_reasons))
        params.append(item_id)
        conn = self._c()
        cur = conn.execute(
            f"UPDATE intel_items SET {', '.join(sets)} WHERE id = ?", params
        )
        conn.commit()
        return cur.rowcount > 0


__all__ = ["IntelRepository"]
