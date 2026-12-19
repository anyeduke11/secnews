"""S2 验证 — scenarios.py 四级链解析 (v0.7.4-image).

四级链 (与 AIService._resolve_api_key 同构):
1. env HOTSPOT_SCENARIO_{DEEP|LIGHT|IMAGE}_MODEL
2. settings.kv 'llm.scenario.{scenario}_model'
3. router (yaml task_overrides 命中, S1 落)
4. SCENARIO_DEFAULT_MODEL 兜底
"""
from __future__ import annotations

from unittest.mock import patch

from backend.services.ai_hub.scenarios import (
    SCENARIO_DEFAULT_MODEL,
    SCENARIO_ENDPOINT,
    SCENARIO_MAX_TOKENS,
    Scenario,
    ScenarioRoute,
    get_tier_for,
    resolve_scenario_model,
)


def test_env_overrides_settings_and_router(monkeypatch):
    """env 命中 → 最高优先级。"""
    monkeypatch.setenv("HOTSPOT_SCENARIO_DEEP_MODEL", "env-test-model")
    # 即使 mock 后续链全部返回别的, env 应胜
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value="kv-model"
    ), patch(
        "backend.services.ai_hub.scenarios._router_lookup", return_value="router-model"
    ):
        route = resolve_scenario_model(Scenario.DEEP)
    assert route.model == "env-test-model"


def test_settings_kv_overrides_router(monkeypatch):
    """env 未设 + kv 设了 → kv 胜, router 不被问。"""
    monkeypatch.delenv("HOTSPOT_SCENARIO_LIGHT_MODEL", raising=False)
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value="kv-light"
    ) as mock_kv, patch(
        "backend.services.ai_hub.scenarios._router_lookup"
    ) as mock_router:
        route = resolve_scenario_model(Scenario.LIGHT)
    assert route.model == "kv-light"
    assert mock_kv.called
    assert not mock_router.called, "kv 命中后 router 不应被问"


def test_router_lookup_when_no_env_no_kv(monkeypatch):
    """env 未设 + kv 空 → router 命中 (yaml task_overrides, S1 落 sensenova-6.8-flash)."""
    monkeypatch.delenv("HOTSPOT_SCENARIO_DEEP_MODEL", raising=False)
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value=""
    ), patch(
        "backend.services.ai_hub.scenarios._router_lookup", return_value="sensenova-6.8-flash"
    ):
        route = resolve_scenario_model(Scenario.DEEP)
    assert route.model == "sensenova-6.8-flash"


def test_default_when_all_fail(monkeypatch):
    """全部失败 → SCENARIO_DEFAULT_MODEL 兜底 (三场景均为 sensenova 当前可用模型)。"""
    for scenario in (Scenario.DEEP, Scenario.LIGHT, Scenario.IMAGE):
        monkeypatch.delenv(f"HOTSPOT_SCENARIO_{scenario.value.upper()}_MODEL", raising=False)
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value=""
    ), patch(
        "backend.services.ai_hub.scenarios._router_lookup", return_value=""
    ):
        deep = resolve_scenario_model(Scenario.DEEP)
        light = resolve_scenario_model(Scenario.LIGHT)
        image = resolve_scenario_model(Scenario.IMAGE)
    assert deep.model == SCENARIO_DEFAULT_MODEL[Scenario.DEEP] == "sensenova-6.8-flash"
    assert light.model == SCENARIO_DEFAULT_MODEL[Scenario.LIGHT] == "sensenova-6.8-flash-lite"
    assert image.model == SCENARIO_DEFAULT_MODEL[Scenario.IMAGE] == "sensenova-u1.5-lite"
    assert {deep.provider, light.provider, image.provider} == {"sensenova"}


def test_router_provider_follows_yaml(monkeypatch):
    """2026-12-19: scenario 路由除 model 外还解析 provider (t1_score→agnes)。"""
    monkeypatch.delenv("HOTSPOT_SCENARIO_LIGHT_MODEL", raising=False)
    monkeypatch.delenv("HOTSPOT_SCENARIO_DEEP_MODEL", raising=False)
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value=""
    ):
        light = resolve_scenario_model(Scenario.LIGHT)
        deep = resolve_scenario_model(Scenario.DEEP)
    from backend.config.llm_schema import load_llm_config

    cfg = load_llm_config()
    assert cfg is not None and cfg.task_overrides is not None
    assert light.provider == cfg.task_overrides["t1_score"].provider
    assert light.model == cfg.task_overrides["t1_score"].model
    assert deep.provider == cfg.task_overrides["t3_summary"].provider
    assert deep.model == cfg.task_overrides["t3_summary"].model


