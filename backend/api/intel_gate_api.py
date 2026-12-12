"""资讯准入闸门 / 分阶段加工 API (DEV-0532)。

路由清单:
- ``GET  /api/intel-gate/status``   各状态计数 (工作台卡片 / 运维面板)
- ``GET  /api/intel-gate/items``    按状态列条目 (含结构化结果与导读)
- ``POST /api/intel-gate/run``      手动跑一批闸门 + 加工 (开发/验收用)
- ``POST /api/intel-gate/items/{id}/retry`` 重置单条状态, 让它重进队列

无条件注册 (与 intel_api 一致): 闸门是资讯链路的勤劳件, 不应被扩展 gate 关掉。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, Query

from backend.services import intel_gate_service
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/intel-gate", tags=["intel-gate"])

_VALID_GATE = ("pending", "allowed", "rejected", "error")
_VALID_ENRICH = ("pending", "processing", "ready", "partial", "failed")


@router.get("/status", response_model=None)
async def status() -> dict[str, Any]:
    """闸门与加工当前计数 (全部 hotspot, 不限时间窗)。"""
    counts = await asyncio.to_thread(intel_gate_service.pipeline_counts)
    return {"version": API_VERSION, **counts}


@router.get("/items", response_model=None)
async def list_items(
    gate_status: str | None = Query(None, max_length=20),
    enrich_status: str | None = Query(None, max_length=20),
    limit: int = Query(30, ge=1, le=100),
) -> dict[str, Any]:
    """按状态列条目; 返回结构化 payload (已解析) 与导读, 供前端直接渲染。"""
    if gate_status and gate_status not in _VALID_GATE:
        return {"version": API_VERSION, "status": "error",
                "message": f"invalid gate_status; expected {list(_VALID_GATE)}"}
    if enrich_status and enrich_status not in _VALID_ENRICH:
        return {"version": API_VERSION, "status": "error",
                "message": f"invalid enrich_status; expected {list(_VALID_ENRICH)}"}

    items = await asyncio.to_thread(
        intel_gate_service.list_items,
        gate_status=gate_status, enrich_status=enrich_status, limit=limit,
    )
    return {"version": API_VERSION, "items": items, "count": len(items)}


@router.post("/run", response_model=None)
async def run_batch(body: dict[str, Any] | None = Body(None)) -> dict[str, Any]:
    """手动跑一批: 先闸门, 再对已放行条目加工。开发/验收用 (生产由调度器跑)。

    body 可选: ``{"gate_limit": 20, "enrich_limit": 8, "window_hours": 168}``

    ``gate.skipped`` / ``enrich.skipped`` = 1 表示「有另一批次在跑, 本次让行」,
    与 ``claimed=0``(队列真空) 语义不同; 前端据此显示不同文案。
    """
    data = body or {}
    gate_limit = max(1, min(100, int(data.get("gate_limit", 20))))
    enrich_limit = max(1, min(50, int(data.get("enrich_limit", 8))))
    # window_hours=0 → 不限时间 (存量清仓); 会真实产生模型调用费用, 只由人工显式触发。
    raw_window = int(data.get("window_hours", intel_gate_service.DEFAULT_WINDOW_HOURS))
    window_hours: int | None = None if raw_window <= 0 else min(24 * 365, raw_window)
    gate_stats = await intel_gate_service.run_gate_batch(
        gate_limit, window_hours=window_hours,
    )
    enrich_stats = await intel_gate_service.run_enrich_batch(
        enrich_limit, window_hours=window_hours,
    )
    return {
        "version": API_VERSION,
        "gate": gate_stats,
        "enrich": enrich_stats,
    }


@router.post("/items/{hotspot_id}/retry", response_model=None)
async def retry_item(hotspot_id: str) -> dict[str, Any]:
    """把单条重置回 pending; 已加工成功的条目会清空旧产物后重跑 (人工纠错用)。"""
    changed = await asyncio.to_thread(intel_gate_service.reset_item, hotspot_id)
    return {
        "version": API_VERSION,
        "status": "ok" if changed else "not_found",
        "hotspot_id": hotspot_id,
    }
