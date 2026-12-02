"""v0.9.0 V2 (K2) RunReceiptRepository — v1_run_receipts 单表 (migration 146 schema).

设计:
  - 连接经 ``backend.repository.db.get_connection`` (thread-local), 或由调用方注入
    (单测 temp_db) — 与 advice_suppress_repo / artifact_repo 同风格, 写方法自行 commit。
  - 一行 = 一次「run 已终态 done 且 artifact 已登记」的收口回执; ``run_id`` 有唯一索引,
    重复写走 upsert 覆盖 (产物内容变了 → hash 跟着变, 首写 created_at 不动)。
  - **只在成功分支被调用**: 失败 / 无 artifact 的 run 不写回执 (禁止空回执蒙混),
    缺件情况由 ``kpi_service.run_receipt_stats`` 的 with_artifact / with_receipt 显式给出。
  - 时间戳写 ISO-UTC 文本 (与 v1_runs.created_at 同形), 不依赖 DDL 的 localtime 默认值。
"""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timezone
from typing import Any

from backend.repository.db import get_connection

_ULID_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")


def _receipt_ulid() -> str:
    """回执 ID = 'rcpt_' + 26 字符 ULID (与 run_service._run_ulid 同形态)。"""
    return "rcpt_" + "".join(random.choice(_ULID_ALPHABET) for _ in range(26))


class RunReceiptRepository:
    """v1_run_receipts 单表仓储 (幂等写 + 按 run 计数)。"""

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    def upsert_receipt(
        self,
        *,
        run_id: str,
        artifact_id: str,
        receipt_hash: str,
        executor: str | None = None,
        outcome: str = "done",
        summary: str | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        """按 run_id 幂等写回执, 返回落库行。

        越界值 (空 run_id / 空 hash) 不静默兜底 —— 直接抛, 让「回执造假」在写入口
        就失败 (K2 三件套纪律)。
        """
        if not run_id or not artifact_id or not receipt_hash:
            raise ValueError(
                f"receipt requires run_id + artifact_id + receipt_hash "
                f"(got run_id={run_id!r} artifact_id={artifact_id!r} hash={bool(receipt_hash)})"
            )
        now = created_at or _utcnow_iso()
        existing = self._c().execute(
            "SELECT id FROM v1_run_receipts WHERE run_id = ?", (run_id,)
        ).fetchone()
        if existing is None:
            rid = _receipt_ulid()
            self._c().execute(
                "INSERT INTO v1_run_receipts "
                "(id, run_id, artifact_id, executor, outcome, receipt_hash, summary, "
                " created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    rid, run_id, artifact_id, executor, outcome,
                    receipt_hash, (summary or "")[:500] or None, now, now,
                ),
            )
        else:
            rid = existing["id"]
            # 覆盖内容列, 保留首写 created_at (回执的出现时间不可漂移)
            self._c().execute(
                "UPDATE v1_run_receipts SET artifact_id = ?, executor = ?, outcome = ?, "
                "receipt_hash = ?, summary = ?, updated_at = ? WHERE id = ?",
                (
                    artifact_id, executor, outcome, receipt_hash,
                    (summary or "")[:500] or None, now, rid,
                ),
            )
        self._c().commit()
        return self.get(run_id) or {"id": rid, "run_id": run_id}

    def get(self, run_id: str) -> dict[str, Any] | None:
        row = self._c().execute(
            "SELECT * FROM v1_run_receipts WHERE run_id = ?", (run_id,)
        ).fetchone()
        return dict(row) if row is not None else None

    def count_for_run(self, run_id: str) -> int:
        """某 run 的回执行数 (正常 0 或 1; >1 = 唯一索引被绕过, 由调用方判异常)。"""
        row = self._c().execute(
            "SELECT COUNT(*) AS n FROM v1_run_receipts WHERE run_id = ?", (run_id,)
        ).fetchone()
        return int(row["n"]) if row else 0


run_receipt_repo = RunReceiptRepository()
