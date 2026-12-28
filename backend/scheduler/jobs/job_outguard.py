"""A5 (自动化评审 2026-12-24) — 供给型 job 「连续零产出」守卫 + 告警.

背景
----
``intel_extraction`` / ``knowledge_intake`` / ``advice_auto_tick`` 三个「供给/产出型」
job 已把产出字段落 ``job_runs.meta_json`` (DEV-0591 / DEV-0596 / advice_tick)。
但「连续 N 轮 ok 却零产出」仍无人看 —— 本模块把它变成机械可检测信号:

1. 读 job_runs 最近 ``ZERO_OUTPUT_WINDOW_HOURS`` 小时内的行 (新→旧);
2. 从最新往回数「连续零产出」(遇非 ok 行 / meta_json 缺或不可判 → 断链, 不当零);
3. 达 ``ZERO_OUTPUT_RUNS`` 轮 → 写 observability_alerts
   (level=warn, metric=``job.zero_output.<job_type>``) + audit_log; cooldown 去重。

调用点: 既有 ``observability_threshold_check_job`` 末尾 (每小时 +10min 已在跑,
不新增调度 job → jobs 计数/调度表不变)。全部函数吞错 (不阻断 threshold check)。
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from backend.logging_config import logger

_logger = logger.bind(component="jobs")

# 「连续零产出」判阈: 最近 24h 内 ok 行, 从最新往回连续 N 轮零产出 → 告警。
ZERO_OUTPUT_RUNS = 3
ZERO_OUTPUT_WINDOW_HOURS = 24
ZERO_OUTPUT_ALERT_COOLDOWN_MINUTES = 360  # 6h: 同 job 的活跃告警不每时刷屏

# 供给型 job 的「零产出」口径 (逐 job 显式, 不猜):
#   实际产出计数字段全 0 → 零产出 (即使 outcome 声称 extracted/generated);
#   count_fields 缺 → 退回显式 zero_outcomes; 两者都不可判 → None (断链, 不误报)。
JOB_OUTPUT_SPECS: dict[str, dict] = {
    "intel_extraction": {
        "zero_outcomes": ("no_candidates", "queue_full"),
        "count_fields": ("created", "confirmed"),
    },
    "knowledge_intake": {
        "zero_outcomes": ("no_candidates", "idempotent"),
        "count_fields": ("generated", "published"),
    },
    "advice_auto_tick": {
        "zero_outcomes": (),
        "count_fields": ("generated", "trial_generated"),
    },
}


def _run_is_zero_output(job_type: str, meta: dict | None) -> bool | None:
    """True=零产出 / False=有产出 / None=不可判 (无 metrics / crashed)。"""
    if not isinstance(meta, dict):
        return None
    spec = JOB_OUTPUT_SPECS.get(job_type)
    if spec is None:
        return None
    outcode = meta.get("outcome")
    if outcode == "crashed":
        return None
    count_fields = spec["count_fields"]
    if any(field in meta for field in count_fields):
        try:
            produced = sum(int(meta.get(field) or 0) for field in count_fields)
        except (TypeError, ValueError):
            return None
        return produced <= 0
    if outcode in spec["zero_outcomes"]:
        return True
    if outcode is not None:
        return False
    return None


def detect_consecutive_zero(job_type: str) -> dict:
    """读 job_runs 最近行 → 从最新往回数连续零产出 (非 ok / meta 缺 = 断链)."""
    out: dict = {"job_type": job_type, "n_zero": 0, "considered": 0, "detected": False}
    try:
        from backend.repository.db import get_connection

        now = datetime.now(timezone.utc)
        cutoff = (now - timedelta(hours=ZERO_OUTPUT_WINDOW_HOURS)).isoformat()
        rows = get_connection().execute(
            "SELECT id, started_at, status, meta_json FROM job_runs "
            "WHERE job_type = ? AND started_at > ? "
            "ORDER BY started_at DESC, id DESC LIMIT ?",
            (job_type, cutoff, ZERO_OUTPUT_RUNS + 5),
        ).fetchall()
        n_zero = 0
        considered = 0
        for row in rows:
            if row["status"] != "ok":
                break
            considered += 1
            raw = row["meta_json"]
            try:
                meta = json.loads(raw) if raw else None
            except Exception:
                meta = None
            verdict = _run_is_zero_output(job_type, meta)
            if verdict is True:
                n_zero += 1
                continue
            break
        out.update(
            n_zero=n_zero, considered=considered,
            detected=n_zero >= ZERO_OUTPUT_RUNS,
        )
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
        _logger.warning(f"job_outguard: detect {job_type} failed: {e}")
    return out


def _insert_zero_output_alert(job_type: str, det: dict) -> int | None:
    """cooldown 内不重复写 → None; 否则写 observability_alerts 并返行 id."""
    from backend.observability_records import record_audit
    from backend.repository.db import get_connection

    now = datetime.now(timezone.utc)
    metric = f"job.zero_output.{job_type}"
    conn = get_connection()
    existing = conn.execute(
        "SELECT id, cooldown_until FROM observability_alerts "
        "WHERE metric = ? AND level = 'warn' AND acked = 0 "
        "ORDER BY fired_at DESC LIMIT 1",
        (metric,),
    ).fetchone()
    if existing and existing["cooldown_until"] > now.isoformat():
        return None
    # v0.11.0 P2 ack 规则①: 同 (metric, level) 旧未 ack 顶替 (不删行)
    from backend.services.observability_alert_service import supsede_stale_unacked

    supsede_stale_unacked(conn, metric=metric, level="warn", now_iso=now.isoformat())
    conn.execute(
        "INSERT INTO observability_alerts "
        "(level, metric, value, threshold, window_minutes, detail, "
        "fired_at, cooldown_until, acked) "
        "VALUES ('warn', ?, ?, ?, ?, ?, ?, ?, 0)",
        (
            metric, float(det["n_zero"]), float(ZERO_OUTPUT_RUNS),
            ZERO_OUTPUT_WINDOW_HOURS * 60,
            json.dumps({"job_type": job_type, "n_zero": det["n_zero"]}),
            now.isoformat(),
            (now + timedelta(minutes=ZERO_OUTPUT_ALERT_COOLDOWN_MINUTES)).isoformat(),
        ),
    )
    alert_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    try:
        record_audit(
            "system", "job.zero_output", target=job_type,
            detail={"n_zero": det["n_zero"], "threshold": ZERO_OUTPUT_RUNS},
        )
    except Exception as e:
        _logger.debug(f"job_outguard: record_audit failed: {e}")
    return alert_id


def scan_zero_output_alerts() -> dict:
    """对全部供给型 job 判「连续零产出」→ 达阈写告警. 吞错 (不阻断 threshold check)."""
    out: dict = {"detected": [], "alerted": []}
    try:
        for job_type in JOB_OUTPUT_SPECS:
            try:
                det = detect_consecutive_zero(job_type)
                if not det.get("detected"):
                    continue
                out["detected"].append(job_type)
                alert_id = _insert_zero_output_alert(job_type, det)
                if alert_id is not None:
                    out["alerted"].append(job_type)
                    _logger.warning(
                        f"job_outguard: {job_type} 连续 {det['n_zero']} 轮零产出 "
                        f"→ alert #{alert_id}"
                    )
            except Exception as e:
                _logger.warning(f"job_outguard: scan {job_type} failed: {e}")
    except Exception as e:
        _logger.warning(f"job_outguard: scan failed: {e}")
    return out


__all__ = [
    "JOB_OUTPUT_SPECS",
    "ZERO_OUTPUT_ALERT_COOLDOWN_MINUTES",
    "ZERO_OUTPUT_RUNS",
    "ZERO_OUTPUT_WINDOW_HOURS",
    "detect_consecutive_zero",
    "scan_zero_output_alerts",
]
