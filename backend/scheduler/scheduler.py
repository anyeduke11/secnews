"""APScheduler 封装

:class:`HotspotScheduler` is the lifecycle owner for the periodic
collection jobs. It uses ``apscheduler.schedulers.asyncio.AsyncIOScheduler``
so the registered job functions can be plain ``async def`` coroutines.

Lifecycle
---------
1. ``attach_service(service)`` — inject the ``CollectionService``
   instance. Must be called before ``start()``; ``jobs.set_service``
   is called as a side-effect so the job functions can find it.
2. ``start()`` — start APScheduler, register the periodic jobs
   (delegated to ``_register_*`` domain methods), and
   schedule a one-shot initial run after a 5s warm-up delay.
3. ``stop()`` — graceful shutdown (waits for in-flight jobs to finish).
4. ``reschedule(interval_seconds)`` — dynamically adjust the
   ``collect_all`` interval at runtime (e.g. driven by the settings UI).

Both jobs (``collect_all`` and ``trend_rebuild``) run on the same
interval (``config.collect_interval_seconds``, default 300s) — the
trend rebuild is idempotent so a coarser schedule is unnecessary.

Phase 24 bug fix
----------------
之前 `next_run_time=None` 显式设为 None 的 jobs (collect_all, url_content_check,
source_reputation_rebuild, export_rebuild) 在 IntervalTrigger 下首次跑完后
next_run_time 永久为 None, **永远不再调度**。trend_rebuild 没设 None 所以正常。
现在统一用 start_date 替代 next_run_time=None, 确保 trigger 自动从当前时间计算。
"""
import asyncio
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from apscheduler.events import (
    EVENT_JOB_ERROR,
    EVENT_JOB_EXECUTED,
    EVENT_JOB_MAX_INSTANCES,
    EVENT_JOB_MISSED,
)
from apscheduler.executors.asyncio import AsyncIOExecutor
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from backend.config import config
from backend.extensions import is_extension_enabled
from backend.logging_config import logger
from backend.scheduler import jobs
from backend.scheduler.job_registration import JobRegistrationMixin
from backend.scheduler.strict_hourly import (
    STRICT_HOURLY_JOB_IDS,
    write_next_run,
)

_logger = logger.bind(component="scheduler")

# Phase 42: 跨端同步的固定时区 (用户决策 Q2: 每周一 10:30 Asia/Shanghai)
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")

# P0.5: 调度器并发限制
# AsyncIOExecutor 是单线程异步执行器, 本身就限制并发 (同时只有一个协程运行)。
# max_instances=1: 同一 job 不重叠 (collect_all 跑 5min 时, 下一轮不启动)
# coalesce=True: 错过的合并为一次 (服务重启后不补跑堆积的 job)
# 这两个配置组合防止 43 个 job 资源耗尽。


def create_scheduler() -> AsyncIOScheduler:
    """P0.5: 创建带并发限制的 AsyncIOScheduler。

    集中管理 scheduler 配置:
    - AsyncIOExecutor: 单线程异步 (天然限制并发)
    - job_defaults.max_instances=1: 同一 job 不重叠
    - job_defaults.coalesce=True: 错过合并
    - job_defaults.misfire_grace_time=900 — v0.8.6 P0-5 (审计 E4):
      APScheduler 默认 grace 仅 1s, 58 个 job 曾只有 3 个显式覆盖,
      错过即静默丢弃。全量统一 900s: 延迟 <15min 的 run 补跑,
      超过的由 EVENT_MISSED listener 落 job_runs (status=missed)。
    - A8② 例外: 两个供给型 hourly job (intel_extraction / knowledge_intake)
      在注册处显式覆盖为 coalesce=False + misfire_grace_time=3600 +
      max_instances=1: 1h 内的错过槽逐个补跑, 超出仍落 missed; 其他 job
      继续继承上述 900s + coalesce=True 默认, 防止补跑风暴。
    """
    return AsyncIOScheduler(
        timezone="UTC",
        executors={
            "default": AsyncIOExecutor(),
        },
        job_defaults={
            "max_instances": 1,
            "coalesce": True,
            "misfire_grace_time": 900,
        },
    )

def _is_job_enabled(job_id: str) -> bool:
    """job 是否参与调度 — 无扩展归属的 job 永远启用。

    P1-1 (v0.6.2): job→扩展 映射改为从 ``backend.extensions.JOB_TO_EXTENSION``
    派生 (单一来源), 移除原 scheduler.py 内的 _JOB_EXT_MAP 硬编码副本.
    """
    from backend.extensions import JOB_TO_EXTENSION
    ext = JOB_TO_EXTENSION.get(job_id)
    if ext is None:
        return True
    enabled = is_extension_enabled(ext)
    if not enabled:
        _logger.info(f"skipping job {job_id} (extension {ext} disabled)")
    return enabled


