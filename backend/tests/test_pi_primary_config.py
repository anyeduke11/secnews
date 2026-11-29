"""pi 主力化配置锚 (2026-09-27 owner 裁决) — 防 fallback 链回退漂移。

契约: pi 是 default_provider 且 fallback_order 首位; agnes 常驻第 2 位
(v0.8.10 P2 / DEV-0429 owner 裁决「转常驻 provider」), ollama 及其余 provider
保留为兜底 (spec §2.2: 降级不删除)。
锚定仓库内真实 config/llm.yaml, 防"改回 sensenova 主力而无人知晓"。
"""
from pathlib import Path

import yaml

from backend.config.llm_schema import LLMConfig

_REPO_LLM_YAML = Path(__file__).resolve().parents[2] / "config" / "llm.yaml"


def _load_repo_llm_yaml() -> LLMConfig:
    return LLMConfig.model_validate(yaml.safe_load(_REPO_LLM_YAML.read_text(encoding="utf-8")))


def test_pi_is_default_provider():
    assert _load_repo_llm_yaml().default_provider == "pi"


def test_pi_leads_fallback_order():
    order = _load_repo_llm_yaml().fallback_order
    assert order[0] == "pi"
    # 第 2 位 = agnes (DEV-0429 常驻); ollama 本地零成本仍紧随其后
    assert order[1] == "agnes"
    assert order[2] == "ollama"


def test_legacy_providers_kept_as_fallback():
    names = set(_load_repo_llm_yaml().providers)
    assert {"ollama", "sensenova", "qwen", "openai"} <= names
