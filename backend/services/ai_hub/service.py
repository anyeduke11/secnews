"""ai_hub/service.py — AIService 集中式 AI 编排 (v0.7 Step 2 拆分自 tasks.py)。

原 ``backend/services/ai_hub/tasks.py`` (412 行) 拆为:
- ``service.py`` (本文件, ~290 行) — ``AIService`` 整个类 (评价/门禁/限频/缓存/用量)
- ``tasks.py`` (剩余 ~80 行) — 评价辅助 (_eval_prompt / _parse_* / _est_tokens) + ``evaluate_article`` 入口

向后兼容: ``from backend.services.ai_hub import AIService, ai_service`` 仍可解析
(由 ``__init__.py`` re-export 统一暴露).
"""
from __future__ import annotations

import logging
import time
from collections import deque
from typing import ClassVar

import httpx

from backend.logging_config import logger as _logger
from backend.services.ai_hub.cache import get_ai_cache, set_ai_cache
from backend.services.ai_hub.egress import check_credential_egress
from backend.services.ai_hub.gateway import llm_service
from backend.services.ai_hub.proxy_bridge import proxy_for as _proxy_for
from backend.services.ai_hub.rate_limit import (
    get_rate_limit_tracker,
    policy_for,
    wait_for_retry_sync,
)

log = logging.getLogger("hotspot.ai_hub")


# Prompt 常量 — AIService._call_sensenova_detect / _call_ollama_detect 使用
_DETECT_SYSTEM = (
    "你是一名内容质量审查员。判断下面的资讯是否为AI批量生成的低信息密度内容"
    "或营销软文。只输出一个0到1的数字（1=极可能AI生成/软文，0=真实高信息密度），"
    "不要输出任何其他文字。"
)


