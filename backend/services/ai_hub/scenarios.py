"""三场景模型路由 — deep/light/image (v0.7.4-image).

设计原则: 与 AIService._resolve_api_key / _key_source 同构 (Batch ⑥ 已落),
即四级链 ``env > settings.kv > router > default``。调用方拿到的是
``ScenarioRoute`` 数据类 (scenario/model/endpoint/max_tokens), 不直传 provider 字符串,
避免 ai_hub 内部出现 "model 在哪一层解析" 的认知分裂。

调用路径:
- AIService.evaluate(..., scenario=DEEP) → scenarios.resolve_scenario_model(DEEP)
- LLMService.generate(task="deep_read") → router HEAVY 档 → yaml t3_summary override (S1 落)
- ImageGenerationService.generate(...) → scenarios.resolve_scenario_model(IMAGE)

不在本批: yaml task_overrides 全展开 / 图片存储 / 多模态端到端 (留 v0.7.5+).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any

from backend.logging_config import logger

if TYPE_CHECKING:
    from backend.services.llm.model_router import ModelTier


class Scenario(str, Enum):
    DEEP = "deep"      # 长文深读 / 安全研判 / 多节结构化
    LIGHT = "light"    # 评分 / 分类 / 摘要 / 实体 / 限频热路径
    IMAGE = "image"    # 文生图 / 多模态图理解


@dataclass(frozen=True)
class ScenarioRoute:
    """场景 → 路由的不可变结果。"""
    scenario: Scenario
    model: str
    endpoint: str  # "/chat/completions" | "/v1/images/generations"
    max_tokens: int | None
    # 2026-12-19: provider 随 router 任务配置解析 (此前端点硬编码 sensenova,
    # 当 t1_score 指到 agnes 时会把 agnes 模型发往 sensenova 域名)。
    provider: str = "sensenova"


# 单一兜底表 — 真值链全失败时回退到这里;env/kv/yaml 任意一层成功则覆盖
SCENARIO_DEFAULT_MODEL: dict[Scenario, str] = {
    Scenario.DEEP: "sensenova-6.8-flash",      # 对齐 yaml t3_summary; router 失败时 provider 回落 sensenova
    Scenario.LIGHT: "sensenova-6.8-flash-lite",
    Scenario.IMAGE: "sensenova-u1.6-lite",
}

SCENARIO_ENDPOINT: dict[Scenario, str] = {
    Scenario.DEEP: "/chat/completions",
    Scenario.LIGHT: "/chat/completions",
    Scenario.IMAGE: "/v1/images/generations",
}

SCENARIO_MAX_TOKENS: dict[Scenario, int | None] = {
    Scenario.DEEP: 1100,    # 对齐 deep_read_service.py:37 DEEP_READ_MAX_TOKENS
    Scenario.LIGHT: 600,    # 对齐 service.py:354 (evaluate/gate_detect)
    Scenario.IMAGE: None,   # image_generation 不传 max_tokens
}

# Scenario → router task key (单点表, 新增场景只动这一处)
_SCENARIO_TASK_KEYS: dict[Scenario, str] = {
    Scenario.DEEP: "deep_read",         # router HEAVY 档 → t3_summary
    Scenario.LIGHT: "score",            # router STANDARD 档 → t1_score
    Scenario.IMAGE: "image_generation",  # router IMAGE 档 → image_generation
}


def get_tier_for(scenario: Scenario) -> ModelTier:
    """场景 → router tier (复用 model_router.ModelTier, 单一映射表)。"""
    from backend.services.llm.model_router import ModelTier
    return {
        Scenario.DEEP: ModelTier.HEAVY,
        Scenario.LIGHT: ModelTier.FLASH,
        Scenario.IMAGE: ModelTier.IMAGE,
    }[scenario]


def resolve_scenario_model(
    scenario: Scenario,
    *,
    provider: str | None = None,
    config: Any = None,
) -> ScenarioRoute:
    """四级链: env > settings.kv > router > default (与 AIService._resolve_api_key 同构).

    - env ``HOTSPOT_SCENARIO_{DEEP|LIGHT|IMAGE}_MODEL``: 运维首选, 进程内立即生效
    - settings.kv ``llm.scenario.{scenario}_model``: 用户切换 (S7 settings API 写入)
    - router ``route_model(task_key, config)``: yaml task_overrides 命中 (S1 落)
    - 兜底 ``SCENARIO_DEFAULT_MODEL[scenario]``

    ``provider`` 显式传入时优先，且 model 取该 provider 对应场景档位的模型
    （防止「qiniu 端点 + agnes 模型」这类跨厂商错配）；否则 router 命中用路由
    provider，env/kv 自定义模型按模型名反查 yaml provider（找不到则沿用旧默认
    sensenova — 历史兼容，无法从模型名判定归属）。失败不抛 — 与 _resolve_api_key
    一致, fail-soft 返回 default。
    """
    env_key = f"HOTSPOT_SCENARIO_{scenario.value.upper()}_MODEL"
    explicit_provider = (provider or "").strip() or None
    resolved_provider = explicit_provider or "sensenova"
    explicit_model = (
        _scenario_model_for_provider(scenario, explicit_provider, config)
        if explicit_provider
        else ""
    )
    if env_val := os.environ.get(env_key, "").strip():
        model = explicit_model or env_val
        resolved_provider = explicit_provider or _provider_for_model(model, config)
        logger.debug("scenarios[{}] resolved from env {}={}", scenario.value, env_key, env_val)
    else:
        kv_model = _settings_lookup(scenario)
        if kv_model:
            model = explicit_model or kv_model
            resolved_provider = explicit_provider or _provider_for_model(model, config)
        else:
            model = _router_lookup(scenario, config)
            if model:
                resolved_provider = explicit_provider or _router_provider(scenario, config)
            if explicit_model:
                model = explicit_model

    return ScenarioRoute(
        scenario=scenario,
        model=model or SCENARIO_DEFAULT_MODEL[scenario],
        endpoint=SCENARIO_ENDPOINT[scenario],
        max_tokens=SCENARIO_MAX_TOKENS[scenario],
        provider=resolved_provider or "sensenova",
    )


def _settings_lookup(scenario: Scenario) -> str:
    """settings.kv lookup — 走 SettingsRepository 单点 (Batch ⑥ 同款)。"""
    try:
        from backend.repository.settings_repo import SettingsRepository
        kv = SettingsRepository().get(f"llm.scenario.{scenario.value}_model")
        if isinstance(kv, str) and kv.strip():
            logger.debug("scenarios[{}] resolved from settings.kv: {}", scenario.value, kv)
            return kv.strip()
    except Exception as e:
        logger.debug("scenarios._settings_lookup({}) swallow: {}", scenario.value, e)
    return ""


def _router_lookup(scenario: Scenario, config: Any) -> str:
    """router 路由 — 让 yaml task_overrides 显式 override 生效 (S1 配的 t3_summary / image_generation)。

    关键转换: Scenario 枚举值 (deep/light/image) 必须映射到 router 的 task key
    (image_generation / image_understand), 否则 ``route_model("image")`` 落 STANDARD 兜底。
    """
    try:
        from backend.services.ai_hub import llm_service
        from backend.services.llm.model_router import route_model
        cfg = config or llm_service.config
        routed = route_model(_SCENARIO_TASK_KEYS[scenario], config=cfg)
        if routed:
            return routed[1]
    except Exception as e:
        logger.debug("scenarios._router_lookup({}) fallback: {}", scenario.value, e)
    return SCENARIO_DEFAULT_MODEL[scenario]


def _router_provider(scenario: Scenario, config: Any) -> str:
    """router 命中时的 provider (与 `_router_lookup` 同一次路由口径)。"""
    try:
        from backend.services.ai_hub import llm_service
        from backend.services.llm.model_router import route_model
        cfg = config or llm_service.config
        routed = route_model(_SCENARIO_TASK_KEYS[scenario], config=cfg)
        if routed and routed[0]:
            return routed[0]
    except Exception as e:
        logger.debug("scenarios._router_provider({}) fallback: {}", scenario.value, e)
    return "sensenova"


_SCENARIO_MODEL_ATTR: dict[Scenario, tuple[str, ...]] = {
    Scenario.DEEP: ("summary", "score"),
    Scenario.LIGHT: ("score",),
    Scenario.IMAGE: ("image", "score"),
}


def _scenario_model_for_provider(scenario: Scenario, provider: str, config: Any) -> str:
    """显式 provider 时取该 provider 的场景档位模型（yaml models.summary/score/image）。"""
    try:
        from backend.services.ai_hub import llm_service
        cfg = config or llm_service.config
        if cfg is not None:
            pcfg = cfg.providers.get(provider)
            if pcfg is not None:
                for attr in _SCENARIO_MODEL_ATTR[scenario]:
                    model = (getattr(pcfg.models, attr, "") or "").strip()
                    if model:
                        return model
    except Exception as e:
        logger.debug("scenarios._scenario_model_for_provider({}) fallback: {}", scenario.value, e)
    return ""


def _provider_for_model(model: str, config: Any) -> str:
    """env/kv 自定义模型 → 按 yaml provider 模型声明反查归属 (无命中回落 sensenova)。

    2026-12-19: 此前 env/kv 分支固定 provider=sensenova，设置 agnes 模型会被发往
    sensenova 端点；反查让自定义模型仍落到正确厂商域名。
    """
    target = (model or "").strip()
    if not target:
        return "sensenova"
    try:
        from backend.services.ai_hub import llm_service
        cfg = config or llm_service.config
        if cfg is not None:
            for name, pcfg in cfg.providers.items():
                models = pcfg.models
                declared = {
                    models.score, models.tag, models.ner,
                    models.summary, models.chunk_summary, models.image,
                }
                if target in declared:
                    return name
    except Exception as e:
        logger.debug("scenarios._provider_for_model({}) fallback: {}", target, e)
    return "sensenova"


__all__ = [
    "SCENARIO_DEFAULT_MODEL",
    "SCENARIO_ENDPOINT",
    "SCENARIO_MAX_TOKENS",
    "Scenario",
    "ScenarioRoute",
    "get_tier_for",
    "resolve_scenario_model",
]
