"""Item 27 — ack sweep 与 24h escalation 的端到端守卫 (2026-12-30).

背景: ``alert_ack_sla_job`` 先跑 ``apply_ack_rules_sweep`` (同 metric/level
只留最新未 ack) 再扫 >24h critical 升级。旧实现下高频 critical 每次重发都会
把上一条顶替成 ``auto:superseded`` → 组内永远没有 >24h 的未 ack 行 →
FR-9「critical 24h 未 ack 升级」永不触发。

修复口径: 顶替仍保留「每组只留最新一条」的降噪语义, 但把本组最早未 ack
时刻 (``_chain_started_at``) 沿 detail 带到留下的新行; 升级按链起点判定。

三条验收路径:
1. 未满 24h 不得被 sweep 遮蔽 (留未 ack、不升级);
2. 满 24h 能升级 (escalated_at 落 detail + audit 留痕);
3. 同 metric/level 高频场景 (反复重发后仍能升级, 且 24h 内不重复升级)。
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

from backend.repository.db import get_connection
from backend.services.observability_alert_service import ACKED_BY_SUPERSEDED

# detail JSON 里的链起点键 (与 observability_alert_service.CHAIN_STARTED_KEY 同值;
# 这里写字面量, 使本文件在修复前的旧代码上也能跑出行为失败而不是 ImportError)
CHAIN_STARTED_KEY = "_chain_started_at"


def _iso(hours_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def _seed_critical(
    conn,
    *,
    metric: str = "api.error_rate_pct",
    hours_ago: float,
    value: float = 9.0,
    detail: dict | None = None,
    acked: int = 0,
) -> int:
    fired = _iso(hours_ago)
    cur = conn.execute(
        "INSERT INTO observability_alerts (level, metric, value, threshold, "
        "window_minutes, detail, fired_at, cooldown_until, acked) "
        "VALUES ('critical', ?, ?, 5.0, 60, ?, ?, ?, ?)",
        (metric, value, json.dumps(detail or {}), fired, fired, acked),
    )
    return int(cur.lastrowid)


def _run_job() -> None:
    from backend.scheduler.jobs.maintenance import alert_ack_sla_job

    asyncio.run(alert_ack_sla_job())


def _detail(conn, aid: int) -> dict:
    raw = conn.execute(
        "SELECT detail FROM observability_alerts WHERE id = ?", (aid,)
    ).fetchone()[0]
    return json.loads(raw or "{}")


def _acked_by(conn, aid: int) -> str | None:
    return conn.execute(
        "SELECT acked_by FROM observability_alerts WHERE id = ?", (aid,)
    ).fetchone()[0]


def _fired_at(conn, aid: int) -> str:
    return conn.execute(
        "SELECT fired_at FROM observability_alerts WHERE id = ?", (aid,)
    ).fetchone()[0]


# --------------------------------------------------------------- 路径 1: 未满 24h
def test_fresh_critical_not_shadowed_by_sweep(temp_db):
    """未满 24h 的 critical 组: 最新一条留未 ack、不升级 (不得被 sweep 抹掉)."""
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    older = _seed_critical(conn, hours_ago=10)
    newest = _seed_critical(conn, hours_ago=2)
    older_fired = _fired_at(conn, older)

    _run_job()

    # 降噪语义保留: 旧的被顶替, 只留最新一条未 ack
    assert _acked_by(conn, older) == ACKED_BY_SUPERSEDED
    assert _acked_by(conn, newest) is None
    # 链起点带到新行 (10h 前), 但未满 24h → 不升级
    d = _detail(conn, newest)
    assert d[CHAIN_STARTED_KEY] == older_fired
    assert "escalated_at" not in d


def test_single_fresh_critical_stays_unacked_and_not_escalated(temp_db):
    """单条 2h 前 critical: 仍可见 (未 ack) 且不升级."""
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    aid = _seed_critical(conn, hours_ago=2)

    _run_job()

    assert _acked_by(conn, aid) is None
    assert "escalated_at" not in _detail(conn, aid)


# --------------------------------------------------------------- 路径 2: 满 24h
def test_over_24h_critical_escalates_and_audits(temp_db):
    """满 24h 未 ack critical → detail 落 escalated_at + audit_log 留痕."""
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    conn.execute("DELETE FROM audit_log")
    aid = _seed_critical(conn, hours_ago=30)

    _run_job()

    d = _detail(conn, aid)
    assert "escalated_at" in d and "escalation" in d
    audit = conn.execute(
        "SELECT COUNT(*) FROM audit_log WHERE action = 'alert.escalation'"
    ).fetchone()[0]
    assert audit == 1


# --------------------------------------------------------------- 路径 3: 高频场景
def test_high_frequency_critical_supersede_keeps_chain_and_escalates(temp_db):
    """同 metric/level 高频: 30h 前旧 critical 被新 critical 顶替后, 组仍能升级.

    真实触发路径: 旧 critical 的 cooldown 已过 → 新 critical 落库时把它顶替
    (fire-time 规则①) → 随后 job 跑 sweep + escalation。旧实现下旧行已
    auto:superseded, 新行 fired_at 新鲜 → 整组永远升不了级。
    """
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    old = _seed_critical(conn, hours_ago=30, value=9.0)

    from backend.services.observability_alert_service import fire_alert

    new_id = asyncio.run(
        fire_alert(
            metric="api.error_rate_pct", level="critical", value=11.0,
            threshold=5.0, cooldown_minutes=60,
        )
    )
    assert new_id is not None
    # fire-time 顶替: 旧行被 auto:superseded, 链起点已带到新行
    assert _acked_by(conn, old) == ACKED_BY_SUPERSEDED
    assert CHAIN_STARTED_KEY in _detail(conn, int(new_id))

    _run_job()

    d = _detail(conn, int(new_id))
    assert "escalated_at" in d, "高频重发不得把 24h escalation 遮蔽掉"
    assert _acked_by(conn, int(new_id)) is None


def test_high_frequency_critical_repeated_fires_still_escalate(temp_db):
    """连续多次重发 (每次都顶替上一条) 后, 组仍按最早时刻升级一次."""
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    _seed_critical(conn, hours_ago=30, value=9.0)

    from backend.services.observability_alert_service import fire_alert

    last_id = None
    for value in (10.0, 11.0, 12.0):
        # 模拟「cooldown 已过 → 高频重发」: 先把未 ack 行的 cooldown 拨到过去
        conn.execute(
            "UPDATE observability_alerts SET cooldown_until = ? "
            "WHERE COALESCE(acked, 0) = 0",
            (_iso(hours_ago=1),),
        )
        last_id = asyncio.run(
            fire_alert(
                metric="api.error_rate_pct", level="critical", value=value,
                threshold=5.0, cooldown_minutes=60,
            )
        )
        assert last_id is not None

    _run_job()

    d = _detail(conn, int(last_id))
    assert "escalated_at" in d
    # 组内未 ack 仅剩最新一条 (降噪语义仍在)
    unacked = conn.execute(
        "SELECT COUNT(*) FROM observability_alerts "
        "WHERE level='critical' AND metric='api.error_rate_pct' AND COALESCE(acked,0)=0"
    ).fetchone()[0]
    assert unacked == 1


def test_escalation_not_repeated_within_24h(temp_db):
    """升级后 24h 内再跑 job 不重复升级 (防刷屏)."""
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    aid = _seed_critical(conn, hours_ago=30)

    _run_job()
    first = _detail(conn, aid)["escalated_at"]

    _run_job()
    assert _detail(conn, aid)["escalated_at"] == first


def test_human_ack_resets_chain(temp_db):
    """人工 ack 后链断: 新 critical 从当下起算, 不继承旧链起点."""
    conn = get_connection()
    conn.execute("DELETE FROM observability_alerts")
    old = _seed_critical(conn, hours_ago=30)
    conn.execute(
        "UPDATE observability_alerts SET acked = 1, acked_by = 'web' WHERE id = ?",
        (old,),
    )

    from backend.services.observability_alert_service import fire_alert

    new_id = asyncio.run(
        fire_alert(
            metric="api.error_rate_pct", level="critical", value=12.0,
            threshold=5.0, cooldown_minutes=60,
        )
    )
    assert new_id is not None
    _run_job()
    d = _detail(conn, int(new_id))
    assert CHAIN_STARTED_KEY not in d
    assert "escalated_at" not in d
