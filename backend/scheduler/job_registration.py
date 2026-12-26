"""按域注册调度 job 的 mixin (DEV-0532 拆分)。

从 ``scheduler.py`` 原样搬出 ``_register_*`` 七个方法, 方法体逐字未改 ——
拆分只为让 ``scheduler.py`` 回到 ``test_large_file_guard`` 的 800 行以内
(新增 intel_gate job 后越线), 不改变任何 job 的 id / trigger / 参数 / 顺序。

为什么用 mixin 而不是独立函数: 这些方法体里密集使用 ``self.scheduler`` /
``self._interval`` / ``config`` 与 ``_sched_gate`` (转调 scheduler)。
改成自由函数要么传一堆参数, 要么把模块级常量复制一份 —— 前者改动面大,
后者制造第二份真源。mixin 保留原有 ``self.`` 语义, 调用点零改动。

依赖 (均由 ``scheduler.py`` 注入/重导出): ``jobs`` / ``config`` /
``_sched_gate`` (门禁转调)。
"""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from backend.config import config
from backend.scheduler import jobs
from backend.scheduler.strict_hourly import effective_next_run_time

SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")  # 与 scheduler.py 同值 (调度时区)


class JobRegistrationMixin:
    """七个按域注册方法; 宿主类需提供 ``self.scheduler`` / ``self._interval``。"""

    def _sched_gate(self, job_id: str) -> bool:
        """门禁入口: 运行时经 ``scheduler`` 模块解析, 保留既有 patch 点。

        mixin 在 import 时无法引用宿主模块 (循环导入), 所以延迟解析;
        这也让 ``backend.scheduler.scheduler.is_extension_enabled`` /
        ``_is_job_enabled`` 两种 monkeypatch 继续作用到 mixin 的注册路径。
        """
        from backend.scheduler import scheduler as _sched_mod

        return _sched_mod._is_job_enabled(job_id)

    def _register_ingest_jobs(self, _now_utc: datetime) -> None:
        """采集 / 源健康域: collect_all + post-ingest 链 + 源级调度/探活/告警。"""
        # Phase 24: 用 start_date 替代 next_run_time=None。apscheduler 在
        # `next_run_time=None` + `IntervalTrigger` 组合下,首次跑完后 next_run_time
        # 不会被 trigger 自动更新成下一次,导致永久不再调度。
        # `start_date=now` 让 trigger 从当前时间计算 next_run_time, 自动链式调度。
        # job 1: 完整采集
        self.scheduler.add_job(
            jobs.collect_all_job,
            trigger=IntervalTrigger(seconds=self._interval, start_date=_now_utc),
            id="collect_all",
            name="collect all hotspots",
            replace_existing=True,
            # 首次跑由 _run_initial 在 5s 后触发;trigger 自身也从 start_date 开始
        )
        # v1.8 R3: 原 job 2/3/5 (trend_rebuild / url_content_check /
        # export_rebuild) 已收敛进 collect_all_job 尾部 post-ingest 链
        # Phase 3.5: job 4 — 来源信誉重算 (默认 6h; v0.4.0: 接线 config)
        self.scheduler.add_job(
            jobs.source_reputation_rebuild_job,
            trigger=IntervalTrigger(
                seconds=config.quality_reputation_interval_seconds,
                start_date=_now_utc,
            ),
            id="source_reputation_rebuild",
            name="source reputation rebuild",
            replace_existing=True,
        )
        # v1.8 Phase 8: job 28 — 追抓 watchdog (每 60 秒)
        self.scheduler.add_job(
            jobs.catchup_watchdog_job,
            trigger=IntervalTrigger(seconds=60, start_date=_now_utc),
            id="catchup_watchdog",
            name="catchup watchdog (every 60s)",
            replace_existing=True,
        )
        # v1.8 Phase 8: job 29 — 死源复活 (每日 03:00 Asia/Shanghai)
        self.scheduler.add_job(
            jobs.source_revival_check_job,
            trigger=CronTrigger(hour=3, minute=0, timezone=SHANGHAI_TZ),
            id="source_revival_check",
            name="source revival check (daily 03:00 Shanghai)",
            replace_existing=True,
        )
        # P1-1: job 30 — validation issues 自动归档 (每日 04:00 Asia/Shanghai)
        self.scheduler.add_job(
            jobs.collect_validations_cleanup_job,
            trigger=CronTrigger(hour=4, minute=0, timezone=SHANGHAI_TZ),
            id="collect_validations_cleanup",
            name="collect validations cleanup (daily 04:00 Shanghai)",
            replace_existing=True,
        )
        # DEV-0178: bid_expiry_check job 已随标讯剔除移除
        # Phase 2.2 (Crawler v2): job — URL 全量校验 (每 15 分钟; cadence 修正批
        # 300→900: 5 分钟 HEAD 全量与 30 分钟采集节奏不匹配, 纯噪声源)
        self.scheduler.add_job(
            jobs.url_full_check_job,
            trigger=IntervalTrigger(seconds=900, start_date=_now_utc),
            id="url_full_check",
            name="URL full check (every 900s)",
            replace_existing=True,
        )
        # Phase 3: job — 源级调度器 tick (每 60s)
        self.scheduler.add_job(
            jobs.source_scheduler_tick_job,
            trigger=IntervalTrigger(seconds=60, start_date=_now_utc),
            id="source_scheduler_tick",
            name="source scheduler tick (every 60s)",
            replace_existing=True,
        )
        # v0.9.0 V3-2 四轴收敛: v1_signals/v1_subjects 停写, 原 v1 采集桥 job
        # (v1_signal_intake_tick) 删除; 语义门补偿判别独立保留 (跟随 collect
        # 主节奏), 见 DEV-0464 处置留痕。
        self.scheduler.add_job(
            jobs.post_ingest_semantic_filter_job,
            trigger=IntervalTrigger(
                seconds=config.collect_interval_seconds, start_date=_now_utc
            ),
            id="post_ingest_semantic_filter",
            name="post-ingest semantic filter (follows collect interval)",
            replace_existing=True,
        )
        # DEV-0532: 准入闸门 + 分阶段加工 (每 10 分钟; 与采集节奏错开,
        # 避免和 post_ingest 语义过滤抢同一批新条目)。
        # 批量上限走 env (HOTSPOT_GATE_BATCH / HOTSPOT_ENRICH_BATCH)。
        self.scheduler.add_job(
            jobs.intel_gate_job,
            trigger=IntervalTrigger(
                minutes=10, start_date=_now_utc + timedelta(minutes=2)
            ),
            id="intel_gate",
            name="intel gate + staged enrichment (every 10min)",
            replace_existing=True,
        )
        # Phase 3: job — 死源探活 (每日 03:30 Asia/Shanghai)
        self.scheduler.add_job(
            jobs.source_probe_job,
            trigger=CronTrigger(hour=3, minute=30, timezone=SHANGHAI_TZ),
            id="source_probe",
            name="dead source probe (daily 03:30 Shanghai)",
            replace_existing=True,
        )
        # Phase 3: job — 源级告警评估 (每 300s)
        self.scheduler.add_job(
            jobs.source_alert_eval_job,
            trigger=IntervalTrigger(seconds=300, start_date=_now_utc),
            id="source_alert_eval",
            name="source alert evaluation (every 300s)",
            replace_existing=True,
        )
        # job 26: 数据源健康检查 (15min)
        self.scheduler.add_job(
            jobs.source_health_check_job,
            trigger=IntervalTrigger(seconds=900, start_date=_now_utc),
            id="source_health_check",
            name="source health check (every 15min)",
            replace_existing=True,
        )
        # v1.7 Phase 5 — Agent 集成与双向环
        # Phase 7 Option A 简化: 移除 agent_task_consumer / kv_cache_cleanup 两个 job
        # v1.8 R3: 原 job 21 (auto_extract) + job 22 (alert_evaluator) 合并
        # 为单个 60s job (同节奏、同扫描对象, 顺序执行)
        self.scheduler.add_job(
            jobs.auto_extract_alert_job,
            trigger=IntervalTrigger(seconds=60, start_date=_now_utc),
            id="auto_extract_alert",
            name="auto extract tags + alert evaluator (every 60s)",
            replace_existing=True,
        )

    def _register_kl_jobs(self, _now_utc: datetime) -> None:
        """KL / SecNews 管线域: 心跳 + 书签存活 + T1-T4 触发器 + 死信 + 规划。"""
        # SECNEWS Phase 1 (2026-08-24): kl_queue 心跳消费 (每 60 秒) —
        # drain_due 常规消化 + 每 10 拍 sweep 兜底; 归属 secnews 扩展域。
        if self._sched_gate("kl_pipeline_heartbeat"):
            self.scheduler.add_job(
                jobs.kl_pipeline_heartbeat_job,
                trigger=IntervalTrigger(seconds=60, start_date=_now_utc),
                id="kl_pipeline_heartbeat",
                name="kl pipeline heartbeat: drain due tasks (every 60s)",
                replace_existing=True,
            )
        # SECNEWS S1-3 (2026-08-24): 书签存活三态批扫 (每周日 02:00 UTC)。
        if self._sched_gate("secnews_liveness_sweep"):
            self.scheduler.add_job(
                jobs.secnews_liveness_sweep_job,
                trigger=CronTrigger(day_of_week="sun", hour=2, minute=0, timezone="UTC"),
                id="secnews_liveness_sweep",
                name="bookmark liveness sweep: alive/dead/unknown (Sun 02:00 UTC)",
                replace_existing=True,
            )
        # Phase 10: job 31 — KL T1 触发器 (kl:raw → kl:refine, 每 60s)
        self.scheduler.add_job(
            jobs.kl_trigger_t1_job,
            trigger=IntervalTrigger(seconds=60, start_date=_now_utc),
            id="kl_trigger_t1",
            name="KL T1 trigger: kl:raw -> kl:refine (every 60s)",
            replace_existing=True,
        )
        # Phase 10: job 32 — KL T2 触发器 (kl:refine → kl:link, 每 120s)
        self.scheduler.add_job(
            jobs.kl_trigger_t2_job,
            trigger=IntervalTrigger(seconds=120, start_date=_now_utc),
            id="kl_trigger_t2",
            name="KL T2 trigger: kl:refine -> kl:link (every 120s)",
            replace_existing=True,
        )
        # Phase 10: job 33 — 死信队列监控 (每 600s = 10min)
        self.scheduler.add_job(
            jobs.kl_dead_letter_retry_job,
            trigger=IntervalTrigger(seconds=600, start_date=_now_utc),
            id="kl_dead_letter_retry",
            name="KL dead letter monitor (every 10min)",
            replace_existing=True,
        )
        # Phase 12: job 34 — T3 触发器 (每 600s)
        self.scheduler.add_job(
            jobs.kl_trigger_t3_job,
            trigger=IntervalTrigger(seconds=600, start_date=_now_utc),
            id="kl_trigger_t3",
            name="KL T3 trigger: kl:link -> kl:structure (every 600s)",
            replace_existing=True,
        )
        # Phase 12: job 35 — T4 触发器 (每 1800s)
        self.scheduler.add_job(
            jobs.kl_trigger_t4_job,
            trigger=IntervalTrigger(seconds=1800, start_date=_now_utc),
            id="kl_trigger_t4",
            name="KL T4 trigger: kl:structure -> kl:publish (every 1800s)",
            replace_existing=True,
        )
        # Phase 13: job 36 — 规划动作检查 (每 600s)
        self.scheduler.add_job(
            jobs.planning_action_check_job,
            trigger=IntervalTrigger(seconds=600, start_date=_now_utc),
            id="planning_action_check",
            name="planning action check (every 600s)",
            replace_existing=True,
        )

    def _register_knowledge_jobs(self, _now_utc: datetime) -> None:
        """知识库域: 编译/消费/分类/chunk + wiki 归档 + 衰减复习 + 注意力。"""
        # Phase 1d: job 9 — 定时编译 (每日 02:00 Asia/Shanghai)
        self.scheduler.add_job(
            jobs.scheduled_compile_job,
            trigger=CronTrigger(hour=2, timezone=SHANGHAI_TZ),
            id="compile_daily",
            name="knowledge compile (daily 02:00)",
            replace_existing=True,
        )
        # P0 消费策略: job 10 — 自动消费者 (每日 02:30 Asia/Shanghai,
        # 在 compile_daily 之后运行): 消费 pending compile 任务 (规则式
        # 编译: 分类 + lifecycle 流转 + done) + 归档超龄积压。
        self.scheduler.add_job(
            jobs.consume_compile_tasks_job,
            trigger=CronTrigger(hour=2, minute=30, timezone=SHANGHAI_TZ),
            id="compile_consumer",
            name="knowledge compile consumer (daily 02:30)",
            replace_existing=True,
        )
        # P1-5: job — 知识分类消费提速 (每 30 分钟, 500 条/批)
        self.scheduler.add_job(
            jobs.knowledge_classify_job,
            trigger=IntervalTrigger(seconds=1800, start_date=_now_utc),
            id="knowledge_classify",
            name="knowledge classify unclassified items (every 1800s)",
            replace_existing=True,
        )
        # 遗留项: job — 知识库空壳条目补全 (每 6 小时, 20 条/批)
        self.scheduler.add_job(
            jobs.knowledge_stub_backfill_job,
            trigger=IntervalTrigger(seconds=21600, start_date=_now_utc),
            id="knowledge_stub_backfill",
            name="knowledge stub backfill from URLs (every 21600s)",
            replace_existing=True,
        )
        # v0.4 收尾: job — knowledge_chunks 段落切分生成 (每 30 分钟)
        self.scheduler.add_job(
            jobs.knowledge_chunk_generation_job,
            trigger=IntervalTrigger(seconds=1800, start_date=_now_utc),
            id="knowledge_chunk_generation",
            name="knowledge chunk generation (every 1800s)",
            replace_existing=True,
        )
        # v0.5 M3.5: job — wiki_archiver (每日 03:50 Asia/Shanghai)
        # 30 天自动归档到 llm-wiki-2.0/items/ + sources/ + retention.json
        self.scheduler.add_job(
            jobs.wiki_archiver_job,
            trigger=CronTrigger(hour=3, minute=50, timezone=SHANGHAI_TZ),
            id="wiki_archiver",
            name="wiki archiver 30d (daily 03:50 Shanghai)",
            replace_existing=True,
        )
        # DEV-0241: job — wiki 投影全量重建 (每日 04:10 Asia/Shanghai)
        # wiki-first 契约机制化: md→SQLite 全量 upsert + 孤儿清理, 防投影断层
        # (v0.8.6 P0-5: 原 misfire_grace_time=600 删除 — job_defaults 统一 900)
        self.scheduler.add_job(
            jobs.wiki_projection_rebuild_job,
            trigger=CronTrigger(hour=4, minute=10, timezone=SHANGHAI_TZ),
            id="wiki_projection_rebuild",
            name="wiki projection rebuild (daily 04:10 Shanghai)",
            replace_existing=True,
        )
        # v0.5 M3.5: job — retention_decay (每周日 05:30 Asia/Shanghai,
        # 紧跟 05:00 telemetry_window)
        self.scheduler.add_job(
            jobs.retention_decay_job,
            trigger=CronTrigger(day_of_week="sun", hour=5, minute=30, timezone=SHANGHAI_TZ),
            id="retention_decay",
            name="retention Ebbinghaus decay (Sun 05:30 Shanghai)",
            replace_existing=True,
        )
        # v0.4.3 复利驱动器②: SM-2 每日复习推送 (每天 08:00 Asia/Shanghai)
        # (v0.8.6 P0-5: 原 misfire_grace_time=300 删除 — job_defaults 统一 900)
        self.scheduler.add_job(
            jobs.sm2_daily_push_job,
            trigger=CronTrigger(hour=8, minute=0, timezone=SHANGHAI_TZ),
            id="sm2_daily_push",
            name="SM-2 daily review push (08:00 Shanghai)",
            replace_existing=True,
        )
        # v0.4.3 复利驱动器③: 知识地图每日重建 (每天 02:00 Asia/Shanghai)
        # (v0.8.6 P0-5: 原 misfire_grace_time=600 删除 — job_defaults 统一 900)
        self.scheduler.add_job(
            jobs.map_rebuild_daily_job,
            trigger=CronTrigger(hour=2, minute=0, timezone=SHANGHAI_TZ),
            id="map_rebuild_daily",
            name="knowledge map daily rebuild (02:00 Shanghai)",
            replace_existing=True,
        )
        # Phase 17: job — attention 聚合 (每 30 分钟)
        self.scheduler.add_job(
            jobs.attention_aggregate_job,
            trigger=IntervalTrigger(seconds=1800, start_date=_now_utc),
            id="attention_aggregate",
            name="attention event aggregation (every 1800s)",
            replace_existing=True,
        )
        # v0.8.10 P1: 四域归域兜底回填 (每 6h, 50 条/批, LLM fail-open)
        self.scheduler.add_job(
            jobs.intel_domain_backfill_job,
            trigger=IntervalTrigger(hours=6, start_date=_now_utc),
            id="intel_domain_backfill",
            name="intel domain backfill (every 6h)",
            replace_existing=True,
        )
        # v0.9.0 V1-4: draft 积压清理 (每 6h) — 达标历史草案自动确认 + 过期未达标
        # 降级 archived。core 无条件注册 (同 intel_extraction/advice_auto_tick 先例),
        # 它是 K3 退出判据「draft 积压率 < 30%」的唯一自动推进点。
        self.scheduler.add_job(
            jobs.intel_backlog_sweep_job,
            trigger=IntervalTrigger(hours=6, start_date=_now_utc),
            id="intel_backlog_sweep",
            name="intel draft backlog sweep (every 6h)",
            replace_existing=True,
        )
        # v0.8.10 P2 / B2 DEV-0446: 情报提取 (每 1h) — 推手链路第一段, core 无条件
        # 注册。gate 关时服务层走 ai_hub 可见降级 (R2), 不再随 agent_engine 停摆。
        # A8②: 严格 hourly — 停机后 1h 内的错过槽仍补跑, 且不合并多个槽;
        # 超出 1h 的旧槽仍由 EVENT_MISSED 落 missed, 不会形成无限补跑。
        intel_extraction_next = effective_next_run_time("intel_extraction", _now_utc)
        self.scheduler.add_job(
            jobs.intel_extraction_job,
            trigger=IntervalTrigger(hours=1, start_date=intel_extraction_next),
            next_run_time=intel_extraction_next,
            id="intel_extraction",
            name="intel extraction (every 1h)",
            replace_existing=True,
            coalesce=False,
            misfire_grace_time=3600,
            max_instances=1,
        )
        # v0.9.0 V3-1: 知识沉淀 (每 1h) — 推手链路第二段, core 无条件注册。
        # 已确认情报 → v1_knowledge draft → publish 落 wiki; 修复前只有人工端点,
        # 周增量恒 0、转化率停在 0.06% (PRD §4 V3)。
        # A8②: 与 intel_extraction 同口径的严格 hourly 策略。
        knowledge_intake_next = effective_next_run_time(
            "knowledge_intake", _now_utc
        )
        self.scheduler.add_job(
            jobs.knowledge_intake_job,
            trigger=IntervalTrigger(hours=1, start_date=knowledge_intake_next),
            next_run_time=knowledge_intake_next,
            id="knowledge_intake",
            name="knowledge intake: intel -> knowledge -> wiki (every 1h)",
            replace_existing=True,
            coalesce=False,
            misfire_grace_time=3600,
            max_instances=1,
        )

    def _register_security_jobs(self, _now_utc: datetime) -> None:
        """安全图谱域: MITRE 同步 + CVE 同步 + security↔knowledge 实体统一。"""
        # Phase 2 Security Graph: job 18 — MITRE ATT&CK 同步 (每周日 04:00 Asia/Shanghai)
        if self._sched_gate("mitre_sync"):
            self.scheduler.add_job(
                jobs.mitre_sync_job,
                trigger=CronTrigger(day_of_week="sun", hour=4, minute=0, timezone="Asia/Shanghai"),
                id="mitre_sync",
                name="mitre attack sync (Sun 04:00)",
                replace_existing=True,
            )
        # Phase 14: job 39 — CVE 同步 (每 30 分钟)
        if self._sched_gate("cve_sync_to_security"):
            self.scheduler.add_job(
                jobs.cve_sync_to_security_job,
                trigger=IntervalTrigger(seconds=1800, start_date=_now_utc),
                id="cve_sync_to_security",
                name="CVE sync to security entities (every 1800s)",
                replace_existing=True,
            )
        # v0.4 收尾: job — security↔knowledge 实体统一 (每 10 分钟)
        self.scheduler.add_job(
            jobs.security_entity_concept_sync_job,
            trigger=IntervalTrigger(seconds=600, start_date=_now_utc),
            id="security_entity_concept_sync",
            name="security entity ↔ knowledge concept sync (every 600s)",
            replace_existing=True,
        )
        # MP-2: 事件类型实例化 — 采集 agent_A~E → 抽取 technique 候选 → 入池
        # (每日 03:30 Asia/Shanghai; 走 ai_hub LLM, 失败降级 mock)
        if self._sched_gate("mp2_extract"):
            self.scheduler.add_job(
                jobs.mp2_extract_job,
                trigger=CronTrigger(hour=3, minute=30, timezone="Asia/Shanghai"),
                id="mp2_extract",
                name="MP-2 event type instantiation (daily 03:30 Asia/Shanghai)",
                replace_existing=True,
            )

    def _register_digest_jobs(self, _now_utc: datetime) -> None:
        """简报 / 报告域: 发布回收 + 每日简报 + 草稿生成。

        R-03a: job 41 `daily_snapshot` / job 42 `weekly_report` 已随周报整链下线退役。
        """
        # Phase 1f Task 6.9: job 12 — 发布后数据回收 (每日 06:00 Asia/Shanghai)
        self.scheduler.add_job(
            jobs.scheduled_stats_job,
            trigger=CronTrigger(hour=6, timezone=SHANGHAI_TZ),
            id="stats_daily",
            name="stats recycle (daily 06:00)",
            replace_existing=True,
        )
        # job 25: 每日简报生成 (08:00 Shanghai)
        self.scheduler.add_job(
            jobs.digest_generator_job,
            trigger=CronTrigger(hour=8, minute=0, timezone=SHANGHAI_TZ),
            id="digest_generator",
            name="daily digest generator (08:00 Shanghai)",
            replace_existing=True,
        )
        # P3-4: job — 内容草稿生成 (每 6 小时)
        self.scheduler.add_job(
            jobs.content_draft_generation_job,
            trigger=IntervalTrigger(seconds=21600, start_date=_now_utc),
            id="content_draft_generation",
            name="content draft generation from published items (every 21600s)",
            replace_existing=True,
        )

    def _register_maintenance_jobs(self, _now_utc: datetime) -> None:
        """运维 / 观测域: 周维护 + 遥测/备份 + 观测表 TTL/roll-up + 衰减。"""
        # v1.8 R3: 原 job 10 (compile_weekly, 周日 03:00) 已删除 — 与
        # compile_daily 重复注册同一函数, 周日会在 02:00/03:00 跑两次
        # v1.8 R3: 原 soul_weekly (Sun 04:00) / migrate_weekly (Sun 05:00) /
        # summary_weekly (Sun 06:00) 三个链式 cron 合并为单个周日维护 job
        self.scheduler.add_job(
            jobs.weekly_maintenance_job,
            trigger=CronTrigger(day_of_week="sun", hour=4, timezone=SHANGHAI_TZ),
            id="weekly_maintenance",
            name="weekly maintenance: soul -> migrate -> summary (Sun 04:00)",
            replace_existing=True,
        )
        # P0.1 → v0.5 §18: job 13 — 7 天遥测窗口 (每周日 05:00 Asia/Shanghai)
        # 原 quality_logs_cleanup_job v0.5 起并入 telemetry_window_job (同一注册点),
        # v0.6 P0 清场第二批删除 standalone 函数 (现仅 telemetry_window_job 担责).
        # 扩展为 WARM 层全部遥测表 (qcl 归档 / crawler_runs / raw_items
        # truncate), 策略由 retention.json ``scheduled_in`` 标签驱动。
        self.scheduler.add_job(
            jobs.telemetry_window_job,
            trigger=CronTrigger(day_of_week="sun", hour=5, timezone=SHANGHAI_TZ),
            id="telemetry_window",
            name="telemetry window 7d (Sun 05:00)",
            replace_existing=True,
        )
        # v0.7 Batch 1: 观测表 TTL 清理 (每小时一次, 与周日 telemetry_window
        # 错峰; 5 张表均为追加, 高频清理把单次 DELETE 控制在毫秒级)
        self.scheduler.add_job(
            jobs.observability_ttl_job,
            trigger=IntervalTrigger(seconds=3600, start_date=_now_utc),
            id="observability_ttl",
            name="observability tables TTL cleanup (every 3600s)",
            replace_existing=True,
        )
        # v0.8.8 P2.5 C2.2 (R-17 §5): 日志类表环形截断 (每小时一次, +15min
        # offset 与 observability_ttl 错峰)。job_runs 实测 465 行/小时 →
        # 每小时封顶才能守住 20,000 行上限 (每日跑则峰值 31k 超限)。
        # 与 observability_ttl 的 30 天 TTL 互补: TTL 管时间, 本 job 补行数上限。
        self.scheduler.add_job(
            jobs.log_trim_job,
            trigger=IntervalTrigger(seconds=3600, start_date=_now_utc + timedelta(minutes=15)),
            id="log_trim",
            name="log tables ring trim + vacuum (every 3600s, +15min offset)",
            replace_existing=True,
        )
        # v0.7 Batch ③: api_events → api_metrics_hourly roll-up (每小时一次,
        # 与 ttl 错峰 5min 避免同窗口 — 实际由 3600 整数倍漂移自然错开;
        # 重算最近 2h 防小时边界跨越; INSERT OR REPLACE 幂等)
        self.scheduler.add_job(
            jobs.observability_aggregator_job,
            trigger=IntervalTrigger(seconds=3600, start_date=_now_utc + timedelta(minutes=5)),
            id="observability_aggregator",
            name="api_events → api_metrics_hourly roll-up (every 3600s, +5min offset)",
            replace_existing=True,
        )
        # v0.7 Batch ④: 阈值规则检查 (aggregator 之后再 +5min; 阈值评估依赖
        # 当小时完整聚合后做才有意义; cooldown 默认 15min 防风暴)
        self.scheduler.add_job(
            jobs.observability_threshold_check_job,
            trigger=IntervalTrigger(seconds=3600, start_date=_now_utc + timedelta(minutes=10)),
            id="observability_threshold_check",
            name="observability threshold check (every 3600s, +10min offset)",
            replace_existing=True,
        )
        # v0.11.0 FR-9: critical 未 ack 超 24h 升级提醒 (每小时扫, 与 threshold_check
        # 错峰 +25min; 升级时间戳落 detail JSON 防刷屏, 见 alert_ack_sla_job)
        self.scheduler.add_job(
            jobs.alert_ack_sla_job,
            trigger=IntervalTrigger(seconds=3600, start_date=_now_utc + timedelta(minutes=25)),
            id="alert_ack_sla",
            name="critical alert ack SLA escalation (every 3600s, +25min offset)",
            replace_existing=True,
        )
        # v1.8: 原 job 23 (review_scheduler) / job 24 (profile_updater) 为 NoOp
        # 占位, 已删除 —— 复习由前端 /api/reviews/due 驱动, profile 由事件实时写入
        # job 28: Profile 衰减 (03:00 Shanghai)
        self.scheduler.add_job(
            jobs.profile_decay_job,
            trigger=CronTrigger(hour=3, minute=0, timezone=SHANGHAI_TZ),
            id="profile_decay",
            name="profile weight decay (03:00 Shanghai)",
            replace_existing=True,
        )
        # v1.0 T13: job 55 — knowledge_review_due (每日 04:00 Asia/Shanghai, SK-06 复查扫描)
        self.scheduler.add_job(
            jobs.knowledge_review_due_job,
            trigger=CronTrigger(hour=4, minute=0, timezone=SHANGHAI_TZ),
            id="knowledge_review_due",
            name="knowledge review due: SK-06 扫 review_at 到期, 挂 case blocker (Daily 04:00 Shanghai)",
            replace_existing=True,
        )
        # v1.0 C13: job 56 — legacy_promote_due (每小时, legacy 5 态→published promote)
        self.scheduler.add_job(
            jobs.legacy_promote_due_job,
            trigger="interval",
            minutes=60,
            id="legacy_promote_due",
            name="legacy promote due: legacy→published 后台 CAS promote (每小时)",
            replace_existing=True,
        )
        # v1.0 C13: job 57 — legacy_migrate_resume (每 30min, 失败/中断 resume)
        self.scheduler.add_job(
            jobs.legacy_migrate_resume_job,
            trigger="interval",
            minutes=30,
            id="legacy_migrate_resume",
            name="legacy migrate resume: failed 诊断 + awaiting_review 收口 (每 30min)",
            replace_existing=True,
        )

    def _register_workflow_jobs(self, _now_utc: datetime) -> None:
        """v0.8.10 P5 跟踪与理解域: SLA tracker + Watchdog 日报。"""
        # tracker 每小时 (core 无条件: 确定性 DB 计算无引擎依赖, 2026-11-30 DEV-0439 移出 gate; sync+evaluate 幂等)
        self.scheduler.add_job(
            jobs.workflow_sla_tick_job,
            trigger=IntervalTrigger(seconds=3600, start_date=_now_utc),
            id="workflow_sla_tick",
            name="workflow SLA sync + evaluate (every 3600s)",
            replace_existing=True,
        )
        # Watchdog 日简报每日 08:00 Asia/Shanghai (core, ai_hub 直调)
        self.scheduler.add_job(
            jobs.workflow_watchdog_job,
            trigger=CronTrigger(hour=8, minute=0, timezone=SHANGHAI_TZ),
            id="workflow_watchdog",
            name="workflow watchdog daily brief (08:00 Shanghai)",
            replace_existing=True,
        )
        # B2 / DEV-0446 推手链路第二段: 已确认情报 → advice 草案 (每 30min, core 无条件;
        # interest 加权 top≤10, 服务层去重, 连续 3 败本 tick 熔断)
        self.scheduler.add_job(
            jobs.advice_auto_tick_job,
            trigger=IntervalTrigger(seconds=1800, start_date=_now_utc),
            id="advice_auto_tick",
            name="advice auto tick (every 1800s)",
            replace_existing=True,
        )
        # v0.9.0 V2 (K2 有回执的行动): 自动执行「queued + 已审批 plan」的 run
        # (每 600s)。间隔理由见 jobs.run_auto_execute_tick_job docstring。
        # 归属 agent_engine 扩展 (EXTENSION_JOBS): gate 回关即停摆, 双闸第二道
        # 是 config.pi_executor_enabled, 任一关都在 tick 内早退不动数据。
        if self._sched_gate("run_auto_execute_tick"):
            self.scheduler.add_job(
                jobs.run_auto_execute_tick_job,
                trigger=IntervalTrigger(seconds=600, start_date=_now_utc),
                id="run_auto_execute_tick",
                name="run auto execute tick (every 600s)",
                replace_existing=True,
            )
