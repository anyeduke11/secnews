"""v0.8.10 P2 情报链 API — 列表 / 人工创建 / 确认 / 驳回 / 修正。

**无条件注册** (与 v1_signals_api 一致): 引擎 gate 关闭时人工路径仍可用;
自动提取仅在 ``agent_engine`` gate 开启时由 scheduler job 产生。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, Query

from backend.services import intel_service
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/intel", tags=["intel"])


@router.get("/items", response_model=None)
async def list_items(
    status: str | None = Query(None, max_length=20),
    intel_domain: str | None = Query(None, max_length=30),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """情报列表 + 按 (status, domain) 计数 (右栏汇总用)。"""
    result = await asyncio.to_thread(
        intel_service.list_items,
        status=status,
        intel_domain=intel_domain,
        limit=limit,
        offset=offset,
    )
    return {"version": API_VERSION, **result}


@router.post("/items", status_code=201, response_model=None)
async def create_item(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """人工创建情报草案 (created_by=human); 锚点已存在时 409。"""
    item = await asyncio.to_thread(
        intel_service.create_manual,
        intel_domain=body.get("intel_domain", ""),
        anchor_hotspot_id=body.get("anchor_hotspot_id", ""),
        payload=body.get("payload") or {},
        item_type=body.get("item_type"),
        confidence=body.get("confidence"),
    )
    return {"version": API_VERSION, "item": item}


@router.post("/items/{item_id}/confirm", response_model=None)
async def confirm_item(item_id: str) -> dict[str, Any]:
    """确认草案 (draft → confirmed); 非 draft 状态 409。"""
    item = await asyncio.to_thread(intel_service.confirm, item_id)
    return {"version": API_VERSION, "item": item}


@router.post("/items/{item_id}/reject", response_model=None)
async def reject_item(item_id: str, body: dict[str, Any] | None = Body(None)) -> dict[str, Any]:
    """驳回草案 (draft → rejected); 对锚点资讯记 dislike 负反馈。"""
    reason = (body or {}).get("reason")
    item = await asyncio.to_thread(intel_service.reject, item_id, reason)
    return {"version": API_VERSION, "item": item}


@router.patch("/items/{item_id}", response_model=None)
async def patch_item(item_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """修正草案 payload (仅 draft); 非 draft 状态 409。"""
    item = await asyncio.to_thread(
        intel_service.update_payload, item_id, body.get("payload") or {}
    )
    return {"version": API_VERSION, "item": item}