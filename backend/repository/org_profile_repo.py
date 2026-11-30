"""v0.8.10 P4 画像仓储 — org_profiles 表 (migration 142 schema)。

设计:
  - 连接经 ``backend.repository.db.get_connection`` (thread-local), 或由调用方
    注入 (单测 temp_db)。
  - JSON 列 (tech_stack / compliance_obligations) 在 repo 层统一
    ``json.dumps(ensure_ascii=False)``; 读回交给 service 反序列化。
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


class OrgProfileRepository:
    """org_profiles 单表仓储。"""

    _COLUMNS = (
        "id, name, industry, tech_stack_json, compliance_obligations_json, "
        "environment, tlp_preference, status, created_at, updated_at"
    )

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    # ------------------------------------------------------------------
    # 读
    # ------------------------------------------------------------------
    def get(self, profile_id: str) -> sqlite3.Row | None:
        return self._c().execute(
            f"SELECT {self._COLUMNS} FROM org_profiles WHERE id = ?", (profile_id,)
        ).fetchone()

    def list_profiles(self, *, status: str | None = None) -> list[sqlite3.Row]:
        sql = f"SELECT {self._COLUMNS} FROM org_profiles WHERE 1 = 1"
        params: list[Any] = []
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY created_at DESC"
        return self._c().execute(sql, params).fetchall()

    # ------------------------------------------------------------------
    # 写
    # ------------------------------------------------------------------
    def insert(self, profile: dict[str, Any]) -> None:
        """插入一条画像; 调用方负责 id 与 JSON 字段序列化。"""
        now = _utcnow_iso()
        self._c().execute(
            "INSERT INTO org_profiles (id, name, industry, tech_stack_json, "
            "compliance_obligations_json, environment, tlp_preference, status, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                profile["id"],
                profile["name"],
                profile.get("industry"),
                _dumps(profile.get("tech_stack") or []),
                _dumps(profile.get("compliance_obligations") or []),
                profile.get("environment"),
                profile.get("tlp_preference"),
                profile.get("status") or "active",
                profile.get("created_at") or now,
                now,
            ),
        )
        self._c().commit()

    def update(self, profile_id: str, fields: dict[str, Any]) -> int:
        """按白名单列局部更新; 返回受影响行数 (0 = 不存在)。"""
        mapping = {
            "name": "name",
            "industry": "industry",
            "environment": "environment",
            "tlp_preference": "tlp_preference",
            "status": "status",
        }
        sets: list[str] = []
        params: list[Any] = []
        for key, column in mapping.items():
            if key in fields:
                sets.append(f"{column} = ?")
                params.append(fields[key])
        if "tech_stack" in fields:
            sets.append("tech_stack_json = ?")
            params.append(_dumps(fields["tech_stack"] or []))
        if "compliance_obligations" in fields:
            sets.append("compliance_obligations_json = ?")
            params.append(_dumps(fields["compliance_obligations"] or []))
        if not sets:
            return 1  # 无字段变更视为成功 (幂等)
        sets.append("updated_at = ?")
        params.append(_utcnow_iso())
        params.append(profile_id)
        cur = self._c().execute(
            f"UPDATE org_profiles SET {', '.join(sets)} WHERE id = ?", params
        )
        self._c().commit()
        return cur.rowcount

    def delete(self, profile_id: str) -> int:
        cur = self._c().execute("DELETE FROM org_profiles WHERE id = ?", (profile_id,))
        self._c().commit()
        return cur.rowcount