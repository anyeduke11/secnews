"""scheduler jobs 运行时状态与插桩 (v0.6 P0-③ 自 jobs.py 搬运)。

_service 由 scheduler 注入；job_done_event/instrument_job 为全部 job 共用的
SSE 插桩。可变状态集中于此模块，门面 __init__ 经委托函数暴露，避免快照。

v0.7 Observability Batch 1 (PRD §7.1): instrument_job 在 enter/finally
写 job_runs 表 (start_job_run / finish_job_run) - 通用 job 执行历史,
覆盖 40+ job 之前 "失败只 log.error" 的缺口 (缺口④)。同时 set_trace_id
("job:<type>:<ts>"), 内部 LLM 调用 (record_llm_call) 与 api_events
等自动串联。
"""
import asyncio
import os
import time

from backend.logging_config import logger

# 全局 service 实例（由 scheduler.py 注入）
_service = None
_logger = logger.bind(component="jobs")


def set_service(service) -> None:
    """scheduler.py 在 start() 前注入"""
    global _service
    _service = service


def reset_service() -> None:
    global _service
    _service = None


# fire-and-forget 任务的强引用集 (RUF006): 防止事件循环在任务完成前 GC 掉弱引用 task
_pending_event_tasks: set[asyncio.Task] = set()

# v0.9.0 B-2: 逐 job 硬超时 — 采集间隔 1800s, 默认取 1500s 留 5min 余量;
# 超时抛 asyncio.TimeoutError → job_runs.status=failed (此前无超时, 卡死即
# 永久 running)。运维可用 HOTSPOT_JOB_TIMEOUT_SECONDS 覆盖。
JOB_TIMEOUT_SECONDS = int(os.environ.get("HOTSPOT_JOB_TIMEOUT_SECONDS", "1500"))


def job_done_event(job_type: str, job_id: str, duration_ms: int, ok: bool) -> None:
    """v0.5 M2-Task5: job_done SSE 事件发布 (SPEC §6.2 契约:
    payload = {type, id, duration_ms, ok})。

    用 fire-and-forget 模式 (create_task), 不阻塞 job 主体。
    失败只 log.warning, 避免污染业务流。
    """
    try:
        from backend.core.events import publish_event
        loop = asyncio.get_event_loop()
        task = loop.create_task(
            publish_event("job_done", {
                "type": job_type,
                "id": job_id,
                "duration_ms": duration_ms,
                "ok": ok,
            })
        )
        _pending_event_tasks.add(task)
        task.add_done_callback(_pending_event_tasks.discard)
    except Exception as e:
        _logger.warning(f"job_done_event publish failed ({job_type}/{job_id}): {e}")


def instrument_job(job_type: str):
    """装饰器: 自动包 job 函数, 完成后推 job_done SSE + 落 job_runs 表。

    v0.7 Batch 1: enter 时 set_trace_id("job:<type>:<ts>") + INSERT
    job_runs (status=running); finally UPDATE status=ok/failed +
    duration_ms + error (异常时)。成功失败都落表, 失败 finally 必走
    (不依赖异常冒泡)。所有观测写操作吞错 (沿用 PRD §10 红线 ②)。

    用法::

        @instrument_job("collect_all")
        async def collect_all_job() -> None: ...

    注意: APScheduler 直接调 job 函数, 装饰器必须在 schedule_jobs 之前完成。
    """
    def decorator(coro):
        async def wrapper(*args, **kwargs):
            started_at = time.time()
            job_id = f"{job_type}-{int(started_at)}"
            # trace_id: job:<type>:<ts> (非 UUID, 便于 grep); 同时 set contextvar
            # 让 job 内 LLM 调用 (record_llm_call) 自动串联到 llm_usage_log.trace_id
            from backend.observability import (
                reset_trace_id,
                set_trace_id,
            )
            trace_id = f"job:{job_type}:{int(started_at)}"
            trace_token = set_trace_id(trace_id)

            # INSERT job_runs (status=running), 失败 rowid=None, 收尾 noop
            from backend.observability_records import finish_job_run, start_job_run
            rowid = start_job_run(job_type=job_type, job_id=job_id,
                                  trace_id=trace_id)
            ok = False
            error_msg: str | None = None
            result = None
            try:
                # v0.9.0 B-2: 逐 job 硬超时 — 卡死不再永久 running
                result = await asyncio.wait_for(
                    coro(*args, **kwargs), timeout=JOB_TIMEOUT_SECONDS
                )
                ok = True
                # v0.9.0 B-2: job 返回 dict 且 errors>0 = 内部部分失败。
                # 此前一律 ok=True, job_runs 全绿 (20,267 ok / 0 failed) 掩盖
                # 质量门 7 天 99.8% 失败 (审计 P1-3)。
                errors = result.get("errors") if isinstance(result, dict) else None
                if errors:
                    ok = False
                    error_msg = f"{errors} sub-errors"
                return result
            except asyncio.TimeoutError:
                error_msg = f"TimeoutError: job exceeded {JOB_TIMEOUT_SECONDS}s"
                _logger.error(f"{job_type} timed out after {JOB_TIMEOUT_SECONDS}s")
                raise
            except Exception as e:
                _logger.error(f"{job_type} crashed: {e}")
                error_msg = f"{type(e).__name__}: {e}"
                raise
            finally:
                duration_ms = int((time.time() - started_at) * 1000)
                job_done_event(job_type, job_id, duration_ms, ok)
                # v0.8.8 P2.5 M2: job 返回 dict → 落 job_runs.meta_json (指标可观测)
                finish_job_run(rowid, ok=ok, duration_ms=duration_ms,
                               error=error_msg,
                               meta=result if isinstance(result, dict) else None)
                reset_trace_id(trace_token)

        wrapper.__name__ = coro.__name__
        wrapper.__doc__ = coro.__doc__
        # v0.8.6 P0-5: 标记已插桩 (scheduler 注册口 ensure_instrumented 据此幂等)
        wrapper._instrument_job_type = job_type  # type: ignore[attr-defined]
        return wrapper

    return decorator


def ensure_instrumented(func, job_id: str):
    """v0.8.6 P0-5 (run record 统一): scheduler 注册口的统一包装。

    58 个 job 仅 8 个有模块级 ``@instrument_job`` — 其余失败只进日志、
    job_runs 无记录 (审计 R2 静默失败面)。HotspotScheduler.start() 对
    每个 add_job 的 func 走本函数: 已插桩原样返回 (幂等, 不双重记录),
    未插桩以 **scheduler job id** 为 job_type 补一层 instrument_job。

    DEV-0287 (债务工单 D1) 修复: 同步 def job (knowledge_review_due /
    legacy_promote_due / legacy_migrate_resume) 此前被 async wrapper 直接
    ``await coro()`` → `'dict' object can't be awaited'` (每 30/60min 必炸,
    生产 job_runs failed 200+ 条)。同步 func 先包 thin async adapter
    (仍在 loop 线程执行, SQLite 单线程语义不变), 再交给 instrument_job。
    """
    if getattr(func, "_instrument_job_type", None):
        return func
    if not asyncio.iscoroutinefunction(func):
        _orig = func  # 闭包捕获原函数 — func 变量会被重绑, 直接引用会自递归

        async def _sync_runner(*args, **kwargs):
            # 同步 job 仍在 loop 线程直呼 (SQLite 单线程语义不变, 与旧调度一致)
            return _orig(*args, **kwargs)

        _sync_runner.__name__ = getattr(func, "__name__", job_id)
        func = _sync_runner
    return instrument_job(job_id)(func)
