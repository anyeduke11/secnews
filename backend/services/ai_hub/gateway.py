"""ai_hub/gateway.py — LLM 网关: 多 provider 调用 + 路由 + 缓存/用量委托 (v0.7+ 拆分)。

v0.7+ 拆分: 原 gateway.py (406 行) 拆为:
- ``gateway.py``     (本文件, ~260 行) — ``LLMService`` 类 (构造 / config / provider 解析 /
  4 任务循环 / provider 调用 / 模型+key 解析)
- ``prompts.py``     (~110 行) — 无状态工具: prompt 构造 + LLM 响应解析 + 缓存 key
- ``cache.py`` / ``usage.py`` — 数据面 (DB 投影)

向后兼容: ``from backend.services.ai_hub import llm_service, LLMService,
COST_PER_1M_TOKENS`` 仍可解析 (由 ``__init__.py`` re-export).
v0.8.6 P0-6: ``DEFAULT_SCORE`` 已删除 (审计 E3 假成功), score() 失败返回 None.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx

from backend.config.llm_schema import LLMConfig, ProviderConfig, load_llm_config

from .cache import get_llm_cache, set_llm_cache
from .egress import check_credential_egress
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
from .proxy_bridge import proxy_for as _proxy_for
from .rate_limit import _maybe_record_429, get_rate_limit_tracker, policy_for, wait_for_retry_async
from .route_gate import DEGRADED_FAILURE_RATE, route_gate
from .runtime_support import _llm_semaphore, _provider_key
from .usage import record_llm_call, record_llm_error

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


class LLMService:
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

    # ── Provider 调用 ─────────────────────────────────────────────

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
                    # 2026-09-18 方案 B: pi provider — 子进程 pi -p --mode json,
                    # NDJSON 解析与 agent_bridge 共享 (pi_transport 单点)。
                    # 失败抛异常 → 上方 except 记健康窗口 → fallback 下一 provider。
                    from backend.services.ai_hub.pi_transport import run_pi_print

                    result = await asyncio.to_thread(
                        run_pi_print, prompt, model, cfg.timeout_seconds
                    )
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
            # 2026-09-27 pi 主力化: chat 场景补 pi 通道 — messages 序列化为
            # 单轮 prompt (pi_transport 纯函数), 子进程执行。max_tokens /
            # temperature 为 http provider 语义, pi CLI 不下传; 失败上抛
            # 走 fallback 下一 provider (健康窗口/熔断记账照常)。
            from backend.services.ai_hub.pi_transport import (
                run_pi_print,
                serialize_messages_to_prompt,
            )

            async with _llm_semaphore(cfg, _provider_key(getattr(self, "_config", None), cfg, provider_name)):
                return await asyncio.to_thread(
                    run_pi_print,
                    serialize_messages_to_prompt(messages),
                    model,
                    cfg.timeout_seconds,
                )
        raise ValueError(f"Unsupported provider type for chat: {cfg.type}")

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
