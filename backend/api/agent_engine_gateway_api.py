"""出站网关 API — OpenAI 兼容 ``/v1/chat/completions`` 包装 ai_hub (D1=a 裁决)。

路由清单
--------
- ``POST /api/agent-engine/v1/chat/completions``  模型能力回调 (gate ``agent_engine`` 默认关)

引擎 (pi) 在受管回合内经该端点回调 hotspot 的模型能力, 不直连 provider —
模型路由仍由 ``backend.services.ai_hub`` 单出口承载 (B2.1 收拢 pi 裁决)。

失败语义 (fail-closed, 不伪造 choices):
- ai_hub 失败态 (``_format_status`` JSON: status_code/error) → 504 (timeout) / 503 (其余)
- 空文本 → 503
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.version import APP_VERSION

router = APIRouter(prefix="/api/agent-engine/v1", tags=["agent-engine-gateway"])


class ChatCompletionRequest(BaseModel):
    model: str | None = Field(None, description="仅回显; 实际模型由 ai_hub 路由")
    messages: list[dict[str, Any]] = Field(..., min_length=1)
    max_tokens: int | None = Field(None, gt=0, le=8192)
    temperature: float | None = Field(None, ge=0, le=2)


def _failure(text: str) -> HTTPException | None:
    """识别 ai_hub 失败态; 普通回答 (含 JSON 文本) 一律视为成功返回 None。"""
    if not text or not text.strip():
        return HTTPException(status_code=503, detail={"message": "ai_hub 返回空文本 (fail-closed)"})
    stripped = text.strip()
    if not (stripped.startswith("{") and stripped.endswith("}")):
        return None
    try:
        data = json.loads(stripped)
    except ValueError:
        return None
    if not (isinstance(data, dict) and "status_code" in data and "error" in data):
        return None
    timed_out = data.get("status_code") == "timeout"
    return HTTPException(
        status_code=504 if timed_out else 503,
        detail={
            "message": str(data.get("error") or data.get("status_code")),
            "status_code": str(data.get("status_code")),
        },
    )


@router.post("/chat/completions")
async def chat_completions(req: ChatCompletionRequest) -> dict[str, Any]:
    from backend.services.ai_hub import llm_service

    text = await llm_service.chat(
        req.messages,
        task="chat",
        max_tokens=req.max_tokens,
        temperature=req.temperature,
    )
    failure = _failure(text)
    if failure is not None:
        raise failure
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": req.model or f"hotspot-{APP_VERSION}",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
    }


__all__ = ["router"]
