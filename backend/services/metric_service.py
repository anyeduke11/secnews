"""Runtime queries for the machine-readable metric registry."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from backend.config.metric_registry import metric_definition, metric_window
from backend.repository.db import get_connection, knowledge_items_table


def metric_value(
    metric_id: str,
    now: datetime | None = None,
    *,
    week_start: str | None = None,
    offset: int = 0,
) -> int:
    definition = metric_definition(metric_id)
    if metric_id in {"today_intake", "rolling_24h", "weekly_report", "monthly_report"}:
        start, end, _ = metric_window(metric_id, now, week_start=week_start, offset=offset)
        conn = get_connection()
        row = conn.execute(
            "SELECT COUNT(*) FROM hotspots "
            "WHERE ingested_at >= ? AND ingested_at < ? "
            "AND is_fallback = 0 AND is_hidden = 0",
            (start, end),
        ).fetchone()
        return int(row[0]) if row else 0

    if metric_id == "knowledge_items":
        conn = get_connection()
        row = conn.execute(f"SELECT COUNT(*) FROM {knowledge_items_table()}").fetchone()
        return int(row[0]) if row else 0

    if metric_id == "signals_today":
        start, end, _ = metric_window(metric_id, now)
        conn = get_connection()
        row = conn.execute(
            "SELECT COUNT(*) FROM v1_signals WHERE occurred_at >= ? AND occurred_at < ?",
            (start, end),
        ).fetchone()
        return int(row[0]) if row else 0

    if metric_id == "ai_extracted_today":
        start, end, _ = metric_window(metric_id, now)
        conn = get_connection()
        row = conn.execute(
            "SELECT COUNT(*) FROM intel_items WHERE created_at >= ? AND created_at < ?",
            (start, end),
        ).fetchone()
        return int(row[0]) if row else 0

    if metric_id == "intel_pending":
        conn = get_connection()
        row = conn.execute("SELECT COUNT(*) FROM intel_items WHERE status = 'draft'").fetchone()
        return int(row[0]) if row else 0

    if metric_id == "sources_total":
        conn = get_connection()
        row = conn.execute("SELECT COUNT(*) FROM crawler_sources WHERE enabled = 1").fetchone()
        return int(row[0]) if row else 0

    if metric_id == "hotspots_total":
        conn = get_connection()
        row = conn.execute("SELECT COUNT(*) FROM hotspots").fetchone()
        return int(row[0]) if row else 0

    if metric_id == "reviews_due":
        from backend.services.review_service import stats

        return int(stats().get("due", 0))

    raise KeyError(f"unsupported metric: {metric_id}")


def metric_payload(
    metric_id: str,
    now: datetime | None = None,
    *,
    week_start: str | None = None,
    offset: int = 0,
) -> dict[str, Any]:
    definition = metric_definition(metric_id)
    start, end, timezone_name = metric_window(metric_id, now, week_start=week_start, offset=offset)
    return {
        "metric_id": metric_id,
        "label": definition["label"],
        "value": metric_value(metric_id, now, week_start=week_start, offset=offset),
        "window_start": start,
        "window_end": end,
        "timezone": timezone_name,
        "sample_limit": definition["sample_limit"],
        "source_table": definition["source_table"],
        "cutoff_field": definition["cutoff_field"],
        "exclusions": definition["exclusions"],
        "consumers": definition["consumers"],
    }


__all__ = ["metric_payload", "metric_value"]
