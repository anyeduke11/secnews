"""图片生成 + 视觉理解服务 (v0.7.4-image).

不复用 LLMService.score/summarize 循环 (避免污染 chat completions 路径)。
复用 AIService 单点四级链 (凭据解析与密钥打标走 Batch ⑥ 已落路径)。
观测面: 每次调用走 ``record_llm_call`` → ``llm_usage_log`` 写一条 (scene=image_generation / image_understand).

模型选择: ``scenarios.resolve_scenario_model(Scenario.IMAGE)`` → ScenarioRoute.
endpoint 区分:
- generate() → /v1/images/generations  (sensenova-u1.6-lite 文生图)
- understand() → /chat/completions  (sensenova-u1.6-lite 多模态, image_url 携 data URI)

2026-12-19 修复 (DEV-0583):
- URL 拼接经 ``_join_url`` — base_url 已含 ``/v1`` 时不再拼出 ``/v1/v1/...``;
- ``understand()`` 合并 provider ``extra_request_body`` (如 sensenova 关 thinking);
- 429 冷却快速失败 + 按 provider ``retry`` 策略短重试 (见 ``rate_limit.py``)。
"""
from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx

from backend.logging_config import logger

from .egress import check_credential_egress
from .provider_health import get_provider_health
from .proxy_bridge import proxy_for as _proxy_for
from .rate_limit import get_rate_limit_tracker, policy_for, wait_for_retry_async
from .scenarios import Scenario, resolve_scenario_model


def _join_url(base_url: str, path: str) -> str:
    """规范化拼接 provider base_url 与端点路径，避免 /v1/v1 与 query 错位。"""
    base = (base_url or "").strip()
    p = (path or "").strip()
    if not base:
        raise ValueError("base_url 不能为空")
    if not p:
        return base
    p_parts = urlsplit(p)
    if p_parts.scheme and p_parts.netloc:
        return p
    parts = urlsplit(base)
    if not parts.scheme or not parts.netloc:
        raise ValueError(f"base_url 必须是绝对 URL: {base!r}")
    base_path = parts.path.rstrip("/")
    extra = p if p.startswith("/") else f"/{p}"
    while base_path.endswith("/v1") and (extra == "/v1" or extra.startswith("/v1/")):
        extra = extra[3:]
    new_path = base_path + extra
    if not new_path.startswith("/"):
        new_path = "/" + new_path
    return urlunsplit((parts.scheme, parts.netloc, new_path, parts.query, parts.fragment))


class ImageGenerationError(Exception):
    """图片生成/理解流程失败 (provider不可达 / 4xx/5xx / 解析失败 / 凭据空)."""


