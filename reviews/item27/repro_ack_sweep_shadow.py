"""Item 27 复现: 24h escalation 被 ack sweep 遮蔽 (只读复现, 不改代码).

场景: 同一 (metric, level) 高频 critical —— 30h 前一条旧 critical (未 ack),
1h 前又来了新 critical (未 ack). 期望: 旧的那条 >24h 未 ack 应被升级提醒。
实际: 每小时 alert_ack_sla_job 先跑 ack 规则扫, 把旧的同 (metric, level)
critical 标成 auto:superseded; 升级查询只扫 acked=0, 于是旧的永远升级不到。
"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def iso(hours_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def main() -> int:
    from backend.config import config
    from backend.repository import db

    tmp = Path(tempfile.mkdtemp(prefix="item27-repro-"))
    config.db_path = tmp / "repro.db"
    db.close_db()
    db.init_db()
    conn = db.get_connection()

    def seed(hours_ago: float, value: float) -> int:
        fired = iso(hours_ago)
        cur = conn.execute(
            "INSERT INTO observability_alerts (level, metric, value, threshold, "
            "window_minutes, detail, fired_at, cooldown_until, acked) "
            "VALUES ('critical', 'api.error_rate_pct', ?, 5.0, 60, '{}', ?, ?, 0)",
            (value, fired, fired),
        )
        return cur.lastrowid

    old_id = seed(30, 9.0)    # 30h 前, 未 ack, 应升
    new_id = seed(1, 11.0)    # 1h 前, 未 ack, 尚不该升级

    from backend.scheduler.jobs.maintenance import alert_ack_sla_job

    asyncio.run(alert_ack_sla_job())

    rows = {}
    for aid in (old_id, new_id):
        r = conn.execute(
            "SELECT acked, acked_by, detail FROM observability_alerts WHERE id = ?",
            (aid,),
        ).fetchone()
        rows[aid] = {
            "acked": r["acked"],
            "acked_by": r["acked_by"],
            "detail": json.loads(r["detail"] or "{}"),
        }
    print(f"old_id={old_id} (30h ago, unacked) -> {rows[old_id]}")
    print(f"new_id={new_id} (1h ago,  unacked) -> {rows[new_id]}")

    all_rows = conn.execute(
        "SELECT id, acked, acked_by, detail FROM observability_alerts "
        "WHERE metric='api.error_rate_pct' AND level='critical' ORDER BY id"
    ).fetchall()
    escalated_any = any(
        "escalated_at" in json.loads(r["detail"] or "{}") for r in all_rows
    )
    old = rows[old_id]
    shadowed = old["acked"] == 1 and old["acked_by"] == "auto:superseded"
    print(f"group_escalated_any={escalated_any} old_shadowed={shadowed}")
    if shadowed and not escalated_any:
        print(
            "REPRODUCED: 30h-old critical 未升就被 auto:superseded 遮蔽 "
            "(组内 escalated_at 全无)"
        )
        return 0
    if escalated_any:
        print("FIXED: 该 critical 组 (>24h 未 ack) 已触发 24h escalation")
        return 0
    print("NOT REPRODUCED/FIXED: 状态与预期不符")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
