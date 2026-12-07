"""Data maintenance service facade — DB health / cleanup / telemetry / dedup.

实现位于 ``backend.services.maintenance`` 子包; 本模块显式 re-export 全部符号
(含下划线私有名), 保持既有 import 路径与行为不变。
"""

from __future__ import annotations

from backend.services import maintenance as _impl

DEFAULT_HISTORY_DAYS = _impl.DEFAULT_HISTORY_DAYS
DEFAULT_QUALITY_LOG_DAYS = _impl.DEFAULT_QUALITY_LOG_DAYS
DEFAULT_QUALITY_LOG_TIERS = _impl.DEFAULT_QUALITY_LOG_TIERS
TELEMETRY_RETENTION_PATH = _impl.TELEMETRY_RETENTION_PATH
TELEMETRY_SCHEDULE_TAG = _impl.TELEMETRY_SCHEDULE_TAG
_fts5_tables = _impl._fts5_tables
_is_fts5_probe_error = _impl._is_fts5_probe_error
_qcl_retention_days = _impl._qcl_retention_days
_quote_ident = _impl._quote_ident
archive_quality_logs = _impl.archive_quality_logs
cleanup_duplicate_hotspots = _impl.cleanup_duplicate_hotspots
cleanup_duplicate_knowledge_items = _impl.cleanup_duplicate_knowledge_items
cleanup_history = _impl.cleanup_history
cleanup_quality_logs = _impl.cleanup_quality_logs
db_health = _impl.db_health
detect_duplicate_hotspots = _impl.detect_duplicate_hotspots
detect_duplicate_knowledge_items = _impl.detect_duplicate_knowledge_items
detect_orphan_items = _impl.detect_orphan_items
dirty_data_report = _impl.dirty_data_report
index_health = _impl.index_health
load_telemetry_specs = _impl.load_telemetry_specs
log = _impl.log
probe_schema = _impl.probe_schema
quality_log_tiers = _impl.quality_log_tiers
run_telemetry_window = _impl.run_telemetry_window
run_vacuum = _impl.run_vacuum
table_stats = _impl.table_stats

__all__ = [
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
    "quality_log_tiers",
    "run_telemetry_window",
    "run_vacuum",
    "table_stats",
]
