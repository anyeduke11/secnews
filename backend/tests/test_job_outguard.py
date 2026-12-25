"""A5 (自动化评审 2026-12-24): 供给型 job「连续零产出」告警守卫.

钉:
  1. 三个供给型 job 都有显式零产出口径 (intel_extraction / knowledge_intake / advice_auto_tick);
  2. 最近 N 轮 ok 全零产出 → detected; 有一轮有产出 → 断链 (负例);
  3. meta_json 缺 (老行) 不当零产出 → 断链 (不误报);
  4. 达阈 → observability_alerts 写一条 warn (metric=job.zero_output.<job_type>), cooldown 去重;
  5. 既有 observability_threshold_check_job 真的会跑这个扫描 (挂点);
  6. failed 行不参与「ok 但零产出」判定.
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

from backend.repository.db import get_connection
from backend.scheduler.jobs import job_outguard as jg


def _now_iso(minutes_ago: int) -> str:
    return (
        datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    ).isoformat()


def _run(
    job_type: str, minutes_ago: int, *, meta: dict | None = None,
    status: str = "ok",
) -> None:
    get_connection().execute(
        "INSERT INTO job_runs (job_id, job_type, started_at, status, meta_json) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            f"{job_type}-{minutes_ago}", job_type, _now_iso(minutes_ago), status,
            json.dumps(meta) if meta is not None else None,
        ),
    )


def _zero_intel(n: int = 3) -> None:
    for i in range(n):
        _run("intel_extraction", 60 - i, meta={"outcome": "no_candidates"})


def test_three_supply_job_specs_exist() -> None:
    """至少 3 个供给型 job 在 meta_json 有可区分产出字段 (A5 验收)."""
    assert set(jg.JOB_OUTPUT_SPECS) == {
        "intel_extraction", "knowledge_intake", "advice_auto_tick",
    }


def test_consecutive_zero_output_is_detected(temp_db) -> None:
    _zero_intel(3)
    det = jg.detect_consecutive_zero("intel_extraction")
    assert det["detected"] is True
    assert det["n_zero"] == 3


def test_one_productive_run_breaks_the_zero_streak(temp_db) -> None:
    """负例: 最新一轮有产出 → 断链."""
    _zero_intel(2)
    _run("intel_extraction", 0, meta={"outcome": "extracted", "created": 2})
    det = jg.detect_consecutive_zero("intel_extraction")
    assert det["detected"] is False
    assert det["n_zero"] == 0


def test_older_productive_run_does_not_break_newer_zero_streak(temp_db) -> None:
    """从最新往回数: 更早的有产出行不抹掉最近 3 轮零产出."""
    _run("intel_extraction", 200, meta={"outcome": "extracted", "created": 1})
    _zero_intel(3)
    det = jg.detect_consecutive_zero("intel_extraction")
    assert det["detected"] is True
    assert det["n_zero"] == 3


def test_knowledge_intake_zero_outcomes(temp_db) -> None:
    for i in range(3):
        _run("knowledge_intake", 60 - i, meta={"outcome": "idempotent"})
    det = jg.detect_consecutive_zero("knowledge_intake")
    assert det["detected"] is True
    # 有产出 (published) → 断链
    _run("knowledge_intake", 0, meta={"outcome": "published", "published": 1})
    det2 = jg.detect_consecutive_zero("knowledge_intake")
    assert det2["detected"] is False


def test_advice_auto_tick_uses_count_fields(temp_db) -> None:
    for i in range(3):
        _run("advice_auto_tick", 60 - i, meta={"generated": 0, "trial_generated": 0})
    det = jg.detect_consecutive_zero("advice_auto_tick")
    assert det["detected"] is True
    _run("advice_auto_tick", 0, meta={"generated": 2, "trial_generated": 1})
    det2 = jg.detect_consecutive_zero("advice_auto_tick")
    assert det2["detected"] is False


def test_outcome_label_does_not_mask_zero_actual_output(temp_db) -> None:
    """outcome=extracted/generated 但实际计数为 0 → 仍判零产出."""
    for i in range(3):
        _run("intel_extraction", 60 - i, meta={
            "outcome": "extracted", "created": 0, "confirmed": 0,
        })
    det = jg.detect_consecutive_zero("intel_extraction")
    assert det["detected"] is True

    for i in range(3):
        _run("knowledge_intake", 60 - i, meta={
            "outcome": "generated", "generated": 0, "published": 0,
        })
    det2 = jg.detect_consecutive_zero("knowledge_intake")
    assert det2["detected"] is True


def test_meta_missing_is_unknown_not_zero(temp_db) -> None:
    """老行 (meta_json 空) 不当零产出 → 断链, 不误报."""
    _zero_intel(3)
    _run("intel_extraction", 0, meta=None)
    det = jg.detect_consecutive_zero("intel_extraction")
    assert det["detected"] is False
    assert det["n_zero"] == 0


def test_failed_runs_are_ignored(temp_db) -> None:
    for i in range(3):
        _run("intel_extraction", 60 - i, meta={"outcome": "no_candidates"}, status="failed")
    det = jg.detect_consecutive_zero("intel_extraction")
    assert det["considered"] == 0
    assert det["detected"] is False


def test_newer_failed_run_breaks_zero_streak(temp_db) -> None:
    """任意非 ok 行打断连续链: 不能在最新轮已失败时仍按更早 ok 行告警."""
    _zero_intel(3)
    _run("intel_extraction", 0, meta={"outcome": "crashed", "errors": 1}, status="failed")
    det = jg.detect_consecutive_zero("intel_extraction")
    assert det["n_zero"] == 0
    assert det["considered"] == 0
    assert det["detected"] is False


def _alert_count(job_type: str) -> int:
    row = get_connection().execute(
        "SELECT COUNT(*) AS n FROM observability_alerts WHERE metric = ?",
        (f"job.zero_output.{job_type}",),
    ).fetchone()
    return int(row["n"] or 0)


def test_scan_writes_alert_and_cooldown_dedupes(temp_db) -> None:
    _zero_intel(3)
    out = jg.scan_zero_output_alerts()
    assert "intel_extraction" in out["alerted"]
    assert _alert_count("intel_extraction") == 1
    audit = get_connection().execute(
        "SELECT actor, action, target, detail FROM audit_log "
        "WHERE action = 'job.zero_output' AND target = 'intel_extraction' "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert audit["actor"] == "system"
    assert json.loads(audit["detail"]) == {
        "n_zero": jg.ZERO_OUTPUT_RUNS,
        "threshold": jg.ZERO_OUTPUT_RUNS,
    }
    out2 = jg.scan_zero_output_alerts()
    assert "intel_extraction" in out2["detected"]
    assert "intel_extraction" not in out2["alerted"]
    assert _alert_count("intel_extraction") == 1  # cooldown 不刷屏


def test_scan_with_no_zero_writes_nothing(temp_db) -> None:
    out = jg.scan_zero_output_alerts()
    assert out["alerted"] == []
    assert _alert_count("intel_extraction") == 0


def test_threshold_check_job_runs_the_zero_output_scan(temp_db) -> None:
    """挂点: 既有的每小时 observability_threshold_check_job 会跑零产出扫描."""
    from backend.scheduler.jobs.maintenance import observability_threshold_check_job

    _zero_intel(3)
    asyncio.run(observability_threshold_check_job())
    assert _alert_count("intel_extraction") == 1


def test_alert_row_shape(temp_db) -> None:
    _zero_intel(3)
    jg.scan_zero_output_alerts()
    row = get_connection().execute(
        "SELECT level, value, threshold, window_minutes, detail, acked "
        "FROM observability_alerts WHERE metric = 'job.zero_output.intel_extraction'"
    ).fetchone()
    assert row["level"] == "warn"
    assert float(row["value"]) == 3.0
    assert float(row["threshold"]) == float(jg.ZERO_OUTPUT_RUNS)
    assert int(row["window_minutes"]) == jg.ZERO_OUTPUT_WINDOW_HOURS * 60
    assert json.loads(row["detail"])["job_type"] == "intel_extraction"
    assert int(row["acked"]) == 0
