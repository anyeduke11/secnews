"""LLM 通道链配置锚 — 防 fallback 链回退漂移。

契约 (2026-12-19, owner 提供 Agnes / SenseNova / 七牛三路 LLM 并要求「LLM 不降级」):
- 三云通道排 fallback_order 前 3 位: agnes → sensenova → qiniu;
- default_provider = agnes (原 v0.10.0 D3=b「pi 主」由本次 owner 指令覆盖);
- pi 保留为云端全失败后的兜底 (不删除);
- 三家 provider 的 base_url / 模型 / 关思考开关锚定实测有效值。
"""
from pathlib import Path

import yaml

from backend.config.llm_schema import LLMConfig

_REPO_LLM_YAML = Path(__file__).resolve().parents[2] / "config" / "llm.yaml"


def _load_repo_llm_yaml() -> LLMConfig:
    return LLMConfig.model_validate(yaml.safe_load(_REPO_LLM_YAML.read_text(encoding="utf-8")))


def test_cloud_three_channels_lead_chain():
    cfg = _load_repo_llm_yaml()
    assert cfg.default_provider == "agnes"
    assert cfg.fallback_order == [
        "agnes", "sensenova", "qiniu", "pi", "ollama", "qwen", "openai",
    ]
    assert "pi" in cfg.fallback_order
    assert cfg.fallback_order.index("pi") > cfg.fallback_order.index("qiniu")


def test_legacy_providers_kept_as_fallback():
    names = set(_load_repo_llm_yaml().providers)
    assert {"pi", "ollama", "sensenova", "qwen", "openai"} <= names


def test_agnes_uses_new_host_and_owner_model():
    cfg = _load_repo_llm_yaml()
    agnes = cfg.providers["agnes"]
    assert agnes.base_url == "https://api.agnes-ai.cn/v1"
    assert agnes.api_key_env == "AGNES_API_KEY"
    assert {agnes.models.score, agnes.models.summary} == {"agnes-3.0-flash"}
    assert agnes.extra_request_body == {"chat_template_kwargs": {"enable_thinking": False}}
    for key in ("gate_verdict", "enrich_struct", "enrich_brief", "t1_score"):
        ov = cfg.task_overrides[key]
        assert (ov.provider, ov.model) == ("agnes", "agnes-3.0-flash")


def test_sensenova_multi_model_and_thinking_disabled():
    cfg = _load_repo_llm_yaml()
    sn = cfg.providers["sensenova"]
    assert sn.base_url == "https://token.sensenova.cn/v1"
    assert sn.extra_request_body == {"thinking": {"type": "disabled"}}
    assert sn.max_concurrent == 1
    models = {sn.models.score, sn.models.summary, sn.models.chunk_summary}
    assert "sensenova-6.8-flash-lite" in models and len(models) >= 2
    assert sn.models.image == "sensenova-u1.6-lite"  # 2026-12-19 图像默认模型切换
    t3 = cfg.task_overrides["t3_summary"]
    assert t3.provider == "sensenova" and t3.model == "sensenova-6.8-flash"


def test_qiniu_provider_registered():
    cfg = _load_repo_llm_yaml()
    qiniu = cfg.providers["qiniu"]
    assert qiniu.type == "openai_compatible"
    assert qiniu.base_url == "https://api.qnaigc.com/v1"
    assert qiniu.api_key_env == "QINIU_API_KEY"
    assert qiniu.models.score == "qiniu/conatus-free"
