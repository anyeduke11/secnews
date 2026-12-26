"""LLM 网关流式层: 事件流、HTTP 增量解析与非流式单 chunk 回退。"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from backend.config.llm_schema import ProviderConfig

from .egress import check_credential_egress
from .gateway_support import (
    _STREAM_TOOL_TYPES,
    _ai_key_source,
    _capture_stream_usage,
    _is_cancelled,
    _parse_stream_delta,
)
from .proxy_bridge import proxy_for as _proxy_for
from .rate_limit import _maybe_record_429, get_rate_limit_tracker
from .runtime_support import _llm_semaphore, _provider_key
from .usage import record_llm_call, record_llm_error

log = logging.getLogger("hotspot.ai_hub")


class StreamMixin:
    """LLMService 的流式 chat 实现。"""

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        *,
        task: str = "chat",
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
        cancel_event: Any | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any | None = None,
    ) -> AsyncIterator[str]:
        """逐 token 流式 chat 的纯文本视图 — 只 yield 内容增量。

        需要工具调用帧 (``tool_calls``) 时用 :meth:`chat_stream_events`;
        本方法丢弃 tool_call 事件 (不静默错误: 调用方需自行选择正确方法)。
        """
        async for ev in self.chat_stream_events(
            messages, task=task, model=model, max_tokens=max_tokens,
            temperature=temperature, cancel_event=cancel_event,
            tools=tools, tool_choice=tool_choice,
        ):
            if ev["type"] == "content":
                yield ev["text"]

    async def chat_stream_events(
        self,
        messages: list[dict[str, Any]],
        *,
        task: str = "chat",
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
        cancel_event: Any | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """逐增量流式 chat (v0.8.10 P1 C5/C6) — 事件流, 不 yield 帧。

        事件形状 (两种):
          - ``{"type": "content", "text": str}`` — 文本增量;
          - ``{"type": "tool_call", "tool_call": {...}}`` — provider 原始
            tool_calls 增量, 原样透传 (OpenAI 兼容: index/id/type/function;
            ollama: 整对象, 无 id)。

        与 :meth:`chat` 的契约差异 (调用方必须按此判定):
          - **不读不写整轮 cache** — 流式无整轮产物, 缓存会吞掉增量;
          - **provider 能力过滤**: ``tools`` 非空时只尝试能真流式且兼容
            OpenAI 工具协议的 provider (openai / openai_compatible / ollama);
            无可用项 → 显式 ``RuntimeError`` (不静默丢弃工具声明);
          - ``tools`` 为空时: 真流式 provider 优先 (逐 token), 其后才回退
            anthropic / pi「非流式整段 → 单 chunk」(语义同 :meth:`chat`);
          - openai / openai_compatible → 真 SSE 流 (``stream: true``, 解析
            ``data:`` 行的 ``choices[0].delta``); ollama → NDJSON 流;
          - 失败语义: 首个事件前失败 → 内部按尝试顺序换下一家, 全失败后抛
            原始异常 (调用方可在开流前 fail-closed 映射 504/503);
            已 yield 过事件后失败 → 直接上抛 (流已开, 无法换 provider 或
            改状态码, 调用方按传输层截断 fail loud)。
        健康窗口 / 用量记账与 :meth:`chat` 同口径, 每次尝试记一条。
        """
        if cancel_event is not None and _is_cancelled(cancel_event):
            raise RuntimeError("cancelled before call")
        if not self.enabled:
            raise RuntimeError("ai_hub disabled")
        try:
            messages_key = json.dumps(messages, ensure_ascii=False, sort_keys=True)
        except (TypeError, ValueError):
            messages_key = repr(messages)
        if tools:
            # cache 无整轮产物, 但记账需要区分工具回合 — 只记形状, 不记内容
            messages_key = f"{messages_key}|tools={len(tools)}"

        order = self._try_order(task)
        if tools:
            # 工具回合只走能真流式 + 兼容 OpenAI 工具协议的 provider;
            # anthropic / pi 回退路径无法透传 tools, 静默降级会产出
            # "看似成功但没有 tool_calls" 的假成功 —— 这里 fail loud。
            order = [p for p in order if self._supports_stream_tools(p)]
            if not order:
                raise RuntimeError(
                    "chat_stream_events(tools=...): 无可用流式工具 provider "
                    "(需要 openai / openai_compatible / ollama 类型)"
                )
        else:
            # 无工具时优先真流式 (逐 token), 再把非流式回退置于尾部
            native = [p for p in order if self._supports_stream_tools(p)]
            order = native + [p for p in order if p not in native]

        last_exc: Exception | None = None
        for provider_name in order:
            if not self._provider_allowed(provider_name):
                log.warning("provider %s skipped (breaker / 429 cooldown / 7d / 5m), trying next", provider_name)
                continue
            if cancel_event is not None and _is_cancelled(cancel_event):
                raise RuntimeError("cancelled mid-fallback")
            cfg = self._config.providers[provider_name]
            resolved_model = model or self._resolve_model(provider_name, task)
            t0 = time.monotonic()
            parts: list[str] = []
            started = False
            usage: dict = {}
            try:
                async for delta in self._iter_provider_chat_stream(
                    cfg, resolved_model, messages,
                    max_tokens=max_tokens, temperature=temperature,
                    provider_name=provider_name, tools=tools, tool_choice=tool_choice,
                    usage_out=usage,
                ):
                    started = True
                    if delta.get("content"):
                        parts.append(delta["content"])
                        yield {"type": "content", "text": delta["content"]}
                    for call in delta.get("tool_calls") or []:
                        yield {"type": "tool_call", "tool_call": call}
            except Exception as e:
                last_exc = e
                log.warning("Provider %s chat_stream failed: %s", provider_name, e)
                record_llm_error("chat_stream", provider_name, str(e))
                record_llm_call(
                    provider=provider_name, model=resolved_model, task=task or "chat",
                    prompt=messages_key, ok=False, error=str(e),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="chat",
                    config_source=self._config_source_for(task, provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                if started:
                    raise
                continue
            record_llm_call(
                provider=provider_name, model=resolved_model, task=task or "chat",
                prompt=messages_key, response="".join(parts), ok=True,
                prompt_tokens=usage.get("prompt_tokens"),
                completion_tokens=usage.get("completion_tokens"),
                latency_ms=(time.monotonic() - t0) * 1000,
                scene="chat",
                config_source=self._config_source_for(task, provider_name),
                key_source=_ai_key_source(provider_name),
            )
            return
        raise last_exc or RuntimeError("all providers failed")

    def _supports_stream_tools(self, provider_name: str) -> bool:
        """该 provider 是否支持真流式 + OpenAI 工具协议 (P1 C5/C6)。

        anthropic / pi 只能走「非流式整段 → 单 chunk」回退, 且工具协议不同 —
        带 tools 的回合不得路由到它们 (否则会静默丢弃 tool_calls)。
        """
        cfg = self._config.providers.get(provider_name) if self._config else None
        return cfg is not None and cfg.type in _STREAM_TOOL_TYPES

    async def _iter_provider_chat_stream(
        self,
        cfg: ProviderConfig,
        model: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        provider_name: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any | None = None,
        usage_out: dict | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """provider 级流式迭代: 能真流式的走 HTTP 增量, 其余回退单 chunk。

        回退路径 (anthropic / pi) 不支持 OpenAI 工具协议 —— 带 ``tools`` 调用
        会显式 ``RuntimeError`` (fail loud), 不静默丢弃工具声明。
        ``usage_out`` v0.9.0 B-2: 真流式帧里抓到的 usage 与回退整段调用的
        usage 都写入同一 dict, 由 ``chat_stream_events`` 记账。
        """
        if cfg.type in _STREAM_TOOL_TYPES:
            async for delta in self._iter_http_chat_stream(
                cfg, model, messages,
                max_tokens=max_tokens, temperature=temperature,
                provider_name=provider_name, tools=tools, tool_choice=tool_choice,
                usage_out=usage_out,
            ):
                yield delta
            return
        if tools:
            raise RuntimeError(
                f"provider type={cfg.type!r} 不支持流式工具调用 (需要 "
                "openai / openai_compatible / ollama); 拒绝静默丢弃 tools"
            )
        text = await self._call_provider_chat(
            cfg, model, messages,
            max_tokens=max_tokens, temperature=temperature,
            provider_name=provider_name, usage_out=usage_out,
        )
        if text:
            yield {"content": text, "tool_calls": None}

    async def _iter_http_chat_stream(
        self,
        cfg: ProviderConfig,
        model: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        provider_name: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any | None = None,
        usage_out: dict | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """OpenAI 兼容 SSE / Ollama NDJSON 增量解析 (无 cache, messages 原样)。"""
        api_key = self._get_api_key(cfg.api_key_env, provider_name)
        headers = {"Content-Type": "application/json"}
        if cfg.type == "ollama":
            base_url = cfg.base_url or "http://127.0.0.1:11434"
            url = f"{base_url.rstrip('/')}/api/chat"
            payload: dict = {
                "model": model, "messages": messages, "stream": True,
                "options": {
                    "temperature": temperature if temperature is not None else 0.0,
                    "num_predict": max_tokens if max_tokens else 500,
                },
            }
            if tools:
                payload["tools"] = tools
                if tool_choice is not None:
                    payload["tool_choice"] = tool_choice
        else:
            base_url = cfg.base_url or ("https://api.openai.com/v1" if cfg.type == "openai" else "")
            if not base_url:
                raise ValueError(
                    f"provider {provider_name or cfg.type} 缺少 base_url，拒绝回退到其他厂商端点"
                )
            check_credential_egress(base_url)
            url = f"{base_url.rstrip('/')}/chat/completions"
            payload = {
                "model": model, "messages": messages, "stream": True,
                "temperature": temperature if temperature is not None else 0.0,
            }
            if max_tokens:
                payload["max_tokens"] = max_tokens
            if tools:
                payload["tools"] = tools
                if tool_choice is not None:
                    payload["tool_choice"] = tool_choice
            if cfg.extra_request_body:
                payload.update(cfg.extra_request_body)
            headers["Authorization"] = f"Bearer {api_key}"

        # provider 级并发背压与 _call_provider 同口径 (饱和 ≠ 失败, 不计健康窗口)
        provider_key = _provider_key(getattr(self, "_config", None), cfg, provider_name)
        sem = _llm_semaphore(cfg, provider_key)
        token = get_rate_limit_tracker().begin_request(provider_key)
        try:
            async with sem:
                async with httpx.AsyncClient(timeout=cfg.timeout_seconds, proxy=_proxy_for(url)) as client:
                    async with client.stream("POST", url, json=payload, headers=headers) as resp:
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if usage_out is not None:
                                _capture_stream_usage(cfg.type, line, usage_out)
                            delta = _parse_stream_delta(cfg.type, line)
                            if delta:
                                yield delta
        except Exception as e:
            if provider_key:
                _maybe_record_429(provider_key, e, cfg)
                self._record_result(provider_key, False)
            raise
        if provider_key:
            get_rate_limit_tracker().record_success(provider_key, token=token)
            self._record_result(provider_key, True)
