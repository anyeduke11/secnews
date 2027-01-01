"""v0.8.10 P5 跟踪与理解 API — 链路投影 / 漏斗 / 积压 / SLA / Watchdog 日报。

路由清单:
  GET  /api/v1/workflow/projection      单条链路投影 (ref + ref_type)
  GET  /api/v1/workflow/funnel          三段转化率 + 分诊时延
  GET  /api/v1/workflow/backlog         在途积压 (四组)
  GET  /api/v1/workflow/slas            清单 (status / sla_type 过滤)
  POST /api/v1/workflow/slas/sync       重算三类 SLA
  POST /api/v1/workflow/slas/evaluate   评估逾期/临期 (告警 + SSE)
  GET  /api/v1/workflow/briefs          日报列表
  GET  /api/v1/workflow/briefs/{id}     单期日报
  POST /api/v1/workflow/briefs/generate 生成当日日报 (幂等)
  POST /api/v1/workflow/briefs/backfill 回填 N 期 (默认 5)

**无条件注册**: 简报/投影走 ai_hub 同步直调 (Q1=A), 不依赖 agent_engine gate;
无 AI 时确定性统计与全部只读查询仍可用。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, Query

from backend.exceptions import InvalidParamException, NotFoundException
from backend.services import workflow_brief_service
from backend.services.sla_tracker_service import get_sla_tracker_service
from backend.services.workflow_service import (
    WorkflowRefNotFound,
    get_workflow_service,
)
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/workflow", tags=["workflow"])


def _projection(ref: str, ref_type: str | None) -> dict[str, Any]:
    try:
        return get_workflow_service().projection(ref, ref_type)
    except WorkflowRefNotFound:
        raise NotFoundException(f"workflow ref not found: {ref}") from None


@router.get("/projection", response_model=None)
async def projection(
    ref: str = Query(..., min_length=1, max_length=80),
    ref_type: str | None = Query(None, max_length=20),
) -> dict[str, Any]:
    result = await asyncio.to_thread(_projection, ref, ref_type)
    return {"version": API_VERSION, **result}


@router.get("/funnel", response_model=None)
async def funnel(window_days: int = Query(30, ge=1, le=365)) -> dict[str, Any]:
    result = await asyncio.to_thread(get_workflow_service().funnel, window_days=window_days)
    return {"version": API_VERSION, **result}


@router.get("/backlog", response_model=None)
async def backlog() -> dict[str, Any]:
    result = await asyncio.to_thread(get_workflow_service().backlog)
    return {"version": API_VERSION, **result}


@router.get("/slas", response_model=None)
async def list_slas(
    status: str | None = Query(None, max_length=20),
    sla_type: str | None = Query(None, max_length=30),
    limit: int = Query(200, ge=1, le=1000),
) -> dict[str, Any]:
    service = get_sla_tracker_service()
    items = await asyncio.to_thread(
        service.list_slas, status=status, sla_type=sla_type, limit=limit
    )
    summary = await asyncio.to_thread(service.summary)
    return {"version": API_VERSION, "items": items, "summary": summary}


@router.post("/slas/sync", response_model=None)
async def sync_slas() -> dict[str, Any]:
    result = await asyncio.to_thread(get_sla_tracker_service().sync)
    return {"version": API_VERSION, **result}


@router.post("/slas/evaluate", response_model=None)
async def evaluate_slas() -> dict[str, Any]:
    result = await asyncio.to_thread(get_sla_tracker_service().evaluate)
    return {"version": API_VERSION, **result}


@router.get("/briefs", response_model=None)
async def list_briefs(limit: int = Query(10, ge=1, le=50)) -> dict[str, Any]:
    items = await asyncio.to_thread(workflow_brief_service.list_briefs, limit=limit)
    return {"version": API_VERSION, "items": items}


@router.get("/briefs/{brief_id}", response_model=None)
async def get_brief(brief_id: str) -> dict[str, Any]:
    brief = await asyncio.to_thread(workflow_brief_service.get_brief, brief_id)
    if brief is None:
        raise NotFoundException(f"brief {brief_id} not found")
    return {"version": API_VERSION, "brief": brief}


@router.post("/briefs/generate", response_model=None)
async def generate_brief(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    raw_date = body.get("brief_date")
    brief_date = None if raw_date in (None, "") else raw_date
    brief = await asyncio.to_thread(
        workflow_brief_service.generate_daily, brief_date=brief_date
    )
    return {"version": API_VERSION, "brief": brief}


@router.post("/briefs/backfill", response_model=None)
async def backfill_briefs(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    days = body.get("days", 5)
    raw_end = body.get("end_date")
    end_date = None if raw_end in (None, "") else raw_end
    if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 30:
        raise InvalidParamException("days must be an integer in [1, 30]")
    items = await asyncio.to_thread(
        workflow_brief_service.backfill, days=days, end_date=end_date
    )
    return {"version": API_VERSION, "items": items}
