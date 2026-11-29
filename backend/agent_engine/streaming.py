"""OpenAI 兼容 SSE 真逐 token 流式 (v0.8.10 P1 C5)。

帧序: role → content 增量 (跨 chunk 还原脱敏占位符) → tool_calls 增量 (原样
透传, arguments 尽量还原) → finish_reason=stop/tool_calls → ``[DONE]``。
失败语义 (fail-closed / fail loud):
- 开流前失败 → ``HTTPException`` 504 (超时) / 503, 不伪造 choices;
- 开流后失败 → 异常上抛由 Starlette 截断连接, 不伪造 finish 帧。
"""
from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from . import outbound

# 与 outbound 占位符同源: __PII_<NAME>_<n>__
HOLD_PREFIX = "__PII_"
HOLD_MARK = "__"


def chunk_frame(
    cid: str,
    created: int,
    model: str,
    delta: dict[str, Any],
    finish_reason: str | None = None,
) -> str:
    payload = {
        "id": cid,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def hold_len(buf: str) -> int:
    """末尾未闭合占位符长度 (含前缀残片) — 需留到下一 chunk 再还原。"""
    idx = buf.rfind(HOLD_PREFIX)
    if idx >= 0:
        tail = buf[idx + len(HOLD_PREFIX):]
        if HOLD_MARK not in tail:
            return len(buf) - idx
        buf = buf[idx + len(HOLD_PREFIX) + tail.index(HOLD_MARK) + len(HOLD_MARK):]
    for k in range(len(HOLD_PREFIX) - 1, 0, -1):
        if buf.endswith(HOLD_PREFIX[:k]):
            return k
    return 0


def rehydrate_tool_call(call: Any, mapping: dict[str, str]) -> Any:
    """tool_call 增量内的 arguments 还原 (整段还原, 不做跨增量 hold)。

    模型若把入站占位符原样写进工具参数, 这里还原回原文交给本地工具执行。
    跨增量被切断的占位符不还原 —— 只会退化成占位符字符串, 不外泄原文。
    """
    fn = call.get("function") if isinstance(call, dict) else None
    if not isinstance(fn, dict) or not isinstance(fn.get("arguments"), str):
        return call
    args = outbound.rehydrate(fn["arguments"], mapping)
    if args == fn["arguments"]:
        return call
    return {**call, "function": {**fn, "arguments": args}}


async def rehydrated_events(
    events: AsyncIterator[dict[str, Any]], mapping: dict[str, str]
) -> AsyncIterator[dict[str, Any]]:
    """内容事件跨增量缓冲: 不吐出半个占位符, 完整后再按映射还原。

    tool_call 事件先 flush 缓冲的内容, 再还原 arguments 后透传。
    """
    buf = ""
    async for ev in events:
        if ev["type"] == "tool_call":
            if buf:
                yield {"type": "content", "text": outbound.rehydrate(buf, mapping)}
                buf = ""
            yield {
                "type": "tool_call",
                "tool_call": rehydrate_tool_call(ev["tool_call"], mapping),
            }
            continue
        text = ev.get("text") or ""
        if not text:
            continue
        buf += text
        hold = hold_len(buf)
        emit = buf[: len(buf) - hold] if hold else buf
        buf = buf[len(buf) - hold:] if hold else ""
        if emit:
            yield {"type": "content", "text": outbound.rehydrate(emit, mapping)}
    if buf:
        yield {"type": "content", "text": outbound.rehydrate(buf, mapping)}


async def stream_response(
    llm_service: Any,
    prepared: outbound.PreparedOutbound,
    *,
    cid: str,
    created: int,
    model: str,
    max_tokens: int | None,
    temperature: float | None,
    audit: dict[str, Any],
    tools: list[dict[str, Any]] | None = None,
    tool_choice: Any | None = None,
) -> StreamingResponse:
    """开流前 fail-closed 校验 + 逐帧转发 (C5 内容增量 + C6 tool_calls 增量)。"""
    events = llm_service.chat_stream_events(
        prepared.messages, task="chat", max_tokens=max_tokens, temperature=temperature,
        tools=tools, tool_choice=tool_choice,
    )
    try:
        # 先取首个事件: 此时失败还能改状态码 (开流后只能截断连接)
        first = await anext(events)
    except StopAsyncIteration:
        outbound.record_call(prepared, ok=False, error="empty_stream", **audit)
        raise HTTPException(
            503, detail={"message": "ai_hub 空流 (fail-closed)", "status_code": "empty"}
        ) from None
    except Exception as exc:
        outbound.record_call(prepared, ok=False, error=type(exc).__name__, **audit)
        status = 504 if isinstance(exc, httpx.TimeoutException) else 503
        raise HTTPException(
            status,
            detail={"message": str(exc) or type(exc).__name__, "status_code": type(exc).__name__},
        ) from None

    async def _events() -> AsyncIterator[dict[str, Any]]:
        yield first
        async for ev in events:
            yield ev

    async def _frames() -> AsyncIterator[str]:
        try:
            yield chunk_frame(cid, created, model, {"role": "assistant", "content": ""})
            saw_tools = False
            async for ev in rehydrated_events(_events(), prepared.mapping):
                if ev["type"] == "tool_call":
                    saw_tools = True
                    yield chunk_frame(cid, created, model, {"tool_calls": [ev["tool_call"]]})
                else:
                    yield chunk_frame(cid, created, model, {"content": ev["text"]})
            # tool_calls 回合 finish_reason 必须是 tool_calls, 否则 pi 侧不发起工具执行
            finish = "tool_calls" if saw_tools else "stop"
            yield chunk_frame(cid, created, model, {}, finish_reason=finish)
            yield "data: [DONE]\n\n"
            outbound.record_call(prepared, ok=True, **audit)
        except Exception as exc:  # 已开流: 留痕后上抛, 由 Starlette 截断
            outbound.record_call(prepared, ok=False, error=type(exc).__name__, **audit)
            raise

    return StreamingResponse(
        _frames(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


__all__ = [
    "chunk_frame",
    "hold_len",
    "rehydrate_tool_call",
    "rehydrated_events",
    "stream_response",
]