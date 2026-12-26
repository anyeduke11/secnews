"""ai_hub/gateway.py — LLM 网关: 路由、缓存/用量编排与公共 API。

v0.7 起拆出 prompts/cache/usage；v0.11.0 将流式与 provider 调用拆为
``gateway_stream.py`` / ``gateway_calls.py``，纯 helper 在
``gateway_support.py``；本文件保留配置、路由、score/summarize/extract/
generate/chat 与兼容 re-export。

向后兼容: ``from backend.services.ai_hub import llm_service, LLMService,
COST_PER_1M_TOKENS`` 仍可解析 (由 ``__init__.py`` re-export).
v0.8.6 P0-6: ``DEFAULT_SCORE`` 已删除 (审计 E3 假成功), score() 失败返回 None.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import httpx  # noqa: F401 - 兼容 ai_hub/__init__.py 与测试对 gateway.httpx 的引用

from backend.config.llm_schema import LLMConfig, load_llm_config

from .cache import get_llm_cache, set_llm_cache
from .gateway_calls import ProviderCallMixin
from .gateway_stream import StreamMixin
from .gateway_support import (
    _STREAM_TOOL_TYPES,  # noqa: F401
    _ai_key_source,
    _capture_stream_usage,  # noqa: F401
    _extract_usage,  # noqa: F401
    _format_status,
    _is_cancelled,
    _parse_stream_delta,  # noqa: F401
    _parse_stream_line,  # noqa: F401
)
from .prompts import (
    COST_PER_1M_TOKENS,  # noqa: F401
    ScoreParseError,
    _build_extract_entities_prompt,
    _build_score_prompt,
    _build_summary_prompt,
    _estimate_cost,
    _make_cache_key,
    _parse_entity_list,
    _parse_score,
)
from .route_gate import DEGRADED_FAILURE_RATE, route_gate
from .usage import record_llm_call, record_llm_error

log = logging.getLogger("hotspot.ai_hub")


class LLMService(StreamMixin, ProviderCallMixin):
    """统一 LLM 入口，支持多 provider + 降级 + 缓存.

    Usage::

        from backend.services.ai_hub import llm_service

        score = await llm_service.score("article content", "h-123")
        summary = await llm_service.summarize(["chunk1", "chunk2"])
    """

    def __init__(
        self,
        config_path: Path | None = None,
    ):
        self._config_path = config_path  # v0.8.2 Y-A2: 显式 path (测试) 不参与热重载
        self._config_overridden = False  # 外部手动注入 _config (测试/DI) → 禁用热重载
        self._config_value: LLMConfig | None = load_llm_config(config_path)
        if self._config_value is None:
            log.info("LLM config not found, running in v1.7 compatibility mode")
        else:
            log.info(
                "LLMService initialized: default=%s, fallback=%s",
                self._config_value.default_provider,
                self._config_value.fallback_order,
            )

    @property
    def _config(self) -> LLMConfig | None:
        return self._config_value

    @_config.setter
    def _config(self, value: LLMConfig | None) -> None:
        """手动注入 (既有测试/运维模式) → 该实例退出热重载管理。"""
        self._config_value = value
        self._config_overridden = True

    def _maybe_reload_config(self) -> None:
        """v0.8.2 Y-A2: llm.yaml 热重载 (5s TTL/mtime 由 schema 层缓存承担)。

        每次调度漏斗口 (_try_order / resolve_provider_for_task) 调一次 —
        load_llm_config() 命中缓存时是纯内存比较, 开销可忽略。
        两种情况跳过: 显式 config_path (测试注入) / _config 被手动赋值 —
        两者都是"调用方接管配置"的既有语义, 热重载不得覆盖。
        """
        if self._config_path is not None or self._config_overridden:
            return
        fresh = load_llm_config()
        if fresh is not None and fresh is not self._config_value:
            self._config_value = fresh
            log.info(
                "llm.yaml 热重载: default=%s, fallback=%s",
                fresh.default_provider, fresh.fallback_order,
            )

    # ── Public API ────────────────────────────────────────────────

    @property
    def enabled(self) -> bool:
        """是否启用 LLM 功能."""
        return self._config is not None and self._config.enabled

    @property
    def config(self) -> LLMConfig | None:
        return self._config

    def resolve_provider_for_task(self, task: str) -> tuple[str, str] | None:
        """S4-1: 委托 ``model_router.route_model`` 返回 (provider, model)。

        返回 None 时表示 router 不可用 (LLM 未启用或 import 失败), 调用方
        走原有 fallback_order 兜底链; 此时行为完全等价于 S4-1 之前的实现。
        """
        if not self.enabled or self._config is None:
            return None
        try:
            from backend.services.llm.model_router import route_model
            return route_model(task, config=self._config)
        except Exception as e:
            log.warning(f"resolve_provider_for_task({task}) failed: {e}")
            return None

    def _try_order(self, task_attr: str) -> list[str]:
        """S4-1: 拼接"router 优先 + fallback_order 兜底"的尝试列表。

        首位插入 router 推荐的 provider; 后续 fallback_order 元素去重保留,
        行为不变 (router 推荐失败 → fallback_order 全部仍然尝试)。
        v0.8.1 Day 4: fallback 尾部按场景权重重排 (仅 deep_read; light 原样
        零变化) — **router 推荐的 primary 保持首位**, 权重只作用于尾部;
        无 router 推荐时整个列表即尾部, 全量重排。OPEN provider 由循环头
        breaker 检查跳过 → 权重 + skip = 健康感知场景降级 (PRD §2.2)。
        """
        self._maybe_reload_config()  # v0.8.2 Y-A2: llm.yaml 5s TTL 热重载
        routed = self.resolve_provider_for_task(task_attr)
        order: list[str] = []
        if routed is not None:
            pname = routed[0]
            if pname in self._config.providers:
                order.append(pname)
        tail = [p for p in self._config.fallback_order if p not in order]
        try:
            from backend.quality.scenario_router import scenario_fallback_order
            tail = scenario_fallback_order(task_attr, tail)
        except Exception as e:
            log.warning("scenario reorder failed (ignored): %s", e)
        order = order + tail
        return order

    def _config_source_for(self, task_attr: str, provider_name: str) -> str:
        """v0.7 Batch 1 (PRD §5.2): 判定 provider 解析来源, 写入 llm_usage_log.config_source。

        判定逻辑 (按 _try_order 输出顺序):
            - 首位 = router 推荐 -> "router" (model_router task_overrides / tier)
            - 在 fallback_order 中但不在 router -> "fallback"
            - 都不在 -> "default" (config.default_provider 直选)

        简化说明: 这里不区分 task_override 与 router tier (model_router.py
        内部已合并), 一律记 "router"; 细粒度归属留给 model_router 后续
        批次按需扩展。
        """
        if not self._config:
            return "unknown"
        routed = self.resolve_provider_for_task(task_attr)
        if routed is not None and routed[0] == provider_name:
            return "router"
        if provider_name in self._config.fallback_order:
            return "fallback"
        if self._config.default_provider == provider_name:
            return "default"
        return "unknown"

    # ── v0.8.1 Day 3: 运行时弹性接线 (V0.8.1_PRD v1.0 §2.2) ──────────
    DEGRADED_FAILURE_RATE = DEGRADED_FAILURE_RATE

    @staticmethod
    def _route_gate(provider_name: str, *, consume_probe: bool = True) -> dict:
        """路由门禁 — 实现在 `ai_hub/route_gate.route_gate`（单一真相源）。

        v0.10.0 FR-6 + v0.11.0 D18：breaker / 外部 7 日 ≥20% / 5m ≥20% 三类排除，
        pi（三云主链下的兜底通道）保留 7 日豁免但受 breaker 与 5m 约束。
        ``consume_probe=False`` 为只读预判，供健康面板展示，不占用 half-open 探针。
        """
        return route_gate(provider_name, consume_probe=consume_probe)

    @staticmethod
    def _provider_allowed(provider_name: str) -> bool:
        """真实路由入口 — 语义 = ``route_gate(...)['allowed']``（会消费探针）。"""
        return bool(route_gate(provider_name)["allowed"])

    @staticmethod
    def _record_result(provider_name: str, ok: bool) -> None:
        """真实调用结果 → ProviderHealth 记账 (窗口判定 + breaker 驱动)。"""
        try:
            from backend.services.ai_hub.provider_health import get_provider_health
            get_provider_health().record(provider_name, ok)
        except Exception as e:
            log.warning("provider health record failed (ignored): %s", e)

    async def score(self, content: str, hotspot_id: str = "") -> float | None:
        """T1 评分，返回 0~10; **失败返回 None** (v0.8.6 P0-6 / 审计 E3)。

        - 解析失败 (模型拒绝/截断/无数字) → 该 provider 记 ok=False、
          **不缓存**、换下一家重试 — 不再回落 5.0 假成功;
        - 全部 provider 失败 / LLM 未启用 → 返回 None, 调用方必须显式
          处理 (t1 落 DB 评分 / dsh 报 failed), 不得把 None 当分数用。
        S4-1: router 推荐的 provider 作为首位优先尝试, 失败后兜底链不变。
        """
        if not self.enabled:
            return None

        cache_key = _make_cache_key("score", content)
        cached = get_llm_cache(cache_key)
        if cached is not None:
            try:
                return float(cached)
            except (TypeError, ValueError):
                pass

        for provider_name in self._try_order("score"):
            if not self._provider_allowed(provider_name):
                log.warning("provider %s skipped (breaker / 429 cooldown / 7d / 5m), trying next", provider_name)
                continue
            t0 = time.monotonic()
            try:
                cfg = self._config.providers[provider_name]
                model = self._resolve_model(provider_name, "score")
                prompt = _build_score_prompt(content)
                usage: dict = {}
                raw = await self._call_provider(cfg, model, prompt,
                                                provider_name=provider_name,
                                                usage_out=usage)
                # P0-6 (E3): 响应解析不出分数 = 失败 — 不缓存不记 ok=True
                try:
                    score = _parse_score(raw)
                except ScoreParseError as spe:
                    log.warning(
                        "Provider %s returned unparseable score response: %s",
                        provider_name, spe,
                    )
                    record_llm_error("score", provider_name, f"unparseable: {spe}")
                    record_llm_call(
                        provider=provider_name, model=model, task="score",
                        prompt=prompt, response=raw, ok=False,
                        error=f"unparseable response: {spe}",
                        prompt_tokens=usage.get("prompt_tokens"),
                        completion_tokens=usage.get("completion_tokens"),
                        latency_ms=(time.monotonic() - t0) * 1000,
                        scene="t1_score",
                        config_source=self._config_source_for("score", provider_name),
                        key_source=_ai_key_source(provider_name),
                    )
                    continue
                set_llm_cache(cache_key, str(score))
                record_llm_call(
                    provider=provider_name, model=model, task="score",
                    prompt=prompt, response=raw, ok=True,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="t1_score",
                    config_source=self._config_source_for("score", provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                return score
            except Exception as e:
                log.warning("Provider %s score failed: %s", provider_name, e)
                record_llm_error("score", provider_name, str(e))
                record_llm_call(
                    provider=provider_name, model="", task="score",
                    prompt=prompt, ok=False, error=str(e),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="t1_score",
                    config_source=self._config_source_for("score", provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                continue

        log.warning("All LLM providers failed for score — returning None (explicit failure)")
        return None

    async def summarize(self, chunks: list[str]) -> str:
        """T3 摘要，返回汇总文本.

        优先用本地 LLM（Ollama）批量处理，失败时降级。
        """
        if not self.enabled:
            return ""

        text = "\n\n".join(chunks) if isinstance(chunks, list) else chunks
        cache_key = _make_cache_key("summary", text)
        cached = get_llm_cache(cache_key)
        if cached is not None:
            return cached

        for provider_name in self._try_order("summary"):
            if not self._provider_allowed(provider_name):
                log.warning("provider %s skipped (breaker / 429 cooldown / 7d / 5m), trying next", provider_name)
                continue
            t0 = time.monotonic()
            try:
                cfg = self._config.providers[provider_name]
                model = self._resolve_model(provider_name, "summary")
                prompt = _build_summary_prompt(text)
                usage: dict = {}
                raw = await self._call_provider(cfg, model, prompt,
                                                provider_name=provider_name,
                                                usage_out=usage)
                set_llm_cache(cache_key, raw)
                record_llm_call(
                    provider=provider_name, model=model, task="summarize",
                    prompt=prompt, response=raw, ok=True,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="t3_summary",
                    config_source=self._config_source_for("summary", provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                return raw
            except Exception as e:
                log.warning("Provider %s summarize failed: %s", provider_name, e)
                record_llm_error("summarize", provider_name, str(e))
                record_llm_call(
                    provider=provider_name, model="", task="summarize",
                    prompt=prompt, ok=False, error=str(e),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="t3_summary",
                    config_source=self._config_source_for("summary", provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                continue

        # v0.6.3 P1-1: 全链失败返回空串而非 text[:200] —— 旧兜底把
        # "prompt 指令头" 当摘要写进 digest.summary_md, 前端优先渲染它,
        # 用户看到的是指令回显而非叙事 (内容污染而非降级, 审计发现 #1②)。
        # 调用方 (digest_service) 对空串有明确的"未生成"处理路径。
        log.warning("All LLM providers failed for summarize — returning empty")
        return ""

    async def extract_entities(self, content: str) -> list[str]:
        """T1 实体提取."""
        if not self.enabled:
            return []

        cache_key = _make_cache_key("entities", content)
        cached = get_llm_cache(cache_key)
        if cached is not None:
            try:
                return json.loads(cached)
            except (json.JSONDecodeError, TypeError):
                pass

        for provider_name in self._try_order("ner"):
            if not self._provider_allowed(provider_name):
                log.warning("provider %s skipped (breaker / 429 cooldown / 7d / 5m), trying next", provider_name)
                continue
            t0 = time.monotonic()
            try:
                cfg = self._config.providers[provider_name]
                model = self._resolve_model(provider_name, "ner")
                prompt = _build_extract_entities_prompt(content)
                usage: dict = {}
                raw = await self._call_provider(cfg, model, prompt,
                                                provider_name=provider_name,
                                                usage_out=usage)
                entities = _parse_entity_list(raw)
                set_llm_cache(cache_key, json.dumps(entities))
                record_llm_call(
                    provider=provider_name, model=model, task="extract_entities",
                    prompt=prompt, response=raw, ok=True,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="t1_entities",
                    config_source=self._config_source_for("ner", provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                return entities
            except Exception as e:
                log.warning("Provider %s extract_entities failed: %s", provider_name, e)
                record_llm_error("ner", provider_name, str(e))
                record_llm_call(
                    provider=provider_name, model="", task="extract_entities",
                    prompt=prompt, ok=False, error=str(e),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="t1_entities",
                    config_source=self._config_source_for("ner", provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                continue

        return []

    async def generate(
        self,
        prompt: str,
        *,
        task: str = "summary",
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        """通用生成接口.

        ``task`` 决定 router 选哪条链 (provider + 模型档位)。默认 ``"summary"``
        等于本函数历史上写死的那个值 —— 不传参的调用点行为逐字节不变。
        深度阅读传 ``"deep_read"`` 才能命中 HEAVY 档; 历史上它被写死成
        ``summary`` → FLASH 档 → ``t3_chunk_summary`` → 未运行的 ollama,
        于是 ``deep_reads`` 表长期 0 行。
        """
        if not self.enabled:
            return ""

        cache_key = _make_cache_key(task, prompt)
        cached = get_llm_cache(cache_key)
        if cached is not None:
            return cached

        for provider_name in self._try_order(task):
            if not self._provider_allowed(provider_name):
                log.warning("provider %s skipped (breaker / 429 cooldown / 7d / 5m), trying next", provider_name)
                continue
            t0 = time.monotonic()
            try:
                cfg = self._config.providers[provider_name]
                model = self._resolve_model(provider_name, task)
                usage: dict = {}
                raw = await self._call_provider(
                    cfg, model, prompt,
                    max_tokens=max_tokens, temperature=temperature,
                    provider_name=provider_name,
                    usage_out=usage,
                )
                if raw:
                    set_llm_cache(cache_key, raw)
                record_llm_call(
                    provider=provider_name, model=model, task=task or "generate",
                    prompt=prompt, response=raw, ok=True,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    # 通用 generate 接口: scene 推断; deep_read 显式识别
                    scene="deep_read" if task == "deep_read" else "generate",
                    config_source=self._config_source_for(task, provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                return raw
            except Exception as e:
                log.warning("Provider %s generate failed: %s", provider_name, e)
                record_llm_error("generate", provider_name, str(e))
                record_llm_call(
                    provider=provider_name, model="", task=task or "generate",
                    prompt=prompt, ok=False, error=str(e),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="deep_read" if task == "deep_read" else "generate",
                    config_source=self._config_source_for(task, provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                continue

        return ""

    async def chat(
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
    ) -> str:
        """v1.0 T10: 多消息 chat 接口 — 保留所有 role (含 tool)。

        与 ``generate`` 的差异:
          - 输入是完整 messages 列表 (system/user/assistant/tool),
            不再被压缩成单一 prompt 字符串 — 工具回执 / 工具调用结果可往返;
          - 接受可选 ``model`` 覆盖, 由调用方精确指定 (默认走 router);
          - 接受可选 ``cancel_event`` (asyncio.Event 风格), 触发即终止:
            取消信号 → status_code=cancelled (不算 timeout, F09 修复);
          - 失败语义: 返回 ``{"status_code": str, "error": str}`` 形状的
            JSON 字符串, status_code ∈ {ok, timeout, cancelled, error};
            调用方按 F05 修复后的方式判定。

        工具消息保留契约:
          - messages 中 ``role="tool"`` 的项原样下发到 provider,
            ``tool_call_id`` 字段也原样保留 (round-trip 可被引用);
          - provider 内部截断/合并消息是 provider 行为, 本接口不擅自做;
          - cache key 基于 messages 整体哈希 — 不同 tool_call_id 不同 cache。

        工具声明 (v0.8.10 P1 C6):
          - ``tools`` / ``tool_choice`` 需要结构化的 ``tool_calls`` 回执, 本轮
            **非流式未实现** → 显式 ``ValueError`` (fail loud, 不静默丢弃);
            工具回合请走 :meth:`chat_stream_events` (pi-ai 强制 stream=true)。
        """
        if tools:
            raise ValueError(
                "chat(tools=...) 未实现非流式工具回执; 请用 chat_stream_events (pi-ai 契约)"
            )
        # 取消信号优先检查 — F09: 取消不算 timeout
        if cancel_event is not None and _is_cancelled(cancel_event):
            return _format_status("cancelled", error="cancelled before call")
        if not self.enabled:
            return _format_status("error", error="ai_hub disabled")

        # cache key 基于 messages 整体 (含 tool_call_id 等)
        try:
            messages_key = json.dumps(messages, ensure_ascii=False, sort_keys=True)
        except (TypeError, ValueError):
            messages_key = repr(messages)
        cache_key = _make_cache_key(task, messages_key)
        cached = get_llm_cache(cache_key)
        if cached is not None:
            return cached

        last_error: str | None = None
        for provider_name in self._try_order(task):
            if not self._provider_allowed(provider_name):
                log.warning("provider %s skipped (breaker / 429 cooldown / 7d / 5m), trying next", provider_name)
                continue
            if cancel_event is not None and _is_cancelled(cancel_event):
                return _format_status("cancelled", error="cancelled mid-fallback")
            t0 = time.monotonic()
            try:
                cfg = self._config.providers[provider_name]
                resolved_model = model or self._resolve_model(provider_name, task)
                usage: dict = {}
                raw = await self._call_provider_chat(
                    cfg, resolved_model, messages,
                    max_tokens=max_tokens, temperature=temperature,
                    provider_name=provider_name, usage_out=usage,
                    **({"cancel_event": cancel_event} if cancel_event is not None else {}),
                )
                if raw:
                    set_llm_cache(cache_key, raw)
                record_llm_call(
                    provider=provider_name, model=resolved_model,
                    task=task or "chat",
                    prompt=messages_key, response=raw, ok=True,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="chat",
                    config_source=self._config_source_for(task, provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                return raw
            except Exception as e:
                if cancel_event is not None and _is_cancelled(cancel_event):
                    return _format_status("cancelled", error="cancelled mid-provider")
                # 取消信号在底层 httpx 抛异常前已 check, 此处归 error
                last_error = f"{type(e).__name__}: {e}"[:300]
                log.warning("Provider %s chat failed: %s", provider_name, e)
                record_llm_error("chat", provider_name, str(e))
                record_llm_call(
                    provider=provider_name, model="", task=task or "chat",
                    prompt=messages_key, ok=False, error=str(e),
                    latency_ms=(time.monotonic() - t0) * 1000,
                    scene="chat",
                    config_source=self._config_source_for(task, provider_name),
                    key_source=_ai_key_source(provider_name),
                )
                continue
        return _format_status("error", error=last_error or "all providers failed")

    # ── 辅助方法 ──────────────────────────────────────────────────

    def _resolve_model(self, provider_name: str, task: str) -> str:
        """解析任务对应的模型名.

        P0-1 (v0.8.6 / 审计 E1) 修复: task_overrides 的 model 在此真实生效。
        此前 ``_try_order`` 只取 ``routed[0]`` (provider 半边), model 半边被
        丢弃 → override.model 是纯装饰, deep_read 恒跑 ``models.summary``
        (flash-lite) 而非 override 声明的 deepseek-v4-pro。现在 router 返回
        的 (provider, model) 在 provider 命中当前尝试位且 model 非空时直接
        采用; 未命中 (fallback 位 / override 为空) 沿用既有 models.* 映射,
        行为不变。

        pi 例外语义: yaml 中 pi 的 models 留空 = 不下传 --model (裸模型名
        跨 provider 歧义且 rc=1, 见 llm.yaml 2026-09-27 注) — t1_score 的
        model 同理保持空串, owner pi auth 全限定名后再填。
        """
        routed = self.resolve_provider_for_task(task)
        if routed is not None and routed[0] == provider_name and routed[1]:
            return routed[1]
        cfg = self._config.providers[provider_name]
        model_map = {
            "score": cfg.models.score,
            "summarize": cfg.models.summary,
            "ner": cfg.models.ner,
            "tag": cfg.models.tag,
            "chunk_summary": cfg.models.chunk_summary,
            # 深度阅读走 summary 档模型。刻意**不**给 "summary" 补键:
            # 它今天回落到 models.score, 补上会让 summarize 换档 (独立行为变更)。
            "deep_read": cfg.models.summary,
        }
        return model_map.get(task, cfg.models.score)

    @staticmethod
    def _get_api_key(env_var: str | None, provider_name: str | None = None) -> str:
        """v0.7.x Batch ⑥: 四级链 ``env > secrets > default`` — 委托 AIService 单点。

        provider_name 用于 secrets 表按 provider 查表; 若为 None 则退回
        env_var 单源读 (保留向后兼容, 旧测试桩仍可工作)。
        """
        if not env_var and not provider_name:
            return ""
        from backend.services.ai_hub.service import AIService
        ai = AIService()
        if provider_name is not None:
            return ai._resolve_api_key(provider_name)
        # 旧调用路径: 仅 env_var, 不走 secrets (向后兼容)
        import os
        key = os.environ.get(env_var or "", "")
        if not key:
            log.warning("API key env var %s not set", env_var)
        return key

    # ── 静态方法委托 (向后兼容: 旧测试 LLMService._parse_score 等) ───
    # v0.7 拆分后内部实现移至 prompts.py, 类方法仅作委托.
    # 六个静态委托保留原行为, 仅按 ruff 允许的写法压缩为单行 (体积守卫需要)
    _parse_score = staticmethod(_parse_score)  # [委托] 从 LLM 响应中解析评分
    _parse_entity_list = staticmethod(_parse_entity_list)  # [委托] 解析实体列表
    _build_score_prompt = staticmethod(_build_score_prompt)  # [委托] 构建评分 prompt
    _build_summary_prompt = staticmethod(_build_summary_prompt)  # [委托] 构建摘要 prompt
    _make_cache_key = staticmethod(_make_cache_key)  # [委托] 生成缓存 key
    _estimate_cost = staticmethod(_estimate_cost)  # [委托] 估算 USD 成本


# 全局单例
llm_service = LLMService()
