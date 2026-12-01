"""v0.8.10 P3 知识沉淀链 API — 候选 / 生成 draft / 待发布队列。

**无条件注册** (与 intel_api 一致): 情报确认走人工路径时仍需可沉淀;
自动生成仅由人工点击触发, 不依赖 ``agent_engine`` gate。

路由:
  GET  /api/v1/knowledge/intake/candidates  已确认且尚未沉淀的情报候选
  POST /api/v1/knowledge/intake/generate    指定情报生成知识 draft (fail-open)
  POST /api/v1/knowledge/intake/generate-batch  批量沉淀候选 (≤10 条/次, 易用性 DEV-0441)
  GET  /api/v1/knowledge/intake/queue       待发布队列 (draft + source_intel_id)
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query

from backend.services import knowledge_intake_service
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/knowledge/intake", tags=["v1-knowledge"])


@router.get("/candidates", response_model=None)
async def list_candidates(limit: int = Query(20, ge=1, le=100)) -> dict[str, Any]:
    """已确认情报中尚未沉淀为知识的候选 (含建议 kind)。"""
    items = await asyncio.to_thread(
        knowledge_intake_service.list_intake_candidates, limit=limit
    )
    return {"version": API_VERSION, "items": items}


@router.post("/generate", response_model=None)
async def generate(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    """把一条已确认情报沉淀为知识 draft; AI/校验失败时 502 (fail-open 不产半截)."""
    intel_id = (body or {}).get("intel_id")
    if not intel_id:
        raise HTTPException(
            status_code=400, detail={"code": "E_VALIDATION", "message": "intel_id required"}
        )
    result = await asyncio.to_thread(
        knowledge_intake_service.generate_from_intel,
        intel_id,
        kind=body.get("kind"),
    )
    if result is None:
        raise HTTPException(
            status_code=502,
            detail={"code": "E_AI_GENERATION", "message": "知识生成失败，请重试"},
        )
    return {
        "version": API_VERSION,
        "knowledge": result["knowledge"],
        "idempotent": result["idempotent"],
    }


@router.post("/generate-batch", response_model=None)
async def generate_batch(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
    """批量沉淀候选为知识 draft (≤10 条/次)。

    单条 AI 失败不中断整批 (fail-open, 记入 failed); source_intel_id 幂等锚
    保证复跑命中 idempotent 不产重复。
    """
    limit = max(1, min(int(body.get("limit") or 10), 10))
    candidates = await asyncio.to_thread(
        knowledge_intake_service.list_intake_candidates, limit=limit
    )
    created = 0
    idempotent = 0
    failed: list[str] = []
    for c in candidates:
        intel_id = str(c["id"])
        try:
            result = await asyncio.to_thread(
                knowledge_intake_service.generate_from_intel,
                intel_id,
                kind=c.get("suggested_kind"),
            )
        except Exception:
            result = None
        if result is None:
            failed.append(intel_id)
        elif result["idempotent"]:
            idempotent += 1
        else:
            created += 1
    return {
        "version": API_VERSION,
        "processed": len(candidates),
        "created": created,
        "idempotent": idempotent,
        "failed": failed,
    }


@router.get("/queue", response_model=None)
async def list_queue(limit: int = Query(50, ge=1, le=200)) -> dict[str, Any]:
    """待发布队列 — 由情报沉淀、仍为 draft 的知识。"""
    items = await asyncio.to_thread(
        knowledge_intake_service.list_intake_queue, limit=limit
    )
    return {"version": API_VERSION, "items": items}