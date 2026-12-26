"""LLM 网关纯 helper: 密钥来源、取消信号、状态封装、流式解析与 usage 提取。"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger("hotspot.ai_hub")

# 能真流式且兼容 OpenAI 工具协议的 provider 类型 (v0.8.10 P1 C5/C6 能力过滤)
_STREAM_TOOL_TYPES = ("openai", "openai_compatible", "ollama")


def _ai_key_source(provider_name: str) -> str:
    """v0.7.x Batch ⑥: gateway → AIService()._key_source(provider) 单点。

    委托而非内联, 让 AIService 持有密钥解析的真相; gateway 只负责
    provider 调度与 cache/usage 包装。异常时返 "none" 不阻塞 record_llm_call。
    """
    try:
        from backend.services.ai_hub.service import AIService
        return AIService()._key_source(provider_name)
    except Exception as e:
        log.debug("gateway._ai_key_source(%s): %s", provider_name, e)
        return "none"


def _is_cancelled(event: Any) -> bool:
    """v1.0 T10: 检查取消信号 (兼容 asyncio.Event 与简易 .is_set() 对象)。

    F09 修复契约: 取消信号 → status_code=cancelled (不算 timeout)。
    异常时按未取消处理 (fail-open, 调用方仍能在下游拦截)。
    """
    try:
        if event is None:
            return False
        if hasattr(event, "is_set") and callable(event.is_set):
            return bool(event.is_set())
        if hasattr(event, "cancelled") and callable(event.cancelled):
            return bool(event.cancelled())
        return bool(getattr(event, "_cancelled", False))
    except Exception:
        return False


def _format_status(status_code: str, *, error: str | None = None) -> str:
    """v1.0 T10: 失败语义统一返回 — JSON 字符串含 status_code + error。

    F05 修复契约: 调用方按 status_code 判定, 不依赖文本 "failed" 关键字。
    返回字符串 (而非 dict) 是为兼容 ``generate_text → str`` 既有签名。
    """
    return json.dumps(
        {"status_code": status_code, "error": error or ""},
        ensure_ascii=False,
    )


def _parse_stream_delta(provider_type: str, line: str) -> dict[str, Any] | None:
    """解析一行流式响应 → ``{"content": str|None, "tool_calls": list|None}``。

    非内容行 / 结束标记 / 坏 JSON → ``None``。openai 兼容 = SSE
    (``choices[0].delta.content`` / ``delta.tool_calls`` 增量); ollama = NDJSON
    (``message.content`` / ``message.tool_calls`` 整对象)。
    tool_calls 原样透传, 不做形状改写 —— provider 增量语义由帧层保持。
    """
    if provider_type == "ollama":
        if not line.strip():
            return None
        try:
            data = json.loads(line)
        except ValueError:
            return None
        msg = data.get("message") or {}
        content = msg.get("content") or None
        calls = msg.get("tool_calls") or None
        if not content and not calls:
            return None
        return {"content": content, "tool_calls": calls}
    if not line.startswith("data:"):
        return None
    body = line[5:].strip()
    if not body or body == "[DONE]":
        return None
    try:
        data = json.loads(body)
    except ValueError:
        return None
    choices = data.get("choices") or []
    if not choices:
        return None
    delta = choices[0].get("delta") or {}
    content = delta.get("content") or None
    calls = delta.get("tool_calls") or None
    if not content and not calls:
        return None
    return {"content": content, "tool_calls": calls}


def _parse_stream_line(provider_type: str, line: str) -> str:
    """纯文本增量视图 (兼容旧契约): 只看 content, 忽略 tool_calls。"""
    return (_parse_stream_delta(provider_type, line) or {}).get("content") or ""


def _extract_usage(data: dict) -> dict[str, int]:
    """从 provider 响应体提取真实 token 用量 (v0.9.0 B-2)。

    审计 P1-3: llm_usage_log 100% tokens_estimated=1 —— 引擎已有 usage 字段
    但账本只按 len//4 估算。三种协议位置:
      - OpenAI 兼容: ``usage.prompt_tokens / completion_tokens``
      - Anthropic:   ``usage.input_tokens / output_tokens``
      - Ollama:      顶层 ``prompt_eval_count / eval_count``
    缺失项不填 (record_llm_call 仍可回退估算), 值必须是非负 int。
    """
    u = data.get("usage") or {}
    prompt = u.get("prompt_tokens", u.get("input_tokens", data.get("prompt_eval_count")))
    completion = u.get(
        "completion_tokens", u.get("output_tokens", data.get("eval_count")
    ))
    out: dict[str, int] = {}
    if isinstance(prompt, int) and prompt >= 0:
        out["prompt_tokens"] = prompt
    if isinstance(completion, int) and completion >= 0:
        out["completion_tokens"] = completion
    return out


def _capture_stream_usage(
    provider_type: str, line: str, usage_out: dict[str, int]
) -> None:
    """从流式帧抓 usage 写入 ``usage_out`` (v0.9.0 B-2)。

    Ollama 末帧 NDJSON 天然带 ``prompt_eval_count / eval_count``; OpenAI 兼容
    只有在请求声明 ``stream_options.include_usage`` 时末帧才带 ``usage`` —
    缺席则保持无值 (账本回退估算, 不伪造真值)。解析失败静默忽略 (热路径不抛)。
    """
    try:
        if provider_type == "ollama":
            if not line.strip():
                return
            data = json.loads(line)
        else:
            if not line.startswith("data:"):
                return
            body = line[5:].strip()
            if not body or body == "[DONE]":
                return
            data = json.loads(body)
        if isinstance(data, dict):
            usage_out.update(_extract_usage(data))
    except (TypeError, ValueError):
        return