class ImageGenerationService:
    """sensenova-u1.6-lite 文生图 + 多模态图理解。"""

    DEFAULT_SIZE = "1024x1024"
    DEFAULT_N = 1
    REQUEST_TIMEOUT_S = 60.0  # 公测期实测 P95<20s, 60s 兜底
    MAX_PROMPT_LEN = 4000
    MAX_IMAGE_B64_LEN = 8 * 1024 * 1024  # 8MB base64 ≈ 6MB 二进制, 与 sensenova 文档一致

    def __init__(self) -> None:
        # AIService 单点 — _resolve_api_key / _key_source 走 Batch ⑥ 已落四级链
        from backend.services.ai_hub.service import AIService
        self._ai = AIService()

    async def generate(
        self,
        prompt: str,
        *,
        size: str = DEFAULT_SIZE,
        n: int = DEFAULT_N,
        watermark: bool = False,
        scenario: Scenario = Scenario.IMAGE,
    ) -> dict[str, Any]:
        """文生图: POST /v1/images/generations。

        Returns ``{"ok": True, "images": [{url, b64_json}], "provider", "model", "latency_ms"}``。
        公测期 watermark=false 免费 (官方明示); watermark=true 才计费。
        """
        prompt = (prompt or "").strip()
        if not prompt:
            raise ImageGenerationError("prompt 不能为空")
        if len(prompt) > self.MAX_PROMPT_LEN:
            raise ImageGenerationError(
                f"prompt 超长 ({len(prompt)} > {self.MAX_PROMPT_LEN})"
            )

        route = resolve_scenario_model(scenario)
        # 跟随场景路由解析出的 provider（默认仍为 sensenova）；不再硬编码，
        # 否则 HOTSPOT_SCENARIO_IMAGE_MODEL 指向其他厂商模型时会发错端点。
        provider = route.provider or "sensenova"
        # 429 冷却检查必须在 breaker.allow() 之前：allow() 在半开恢复期会
        # 消费探针，冷却期直接拒绝不应占用探针、也不写失败调用行。
        tracker = get_rate_limit_tracker()
        remaining = tracker.cooldown_remaining(provider)
        if remaining > 0:
            tracker.mark_skipped(provider)
            raise ImageGenerationError(
                f"provider={provider} 429 冷却中 (剩余 {remaining:.0f}s), 稍后重试"
            )
        # v0.8.1 Day 3: breaker 前置检查 — OPEN 期快速失败 (拒绝不计账)。
        # allow() 在 OPEN 到期时授予探针 → 图片路径参与熔断恢复探测 (审查 P0-2)。
        breaker = get_provider_health().get_breaker(provider)
        if not breaker.allow():
            raise ImageGenerationError(
                f"provider={provider} 熔断中 (breaker={breaker.state}), 稍后重试"
            )
        key = self._ai._resolve_api_key(provider)
        if not key:
            raise ImageGenerationError(
                f"provider={provider} 凭据为空 (key_source={self._ai._key_source(provider)})"
            )

        # C3: 凭据出站前过代码侧白名单 (base_url 来自 llm.yaml, E2)
        base_url = self._ai._base_url(provider)
        check_credential_egress(base_url)
        url = _join_url(base_url, route.endpoint)
        payload = {
            "model": route.model,
            "prompt": prompt,
            "size": size,
            "n": n,
            "watermark": watermark,
        }
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

        t0 = time.monotonic()
        # v0.8.2 Y-A1: 与 chat 出站共享 llm:<provider> 并发预算 (同一上游)。
        # max_concurrent 容忍式提取 (测试 _ai 为 MagicMock 时 int() 失败 → env/默认)
        from backend.utils.concurrency import get_semaphore

        pcfg = self._ai._provider_cfg(provider)
        try:
            mc = int(pcfg.max_concurrent) if pcfg is not None else 0
        except (TypeError, ValueError):
            mc = 0
        sem = get_semaphore(f"llm:{provider}", size=mc if mc >= 1 else None)

        try:
            deadline = time.monotonic() + self.REQUEST_TIMEOUT_S
            for attempt in range(policy_for(pcfg).max_retries + 1):
                token = tracker.begin_request(provider)
                remaining = max(0.1, deadline - time.monotonic())
                async with sem, httpx.AsyncClient(
                    timeout=remaining, proxy=_proxy_for(url)
                ) as client:
                    resp = await client.post(url, json=payload, headers=headers)
                if not await wait_for_retry_async(
                    provider, resp, attempt, pcfg, token=token, deadline=deadline
                ):
                    break
        except httpx.TimeoutException as e:
            self._record(provider, route.model, "image_generation", ok=False,
                         error=f"TimeoutException: {e}",
                         latency_ms=(time.monotonic() - t0) * 1000)
            raise ImageGenerationError(f"上游超时: {e}") from e
        except httpx.HTTPError as e:
            self._record(provider, route.model, "image_generation", ok=False,
                         error=f"{type(e).__name__}: {e}",
                         latency_ms=(time.monotonic() - t0) * 1000)
            raise ImageGenerationError(f"网络错误: {e}") from e

        latency_ms = (time.monotonic() - t0) * 1000
        if resp.status_code >= 400:
            self._record(provider, route.model, "image_generation", ok=False,
                         error=f"HTTP {resp.status_code}: {resp.text[:300]}",
                         latency_ms=latency_ms)
            raise ImageGenerationError(
                f"{provider} {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        images = data.get("data") or data.get("images") or []
        self._record(provider, route.model, "image_generation", ok=True,
                     prompt=prompt, response=str(images)[:300],
                     latency_ms=latency_ms)
        return {
            "ok": True,
            "images": images,
            "provider": provider,
            "model": route.model,
            "latency_ms": int(latency_ms),
        }

    async def understand(
        self,
        image_b64: str,
        prompt: str,
        *,
        scenario: Scenario = Scenario.IMAGE,
    ) -> dict[str, Any]:
        """多模态图理解: POST /v1/chat/completions 携 image_url (data URI).

        Returns ``{"ok": True, "text": "...", "provider", "model", "latency_ms"}``.
        """
        if not image_b64 or not prompt:
            raise ImageGenerationError("image_b64 与 prompt 均必填")
        if len(image_b64) > self.MAX_IMAGE_B64_LEN:
            raise ImageGenerationError(
                f"image_b64 超 {self.MAX_IMAGE_B64_LEN // (1024 * 1024)}MB 上限"
            )

        route = resolve_scenario_model(scenario)
        # 跟随场景路由解析出的 provider（默认仍为 sensenova）；不再硬编码，
        # 否则 HOTSPOT_SCENARIO_IMAGE_MODEL 指向其他厂商模型时会发错端点。
        provider = route.provider or "sensenova"
        # 429 冷却检查先于 breaker.allow()（同 generate，避免占用半开探针）
        tracker = get_rate_limit_tracker()
        remaining = tracker.cooldown_remaining(provider)
        if remaining > 0:
            tracker.mark_skipped(provider)
            raise ImageGenerationError(
                f"provider={provider} 429 冷却中 (剩余 {remaining:.0f}s), 稍后重试"
            )
        # v0.8.1 Day 3: breaker 前置检查 (同 generate — 审查 P0-2 图片路径闭环)
        breaker = get_provider_health().get_breaker(provider)
        if not breaker.allow():
            raise ImageGenerationError(
                f"provider={provider} 熔断中 (breaker={breaker.state}), 稍后重试"
            )
        key = self._ai._resolve_api_key(provider)
        if not key:
            raise ImageGenerationError(
                f"provider={provider} 凭据为空 (key_source={self._ai._key_source(provider)})"
            )

        # C3: 凭据出站前过代码侧白名单 (base_url 来自 llm.yaml, E2)
        base_url = self._ai._base_url(provider)
        check_credential_egress(base_url)
        url = _join_url(base_url, "/chat/completions")
        # 2026-12-19: understand 走 chat 端点，合并 provider 扩展体 (如 sensenova
        # 关 thinking)；核心字段随后回填，扩展体不得覆盖 model/messages 等。
        extras = (
            self._ai._request_extras(provider)
            if hasattr(self._ai, "_request_extras") else {}
        )
        payload = {
            **(extras if isinstance(extras, dict) else {}),
            "model": route.model,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
                    {"type": "text", "text": prompt},
                ],
            }],
            "max_tokens": 600,
            "temperature": 0.2,
            "stream": False,
        }
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

        t0 = time.monotonic()
        # v0.8.2 Y-A1: 与 chat 出站共享 llm:<provider> 并发预算 (同一上游)。
        # max_concurrent 容忍式提取 (测试 _ai 为 MagicMock 时 int() 失败 → env/默认)
        from backend.utils.concurrency import get_semaphore

        pcfg = self._ai._provider_cfg(provider)
        try:
            mc = int(pcfg.max_concurrent) if pcfg is not None else 0
        except (TypeError, ValueError):
            mc = 0
        sem = get_semaphore(f"llm:{provider}", size=mc if mc >= 1 else None)

        try:
            deadline = time.monotonic() + self.REQUEST_TIMEOUT_S
            for attempt in range(policy_for(pcfg).max_retries + 1):
                token = tracker.begin_request(provider)
                remaining = max(0.1, deadline - time.monotonic())
                async with sem, httpx.AsyncClient(
                    timeout=remaining, proxy=_proxy_for(url)
                ) as client:
                    resp = await client.post(url, json=payload, headers=headers)
                if not await wait_for_retry_async(
                    provider, resp, attempt, pcfg, token=token, deadline=deadline
                ):
                    break
        except httpx.TimeoutException as e:
            self._record(provider, route.model, "image_understand", ok=False,
                         error=f"TimeoutException: {e}",
                         latency_ms=(time.monotonic() - t0) * 1000)
            raise ImageGenerationError(f"上游超时: {e}") from e

        latency_ms = (time.monotonic() - t0) * 1000
        if resp.status_code >= 400:
            self._record(provider, route.model, "image_understand", ok=False,
                         error=f"HTTP {resp.status_code}: {resp.text[:300]}",
                         latency_ms=latency_ms)
            raise ImageGenerationError(
                f"{provider} {resp.status_code}: {resp.text[:300]}"
            )

        data = resp.json()
        text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
        self._record(provider, route.model, "image_understand", ok=True,
                     prompt=prompt, response=text[:300], latency_ms=latency_ms)
        return {
            "ok": True,
            "text": text,
            "provider": provider,
            "model": route.model,
            "latency_ms": int(latency_ms),
        }

    def _record(self, provider: str, model: str, task: str, *, ok: bool, **kw) -> None:
        """观测写入 — 走既有 record_llm_call, scene 区分 image_generation/image_understand.

        v0.8.1 Day 3: 同时回写 ProviderHealth (generate/understand 两处
        httpx 直连点的全部成败路径都经此 — 审查 P0-2 数据闭环)。
        """
        try:
            get_provider_health().record(provider, ok)
        except Exception as e:
            logger.warning(f"provider health record failed (ignored): {e}")
        try:
            from backend.services.ai_hub.usage import record_llm_call
            record_llm_call(
                provider=provider, model=model, task=task,
                ok=ok,
                prompt=kw.get("prompt", ""),
                response=kw.get("response", ""),
                error=kw.get("error", ""),
                latency_ms=kw.get("latency_ms", 0),
                scene=task,
                config_source=self._ai._config_source(),
                key_source=self._ai._key_source(provider),
            )
        except Exception as e:
            logger.debug("image_service._record swallow: {}", e)


__all__ = ["ImageGenerationError", "ImageGenerationService"]
