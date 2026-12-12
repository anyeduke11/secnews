"""v0.11.0 FR-16 — 许可状态与激活 API (v0.11.0 B4).

- ``GET  /api/license``          三态 + 试用倒计时 + 机器指纹 (许可卡消费)
- ``POST /api/license/activate`` 离线激活码 (Ed25519 blob, 本地验签)

PRD FR-16 依据 (付费载体 read/write 面, 端点净增纪律); 状态源
backend/license/license_service (settings KV), 本层无 repo import。
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Body, Request

from backend.exceptions import InvalidParamException
from backend.license import license_service

router = APIRouter(prefix="/api/license", tags=["license"])


@router.get("")
async def read_license() -> dict:
    """当前许可状态 (纯本地计算, 无外呼)。"""
    return {"version": "v1", **await asyncio.to_thread(license_service.get_status)}


@router.post("/activate")
async def activate_license(request: Request, license: str = Body(..., embed=True)) -> dict:
    """离线激活: 验签/机器绑定/有效期任一不过 → 400 + 可解释原因。"""
    blob = (license or "").strip()
    if not blob or len(blob) > 4096:
        raise InvalidParamException("激活码为空或超长")
    try:
        status = await asyncio.to_thread(license_service.activate, blob)
    except ValueError as e:
        raise InvalidParamException(f"激活失败: {e}") from e
    return {"version": "v1", "ok": True, **status}
