"""v1.0 T12 RunRepository — v1_runs 主表CRUD + 幂等检索."""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from backend.repository.db import get_connection


def _budget_from_envelope(envelope: dict[str, Any]) -> tuple[int | None, int | None]:
    """B2-FR-6 (C12): 从审批信封派生 (budget_tokens, budget_seconds)。

    单一真源原则 (D15=b 最小写面): seconds=``plan.total_timeout_sec`` (执行体
    实际消费的总预算, execution_plan schema 默认 600); tokens=pi 引擎会话
    ``maxTokens`` (agentdir.MAX_TOKENS, 函数内惰性 import 避免 repo→agent_engine
    模块级耦合; 取不到引擎常量时返回 None 而非臆造数字)。信封缺 plan/字段非法
    → (None, None), 由调用方 COALESCE 保留旧值。
    """
    plan = envelope.get("plan") if isinstance(envelope, dict) else None
    secs: int | None = None
    if isinstance(plan, dict):
        try:
            v = int(plan.get("total_timeout_sec"))
            secs = v if v > 0 else None
        except (TypeError, ValueError):
            secs = None
    if secs is None:
        return None, None
    try:
        from backend.agent_engine.agentdir import MAX_TOKENS
        tokens: int | None = int(MAX_TOKENS)
    except Exception:
        tokens = None
    return tokens, secs


