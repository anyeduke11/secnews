"""v0.8.12 B1 阻断记录仓储 — advice_suppressions 单表 (migration 145 schema)。

设计 (PRD §5.3 / §5.4 FR-P0-03):
  - 连接经 ``backend.repository.db.get_connection`` (thread-local), 或由调用方
    注入 (单测 temp_db) — 与 nav_repo / advice_repo 同风格, 写方法自行 commit。
  - 一行 = 一次「判定无相关 → 不生成建议」的阻断事实; ``candidate_profiles`` 存
    画像 **id** 的 JSON 数组文本 (不存画像正文, 更不存 LLM prompt/原文)。
  - ``mark_reverted`` = 置 reverted=1, **不删行** — 保留审计链 (OQ-03 不复用
    audit_log 的行级锚点理由)。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import Any

from backend.repository.db import get_connection

DECISIONS = ("no_relevant_profile", "no_profile", "other")
JUDGED_BY = ("ai", "literal_fallback")

_COLUMNS = (
    "id, intel_ref, candidate_profiles, decision, reason_summary, "
    "judged_by, reverted, created_at"
)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")


class AdviceSuppressRepository:
    """advice_suppressions 单表仓储 (写入 + 按日/按条目查询 + 回转标记)。"""

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    # ------------------------------------------------------------------
    # 写
    # ------------------------------------------------------------------
    def record(
        self,
        *,
        intel_ref: str,
        decision: str,
        judged_by: str,
        candidate_profiles: list[str] | None = None,
        reason_summary: str | None = None,
        created_at: str | None = None,
    ) -> int:
        """落一条阻断记录, 返回自增 id。

        ``decision`` / ``judged_by`` 由 migration 145 CHECK 约束; 这里不重复校验
        (调用方为服务层受控路径, 越界值应直接抛 sqlite3.IntegrityError 暴露)。
        """
        cur = self._c().execute(
            "INSERT INTO advice_suppressions (intel_ref, candidate_profiles, decision, "
            "reason_summary, judged_by, reverted, created_at) "
            "VALUES (?, ?, ?, ?, ?, 0, ?)",
            (
                intel_ref,
                json.dumps(list(candidate_profiles or []), ensure_ascii=False),
                decision,
                reason_summary,
                judged_by,
                created_at or _utcnow_iso(),
            ),
        )
        self._c().commit()
        return int(cur.lastrowid or 0)

    def mark_reverted(self, suppress_id: int) -> int:
        """「我不同意」回转: 置 reverted=1 (不删行)。返回受影响行数。"""
        cur = self._c().execute(
            "UPDATE advice_suppressions SET reverted = 1 WHERE id = ?",
            (suppress_id,),
        )
        self._c().commit()
        return cur.rowcount

    # ------------------------------------------------------------------
    # 读
    # ------------------------------------------------------------------
    def list_by_date(
        self, date_str: str, *, include_reverted: bool = True, limit: int = 200
    ) -> list[sqlite3.Row]:
        """按日 (UTC) 查看阻断记录 — /work「已挡条目」区数据源 (AC-06)。"""
        day = date.fromisoformat(date_str)
        upper = (day + timedelta(days=1)).isoformat()
        sql = f"SELECT {_COLUMNS} FROM advice_suppressions WHERE created_at >= ? AND created_at < ?"
        params: list[Any] = [day.isoformat(), upper]
        if not include_reverted:
            sql += " AND reverted = 0"
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        return self._c().execute(sql, params).fetchall()

    def list_by_intel(self, intel_ref: str, *, limit: int = 50) -> list[sqlite3.Row]:
        """按条目回查阻断历史 (回转锚点 / 抽检定位)。"""
        return self._c().execute(
            f"SELECT {_COLUMNS} FROM advice_suppressions "
            "WHERE intel_ref = ? ORDER BY created_at DESC LIMIT ?",
            (intel_ref, limit),
        ).fetchall()

    def get(self, suppress_id: int) -> sqlite3.Row | None:
        return self._c().execute(
            f"SELECT {_COLUMNS} FROM advice_suppressions WHERE id = ?",
            (suppress_id,),
        ).fetchone()


def row_to_dict(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    """读回归一: candidate_profiles JSON 文本 → list。"""
    payload = dict(row)
    try:
        profiles = json.loads(payload.get("candidate_profiles") or "[]")
    except (ValueError, TypeError):
        profiles = []
    payload["candidate_profiles"] = (
        [str(p) for p in profiles] if isinstance(profiles, list) else []
    )
    payload["reverted"] = bool(payload.get("reverted"))
    return payload


advice_suppress_repo = AdviceSuppressRepository()
