"""v0.8.10 P4 场景化建议 API — 队列 / 生成 / 确认 / 驳回 / 升格。

路由清单:
  GET  /api/v1/advice                      列表 + (status,type) 计数
  POST /api/v1/advice/generate             为 confirmed 情报生成三类建议
  POST /api/v1/advice/{id}/confirm         draft → confirmed (二次 409)
  POST /api/v1/advice/{id}/dismiss         draft|confirmed → dismissed
  POST /api/v1/advice/{id}/escalate        confirmed → Case, 回填 case_id

**无条件注册** (与 intel_api 一致): 生成依赖 ai_hub (同步直调, Q1=A),
不依赖 agent_engine gate; 无 AI 时人工确认/升格链路仍可用。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, Query

from backend.exceptions import InvalidParamException
from backend.services import advice_service
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/advice", tags=["advice"])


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


@router.post("/{advice_id}/confirm", response_model=None)
async def confirm(advice_id: str) -> dict[str, Any]:
    draft = await asyncio.to_thread(advice_service.confirm, advice_id)
    return {"version": API_VERSION, "advice": draft}


@router.post("/{advice_id}/dismiss", response_model=None)
async def dismiss(advice_id: str) -> dict[str, Any]:
    draft = await asyncio.to_thread(advice_service.dismiss, advice_id)
    return {"version": API_VERSION, "advice": draft}


@router.post("/{advice_id}/escalate", response_model=None)
async def escalate(advice_id: str) -> dict[str, Any]:
    draft = await asyncio.to_thread(advice_service.escalate, advice_id)
    return {"version": API_VERSION, "advice": draft}