class AIService:
    """集中式 AI 服务：凭据 / 缓存 / 限频 / 调用统一管理。

    v0.6 P0-⑥ 双引擎收敛：provider 定义（base_url / 模型 / api_key_env）
    与 LLMService 共用 ``config/llm.yaml`` 单一来源（经 ``llm_service.config``）。
    ``FALLBACK_*`` 常量仅在配置缺失/未声明该 provider 时兜底，取值与
    收敛前的硬编码一致，保证无配置环境行为不变。
    """

    # 采集热路径限频: 预算迁移 config (v0.8.7 P3-D, DEV-0290) —
    # 旧常量 6/60s (商汤免费 rpm 时代) 在采集爆发期全限频 (t24: 398/24h),
    # 现 gate 走付费 flash-lite → 默认 20/60s, env HOTSPOT_GATE_RATE_MAX/WINDOW_S 可调。
    GATE_RATE_WINDOW_S = 60
    GATE_RATE_MAX = 20

    # 无 llm.yaml 或 provider 未声明时的历史兜底值
    FALLBACK_BASE_URLS: ClassVar[dict[str, str]] = {
        "sensenova": "https://token.sensenova.cn/v1",
        "ollama": "http://127.0.0.1:11434",
    }
    FALLBACK_EVAL_MODELS: ClassVar[dict[str, str]] = {
        "sensenova": "sensenova-6.8-flash-lite",
        "ollama": "qwen2.5:7b",
    }
    # A-1 (FULLSITE_AUDIT 2026-12-05, P0-1): evaluate/gate_detect 仅支持
    # OpenAI 兼容 /chat/completions 的 provider。未在名单内的一律 ok:false,
    # 不再回退到 sensenova 端点 (否则会拿 A 家 key 打 B 家域名, 即凭据跨域泄漏)。
    EVAL_SUPPORTED_PROVIDERS: ClassVar[frozenset[str]] = frozenset(
        {"sensenova", "agnes", "qiniu", "openai", "qwen", "ollama"}
    )
    # 401/403 连续失败熔断 (A-1): 达到阈值后冷却 AUTH_COOLDOWN_S 秒不再出站。
    AUTH_FAIL_THRESHOLD = 3
    AUTH_COOLDOWN_S = 600

    def __init__(self) -> None:
        self._gate_calls: deque[float] = deque(maxlen=128)
        self._auth_fail: dict[str, int] = {}
        self._auth_open_until: dict[str, float] = {}

    # ------------------------------------------------------------------
    # provider / 凭据（llm.yaml 单一来源 + env 覆盖）
    # ------------------------------------------------------------------
    @staticmethod
    def _provider_cfg(name: str):
        """取共享 LLMConfig 中 provider 定义；无配置或未声明时返回 None。"""
        cfg = llm_service.config
        if cfg is None:
            return None
        return cfg.providers.get(name)

    @classmethod
    def _base_url(cls, provider: str) -> str:
        """chat 端点 base（不含路径后缀；openai 系拼 /chat/completions）。

        安全约束（2026-12-19 复核）：只有明确声明过的 provider 才允许回退到
        历史常量；未声明或 base_url 为空的非 ollama provider 直接抛错，
        绝不默认落到 sensenova/openai 等其他厂商端点（防跨域凭据泄漏）。
        """
        pcfg = cls._provider_cfg(provider)
        if pcfg is not None:
            if pcfg.base_url:
                return pcfg.base_url.rstrip("/")
            if provider == "ollama":
                return cls.FALLBACK_BASE_URLS["ollama"]
            raise ValueError(f"provider {provider!r} 未配置 base_url，拒绝回退到其他厂商端点")
        legacy = cls.FALLBACK_BASE_URLS.get(provider)
        if legacy:
            return legacy
        raise ValueError(f"provider {provider!r} 未在 llm.yaml 声明且无历史 base_url")

    @classmethod
    def _eval_model(cls, provider: str) -> str:
        """evaluate / gate_detect 所用模型（未声明时返回空串，不冒用他家模型）。"""
        pcfg = cls._provider_cfg(provider)
        if pcfg is not None:
            return pcfg.models.score
        return cls.FALLBACK_EVAL_MODELS.get(provider, "")

    @classmethod
    def _api_key_env_name(cls, provider: str) -> str | None:
        """provider → 密钥环境变量名；未声明且非 sensenova 时返回 None。

        2026-12-19 复核：此前缺 api_key_env 时一律读 SENSENOVA_API_KEY，
        可能把 SenseNova key 发往其他厂商域名；现在未知 provider 不借用他家 key。
        """
        pcfg = cls._provider_cfg(provider)
        if pcfg is not None:
            if pcfg.api_key_env:
                return pcfg.api_key_env
            return "SENSENOVA_API_KEY" if provider == "sensenova" else None
        return "SENSENOVA_API_KEY" if provider == "sensenova" else None

    @classmethod
    def _request_extras(cls, provider: str) -> dict:
        """provider 的扩展请求体 (如 sensenova 关 thinking / agnes 关思考)。

        2026-12-19: 此前仅 gateway 应用 extra_request_body; AIService 直调的
        evaluate/gate_detect 漏掉此字段 → sensenova 推理吃光 max_tokens。
        """
        pcfg = cls._provider_cfg(provider)
        if pcfg is None or not pcfg.extra_request_body:
            return {}
        return dict(pcfg.extra_request_body)

    @staticmethod
    def _resolve_provider() -> str:
        """v0.7 Batch 2: 四级优先级 — env > settings.kv > router > default。

        三级链 (env/router/default) 是 ``test_s4_1_model_router`` 既有断言的
        硬约束。Batch 2 把 settings.kv 插在 env 之后、router 之前 — 当前端
        切换过 ``llm.default_provider`` 时覆盖 env, 当未切换时退回 env。
        这符合 PRD §5.3 "用户切换 > 运维默认"。

        不读 ``quality.llm_provider``: 那是 QualityRules 死字段 (v4.4 起
        ai_hub 不接), 仍由 ``PUT /api/quality/rules`` 维护。
        """
        import os
        env = os.environ.get("AI_PROVIDER")
        if env:
            return env

        # v0.7 Batch 2: settings.kv "llm.default_provider" 覆盖 (env 之后)
        try:
            from backend.repository.settings_repo import SettingsRepository
            kv_provider = SettingsRepository().get("llm.default_provider")
            if isinstance(kv_provider, str) and kv_provider.strip():
                return kv_provider.strip()
        except Exception as e:
            log.debug(f"_resolve_provider settings.kv fallback: {e}")

        try:
            from backend.services.llm.model_router import route_model
            # AIService 的 evaluate/gate_detect 是标准分析档; router 推荐最稳的 provider
            routed = route_model("evaluate", config=llm_service.config)
            if routed and routed[0]:
                return routed[0]
        except Exception as e:
            log.debug(f"AIService._resolve_provider router fallback: {e}")
        cfg = llm_service.config
        return cfg.default_provider if cfg is not None else "sensenova"

    @staticmethod
    def _config_source() -> str:
        """v0.7 Batch 2: 解析路径打标 (env|settings|router|default)。

        与 :meth:`_resolve_provider` 走同一路径, 但返回来源而非 provider 名;
        调用方写入 ``record_llm_call(config_source=...)``, 看板可按来源
        聚合 (例: 用户切换过几次 / 当前生效比例)。

        不抛 — 任一层失败回退到下一层, 与 ``_resolve_provider`` 等价。
        settings.kv 的非字符串值 (typo 写入 list/dict) **不算** settings 命中,
        因为 resolver 不会接受它, 故打标与解析保持一致。
        """
        import os
        if os.environ.get("AI_PROVIDER"):
            return "env"
        try:
            from backend.repository.settings_repo import SettingsRepository
            kv_provider = SettingsRepository().get("llm.default_provider")
            if isinstance(kv_provider, str) and kv_provider.strip():
                return "settings"
        except Exception:  # noqa: S110  # 单一来源查询失败继续尝试下一来源, 兜底 default
            pass
        try:
            from backend.services.llm.model_router import route_model
            if route_model("evaluate", config=llm_service.config):
                return "router"
        except Exception:  # noqa: S110  # router 探测失败继续尝试, 兜底 default
            pass
        return "default"

    @staticmethod
    def provider_health() -> dict:
        """v0.8.1 Day 3: 全 provider 健康度快照 (窗口 + breaker 状态)。

        供 /api/observability/llm/health (Day 4) 与运维诊断消费; 失败返回空 dict
        (观测不可拖垮业务)。数据源自 ProviderHealth 单例 — gateway 与
        image_service 的真实调用结果都已回写 (PRD §2.2 数据闭环)。
        """
        try:
            from backend.services.ai_hub.provider_health import get_provider_health
            return get_provider_health().snapshot_all()
        except Exception:
            return {}

    def _resolve_api_key(self, provider: str | None = None) -> str:
        """**env-only** 解析 provider API key (2026-11-19 密钥域退役后)。

        与 :meth:`_resolve_provider` 同源 (provider 名取一处):
        1. ``os.environ[api_key_env]`` — 唯一来源 (env 永不落库/永不轮换)
        2. ``""`` — fail-soft, env 未设即无 key (调用方通常已 ``available()`` 守住)
        """
        import os
        p = provider or self._resolve_provider()
        env_name = self._api_key_env_name(p)
        return os.environ.get(env_name, "") if env_name else ""

    def _key_source(self, provider: str | None = None) -> str:
        """解析路径打标 (env|none) — 2026-11-19 起仅 env 一个来源。

        与 :meth:`_resolve_api_key` 走同一路径, 但不取明文 — 仅返回来源
        标签, 供 ``llm_usage_log.key_source`` 列写入。
        """
        import os
        p = provider or self._resolve_provider()
        env_name = self._api_key_env_name(p)
        return "env" if env_name and os.environ.get(env_name, "") else "none"

    @staticmethod
    def _ollama_up(timeout: float = 1.0) -> bool:
        import urllib.request
        base = AIService._base_url("ollama")
        try:
            with urllib.request.urlopen(
                f"{base}/api/tags", timeout=timeout
            ):
                return True
        except Exception:
            return False

    @staticmethod
    def _is_auth_error(exc: Exception) -> bool:
        """401/403 判定 (A-1 熔断只对凭据类失败计数)。"""
        return (
            isinstance(exc, httpx.HTTPStatusError)
            and exc.response is not None
            and exc.response.status_code in (401, 403)
        )

    def _auth_blocked(self, provider: str) -> bool:
        return time.monotonic() < self._auth_open_until.get(provider, 0.0)

    def _rate_limit_blocked(self, provider: str) -> bool:
        """429 冷却期快速失败 (拒绝 ≠ 失败, 只计 skipped 不计健康窗口)。"""
        tracker = get_rate_limit_tracker()
        if tracker.is_cooling_down(provider):
            tracker.mark_skipped(provider)
            return True
        return False

    def _note_auth_failure(self, provider: str) -> None:
        """累计连续凭据失败; 达阈值则熔断冷却并告警。"""
        n = self._auth_fail.get(provider, 0) + 1
        self._auth_fail[provider] = n
        if n >= self.AUTH_FAIL_THRESHOLD:
            self._auth_fail.pop(provider, None)
            self._auth_open_until[provider] = time.monotonic() + self.AUTH_COOLDOWN_S
            _logger.error(
                "ai auth circuit OPEN for provider={} after {} consecutive 401/403; "
                "cooldown {}s — 请检查 {} 对应的 API key",
                provider, n, self.AUTH_COOLDOWN_S, provider,
            )

    def _note_auth_success(self, provider: str) -> None:
        self._auth_fail.pop(provider, None)

    def available(self, provider: str | None = None) -> bool:
        """provider 是否就绪 (含 A-1 熔断态)。"""
        p = provider or self._resolve_provider()
        if self._auth_blocked(p):
            return False
        if p == "ollama":
            return self._ollama_up()
        return bool(self._resolve_api_key(p))

    # ------------------------------------------------------------------
    # 限频（供采集热路径门禁用）
    # ------------------------------------------------------------------
    def _gate_budget(self) -> tuple[int, int]:
        """限频预算 (max, window_s) — config 真值优先, 类常量兜底 (P3-D)。"""
        try:
            from backend.config import config

            return int(config.gate_rate_max), int(config.gate_rate_window_s)
        except Exception:
            return self.GATE_RATE_MAX, self.GATE_RATE_WINDOW_S

    def gate_rate_allowed(self) -> bool:
        max_calls, window_s = self._gate_budget()
        now = time.monotonic()
        while self._gate_calls and \
                now - self._gate_calls[0] > window_s:
            self._gate_calls.popleft()
        return len(self._gate_calls) < max_calls

    def gate_rate_mark(self) -> None:
        self._gate_calls.append(time.monotonic())

    # ------------------------------------------------------------------
    # 能力：提炼关键内容 + 质量评分（用户保留的唯一 LLM 功能）
    # ------------------------------------------------------------------
    def evaluate(
        self,
        content: str,
        *,
        title: str = "",
        provider: str | None = None,
        api_key: str | None = None,
        timeout: float = 20.0,
        model: str | None = None,
    ) -> dict:
        """用大模型评价文章质量并提炼关键内容。

        ``model`` 可选覆盖（2026-12-19：场景路由 deep/light 把 router 模型透传到
        实际出站请求；None = provider 的 score 档）。返回
        { ok, provider, quality_score(0-10), verdict, key_points, summary }。
        失败时 ok=False + error（不静默降级，便于人工复核/测试）。
        """
        p = provider or self._resolve_provider()
        key = api_key if api_key is not None else self._resolve_api_key(p)
        effective_model = model or self._eval_model(p)

        # 缓存 (复用 tasks._cache_key 避免重复定义); 缓存键必须区分 provider 与
        # 实际生效 model（含默认档位：热重载换模型后不能命中旧缓存）
        from backend.services.ai_hub.tasks import _cache_key, _est_tokens
        cache_key = _cache_key("eval", f"{title}|{content}|{p}|{effective_model}")
        if self._cache_get(cache_key) is not None:
            return self._cache_get(cache_key)

        # A-1: 不支持 OpenAI 兼容协议的 provider 直接失败, 绝不落到 sensenova 端点
        if p not in self.EVAL_SUPPORTED_PROVIDERS:
            self._record(p, "", "evaluate", ok=False,
                         error="provider_unsupported", scene="evaluate_article",
                         config_source=self._config_source(), key_source="none")
            return {"ok": False, "provider": p, "error": "provider_unsupported"}
        if self._auth_blocked(p):
            self._record(p, effective_model, "evaluate", ok=False,
                         error="auth_circuit_open", scene="evaluate_article",
                         config_source=self._config_source(),
                         key_source=self._key_source(p))
            return {"ok": False, "provider": p, "error": "auth_circuit_open"}
        if self._rate_limit_blocked(p):
            # 429 冷却期拒绝：只记 skipped 计数，不写 llm_usage_log 失败行，
            # 避免拒绝反过来恶化 7d/24h 失败率（与 route_gate / image_service 口径一致）。
            return {"ok": False, "provider": p, "error": "rate_limit_cooldown"}

        try:
            t0 = time.monotonic()
            if p == "ollama":
                result = self._call_ollama_eval(title, content, timeout, model=model)
            else:
                result = self._call_sensenova_eval(
                    title, content, key, timeout, provider=p, model=model
                )
            self._note_auth_success(p)
        except Exception as e:
            if self._is_auth_error(e):
                self._note_auth_failure(p)
            self._record(p, effective_model, "evaluate",
                         ok=False, error=f"{type(e).__name__}: {e}",
                         latency_ms=(time.monotonic() - t0) * 1000,
                         scene="evaluate_article",
                         config_source=self._config_source(),
                         key_source=self._key_source(p))
            _logger.warning("ai evaluate failed ({}): {}: {}", p, type(e).__name__, e)
            return {"ok": False, "provider": p, "error": f"{type(e).__name__}: {str(e)[:300]}"}

        result["ok"] = True
        result["provider"] = result.get("provider", p)
        self._cache_set(cache_key, result)
        self._record(p, effective_model, "evaluate",
                     ok=True,
                     prompt=f"{title}\n{content}",
                     response=result.get("summary", ""),
                     total_tokens=_est_tokens(f"{title}{content}"),
                     latency_ms=(time.monotonic() - t0) * 1000,
                     scene="evaluate_article",
                     config_source=self._config_source(),
                     key_source=self._key_source(p))
        return result

    def gate_detect(
        self, title: str, summary: str,
        provider: str | None = None, api_key: str | None = None,
        timeout: float = 8.0,
    ) -> float | None:
        """门禁专用 AI 概率（0..1），带限频；超限/失败返回 None（fail-open）。

        v0.8.6 P2-1 (G2①): 三类 None 路径 (provider 不可用 / 限频 / 调用异常)
        与成功路径全部经 _record 落 llm_usage_log 显式 outcome (ok + error 语义),
        维持 fail-open 放行不变 (P0-12 裁决) 但失败可见可数 —— 对照审计
        ~1,006 次/日静默 WARNING 基线; 场景聚合查 /api/llm/status
        observability.success_stats.fails_by_scene_24h。
        """
        t0 = time.monotonic()
        p = provider or self._resolve_provider()
        # A-1: 与 evaluate 同一路由闸 — 不支持/熔断态不出站
        if p not in self.EVAL_SUPPORTED_PROVIDERS:
            self._record(p, "", "gate_detect", ok=False,
                         error="provider_unsupported", scene="gate_detect",
                         config_source=self._config_source(), key_source="none")
            return None
        if self._auth_blocked(p):
            self._record(p, self._eval_model(p), "gate_detect", ok=False,
                         error="auth_circuit_open", scene="gate_detect",
                         config_source=self._config_source(),
                         key_source=self._key_source(p))
            return None
        if self._rate_limit_blocked(p):
            # 同 evaluate：冷却拒绝不写失败调用行，避免延长自身排除窗口。
            return None
        if not self.available(p):
            self._record(p, self._eval_model(p), "gate_detect", ok=False,
                         error="provider_unavailable", scene="gate_detect",
                         config_source=self._config_source(),
                         key_source=self._key_source(p))
            return None
        # 商汤付费：限频；ollama 本地免费不限。
        if p != "ollama" and not self.gate_rate_allowed():
            self._record(p, self._eval_model(p), "gate_detect", ok=False,
                         error="rate_limited", scene="gate_detect",
                         config_source=self._config_source(),
                         key_source=self._key_source(p))
            return None
        key = api_key if api_key is not None else self._resolve_api_key(p)
        try:
            if p == "ollama":
                self.gate_rate_mark()
                score = self._call_ollama_detect(title, summary, timeout)
            else:
                self.gate_rate_mark()
                score = self._call_sensenova_detect(
                    title, summary, key, timeout, provider=p
                )
            self._note_auth_success(p)
        except Exception as e:
            if self._is_auth_error(e):
                self._note_auth_failure(p)
            self._record(p, self._eval_model(p), "gate_detect", ok=False,
                         error=f"{type(e).__name__}: {e}",
                         latency_ms=(time.monotonic() - t0) * 1000,
                         scene="gate_detect",
                         config_source=self._config_source(),
                         key_source=self._key_source(p))
            _logger.warning("ai gate-detect failed ({}): {}: {}", p, type(e).__name__, e)
            return None
        self._record(p, self._eval_model(p), "gate_detect", ok=True,
                     prompt=f"{title}\n{summary}", response=str(score),
                     latency_ms=(time.monotonic() - t0) * 1000,
                     scene="gate_detect",
                     config_source=self._config_source(),
                     key_source=self._key_source(p))
        return score

    async def generate_text(
        self,
        messages: list[dict],
        *,
        task: str = "chat",
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float | None = None,
        cancel_event=None,
    ) -> str:
        """v1.0 T10: AIService 多消息 chat 入口 (透传 tool 消息)。

        与 ``evaluate`` (单 prompt 评分) / ``gate_detect`` (限频检测) 区别:
          - 输入是完整 messages 列表, 含 ``role=tool`` 项原样下发;
          - 用于 dsh/pi 上线后的 tool-capable ai_hub 路径
            (PRD §6 A2: "tool result 可往返")。
        实现 = 委托 ``LLMService.chat`` (gateway.py), 本方法只做签名适配
        与 provider/timeout 解析。
        """
        return await llm_service.chat(
            messages,
            task=task, model=model,
            max_tokens=max_tokens, temperature=temperature,
            cancel_event=cancel_event,
        )

    # ------------------------------------------------------------------
    # 商汤日日新 / ollama 调用
    # ------------------------------------------------------------------
    def _call_sensenova_eval(
        self, title: str, content: str, key: str, timeout: float,
        provider: str = "sensenova", model: str | None = None,
    ) -> dict:
        from backend.services.ai_hub.tasks import _eval_prompt, _parse_eval_json
        # A-1: base_url / model 按解析出的 provider 取, 不再硬编码 sensenova
        base_url = self._base_url(provider)
        # C3: 凭据出站前过代码侧白名单 (base_url 可被同步包写入 llm.yaml, E2)
        check_credential_egress(base_url)
        prompt = _eval_prompt(title, content)
        url = base_url + "/chat/completions"
        payload = {
            "model": model or self._eval_model(provider),
            "messages": [{"role": "user", "content": prompt}],
            "stream": False, "temperature": 0.2, "max_tokens": 600,
        }
        payload.update(self._request_extras(provider))
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

        pcfg = self._provider_cfg(provider)
        tracker = get_rate_limit_tracker()
        deadline = time.monotonic() + timeout
        for attempt in range(policy_for(pcfg).max_retries + 1):
            token = tracker.begin_request(provider)
            timeout_left = max(0.1, deadline - time.monotonic())
            with httpx.Client(timeout=timeout_left, proxy=_proxy_for(url)) as client:
                resp = client.post(url, json=payload, headers=headers)
            if not wait_for_retry_sync(
                provider, resp, attempt, pcfg, raise_on_error=True,
                token=token, deadline=deadline,
            ):
                break
        data = resp.json()
        raw = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
        return _parse_eval_json(raw, provider=provider)

    def _call_ollama_eval(
        self, title: str, content: str, timeout: float, model: str | None = None,
    ) -> dict:
        from backend.services.ai_hub.tasks import _eval_prompt, _parse_eval_json
        prompt = _eval_prompt(title, content)
        url = self._base_url("ollama") + "/api/chat"
        payload = {
            "model": model or self._eval_model("ollama"),
            "messages": [{"role": "user", "content": prompt}],
            "stream": False, "temperature": 0.2, "options": {"num_predict": 600},
        }
        with httpx.Client(timeout=timeout, proxy=_proxy_for(url)) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        raw = (data.get("message") or {}).get("content", "") or ""
        return _parse_eval_json(raw, provider="ollama")

    def _call_sensenova_detect(
        self, title: str, summary: str, key: str, timeout: float,
        provider: str = "sensenova",
    ) -> float:
        from backend.services.ai_hub.tasks import _parse_score01
        # A-1: base_url / model 按解析出的 provider 取, 不再硬编码 sensenova
        base_url = self._base_url(provider)
        # C3: 凭据出站前过代码侧白名单 (base_url 可被同步包写入 llm.yaml, E2)
        check_credential_egress(base_url)
        text = f"标题：{title}\n摘要：{summary}"
        url = base_url + "/chat/completions"
        payload = {
            "model": self._eval_model(provider),
            "messages": [
                {"role": "system", "content": _DETECT_SYSTEM},
                {"role": "user", "content": text},
            ],
            "stream": False, "temperature": 0.0, "max_tokens": 8,
        }
        payload.update(self._request_extras(provider))
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}

        pcfg = self._provider_cfg(provider)
        tracker = get_rate_limit_tracker()
        deadline = time.monotonic() + timeout
        for attempt in range(policy_for(pcfg).max_retries + 1):
            token = tracker.begin_request(provider)
            timeout_left = max(0.1, deadline - time.monotonic())
            with httpx.Client(timeout=timeout_left, proxy=_proxy_for(url)) as client:
                resp = client.post(url, json=payload, headers=headers)
            if not wait_for_retry_sync(
                provider, resp, attempt, pcfg, raise_on_error=True,
                token=token, deadline=deadline,
            ):
                break
        data = resp.json()
        raw = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
        return _parse_score01(raw)

    def _call_ollama_detect(self, title: str, summary: str, timeout: float) -> float:
        from backend.services.ai_hub.tasks import _parse_score01
        text = f"标题：{title}\n摘要：{summary}"
        url = self._base_url("ollama") + "/api/chat"
        payload = {
            "model": self._eval_model("ollama"),
            "messages": [
                {"role": "system", "content": _DETECT_SYSTEM},
                {"role": "user", "content": text},
            ],
            "stream": False, "temperature": 0.0, "options": {"num_predict": 8},
        }
        with httpx.Client(timeout=timeout, proxy=_proxy_for(url)) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        raw = (data.get("message") or {}).get("content", "") or ""
        return _parse_score01(raw)

    # ------------------------------------------------------------------
    # 向后兼容：旧版 _cache_get/_cache_set 方法签名
    # (测试 monkeypatch 仍通过 ai_service 实例调用)
    # ------------------------------------------------------------------
    def _cache_get(self, key: str) -> dict | None:
        return get_ai_cache(key)

    def _cache_set(self, key: str, value: dict) -> None:
        set_ai_cache(key, value)

    def _usage(
        self, provider: str, model: str, task: str, tokens: int, cost: float,
    ) -> None:
        """[deprecated v0.7 Batch 1] 旧接口, 保留签名兼容旧测试桩 (lambda *a)。

        推荐改用 :meth:`_record` (新统一入口)。本方法内部直接转发到
        record_llm_call 保证旧链路不破。
        """
        from .usage import record_llm_call
        record_llm_call(
            provider=provider, model=model, task=task,
            total_tokens=int(tokens), cost_usd=float(cost),
            ok=True, scene="legacy_ai_usage",
        )

    def _record(
        self,
        provider: str,
        model: str,
        task: str,
        *,
        ok: bool,
        error: str | None = None,
        prompt: str | None = None,
        response: str | None = None,
        total_tokens: int | None = None,
        cost_usd: float | None = None,
        latency_ms: float = 0.0,
        scene: str | None = None,
        config_source: str | None = None,
        key_source: str | None = None,
    ) -> None:
        """v0.7 Batch 1: AIService 内部 record_llm_call 薄包装 (避免每个调用
        点重复 import)。参数语义与 usage.record_llm_call 一致 (见该处文档)。
        """
        from .usage import record_llm_call
        record_llm_call(
            provider=provider, model=model, task=task,
            ok=ok, error=error, prompt=prompt, response=response,
            total_tokens=total_tokens, cost_usd=cost_usd,
            latency_ms=latency_ms, scene=scene,
            config_source=config_source, key_source=key_source,
        )

    def _default_provider(self) -> str:
        """当前解析后的 default provider 名 (用于 config_source 判定)。

        返回值供 :meth:`_record` 调用方作为 "default" 源判定基准。
        AIService 不持 LLMConfig, 借 gateway.llm_service.config 间接读。
        """
        try:
            cfg = llm_service.config
            return cfg.default_provider if cfg else "sensenova"
        except Exception:
            return "sensenova"


# 全局单例
ai_service = AIService()


# Re-export 提示常量供 tasks.py 复用
__all__ = ["_DETECT_SYSTEM", "AIService", "ai_service"]
