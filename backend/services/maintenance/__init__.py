"""Maintenance service internals (split from ``backend.services.maintenance_service``).

门面模块 ``backend/services/maintenance_service.py`` 显式 re-export 本包全部
符号, 保持既有 ``from backend.services.maintenance_service import X`` 不变。
"""

from __future__ import annotations

from .db_health import (
    _fts5_tables,
    _is_fts5_probe_error,
    _quote_ident,
    db_health,
    detect_orphan_items,
    index_health,
    log,
    probe_schema,
    run_vacuum,
    table_stats,
)
from .dedup import (
    cleanup_duplicate_hotspots,
    cleanup_duplicate_knowledge_items,
    detect_duplicate_hotspots,
    detect_duplicate_knowledge_items,
    dirty_data_report,
)
from .retention import (
    DEFAULT_HISTORY_DAYS,
    DEFAULT_QUALITY_LOG_DAYS,
    DEFAULT_QUALITY_LOG_TIERS,
    _qcl_retention_days,
    archive_quality_logs,
    cleanup_history,
    cleanup_quality_logs,
    quality_log_tiers,
)
from .telemetry import (
    TELEMETRY_RETENTION_PATH,
    TELEMETRY_SCHEDULE_TAG,
    load_telemetry_specs,
    run_telemetry_window,
)

__all__ = [
    "DEFAULT_HISTORY_DAYS",
    "DEFAULT_QUALITY_LOG_DAYS",
    "DEFAULT_QUALITY_LOG_TIERS",
    "TELEMETRY_RETENTION_PATH",
    "TELEMETRY_SCHEDULE_TAG",
    "_fts5_tables",
    "_is_fts5_probe_error",
    "_qcl_retention_days",
    "_quote_ident",
    "archive_quality_logs",
    "cleanup_duplicate_hotspots",
    "cleanup_duplicate_knowledge_items",
    "cleanup_history",
    "cleanup_quality_logs",
    "db_health",
    "detect_duplicate_hotspots",
    "detect_duplicate_knowledge_items",
    "detect_orphan_items",
    "dirty_data_report",
    "index_health",
    "load_telemetry_specs",
    "log",
    "probe_schema",
    "quality_log_tiers",
    "run_telemetry_window",
    "run_vacuum",
    "table_stats",
]
