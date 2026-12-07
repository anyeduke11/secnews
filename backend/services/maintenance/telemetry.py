"""v0.5 §18 遥测窗口 (7 天滚动清理, WARM 层) — split from maintenance_service."""

from __future__ import annotations

import json
from pathlib import Path

from backend.repository.db import get_connection

TELEMETRY_RETENTION_PATH = Path(__file__).resolve().parents[3] / "scripts" / "retention.json"
TELEMETRY_SCHEDULE_TAG = "telemetry_window"


def load_telemetry_specs(
    path: Path = TELEMETRY_RETENTION_PATH,
) -> list[dict]:
    """从 retention.json 台账取 ``scheduled_in == "telemetry_window"`` 的表规格。

    台账是唯一事实源 — 窗口天数/时间戳列/动作全部由台账声明,
    本函数只做筛选, 不复制任何策略常量。
    """
    specs = json.loads(path.read_text(encoding="utf-8")).get("tables", [])
    return [s for s in specs if s.get("scheduled_in") == TELEMETRY_SCHEDULE_TAG]


def run_telemetry_window(
    dry_run: bool = True,
    specs: list[dict] | None = None,
) -> dict:
    """SPEC §18「7 天遥测窗口」统一入口。

    按 retention.json 中 ``scheduled_in == "telemetry_window"`` 的声明
    逐表清理 WARM 层遥测表 (crawler_runs / raw_items truncate;
    quality_check_logs 走 archive_db_table)。每表独立 try/except 隔离,
    失败不阻塞后续表。

    复用 scripts.db_diet.cleanup_table 的单表执行器 (DRY), 避免第二份
    DELETE 语义; get_connection() 自动 ATTACH warm, 裸表名即可达。
    """
    from scripts.db_diet import cleanup_table

    if specs is None:
        specs = load_telemetry_specs()

    conn = get_connection()
    results: list[dict] = []
    for spec in specs:
        try:
            results.append(cleanup_table(conn, spec, dry_run=dry_run))
            conn.commit()  # 每表一提交: 释放写锁 (与 db_diet.run 相同理由)
        except Exception as e:
            results.append({
                "table": spec.get("table"),
                "action": spec.get("action"),
                "ok": False,
                "skipped_reason": f"exception: {type(e).__name__}: {e}",
            })

    return {
        "dry_run": dry_run,
        "window_days_tag": TELEMETRY_SCHEDULE_TAG,
        "tables": len(results),
        "rows_deleted": sum(r.get("deleted", 0) for r in results),
        "rows_archived": sum(r.get("archived", 0) for r in results),
        # 仅硬错误计为 failed (table_not_found 等 skipped 不告警)
        "failed": sum(
            1 for r in results
            if not r.get("ok") and not r.get("skipped_reason")
        ),
        "results": results,
    }
