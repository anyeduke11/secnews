"""APScheduler 调度的 job 函数（v0.6 P0-③ 自单文件拆分为按域包）。

These are thin async functions invoked by
:class:`backend.scheduler.scheduler.HotspotScheduler`. They delegate the
real work to services 层 — the scheduler itself is just a timing layer.

The ``CollectionService`` instance is injected at scheduler start time
via :func:`set_service`; this avoids a module-level import cycle between
``backend.scheduler`` and ``backend.services``.

拆分布局（空壳门面策略，方案 §9）：
- ``_runtime``   注入状态（_service）+ SSE 插桩（job_done_event/instrument_job）
- ``collect``    采集 / 源健康 / watchdog / alert 链
- ``kl``         kl_queue 触发器 / 死信 / 心跳 / 存活扫描
- ``security``   MITRE / 安全富化 / CVE / 实体概念同步
- ``knowledge``  分类 / 抽取 / 草稿 / chunk / wiki 归档
- ``digest``     简报 / 快照 / 周报 / 编译 / SOUL / SM-2
- ``maintenance``趋势重建 / 推手链路 / 计划自动执行 (重新导出下方两个模块)
- ``housekeeping`` 清理 / 遥测窗口 / 衰减 / 统计回收
- ``observability`` 观测表 TTL / 小时聚合 / 阈值告警 / ack SLA

契约保证：本 ``__init__`` 重导出全部公开名，``from backend.scheduler.jobs
import X``、``jobs.X`` 与 ``patch("backend.scheduler.jobs.X")`` 行为与拆分前
一致；``_service`` 经模块 ``__getattr__`` 活委托到 ``_runtime``。跨域 job 调用
在各域内经 ``_jobs_pkg.<fn>`` 动态解析。
"""

from backend.scheduler.jobs._runtime import (
    ensure_instrumented,
    instrument_job,
    job_done_event,
    reset_service,
    set_service,
)
from backend.scheduler.jobs.collect import (
    _classify_new_items,
    alert_evaluator_job,
    auto_extract_alert_job,
    catchup_watchdog_job,
    collect_all_job,
    collect_validations_cleanup_job,
    post_ingest_semantic_filter_job,  # v0.9.0 V3-2: 语义门补偿判别 (v1 旁路已停写)
    intel_gate_job,  # DEV-0532: 准入闸门 + 分阶段加工
    source_alert_eval_job,
    source_health_check_job,
    source_probe_job,
    source_revival_check_job,
    source_scheduler_tick_job,
    url_content_check_job,
    url_full_check_job,
)
from backend.scheduler.jobs.kl import (
    _KL_SWEEP_EVERY_N_BEATS,
    _kl_heartbeat_beats,
    kl_dead_letter_retry_job,
    kl_pipeline_heartbeat_job,
    kl_trigger_t1_job,
    kl_trigger_t2_job,
    kl_trigger_t3_job,
    kl_trigger_t4_job,
    secnews_liveness_sweep_job,
)
from backend.scheduler.jobs.security import (
    cve_sync_to_security_job,
    mitre_sync_job,
    mp2_extract_job,
    security_enrichment_job,
    security_entity_concept_sync_job,
)
from backend.scheduler.jobs.knowledge import (
    auto_extract_job,
    content_draft_generation_job,
    knowledge_chunk_generation_job,
    knowledge_classify_job,
    knowledge_stub_backfill_job,
    scheduled_migrate_job,
    wiki_archiver_job,
    wiki_projection_rebuild_job,
)
from backend.scheduler.jobs.digest import (
    consume_compile_tasks_job,
    digest_generator_job,
    sm2_daily_push_job,
    scheduled_compile_job,
    scheduled_soul_job,
    scheduled_summary_job,
)
from backend.scheduler.jobs.maintenance import (
    advice_auto_tick_job,
    alert_ack_sla_job,  # v0.11.0 FR-9: critical 24h 未 ack 升级
    attention_aggregate_job,
    db_diet_job,
    export_rebuild_job,
    intel_backlog_sweep_job,
    intel_domain_backfill_job,
    intel_extraction_job,
    knowledge_intake_job,  # v0.9.0 V3-1: intel → knowledge → wiki (每 1h, K1 主线)
    log_trim_job,
    map_rebuild_daily_job,
    observability_aggregator_job,
    observability_threshold_check_job,
    observability_ttl_job,
    planning_action_check_job,
    profile_decay_job,
    retention_decay_job,
    run_auto_execute_tick_job,
    source_reputation_rebuild_job,
    scheduled_stats_job,
    telemetry_window_job,
    trend_rebuild_job,
    weekly_maintenance_job,
    wiki_items_fts_sync_job,
)
from backend.scheduler.jobs.knowledge_review import (
    knowledge_review_due_job,  # v1.0 T13: SK-06 复查扫描 (每日 04:00)
)
from backend.scheduler.jobs.legacy_promote import (
    legacy_migrate_resume_job,  # v1.0 C13: job 57 失败/中断 resume (每 30min)
    legacy_promote_due_job,  # v1.0 C13: job 56 legacy→published promote (每小时)
)
from backend.scheduler.jobs.workflow_sla import (
    workflow_sla_tick_job,  # v0.8.10 P5: SLA 重算+评估 (每小时, agent_engine gate)
    workflow_watchdog_job,  # v0.8.10 P5: Watchdog 日简报 (每日 08:00, core)
)


