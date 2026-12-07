"""Machine-readable metric registry for dashboard and report counts.

The registry is the single source for window, timezone, exclusions, source table,
cutoff field, sample limit, and consumers. Runtime queries live in
``backend.services.metric_service``; audit tooling replays the same definitions.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")

METRICS: dict[str, dict] = {
    "today_intake": {
        "label": "今日收录",
        "window": "Asia/Shanghai calendar day",
        "timezone": "Asia/Shanghai",
        "exclusions": ["is_fallback = 0", "is_hidden = 0"],
        "source_table": "hotspots",
        "cutoff_field": "ingested_at",
        "sample_limit": 1,
        "consumers": ["/", "shell heartbeat", "GET /api/metrics/today_intake"],
    },
    "rolling_24h": {
        "label": "滚动 24 小时收录",
        "window": "now - 24 hours",
        "timezone": "UTC",
        "exclusions": ["is_fallback = 0", "is_hidden = 0"],
        "source_table": "hotspots",
        "cutoff_field": "ingested_at",
        "sample_limit": 1,
        "consumers": ["/work", "GET /api/metrics/rolling_24h"],
    },
    "weekly_report": {
        "label": "周报全量统计",
        "window": "ISO week [Monday, next Monday)",
        "timezone": "UTC",
        "exclusions": ["is_fallback = 0"],
        "source_table": "hotspots",
        "cutoff_field": "ingested_at",
        "sample_limit": 300,
        "consumers": ["/report", "GET /api/reports/weekly/overview"],
    },
    "monthly_report": {
        "label": "月报全量统计",
        "window": "calendar month [first, next first)",
        "timezone": "UTC",
        "exclusions": ["is_fallback = 0"],
        "source_table": "hotspots",
        "cutoff_field": "ingested_at",
        "sample_limit": 500,
        "consumers": ["/report", "GET /api/reports/monthly/overview"],
    },
    "knowledge_items": {
        "label": "知识条目总数",
        "window": "all",
        "timezone": "UTC",
        "exclusions": [],
        "source_table": "knowledge_items",
        "cutoff_field": None,
        "sample_limit": 1,
        "consumers": ["/knowledge", "/work", "GET /api/knowledge/hub-stats"],
    },
    "reviews_due": {
        "label": "有效到期复习卡",
        "window": "due_at <= now",
        "timezone": "UTC",
        "exclusions": ["suspended = 0", "orphan source excluded"],
        "source_table": "sm2_reviews",
        "cutoff_field": "due_at",
        "sample_limit": 20,
        "consumers": ["/knowledge", "/work", "GET /api/reviews/stats"],
    },
    "ai_extracted_today": {
        "label": "今日 AI 抽取情报",
        "window": "Asia/Shanghai calendar day",
        "timezone": "Asia/Shanghai",
        "exclusions": [],
        "source_table": "intel_items",
        "cutoff_field": "created_at",
        "sample_limit": 1,
        "consumers": ["/work", "GET /api/metrics/ai_extracted_today"],
    },
    "sources_total": {
        "label": "启用信源数",
        "window": "all",
        "timezone": "UTC",
        "exclusions": ["enabled = 0"],
        "source_table": "crawler_sources",
        "cutoff_field": None,
        "sample_limit": 1,
        "consumers": ["shell heartbeat", "GET /api/metrics/sources_total"],
    },
    "signals_today": {
        "label": "今日受管信号",
        "window": "Asia/Shanghai calendar day",
        "timezone": "Asia/Shanghai",
        "exclusions": [],
        "source_table": "v1_signals",
        "cutoff_field": "occurred_at",
        "sample_limit": 1,
        # 口径修正 2026-12-07（DEV-0521）：B-6 signals 下线后 SignalPanel 消费位已移除，
        # 前端全域 grep `signals_today` 零命中 → 仅剩注册表通用出口，无 UI 消费位。
        "consumers": ["GET /api/metrics/signals_today"],
    },
    "intel_pending": {
        "label": "待确认情报",
        "window": "status = draft",
        "timezone": "UTC",
        "exclusions": [],
        "source_table": "intel_items",
        "cutoff_field": None,
        "sample_limit": 1,
        "consumers": ["/work", "GET /api/metrics/intel_pending"],
    },
    "hotspots_total": {
        "label": "资讯总条数",
        "window": "all",
        "timezone": "UTC",
        "exclusions": [],
        "source_table": "hotspots",
        "cutoff_field": None,
        "sample_limit": 1,
        "consumers": ["/settings", "GET /api/metrics/hotspots_total"],
    },
}


def metric_definition(metric_id: str) -> dict:
    try:
        return METRICS[metric_id]
    except KeyError as exc:
        raise KeyError(f"unknown metric: {metric_id}") from exc


def metric_window(
    metric_id: str,
    now: datetime | None = None,
    *,
    week_start: str | None = None,
    offset: int = 0,
) -> tuple[str | None, str | None, str]:
    """Resolve a metric window to half-open UTC ISO bounds."""
    definition = metric_definition(metric_id)
    ref = now or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)

    if metric_id in {"today_intake", "ai_extracted_today", "signals_today"}:
        local = ref.astimezone(SHANGHAI)
        start = local.replace(hour=0, minute=0, second=0, microsecond=0)
        return start.astimezone(timezone.utc).isoformat(), (start + timedelta(days=1)).astimezone(timezone.utc).isoformat(), definition["timezone"]

    if metric_id == "rolling_24h":
        return (ref - timedelta(hours=24)).isoformat(), ref.isoformat(), definition["timezone"]

    if metric_id == "weekly_report":
        if week_start:
            start = datetime.strptime(week_start, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        else:
            local = ref.astimezone(SHANGHAI)
            midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
            start = (midnight - timedelta(days=midnight.weekday())).astimezone(timezone.utc)
        return start.isoformat(), (start + timedelta(days=7)).isoformat(), definition["timezone"]

    if metric_id == "monthly_report":
        year = ref.year
        month = ref.month + offset
        while month < 1:
            month += 12
            year -= 1
        while month > 12:
            month -= 12
            year += 1
        start = datetime(year, month, 1, tzinfo=timezone.utc)
        end = datetime(year + 1, 1, 1, tzinfo=timezone.utc) if month == 12 else datetime(year, month + 1, 1, tzinfo=timezone.utc)
        return start.isoformat(), end.isoformat(), definition["timezone"]

    return None, None, definition["timezone"]


__all__ = ["METRICS", "metric_definition", "metric_window"]
