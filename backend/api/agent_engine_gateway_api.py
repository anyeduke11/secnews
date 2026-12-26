"""出站网关 API — OpenAI 兼容 ``/v1/chat/completions`` 包装 ai_hub (D1=a 裁决)。

路由清单
--------
- ``POST /api/agent-engine/v1/chat/completions``  模型能力回调 (gate ``agent_engine`` 默认关)

引擎 (pi) 在受管回合内经该端点回调 hotspot 的模型能力, 不直连 provider —
模型路由仍由 ``backend.services.ai_hub`` 单出口承载 (B2.1 收拢 pi 裁决)。

失败语义 (fail-closed, 不伪造 choices):
- ai_hub 失败态 (``_format_status`` JSON: status_code/error) → 504 (timeout) / 503 (其余)
- 空文本 → 503

流式 (GW-1 + v0.8.10 P1 C5): pi-ai 的 ``openai-completions`` 强制 ``stream: true``,
本端点按 ``chat.completion.chunk`` 逐 token 转发 ai_hub ``chat_stream`` 的增量
(实现在 ``backend/agent_engine/streaming.py``); 开流前失败仍 fail-closed 504/503。
``usage`` 不伪造 —— 网关无 tokenizer, pi 侧缺省按 0 计。

出站边界 (GW-2/3/4, 实现在 ``backend/agent_engine/outbound.py``):
- GW-2 脱敏令牌化: 消息中的邮箱/私网 IP/内部域名/Bearer 令牌 → 占位符后出站, 回显还原
  (凭据类不还原); 规则在 ``backend/config/redaction_rules.toml`` 可配。
- GW-3 TLP 硬路由: 请求体 ``tlp`` ∈ RED/AMBER/GREEN/CLEAR/WHITE; ``RED`` → 403 拒绝出站
  (不调 ai_hub), 未标注按 AMBER; 未知标签 → 422 (不静默降级)。
- GW-4 审计脱敏: 仅落 prompt 哈希/脱敏类别/路由原因/用量/耗时, 不落原文。
"""
from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from backend.agent_engine import outbound, streaming, tlp_profile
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
    # C6 工具调用: 仅流式支持 (pi-ai openai-completions 强制 stream=true)
    tools: list[dict[str, Any]] | None = Field(
        None, description="OpenAI tools 声明, 原样透传 ai_hub (需 stream=true)"
    )
    tool_choice: Any | None = Field(None, description="OpenAI tool_choice, 原样透传")

    @model_validator(mode="after")
    def _tools_need_stream(self) -> ChatCompletionRequest:
        if self.tools and not self.stream:
            raise ValueError("tools 仅支持 stream=true (pi-ai openai-completions 契约)")
        return self
    # GW-3: 内容 TLP 标签; 缺省按 AMBER, RED 拒绝出站 (fail-closed)
    tlp: str | None = Field(None, description="TLP 标签: RED/AMBER/GREEN/CLEAR/WHITE")


@router.post("/chat/completions", response_model=None)
async def chat_completions(req: ChatCompletionRequest) -> dict[str, Any] | StreamingResponse:
    from backend.services.ai_hub import llm_service

    max_tokens = req.max_tokens or req.max_completion_tokens
    audit = {
        "model": req.model,
        "stream": req.stream,
        "max_tokens": max_tokens,
        "tools": len(req.tools) if req.tools else 0,
    }
    try:
        prepared = outbound.prepare(req.messages, req.tlp, tlp_preference=tlp_profile.profile_tlp_preference())
    except outbound.OutboundBlocked as exc:
        # FR-10: 拒发请求同样落审计 (ok=False, tlp=RED + 定级来源),
        # 使「审计 tlp 字段覆盖率 100%」含被拒路径 —— 越界尝试必须可查。
        outbound.append_audit({
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "event": "agent_engine.gateway.chat",
            "prompt_sha256": exc.prompt_sha256,
            "redaction_kinds": [], "redactions": 0,
            "tlp": "RED", "tlp_source": exc.source,
            "route": "ai_hub.chat", "task": "chat",
            "model_requested": req.model, "stream": req.stream,
            "max_tokens": max_tokens, "tools": audit["tools"],
            "tokens": {"in": None, "out": None},
            "ok": False, "error": "blocked", "duration_ms": 0.0,
        })
        raise HTTPException(status_code=403, detail={"message": str(exc), "tlp": "RED"}) from None
    except ValueError as exc:  # GW-3 未知标签 / GW-2 规则损坏 → fail-closed
        raise HTTPException(status_code=422, detail={"message": str(exc)}) from None

    cid = f"chatcmpl-{uuid.uuid4().hex}"
    created = int(time.time())
    model = req.model or f"hotspot-{APP_VERSION}"
    if req.stream:
        # C5 真逐 token / C6 tool_calls 增量; 开流前失败 504/503
        return await streaming.stream_response(
            llm_service, prepared, cid=cid, created=created, model=model,
            max_tokens=max_tokens, temperature=req.temperature, audit=audit,
            tools=req.tools, tool_choice=req.tool_choice,
        )
    try:
        text = await llm_service.chat(
            prepared.messages,
            task="chat",
            max_tokens=max_tokens,
            temperature=req.temperature,
        )
    except Exception as exc:  # 上游抛异常也留痕 (只记异常类型, 不记原文)
        outbound.record_call(prepared, ok=False, error=type(exc).__name__, **audit)
        raise
    failure = outbound.classify_failure(text)
    if failure is not None:
        status, message, code = failure
        outbound.record_call(prepared, ok=False, error=code, **audit)
        raise HTTPException(
            status_code=status, detail={"message": message, "status_code": code}
        )
    text = outbound.rehydrate(text, prepared.mapping)
    outbound.record_call(prepared, ok=True, **audit)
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
