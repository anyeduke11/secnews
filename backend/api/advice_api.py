"""v0.8.10 P4 场景化建议 API — 队列 / 生成 / 确认 / 驳回 / 升格 / 采纳 / 阻断回转。

路由清单:
  GET  /api/v1/advice                      列表 + (status,type) 计数
  GET  /api/v1/advice/suppressions         v0.8.12 FR-P0-03 按日查看「已挡条目」
  POST /api/v1/advice/generate             为 confirmed 情报生成三类建议
  POST /api/v1/advice/generate-batch       批量生成 (≤10 条/次, 易用性 DEV-0441)
  POST /api/v1/advice/{id}/confirm         draft → confirmed (二次 409)
  POST /api/v1/advice/{id}/dismiss         draft|confirmed → dismissed
  POST /api/v1/advice/{id}/escalate        v0.11.0 FR-5 已退役 (410), 见 _RETIRED
  POST /api/v1/advice/{id}/adopt           v0.8.12 FR-P1-01 采纳并立项 (confirm+escalate)
  POST /api/v1/advice/suppressions/{sid}/revert   v0.8.12 FR-P0-03 阻断记录「我不同意」回转

**无条件注册** (与 intel_api 一致): 生成依赖 ai_hub, 无 AI 时人工确认/升格链路仍可用。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query

from backend.exceptions import InvalidParamException
from backend.services import advice_service, intel_service
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/advice", tags=["advice"])

_RETIRED_ESCALATE_DETAIL = {
    "code": "E_RETIRED",
    "message": "escalate retired in v0.11.0 B2 FR-5 (8跳→1屏): 只立项走 "
               "POST /{id}/adopt, 全链走 POST /{id}/flow/advance (step=adopt)",
}


@router.get("", response_model=None)
async def list_advice(
    status: str | None = Query(None, max_length=20),
    advice_type: str | None = Query(None, max_length=20),
    profile_ref: str | None = Query(None, max_length=40),
    intel_ref: str | None = Query(None, max_length=40),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    result = await asyncio.to_thread(
        advice_service.list_drafts,
        status=status,
        advice_type=advice_type,
        profile_ref=profile_ref,
        intel_ref=intel_ref,
        limit=limit,
        offset=offset,
    )
    return {"version": API_VERSION, **result}


@router.post("/generate", response_model=None)
async def generate(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    intel_ref = (body.get("intel_ref") or "").strip()
    profile_ref = (body.get("profile_ref") or "").strip() or None
    if not intel_ref:
        raise InvalidParamException("intel_ref is required")
    created = await asyncio.to_thread(
        advice_service.generate_for_intel, intel_ref, profile_ref=profile_ref
    )
    return {
        "version": API_VERSION,
        "items": created or [],
        "failed": created is None,  # fail-open: AI 失败时 items 为空
    }


@router.post("/generate-batch", response_model=None)
async def generate_batch(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    """批量为 confirmed 情报生成建议 (≤10 条/次, 与 intel_extraction job 同口径)。

    单条 AI 失败不中断整批 (fail-open, 记入 failed); 幂等锚
    (intel,profile,type) 保证复跑 0 新增。
    """
    profile_ref = (body.get("profile_ref") or "").strip() or None
    limit = max(1, min(int(body.get("limit") or 10), 10))
    data = await asyncio.to_thread(intel_service.list_items, status="confirmed", limit=limit)
    created_total = 0
    failed: list[str] = []
    for item in data["items"]:
        intel_id = str(item["id"])
        res = await asyncio.to_thread(
            advice_service.generate_for_intel, intel_id, profile_ref=profile_ref
        )
        if res is None:
            failed.append(intel_id)
        else:
            created_total += len(res)
    return {
        "version": API_VERSION,
        "processed": len(data["items"]),
        "created": created_total,
        "failed": failed,
    }


@router.post("/{advice_id}/confirm", response_model=None)
async def confirm(advice_id: str) -> dict[str, Any]:
    draft = await asyncio.to_thread(advice_service.confirm, advice_id)
    return {"version": API_VERSION, "advice": draft}


@router.post("/{advice_id}/dismiss", response_model=None)
async def dismiss(advice_id: str, reason: str | None = Body(None, embed=True)) -> dict[str, Any]:
    draft = await asyncio.to_thread(advice_service.dismiss, advice_id, reason=reason)
    return {"version": API_VERSION, "advice": draft}


@router.post("/{advice_id}/escalate", response_model=None)
async def escalate(advice_id: str) -> dict[str, Any]:
    """v0.11.0 B2 FR-5 退役 (410, 端点净减): 语义并入 /{id}/flow/advance 步骤①。"""
    raise HTTPException(status_code=410, detail=dict(_RETIRED_ESCALATE_DETAIL))


@router.post("/{advice_id}/adopt", response_model=None)
async def adopt(advice_id: str) -> dict[str, Any]:
    """v0.8.12 FR-P1-01: 采纳并立项 = confirm + escalate 组合。响应体 ``{ok, phase,
    retry, error, advice}``; ``ok=False, retry=True`` = 已 confirmed 但立项失败可重试
    (AC-09: 不得出现「已采纳无 Case 无提示」中间态)。
    """
    result = await asyncio.to_thread(advice_service.adopt, advice_id)
    return {"version": API_VERSION, **result}


@router.get("/suppressions", response_model=None)
async def list_suppressions(
    date: str | None = Query(None, max_length=10),
    include_reverted: bool = Query(True),
    limit: int = Query(200, ge=1, le=500),
) -> dict[str, Any]:
    """v0.8.12 FR-P0-03: 按日查看「已挡条目」(B3 /work 已挡区数据源)。"""
    result = await asyncio.to_thread(
        advice_service.list_suppressions,
        date,
        include_reverted=include_reverted,
        limit=limit,
    )
    return {"version": API_VERSION, **result}


@router.post("/suppressions/{suppress_id}/revert", response_model=None)
async def revert_suppression(suppress_id: int) -> dict[str, Any]:
    """v0.8.12 FR-P0-03: 阻断记录「我不同意」回转 (置 reverted=1, 行不删)。"""
    result = await asyncio.to_thread(advice_service.revert_suppression, suppress_id)
    return {"version": API_VERSION, **result}