class RunRepository:
    """Run 仓储 — 对齐 contracts §7 字段 + 三层幂等 (§7.4)."""

    def __init__(self, conn: sqlite3.Connection | None = None) -> None:
        self._conn = conn

    def _c(self) -> sqlite3.Connection:
        return self._conn or get_connection()

    def insert(self, r: dict[str, Any]) -> None:
        self._c().execute(
            "INSERT INTO v1_runs "
            "(id, action_id, attempt, skill_id, protocol, trigger_source, "
            " idempotency_key, status, inputs_json, steps_json, "
            " budget_tokens, budget_seconds, started_at, finished_at, duration_ms, "
            " result_excerpt, error, artifact_ids_json, "
            " revision, created_at, updated_at, allowed_actions_json, reason, "
            " plan_json, policy_version, outcome) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                r["id"], r["action_id"], r.get("attempt", 1), r.get("skill_id"),
                r["protocol"], r["trigger_source"], r["idempotency_key"],
                r.get("status", "queued"),
                json.dumps(r.get("inputs", {}), ensure_ascii=False),
                json.dumps(r.get("steps", []), ensure_ascii=False),
                r.get("budget_tokens"), r.get("budget_seconds"),
                r.get("started_at"), r.get("finished_at"), r.get("duration_ms"),
                r.get("result_excerpt"), r.get("error"),
                json.dumps(r.get("artifact_ids", []), ensure_ascii=False),
                r.get("revision", 1),
                r.get("created_at"), r.get("updated_at"),
                json.dumps(r.get("allowed_actions", [])),
                r.get("reason"),
                json.dumps(r.get("plan", {}), ensure_ascii=False),
                r.get("policy_version"), r.get("outcome"),
            ),
        )
        self._c().commit()

    def get(self, run_id: str) -> dict[str, Any] | None:
        row = self._c().execute(
            "SELECT * FROM v1_runs WHERE id = ?", (run_id,),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def find_by_idem(self, action_id: str, idempotency_key: str) -> dict[str, Any] | None:
        """contracts §7.4: (action_id, idempotency_key) 命中已存在 → 200 + replayed."""
        row = self._c().execute(
            "SELECT * FROM v1_runs WHERE action_id = ? AND idempotency_key = ? "
            "ORDER BY created_at DESC LIMIT 1",
            (action_id, idempotency_key),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def find_by_action_attempt(self, action_id: str, attempt: int) -> dict[str, Any] | None:
        """contracts §7.4: 同一 (action_id, attempt) 只 1 Run (UNIQUE INDEX 也保证)."""
        row = self._c().execute(
            "SELECT * FROM v1_runs WHERE action_id = ? AND attempt = ?",
            (action_id, attempt),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def list_by_action(
        self, action_id: str, *, status: str | None = None,
        limit: int = 50, offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        where = ["action_id = ?"]
        params: list[Any] = [action_id]
        if status:
            where.append("status = ?")
            params.append(status)
        sql_where = " AND ".join(where)
        total = self._c().execute(
            f"SELECT COUNT(*) FROM v1_runs WHERE {sql_where}", params,
        ).fetchone()[0]
        rows = self._c().execute(
            f"SELECT * FROM v1_runs WHERE {sql_where} ORDER BY attempt ASC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        ).fetchall()
        return [self._row_to_dict(r) for r in rows], total

    def list_queued_with_approved_plan(self, limit: int) -> list[dict[str, Any]]:
        """v0.9.0 V2: 全局枚举「queued 且信封已审批」的 run (自动执行 job 唯一取数口)。

        既有 ``list_by_action`` 强制 action_id, 无全局视图。``execution_plan_json`` 由
        ``set_execution_plan`` 以 ``json.dumps`` 写入 (JSON 文本), 故用 SQLite
        ``json_extract`` 在 SQL 侧筛 ``$.status = 'approved'``; ``created_at`` 升序
        = 先到先得, 单轮取 ``limit`` 条。

        ``CASE + json_valid`` 而非裸 ``json_extract``: 一条手改坏的 JSON 会让
        ``json_extract`` 直接抛 "malformed JSON", 每 10min 的 tick 从此永久报错 ——
        坏行应当只是**选不出来**, 不能拖垮整轮。
        """
        rows = self._c().execute(
            "SELECT * FROM v1_runs "
            "WHERE status = 'queued' AND execution_plan_json IS NOT NULL "
            "  AND CASE WHEN json_valid(execution_plan_json) "
            "           THEN json_extract(execution_plan_json, '$.status') END = 'approved' "
            "ORDER BY created_at ASC LIMIT ?",
            (limit,),
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def transition(
        self, run_id: str, from_status: str | tuple[str, ...], to_status: str, *,
        outcome: str | None = None, started_at: str | None = None,
        finished_at: str | None = None, duration_ms: int | None = None,
        result_excerpt: str | None = None, error: str | None = None,
        artifact_ids: list[str] | None = None,
        allowed_actions: list[str] | None = None,
        executor: str | None = None,
    ) -> int:
        """R-1 人工回执: CAS 状态迁移 — WHERE id=? AND status IN (from)。

        状态与 outcome 同语句原子更新（单 revision bump）；rowcount=0 = 状态竞争
        或 run 不存在，调用方转 409/404。终端字段仅在不为 None 时写入。
        """
        if isinstance(from_status, str):
            from_status = (from_status,)
        guards = ",".join("?" for _ in from_status)
        sets = ["status = ?", "revision = revision + 1",
                "updated_at = datetime('now', 'localtime')"]
        params: list[Any] = [to_status]
        if outcome is not None:
            sets.append("outcome = ?")
            params.append(outcome)
        if started_at is not None:
            sets.append("started_at = ?")
            params.append(started_at)
        if finished_at is not None:
            sets.append("finished_at = ?")
            params.append(finished_at)
        if duration_ms is not None:
            sets.append("duration_ms = ?")
            params.append(duration_ms)
        if result_excerpt is not None:
            sets.append("result_excerpt = ?")
            params.append(result_excerpt)
        if error is not None:
            sets.append("error = ?")
            params.append(error)
        if artifact_ids is not None:
            sets.append("artifact_ids_json = ?")
            params.append(json.dumps(artifact_ids))
        if allowed_actions is not None:
            sets.append("allowed_actions_json = ?")
            params.append(json.dumps(allowed_actions))
        if executor is not None:
            sets.append("executor = ?")
            params.append(executor)
        params.extend([run_id, *from_status])
        cur = self._c().execute(
            f"UPDATE v1_runs SET {', '.join(sets)} "
            f"WHERE id = ? AND status IN ({guards})",
            params,
        )
        self._c().commit()
        return cur.rowcount

    def set_execution_plan(
        self, run_id: str, envelope: dict[str, Any], boundary_hash: str | None,
    ) -> int:
        """R-2 (C3-2): ExecutionPlan 信封落列 (execution_plan_json + boundary_hash)。

        envelope 为完整信封 (plan/status/submitted_by/...); 调用方 (service) 负责
        状态机守卫 (draft/approved/rejected) 与 run 状态检查 (queued/claimed)。

        B2-FR-6 (C12): 同点接线 budget 两列 —— 预算唯一真源=审批信封
        (``plan.total_timeout_sec`` × pi 引擎 ``MAX_TOKENS``), 派生值为 None 时
        COALESCE 保留旧值不清空; 禁止另造预算源。
        """
        tokens, secs = _budget_from_envelope(envelope)
        cur = self._c().execute(
            "UPDATE v1_runs SET execution_plan_json = ?, boundary_hash = ?, "
            "budget_tokens = COALESCE(?, budget_tokens), "
            "budget_seconds = COALESCE(?, budget_seconds), "
            "revision = revision + 1, updated_at = datetime('now', 'localtime') "
            "WHERE id = ?",
            (json.dumps(envelope, ensure_ascii=False), boundary_hash,
             tokens, secs, run_id),
        )
        self._c().commit()
        return cur.rowcount

    def update_status(
        self, run_id: str, new_status: str, *,
        finished_at: str | None = None, duration_ms: int | None = None,
        result_excerpt: str | None = None, error: str | None = None,
        artifact_ids: list[str] | None = None,
        allowed_actions: list[str] | None = None, reason: str | None = None,
    ) -> int:
        sets = ["status = ?", "revision = revision + 1", "updated_at = datetime('now', 'localtime')"]
        params: list[Any] = [new_status]
        if finished_at is not None:
            sets.append("finished_at = ?")
            params.append(finished_at)
        if duration_ms is not None:
            sets.append("duration_ms = ?")
            params.append(duration_ms)
        if result_excerpt is not None:
            sets.append("result_excerpt = ?")
            params.append(result_excerpt)
        if error is not None:
            sets.append("error = ?")
            params.append(error)
        if artifact_ids is not None:
            sets.append("artifact_ids_json = ?")
            params.append(json.dumps(artifact_ids))
        if allowed_actions is not None:
            sets.append("allowed_actions_json = ?")
            params.append(json.dumps(allowed_actions))
        if reason is not None:
            sets.append("reason = ?")
            params.append(reason)
        params.append(run_id)
        cur = self._c().execute(
            f"UPDATE v1_runs SET {', '.join(sets)} WHERE id = ?", params,
        )
        self._c().commit()
        return cur.rowcount

    def update_outcome(
        self, run_id: str, outcome: str, *,
        reason: str | None = None, policy_version: str | None = None,
        finished_at: str | None = None, duration_ms: int | None = None,
    ) -> int:
        """P1-1/M1: 账本 outcome 终判 (done|failed|cancelled|timeout|needs_human)。

        与 v1.0 七态 status 并存: outcome 是"账本语义结论", 供失败面板/G1 聚合。
        """
        sets = ["outcome = ?", "revision = revision + 1",
                "updated_at = datetime('now', 'localtime')"]
        params: list[Any] = [outcome]
        if reason is not None:
            sets.append("reason = ?")
            params.append(reason)
        if policy_version is not None:
            sets.append("policy_version = ?")
            params.append(policy_version)
        if finished_at is not None:
            sets.append("finished_at = ?")
            params.append(finished_at)
        if duration_ms is not None:
            sets.append("duration_ms = ?")
            params.append(duration_ms)
        params.append(run_id)
        cur = self._c().execute(
            f"UPDATE v1_runs SET {', '.join(sets)} WHERE id = ?", params,
        )
        self._c().commit()
        return cur.rowcount

    def reset_for_retry(self, run_id: str, *, started_at: str) -> int:
        """P1-1 failed Run 原地重试: 清终态与失败痕迹, 回到 running。

        仅限调用方守卫后的账本 proposal Run (status='failed') — 失败史留应用
        日志, 账本行保持"一提案一 Run"不变量与 artifact 命名稳定。
        update_status/update_outcome 传 None 不清列, 复位语义需要显式 UPDATE。
        """
        cur = self._c().execute(
            "UPDATE v1_runs SET status = 'running', outcome = NULL, error = NULL, "
            "reason = NULL, result_excerpt = NULL, artifact_ids_json = '[]', "
            "finished_at = NULL, duration_ms = NULL, started_at = ?, "
            "revision = revision + 1, updated_at = datetime('now', 'localtime') "
            "WHERE id = ?",
            (started_at, run_id),
        )
        self._c().commit()
        return cur.rowcount

    def _row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        for k in ("inputs", "steps", "artifact_ids", "allowed_actions", "plan",
                  "execution_plan"):
            json_key = f"{k}_json"
            if json_key in d and d[json_key] is not None:
                try:
                    d[k] = json.loads(d[json_key])
                except (json.JSONDecodeError, TypeError):
                    d[k] = {} if k in ("inputs", "plan", "execution_plan") else []
            else:
                d[k] = {} if k in ("inputs", "plan", "execution_plan") else []
        return d