# ── DEV-0532: 拆分后兼容层 ────────────────────────────────────────────
# ``_register_*`` 已搬到 ``job_registration.JobRegistrationMixin``。mixin 内
# 的门禁用 ``_sched_gate`` (每次经本模块属性解析), 于是既有测试的 patch 点
# ``backend.scheduler.scheduler.is_extension_enabled`` 与
# ``backend.scheduler.scheduler._is_job_enabled`` 都继续生效 —— 不依赖
# 调用方记得改测试路径。
def _sched_gate(job_id: str) -> bool:
    """mixin 的门禁入口 (运行时解析本模块符号, 保留 patch 点)。"""
    return _is_job_enabled(job_id)


# Module-level singleton (used by /api/health for status reads)
_scheduler_instance: Optional["HotspotScheduler"] = None


def get_scheduler() -> Optional["HotspotScheduler"]:
    """Return the module-level scheduler singleton (or None if not yet started)."""
    return _scheduler_instance


def set_scheduler(scheduler: "HotspotScheduler") -> None:
    _scheduler_instance = scheduler


class HotspotScheduler(JobRegistrationMixin):
    """APScheduler 调度器封装。

    DEV-0532: 七个按域 ``_register_*`` 方法已搬到 ``job_registration.py`` 的
    ``JobRegistrationMixin`` (方法体逐字未改), 本类只保留生命周期
    (start/stop/reschedule) 与 re-export。
    """

    def __init__(self, service=None, interval: int | None = None):
        self.service = service
        self.scheduler: AsyncIOScheduler | None = None
        self._interval = (
            interval if interval is not None
            else config.collect_interval_seconds
        )
        self.logger = logger.bind(component="scheduler")

    def attach_service(self, service) -> None:
        """注入 CollectionService（start() 之前调用）"""
        self.service = service
        jobs.set_service(service)

    # ------------------------------------------------------------------
    # job 注册 — 按域拆分 (v0.7.1 重构: 原 start() 单方法 49 个 add_job
    # 按域聚合为 7 个 _register_* 方法; 仅搬移注册顺序到域分组,
    # 每个 add_job 的 id/trigger/参数/注释与拆分前逐字一致,
    # APScheduler 以 job id + trigger 调度, 注册顺序不影响语义)
    # ------------------------------------------------------------------

    def start(self) -> None:
        """启动调度器 + 立即触发 collect_all"""
        if self.scheduler is not None:
            self.logger.warning("scheduler already started")
            return

        if self.service is None:
            raise RuntimeError("service not attached; call attach_service() first")

        # v0.9.0 B-2: 启动对账 — 单 worker 启动时不可能有在跑 job,
        # 残留 status='running' 行必为上次进程中断 (kill/重启) 的僵尸行,
        # 收尾为 failed 使失败面板可见 (此前永久 running)。
        from backend.observability_records import reconcile_interrupted_job_runs
        reconcile_interrupted_job_runs()

        self.scheduler = create_scheduler()
        # Phase 24: 用 start_date 替代 next_run_time=None (原因见模块 docstring
        # 与 _register_ingest_jobs 内注释)。
        _now_utc = datetime.now(tz=timezone.utc)
        # v0.7.1 重构: job 注册按域聚合为 7 个 _register_* 方法 (仅重排
        # 注册顺序到域分组, 每个 add_job 的 id/trigger/参数与拆分前逐字一致;
        # APScheduler 以 job id + trigger 调度, 注册顺序不影响语义)。
        self._register_ingest_jobs(_now_utc)
        self._register_kl_jobs(_now_utc)
        self._register_knowledge_jobs(_now_utc)
        self._register_security_jobs(_now_utc)
        self._register_digest_jobs(_now_utc)
        self._register_maintenance_jobs(_now_utc)
        self._register_workflow_jobs(_now_utc)

        # v0.8.6 P0-5 (run record 统一 / 审计 R2): 注册口统一补插桩 —
        # 未挂 @instrument_job 的 job (58 个中曾占 50 个) 失败只进日志,
        # job_runs 无记录。在 start 前统一换 func (modify_job 支持)。
        self._ensure_run_records()

        # 监听器必须在 start() 前挂载: 重启时若有历史槽已到期, start 的
        # wakeup 会立即触发补跑/错过事件, 不能漏掉首次持久化机会。
        self._attach_listeners()
        self.scheduler.start()
        # v0.8.6 P0-5 (审计 E4): 超过 grace (900s) 的错过 run 不再静默丢弃 —
        # EVENT_MISSED → job_runs (status='missed'), 失败面板可查。
        self.logger.info(
            f"scheduler started, {len(self.scheduler.get_jobs())} jobs "
            f"(collect_all every {self._interval}s + post-ingest 链: "
            f"trend/fts/enrichment/url_check/export)"
        )
        # 注册到模块级 singleton
        set_scheduler(self)
        # 启动后立即异步触发一次 collect_all
        asyncio.get_event_loop().create_task(self._run_initial())

    def _attach_listeners(self) -> None:
        """挂载错过/严格 hourly 状态监听器 (start 前调用, 测试可单独触发)。"""
        self.scheduler.add_listener(self._on_job_missed, EVENT_JOB_MISSED)
        self.scheduler.add_listener(
            self._on_job_max_instances,
            EVENT_JOB_MAX_INSTANCES,
        )
        self.scheduler.add_listener(
            self._on_strict_hourly_state_changed,
            EVENT_JOB_EXECUTED
            | EVENT_JOB_ERROR
            | EVENT_JOB_MISSED
            | EVENT_JOB_MAX_INSTANCES,
        )

    def _ensure_run_records(self) -> None:
        """P0-5 run record 统一: 每个 job 的 func 走 ensure_instrumented。

        幂等: 已有模块级 ``@instrument_job`` 的 job 原样跳过 (标记判别);
        新包的 wrapper 以 scheduler job id 为 job_type, 与 /api/ops/runs
        的 job_type 维度一致。
        """
        for job in self.scheduler.get_jobs():
            self.scheduler.modify_job(
                job.id, func=jobs.ensure_instrumented(job.func, str(job.id))
            )

    def _on_job_missed(self, event) -> None:
        """EVENT_MISSED → job_runs (status='missed')。写入吞错不阻塞调度。"""
        try:
            from backend.observability_records import record_missed_job_run

            scheduled = getattr(event, "scheduled_run_time", None)
            record_missed_job_run(
                job_type=str(getattr(event, "job_id", "?")),
                job_id=f"missed-{getattr(event, 'job_id', '?')}-"
                       f"{int(scheduled.timestamp()) if scheduled else 0}",
                scheduled_run_time=(
                    scheduled.isoformat() if scheduled
                    else datetime.now(tz=timezone.utc).isoformat()
                ),
            )
            self.logger.warning(
                f"job missed (beyond grace, recorded): "
                f"{getattr(event, 'job_id', '?')} @ "
                f"{scheduled.isoformat() if scheduled else 'unknown'}"
            )
        except Exception as e:  # pragma: no cover - 防御性兜底
            self.logger.warning(f"_on_job_missed record failed (ignored): {e}")

    def _on_strict_hourly_state_changed(self, event) -> None:
        """A8②: 严格 hourly job 的槽完成/失败/错过/并发跳过后, 持久化下一槽。"""
        try:
            job_id = str(getattr(event, "job_id", ""))
            if job_id not in STRICT_HOURLY_JOB_IDS or self.scheduler is None:
                return
            job = self.scheduler.get_job(job_id)
            next_run_time = getattr(job, "next_run_time", None)
            if next_run_time is not None:
                write_next_run(job_id, next_run_time)
        except Exception as e:  # pragma: no cover - 防御性兜底
            self.logger.warning(
                f"_on_strict_hourly_state_changed failed (ignored): {e}"
            )

    def _on_job_max_instances(self, event) -> None:
        """A8②: max_instances 跳过的严格 hourly 槽也落 missed, 不留观测空洞。"""
        try:
            job_id = str(getattr(event, "job_id", ""))
            if job_id not in STRICT_HOURLY_JOB_IDS:
                return
            from backend.observability_records import record_missed_job_run

            for scheduled in getattr(event, "scheduled_run_times", ()) or ():
                record_missed_job_run(
                    job_type=job_id,
                    job_id=f"max-instances-{job_id}-{int(scheduled.timestamp())}",
                    scheduled_run_time=scheduled.isoformat(),
                    reason="max_instances: 上一轮仍在运行，本槽被跳过",
                )
            self.logger.warning(
                f"strict hourly job skipped by max_instances (recorded): {job_id}"
            )
        except Exception as e:  # pragma: no cover - 防御性兜底
            self.logger.warning(f"_on_job_max_instances failed (ignored): {e}")

    async def _run_initial(self) -> None:
        """启动后延迟 5s 执行首次采集"""
        await asyncio.sleep(5)
        await jobs.collect_all_job()

    def stop(self, wait: bool = True, timeout: float = 60.0) -> None:
        """优雅关闭调度器（Phase 8 容错版：所有异常内部吞掉，returncode=0）"""
        try:
            if self.scheduler is None:
                return
            self.logger.info("scheduler stopping...")
            try:
                self.scheduler.shutdown(wait=wait)
            except Exception as e:
                self.logger.warning(f"scheduler.shutdown error (ignored): {e}")
            self.scheduler = None
            try:
                jobs.reset_service()
            except Exception as e:
                self.logger.warning(f"jobs.reset_service error (ignored): {e}")
            self.logger.info("scheduler stopped")
        except Exception as e:
            # Phase 8: 任何未捕获异常都吞掉，确保 SIGTERM rc=0
            self.logger.warning(f"stop() outer error (ignored): {e}")

    def reschedule(self, interval_seconds: int) -> None:
        """动态调整 collect_all 间隔"""
        if self.scheduler is None:
            self._interval = interval_seconds
            return
        self.scheduler.reschedule_job(
            "collect_all",
            trigger=IntervalTrigger(seconds=interval_seconds, start_date=datetime.now(tz=timezone.utc)),
        )
        self._interval = interval_seconds
        self.logger.info(f"rescheduled collect_all to {interval_seconds}s")


__all__ = ["HotspotScheduler"]
