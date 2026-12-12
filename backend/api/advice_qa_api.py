"""advice_qa_api — v0.11.0 FR-12 advice 角色质检端点 (自 advice_api 拆出, 行数守卫)。

路由清单:
  POST /api/v1/advice/{id}/qa   advice 角色 × advisor-qa skill 命名会话质检

与 advice_api 同 prefix (惰性展开惯例), URL 归 advice 域; 无条件注册 —
端点本身不依赖 AI 可用性 (引擎不可达时 200 + fail-soft 结果, 见 service 契约)。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter

from backend.services import advice_qa_service
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/advice", tags=["advice"])


@router.post("/{advice_id}/qa", response_model=None)
async def qa(advice_id: str) -> dict[str, Any]:
    """FR-12: advice 角色质检 (role=advice × skill=advisor-qa 命名会话)。

    引擎回合最长 ~60s (30×2s 轮询); 全路径 fail-soft —— 引擎不可达/报错/超时/
    无 JSON 返回 200 + ``result.ok=False + error``, 不写脏留痕; 成功时结果合入
    草稿 ``body_json["qa"]`` (审计: session-keys 索引 ``advice:{id}`` 行)。
    """
    result = await asyncio.to_thread(advice_qa_service.qa_draft, advice_id)
    return {"version": API_VERSION, "result": result}


__all__ = ["router"]
