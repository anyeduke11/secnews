"""LLM 网关 provider 调用层: 非流式请求与 pi 出站。"""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from backend.config.llm_schema import ProviderConfig

from .egress import check_credential_egress
from .gateway_support import _extract_usage
from .proxy_bridge import proxy_for as _proxy_for
from .rate_limit import get_rate_limit_tracker, policy_for, wait_for_retry_async
from .runtime_support import _llm_semaphore, _provider_key

log = logging.getLogger("hotspot.ai_hub")


class ProviderCallMixin:
    """LLMService 的 provider 级非流式调用实现。"""

    async def _call_provider(
        self,
        cfg: ProviderConfig,
        model: str,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        provider_name: str | None = None,
        usage_out: dict | None = None,
    ) -> str:
        """调用指定 provider 的 LLM API（默认参数沿用历史值，provider_name 走 AIService 凭据链）。"""
        t0 = time.monotonic()

        # v0.8.2 Y-A1: provider 级并发背压 (饱和 ≠ 失败, 不计健康窗口);
        # openai 系列在 _call_openai 内按 attempt 取槽, 退避等待不占槽。
        from contextlib import nullcontext

        provider_key = _provider_key(getattr(self, "_config", None), cfg, provider_name)
        gate = (
            nullcontext() if cfg.type in ("openai", "openai_compatible")
            else _llm_semaphore(cfg, provider_key)
        )
        async with gate:
            try:
                if cfg.type == "ollama":
                    result = await self._call_ollama(
                        cfg, model, prompt, max_tokens=max_tokens, temperature=temperature,
                        usage_out=usage_out,
                    )
                elif cfg.type == "openai":
                    result = await self._call_openai(
                        cfg, model, prompt, max_tokens=max_tokens, temperature=temperature,
                        provider_name=provider_name, usage_out=usage_out,
                    )
                elif cfg.type == "openai_compatible":
                    result = await self._call_openai_compatible(
                        cfg, model, prompt, max_tokens=max_tokens, temperature=temperature,
                        provider_name=provider_name, usage_out=usage_out,
                    )
                elif cfg.type == "anthropic":
                    result = await self._call_anthropic(
                        cfg, model, prompt, max_tokens=max_tokens, temperature=temperature,
                        provider_name=provider_name, usage_out=usage_out,
                    )
                elif cfg.type == "pi":
                    # v0.11.0 P1-1 (F-04): pi provider — 出站前等效 GW-2/GW-3
                    # （与 agent_engine.outbound 同一判定源），spawn 时默认 --no-tools。
                    # 失败抛异常 → 上方 except 记健康窗口 → fallback 下一 provider。
                    result = await self._call_pi_print(prompt, model, cfg.timeout_seconds)
                else:
                    raise ValueError(f"Unsupported provider type: {cfg.type}")
            except Exception:
                # v0.8.1 Day 3: 真实失败 → 健康窗口记账 (判定/breaker 驱动在
                # ProviderHealth.record 内), 再向上抛给调用方的 fallback 循环。
                if provider_name:
                    self._record_result(provider_name, False)
                raise

        elapsed_ms = (time.monotonic() - t0) * 1000
        if provider_name:
            self._record_result(provider_name, True)
        log.debug("LLM call %s/%s: %dms", cfg.type, model, int(elapsed_ms))
        return result

    async def _call_provider_chat(
        self,
        cfg: ProviderConfig,
        model: str,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        provider_name: str | None = None,
        usage_out: dict | None = None,
        cancel_event: Any | None = None,
    ) -> str:
        """v1.0 T10: 多消息 chat 调用 — messages 原样下发到 provider chat 端点。"""
        api_key = self._get_api_key(cfg.api_key_env, provider_name)
        if cfg.type == "ollama":
            base_url = cfg.base_url or "http://127.0.0.1:11434"
            url = f"{base_url.rstrip('/')}/api/chat"
            payload: dict = {
                "model": model, "messages": messages, "stream": False,
                "options": {
                    "temperature": temperature if temperature is not None else 0.0,
                    "num_predict": max_tokens if max_tokens else 500,
                },
            }
            async with _llm_semaphore(cfg, _provider_key(getattr(self, "_config", None), cfg, provider_name)), \
                    httpx.AsyncClient(timeout=cfg.timeout_seconds, proxy=_proxy_for(url)) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
            if usage_out is not None:
                usage_out.update(_extract_usage(data))
            return (data.get("message") or {}).get("content", "") or ""
        if cfg.type in ("openai", "openai_compatible"):
            base_url = cfg.base_url or ("https://api.openai.com/v1" if cfg.type == "openai" else "")
            if not base_url:
                raise ValueError(
                    f"provider {provider_name or cfg.type} 缺少 base_url，拒绝回退到其他厂商端点"
                )
            check_credential_egress(base_url)
            url = f"{base_url.rstrip('/')}/chat/completions"
            payload = {
                "model": model, "messages": messages,
                "temperature": temperature if temperature is not None else 0.0,
            }
            if max_tokens:
                payload["max_tokens"] = max_tokens
            if cfg.extra_request_body:
                payload.update(cfg.extra_request_body)
            headers = {
                "Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
            }
            provider_key = _provider_key(getattr(self, "_config", None), cfg, provider_name)
            sem = _llm_semaphore(cfg, provider_key)
            deadline = time.monotonic() + cfg.timeout_seconds
            for attempt in range(policy_for(cfg).max_retries + 1):
                token = get_rate_limit_tracker().begin_request(provider_key)
                timeout_left = max(0.1, deadline - time.monotonic())
                async with sem, httpx.AsyncClient(timeout=timeout_left, proxy=_proxy_for(url)) as client:
                    resp = await client.post(url, json=payload, headers=headers)
                if not await wait_for_retry_async(
                    provider_key, resp, attempt, cfg, raise_on_error=True,
                    token=token, cancel_event=cancel_event, deadline=deadline,
                ):
                    break
            data = resp.json()
            if usage_out is not None:
                usage_out.update(_extract_usage(data))
            return data["choices"][0]["message"]["content"]
        if cfg.type == "anthropic":
            url = "https://api.anthropic.com/v1/messages"
            # C3: 硬编码主机同样过白名单 (E2 — 100% 凭据出站点有门禁, 防常量漂移)
            check_credential_egress(url)
            payload = {
                "model": model, "max_tokens": max_tokens if max_tokens else 500,
                "messages": messages,
            }
            if temperature is not None:
                payload["temperature"] = temperature
            headers = {
                "x-api-key": api_key, "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }
            async with _llm_semaphore(cfg, _provider_key(getattr(self, "_config", None), cfg, provider_name)), \
                    httpx.AsyncClient(timeout=cfg.timeout_seconds, proxy=_proxy_for(url)) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
            if usage_out is not None:
                usage_out.update(_extract_usage(data))
            return data["content"][0]["text"]
        if cfg.type == "pi":
            # v0.11.0 P1-1 (F-04): chat pi 分支 — 先过 outbound.prepare（GW-2/3），
            # 回显 rehydrate，并默认 --no-tools；失败上抛走 fallback 记账。
            async with _llm_semaphore(cfg, _provider_key(getattr(self, "_config", None), cfg, provider_name)):
                return await self._call_pi_print("", model, cfg.timeout_seconds, messages=messages)
        raise ValueError(f"Unsupported provider type for chat: {cfg.type}")

    async def _call_pi_print(
        self,
        messages_or_prompt: Any,
        model: str,
        timeout_seconds: int,
        *,
        messages: list[dict[str, Any]] | None = None,
        compile_prompt: Any | None = None,
    ) -> str:
        """v0.11.0 P1-1 (F-04): pi 出站统一入口 → ai_hub.outbound.call_pi_print。"""
        from backend.services.ai_hub.outbound import call_pi_print

        return await call_pi_print(
            messages_or_prompt, model, timeout_seconds,
            messages=messages, compile_prompt=compile_prompt,
        )

    async def _call_ollama(
        self,
        cfg: ProviderConfig,
        model: str,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        usage_out: dict | None = None,
    ) -> str:
        """调用 Ollama API."""
        base_url = cfg.base_url or "http://127.0.0.1:11434"
        url = f"{base_url.rstrip('/')}/api/generate"
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                # 默认沿用历史值 (num_predict=100 / temperature=0.0);
                # 调用方显式传 max_tokens 时才放宽, 否则长生成会被静默截断。
                "temperature": temperature if temperature is not None else 0.0,
                "num_predict": max_tokens if max_tokens else 100,
            },
        }
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds, proxy=_proxy_for(url)) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            if usage_out is not None:
                usage_out.update(_extract_usage(data))
            return data.get("response", "")

    async def _call_openai(
        self,
        cfg: ProviderConfig,
        model: str,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        provider_name: str | None = None,
        usage_out: dict | None = None,
    ) -> str:
        """调用 OpenAI API."""
        api_key = self._get_api_key(cfg.api_key_env, provider_name)
        base_url = cfg.base_url or ("https://api.openai.com/v1" if cfg.type == "openai" else "")
        if not base_url:
            raise ValueError(
                f"provider {provider_name or cfg.type} 缺少 base_url，拒绝回退到其他厂商端点"
            )
        # C3: 凭据只允许发往代码侧白名单主机 (base_url 可被同步包写入 llm.yaml)
        check_credential_egress(base_url)
        url = f"{base_url.rstrip('/')}/chat/completions"
        payload: dict = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature if temperature is not None else 0.0,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        if cfg.extra_request_body:
            payload.update(cfg.extra_request_body)
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        provider_key = _provider_key(getattr(self, "_config", None), cfg, provider_name)
        sem = _llm_semaphore(cfg, provider_key)
        deadline = time.monotonic() + cfg.timeout_seconds
        for attempt in range(policy_for(cfg).max_retries + 1):
            token = get_rate_limit_tracker().begin_request(provider_key)
            timeout_left = max(0.1, deadline - time.monotonic())
            async with sem, httpx.AsyncClient(timeout=timeout_left, proxy=_proxy_for(url)) as client:
                resp = await client.post(url, json=payload, headers=headers)
            if not await wait_for_retry_async(
                provider_key, resp, attempt, cfg, raise_on_error=True,
                token=token, deadline=deadline,
            ):
                break
        data = resp.json()
        if usage_out is not None:
            usage_out.update(_extract_usage(data))
        return data["choices"][0]["message"]["content"]

    async def _call_openai_compatible(
        self,
        cfg: ProviderConfig,
        model: str,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        provider_name: str | None = None,
        usage_out: dict | None = None,
    ) -> str:
        """调用兼容 OpenAI API 的 provider（如 Qwen）. """
        return await self._call_openai(
            cfg, model, prompt,
            max_tokens=max_tokens, temperature=temperature,
            provider_name=provider_name, usage_out=usage_out,
        )

    async def _call_anthropic(
        self,
        cfg: ProviderConfig,
        model: str,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        provider_name: str | None = None,
        usage_out: dict | None = None,
    ) -> str:
        """调用 Anthropic API."""
        api_key = self._get_api_key(cfg.api_key_env, provider_name)
        url = "https://api.anthropic.com/v1/messages"
        # C3: 硬编码主机同样过白名单 (E2 — 100% 凭据出站点有门禁, 防常量漂移)
        check_credential_egress(url)
        payload = {
            "model": model,
            # anthropic 要求显式 max_tokens, 默认沿用历史 500
            "max_tokens": max_tokens if max_tokens else 500,
            "messages": [{"role": "user", "content": prompt}],
        }
        if temperature is not None:
            payload["temperature"] = temperature
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=cfg.timeout_seconds, proxy=_proxy_for(url)) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            if usage_out is not None:
                usage_out.update(_extract_usage(data))
            return data["content"][0]["text"]