def __getattr__(name: str):
    """活委托：``_service`` 由 scheduler 运行期注入到 ``_runtime``。

    模块属性读取时才取值，避免 ``from ... import _service`` 快照旧值。
    """
    if name == "_service":
        from backend.scheduler.jobs import _runtime

        return _runtime._service
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    # B2 / DEV-0446: 已确认情报 → advice 草案 (每 30min, core 无条件)
    "advice_auto_tick_job",
    # 存量 bug 清扫补齐 (此前 import 了但 __all__ 漏登记, *-import 拿不到):
    "auto_extract_alert_job",
    "collect_all_job",
    "consume_compile_tasks_job",
    "db_diet_job",
    "export_rebuild_job",
    "instrument_job",
    "intel_backlog_sweep_job",  # v0.9.0 V1-4: draft 积压清理 (每 6h, K3 退出判据)
    "intel_domain_backfill_job",
    "intel_extraction_job",
    "intel_gate_job",  # DEV-0532
    "job_done_event",
    "knowledge_intake_job",  # v0.9.0 V3-1
    "log_trim_job",
    "map_rebuild_daily_job",
    "mitre_sync_job",
    "post_ingest_semantic_filter_job",  # v0.9.0 V3-2
    "reset_service",
    "scheduled_compile_job",
    "scheduled_migrate_job",
    "scheduled_soul_job",
    "scheduled_stats_job",
    "scheduled_summary_job",
    "security_enrichment_job",
    "set_service",
    "sm2_daily_push_job",
    "source_reputation_rebuild_job",
    "telemetry_window_job",  # v0.5 §18: 7 天遥测窗口
    "trend_rebuild_job",
    "url_content_check_job",
    "weekly_maintenance_job",
    "wiki_items_fts_sync_job",
]
__all__.extend([
    "alert_evaluator_job",
    "auto_extract_job",
    "collect_validations_cleanup_job",  # P1-1: validation 自动归档
    "digest_generator_job",
    "profile_decay_job",
    "source_alert_eval_job",
    "source_health_check_job",
    "source_probe_job",
    "source_revival_check_job",  # v1.8 Phase 8: 死源复活
    "source_scheduler_tick_job",
])
__all__.extend([
    "alert_ack_sla_job",  # v0.11.0 FR-9: critical 24h 未 ack 升级提醒
    "attention_aggregate_job",
    "catchup_watchdog_job",
    "content_draft_generation_job",
    "cve_sync_to_security_job",
    "kl_dead_letter_retry_job",
    "kl_pipeline_heartbeat_job",
    "kl_trigger_t1_job",
    "kl_trigger_t2_job",
    "kl_trigger_t3_job",
    "kl_trigger_t4_job",
    "knowledge_chunk_generation_job",
    "knowledge_classify_job",
    "knowledge_stub_backfill_job",
    "mp2_extract_job",  # MP-2: 采集 agent_A~E → LLM 抽取 technique 候选 → 入池 (每日 03:30)
    "observability_aggregator_job",  # v0.7 Batch ③: api_events → api_metrics_hourly roll-up
    "observability_threshold_check_job",  # v0.7 Batch ④: 阈值规则引擎
    "observability_ttl_job",  # v0.7 Batch 1: 观测表 TTL 清理
    "planning_action_check_job",
    "retention_decay_job",
    "run_auto_execute_tick_job",  # v0.9.0 V2: 已审批 plan 自动执行 (K2 有回执的行动)
    "secnews_liveness_sweep_job",
    "security_entity_concept_sync_job",
    "url_full_check_job",
    "wiki_archiver_job",
    "wiki_projection_rebuild_job",
    "workflow_sla_tick_job",  # v0.8.10 P5
    "workflow_watchdog_job",  # v0.8.10 P5
])