def test_env_model_override_resolves_provider_by_model(monkeypatch):
    """2026-12-19: env/kv 自定义模型也按模型归属选 provider，不写死 sensenova。"""
    from backend.config.llm_schema import load_llm_config

    cfg = load_llm_config()
    agnes_model = cfg.providers["agnes"].models.score
    monkeypatch.setenv("HOTSPOT_SCENARIO_LIGHT_MODEL", agnes_model)
    route = resolve_scenario_model(Scenario.LIGHT)
    assert route.model == agnes_model
    assert route.provider == "agnes"
    # 显式 provider 参数优先于模型反查，且 model 配对到该 provider 的场景档位
    explicit = resolve_scenario_model(Scenario.LIGHT, provider="qiniu")
    assert explicit.provider == "qiniu"
    assert explicit.model == cfg.providers["qiniu"].models.score
    # 未声明模型保持旧默认 sensenova（向后兼容）
    monkeypatch.setenv("HOTSPOT_SCENARIO_LIGHT_MODEL", "unknown-model-xyz")
    assert resolve_scenario_model(Scenario.LIGHT).provider == "sensenova"



def test_explicit_provider_pairs_with_its_own_scenario_model(monkeypatch):
    """显式 provider + scenario 时 model 必须来自该 provider（防跨厂商模型错配）。"""
    from backend.config.llm_schema import load_llm_config

    cfg = load_llm_config()
    monkeypatch.setenv("HOTSPOT_SCENARIO_LIGHT_MODEL", cfg.providers["agnes"].models.score)
    q = resolve_scenario_model(Scenario.LIGHT, provider="qiniu")
    assert q.provider == "qiniu"
    assert q.model == cfg.providers["qiniu"].models.score
    a = resolve_scenario_model(Scenario.DEEP, provider="agnes")
    assert a.provider == "agnes"
    assert a.model == cfg.providers["agnes"].models.summary


def test_image_endpoint_is_images_generations():
    """IMAGE 场景 endpoint 是 /v1/images/generations (与 chat 分开)."""
    assert SCENARIO_ENDPOINT[Scenario.IMAGE] == "/v1/images/generations"
    assert SCENARIO_ENDPOINT[Scenario.DEEP] == "/chat/completions"
    assert SCENARIO_ENDPOINT[Scenario.LIGHT] == "/chat/completions"


def test_resolve_returns_complete_dataclass(monkeypatch):
    """resolve_scenario_model 返回完整字段 (scenario/model/endpoint/max_tokens)."""
    monkeypatch.delenv("HOTSPOT_SCENARIO_DEEP_MODEL", raising=False)
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value=""
    ), patch(
        "backend.services.ai_hub.scenarios._router_lookup", return_value="sensenova-6.8-flash"
    ):
        route = resolve_scenario_model(Scenario.DEEP)
    assert isinstance(route, ScenarioRoute)
    assert route.scenario == Scenario.DEEP
    assert route.model == "sensenova-6.8-flash"
    assert route.endpoint == "/chat/completions"
    assert route.max_tokens == 1100
    # IMAGE 端点不走 max_tokens
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value=""
    ), patch(
        "backend.services.ai_hub.scenarios._router_lookup", return_value="sensenova-u1.5-lite"
    ):
        route_img = resolve_scenario_model(Scenario.IMAGE)
    assert route_img.max_tokens is None
    assert route_img.max_tokens == SCENARIO_MAX_TOKENS[Scenario.IMAGE]


def test_deep_fallback_prefers_three_cloud_channels():
    """2026-12-19: deep_read 的 fallback 尾部不再把 agnes/qiniu 当表外缀尾。"""
    from backend.quality.scenario_router import scenario_fallback_order

    order = scenario_fallback_order(
        "deep_read", ["pi", "agnes", "qiniu", "ollama", "sensenova"]
    )
    # pi 是配置中的兜底第 1 位（三云之后），不得被表外缀尾到 ollama 后面
    assert order == ["sensenova", "agnes", "qiniu", "pi", "ollama"]


def test_get_tier_for_all_scenarios():
    """get_tier_for 是单一映射函数 — 改 tier 只动这一处。"""
    from backend.services.llm.model_router import ModelTier
    assert get_tier_for(Scenario.DEEP) == ModelTier.HEAVY
    assert get_tier_for(Scenario.LIGHT) == ModelTier.FLASH
    assert get_tier_for(Scenario.IMAGE) == ModelTier.IMAGE
