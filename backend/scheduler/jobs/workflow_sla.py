"""v0.8.10 P5 跟踪与理解 job — SLA tracker 每小时 + Watchdog 日报每日。

- ``workflow_sla_tick_job``: 重算三类 SLA (sync) 后评估临期/逾期 (evaluate)。
  按 PRD §4.6 归属 ``agent_engine`` gate (默认关), gate 关闭时直接返回;
  G4 演练走 ``POST /api/v1/workflow/slas/evaluate``, 不依赖 gate。
- ``workflow_watchdog_job``: 每日 08:00 生成当日简报 (Q1=A: ai_hub 同步直调,
  不依赖 agent_engine gate), AI 失败由 service 落确定性统计模板。
"""
import asyncio

from backend.logging_config import logger

_logger = logger.bind(component="jobs")


async def workflow_sla_tick_job() -> None:
    """P5: SLA 重算 + 评估 (每小时; agent_engine gate 关闭时不调度)。"""
    from backend.extensions import is_extension_enabled

    if not is_extension_enabled("agent_engine"):
        return
    try:
        from backend.services.sla_tracker_service import get_sla_tracker_service

        service = get_sla_tracker_service()
        synced = await asyncio.to_thread(service.sync)
        evaluated = await asyncio.to_thread(service.evaluate)
        _logger.info(f"workflow_sla_tick: sync={synced} eval={evaluated}")
    except Exception as e:
        _logger.error(f"workflow_sla_tick crashed: {e}")


async def workflow_watchdog_job() -> None:
    """P5: Watchdog 日简报 (每日 08:00, core, 当日已存在则幂等跳过)。"""
    try:
        from backend.services import workflow_brief_service

        brief = await asyncio.to_thread(workflow_brief_service.generate_daily)
        _logger.info(
            f"workflow_watchdog: period={brief.get('period_no')} "
            f"created={brief.get('created')}"
        )
    except Exception as e:
        _logger.error(f"workflow_watchdog crashed: {e}")