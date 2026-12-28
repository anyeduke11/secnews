"""v0.11.0 P2 — 告警 ack 规则 (2026-12-28): 未 ack 数有界, 不再累积.

规则:
1. 同作用域 (metric, level, detail._dedupe_key) 未 ack 只保留最新一条 ——
   新告警落库前旧行自动 acked=1 (`auto:superseded`), 不删行;
2. warn 未 ack 超 7 天自动 ack (`auto:warn_ageout`); critical 不因龄 ack;
3. 不同 `_dedupe_key` 的事件型告警各自独立 (跨 run 越界不互相抹掉);
4. alert_ack_sla_job 每小时执行 ack 规则扫 (`apply_ack_rules_sweep`), 幂等。
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

from backend.repository.db import get_connection
from backend.services.observability_alert_service import (
    ACKED_BY_SUPERSEDED,
    ACKED_BY_WARN_AGE_OUT,
    ack_stale_warn,
    apply_ack_rules_sweep,
    supsede_stale_unacked,
)


def _iso(hours_ago: float = 0.0) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def _seed(
    conn,
    *,
    metric: str = "api.error_rate_pct",
    level: str = "critical",
    hours_ago: float = 0.0,
    detail: dict | None = None,
    acked: int = 0,
) -> int:
    fired = _iso(hours_ago)
    cur = conn.execute(
        "INSERT INTO observability_alerts (level, metric, value, threshold, "
        "window_minutes, detail, fired_at, cooldown_until, acked) "
        "VALUES (?, ?, 9.0, 5.0, 60, ?, ?, ?, ?)",
        (level, metric, json.dumps(detail or {}), fired, fired, acked),
    )
    return cur.lastrowid


def _unacked(conn, *where: str, params: tuple = ()) -> list[int]:
    sql = "SELECT id FROM observability_alerts WHERE COALESCE(acked, 0) = 0"
    for clause in where:
        sql += f" AND {clause}"
    return [int(r["id"]) for r in conn.execute(sql, params).fetchall()]


def _row(conn, aid: int) -> dict:
    r = conn.execute(
        "SELECT acked, acked_by, acked_at FROM observability_alerts WHERE id = ?", (aid,)
    ).fetchone()
    return {"acked": r["acked"], "acked_by": r["acked_by"], "acked_at": r["acked_at"]}


def test_new_alert_supersedes_older_metric_alert(temp_db):
    """新告警落库前, 同 (metric, level) 的旧未 ack 行被顶替 (acked_by=auto:superseded)."""
    conn = get_connection()
    old1 = _seed(conn, hours_ago=3)
    old2 = _seed(conn, hours_ago=2)

    async def _fire():
        from backend.services.observability_alert_service import fire_alert

        return await fire_alert(
            metric="api.error_rate_pct", level="critical", value=25.0,
            threshold=15.0, cooldown_minutes=60,
        )

    new_id = asyncio.run(_fire())
    assert new_id is not None
    for aid in (old1, old2):
        row = _row(conn, aid)
        assert row["acked"] == 1
        assert row["acked_by"] == ACKED_BY_SUPERSEDED
        assert row["acked_at"]
    assert _unacked(conn, "metric = 'api.error_rate_pct'", "level = 'critical'") == [int(new_id)]


def test_distinct_dedupe_keys_are_not_superseded(temp_db):
    """不同 `_dedupe_key` 的事件型告警各自独立: 跨 run 越界互不抹掉."""
    conn = get_connection()

    async def _fire(run_id: str):
        from backend.services.observability_alert_service import fire_alert

        return await fire_alert(
            metric="executor.boundary_violation", level="critical", value=1.0,
            threshold=1.0, detail={"run_id": run_id}, cooldown_minutes=60,
            dedupe_key=run_id,
        )

    a = asyncio.run(_fire("run-a"))
    b = asyncio.run(_fire("run-b"))
    assert a is not None and b is not None
    assert set(_unacked(conn, "metric = 'executor.boundary_violation'")) == {int(a), int(b)}


def test_same_dedupe_key_recurrence_supersedes(temp_db):
    """同 `_dedupe_key` 重复触发 (workflow-sla per tracked_ref) → 旧行被顶替."""
    conn = get_connection()
    key = "workflow-sla:ref-1"
    old = _seed(
        conn, metric="workflow.sla_overdue", level="warn", hours_ago=30,
        detail={"_dedupe_key": key},
    )

    async def _fire():
        from backend.services.observability_alert_service import fire_alert

        return await fire_alert(
            metric="workflow.sla_overdue", level="warn", value=1.0, threshold=1.0,
            detail={"tracked_ref": "ref-1"}, cooldown_minutes=60, dedupe_key=key,
        )

    new_id = asyncio.run(_fire())
    assert new_id is not None
    assert _row(conn, old)["acked"] == 1
    assert _unacked(conn, "metric = 'workflow.sla_overdue'") == [int(new_id)]


def test_ack_stale_warn_acks_old_warn_only(temp_db):
    """规则②: warn 超 7 天自动 ack; 新 warn 与旧 critical 不动."""
    conn = get_connection()
    old_warn = _seed(conn, level="warn", hours_ago=24 * 10)
    fresh_warn = _seed(conn, level="warn", hours_ago=2)
    old_crit = _seed(conn, level="critical", hours_ago=24 * 10)
    n = ack_stale_warn(conn, now_iso=_iso(), cutoff_iso=_iso(hours_ago=24 * 7))
    assert n == 1
    assert _row(conn, old_warn)["acked_by"] == ACKED_BY_WARN_AGE_OUT
    assert _row(conn, fresh_warn)["acked"] == 0
    assert _row(conn, old_crit)["acked"] == 0  # critical 不因龄 ack


def test_apply_ack_rules_sweep_keeps_newest_and_is_idempotent(temp_db):
    """规则扫: 每组留最新未 ack; 再跑一遍 0 变更 (幂等)."""
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    _seed(conn, hours_ago=30)
    _seed(conn, hours_ago=10)
    newest = _seed(conn, hours_ago=1)
    ev1 = _seed(
        conn, metric="executor.boundary_violation", hours_ago=5,
        detail={"_dedupe_key": "run-x"},
    )
    ev2 = _seed(
        conn, metric="executor.boundary_violation", hours_ago=4,
        detail={"_dedupe_key": "run-y"},
    )
    old_warn = _seed(conn, metric="api.p95_latency_ms", level="warn", hours_ago=24 * 8)

    first = apply_ack_rules_sweep(
        conn, now_iso=_iso(), warn_cutoff_iso=_iso(hours_ago=24 * 7)
    )
    assert first["superseded"] == 2
    assert first["warn_ageout"] == 1
    assert set(_unacked(conn)) == {int(newest), int(ev1), int(ev2)}
    assert _row(conn, old_warn)["acked_by"] == ACKED_BY_WARN_AGE_OUT

    second = apply_ack_rules_sweep(
        conn, now_iso=_iso(), warn_cutoff_iso=_iso(hours_ago=24 * 7)
    )
    assert second == {"superseded": 0, "warn_ageout": 0}


def test_supsede_stale_unacked_helper_skips_other_dedupe_keys(temp_db):
    """直接调 helper: dedupe_key=None 只顶替无 `_dedupe_key` 的行."""
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    metric_only = _seed(conn, hours_ago=3)
    event_row = _seed(conn, hours_ago=2, detail={"_dedupe_key": "run-q"})
    acked = supsede_stale_unacked(
        conn, metric="api.error_rate_pct", level="critical", now_iso=_iso()
    )
    assert acked == [int(metric_only)]
    assert _row(conn, event_row)["acked"] == 0


def test_alert_ack_sla_job_runs_ack_rule_sweep(temp_db):
    """挂点: alert_ack_sla_job 每小时真的跑 ack 规则扫 (不是只有 helper)."""
    from backend.scheduler.jobs.maintenance import alert_ack_sla_job

    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    old1 = _seed(conn, hours_ago=30)
    newest = _seed(conn, hours_ago=1)
    asyncio.run(alert_ack_sla_job())
    assert _row(conn, old1)["acked"] == 1
    assert _row(conn, newest)["acked"] == 0
