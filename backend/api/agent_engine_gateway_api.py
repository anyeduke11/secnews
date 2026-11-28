"""出站网关 API — OpenAI 兼容 ``/v1/chat/completions`` 包装 ai_hub (D1=a 裁决)。

路由清单
--------
- ``POST /api/agent-engine/v1/chat/completions``  模型能力回调 (gate ``agent_engine`` 默认关)

引擎 (pi) 在受管回合内经该端点回调 hotspot 的模型能力, 不直连 provider —
模型路由仍由 ``backend.services.ai_hub`` 单出口承载 (B2.1 收拢 pi 裁决)。

失败语义 (fail-closed, 不伪造 choices):
- ai_hub 失败态 (``_format_status`` JSON: status_code/error) → 504 (timeout) / 503 (其余)
- 空文本 → 503

流式 (GW-1): pi-ai 的 ``openai-completions`` 强制 ``stream: true`` 且默认带
``stream_options.include_usage``, 因此本端点必须提供 SSE, 否则引擎接线必然失败。
上游 ai_hub 目前只有非流式 ``chat()``, 故本端点的 SSE 是**协议兼容层**: 先取全文,
再按 ``chat.completion.chunk`` 分帧回放 (真正逐 token 流式留到 ai_hub 出流式接口)。
``usage`` 不伪造 —— 网关无 tokenizer, pi 侧缺省按 0 计。
"""
from __future__ import annotations

import json
import time
import uuid
from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.version import APP_VERSION

router = APIRouter(prefix="/api/agent-engine/v1", tags=["agent-engine-gateway"])


class ChatCompletionRequest(BaseModel):
    model: str | None = Field(None, description="仅回显; 实际模型由 ai_hub 路由")
    messages: list[dict[str, Any]] = Field(..., min_length=1)
    max_tokens: int | None = Field(None, gt=0, le=8192)
    # pi (openai-completions) 发的是 max_completion_tokens; 与 max_tokens 等价, 二者取其一
    max_completion_tokens: int | None = Field(None, gt=0, le=8192)
    temperature: float | None = Field(None, ge=0, le=2)
    stream: bool = Field(False, description="true → SSE (chat.completion.chunk + [DONE])")
    stream_options: dict[str, Any] | None = Field(
        None, description="OpenAI 兼容字段; 仅记录 include_usage, 不回伪造 usage"
    )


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


def _chunk(cid: str, created: int, model: str, delta: dict[str, Any],
           finish_reason: str | None = None) -> str:
    payload = {
        "id": cid,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _sse_body(cid: str, created: int, model: str, text: str) -> Iterator[str]:
    """三段帧 + [DONE]: 首帧 role, 次帧 content, 末帧 finish_reason (pi 缺它会报错)。"""
    yield _chunk(cid, created, model, {"role": "assistant", "content": ""})
    yield _chunk(cid, created, model, {"content": text})
    yield _chunk(cid, created, model, {}, finish_reason="stop")
    yield "data: [DONE]\n\n"


@router.post("/chat/completions", response_model=None)
async def chat_completions(req: ChatCompletionRequest) -> dict[str, Any] | StreamingResponse:
    from backend.services.ai_hub import llm_service

    text = await llm_service.chat(
        req.messages,
        task="chat",
        max_tokens=req.max_tokens or req.max_completion_tokens,
        temperature=req.temperature,
    )
    failure = _failure(text)
    if failure is not None:
        raise failure
    cid = f"chatcmpl-{uuid.uuid4().hex}"
    created = int(time.time())
    model = req.model or f"hotspot-{APP_VERSION}"
    if req.stream:
        return StreamingResponse(
            _sse_body(cid, created, model, text),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return {
        "id": cid,
        "object": "chat.completion",
        "created": created,
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
    }


__all__ = ["router"]
