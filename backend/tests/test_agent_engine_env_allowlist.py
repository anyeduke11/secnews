"""P1-7 (F-10): Agent Engine 子进程 env 最小化守卫。"""
from __future__ import annotations

from backend.agent_engine import supervisor
from backend.agent_engine.config import load_config
from backend.api import api_token


def test_env_strips_provider_keys_and_preserves_runtime(monkeypatch, tmp_path):
    monkeypatch.setenv("SENSENOVA_API_KEY", "sentinel-sensitive-key")
    monkeypatch.setenv("AGNES_API_KEY", "sentinel-agnes-key")
    monkeypatch.setenv("QINIU_API_KEY", "sentinel-qiniu-key")
    monkeypatch.setenv("OPENAI_API_KEY", "sentinel-openai-key")
    monkeypatch.setenv("AGENT_ENGINE_TOKEN", "engine-token")
    monkeypatch.setenv("HOTSPOT_API_TOKEN", "backend-admin-token")
    cfg = load_config({})
    env = supervisor._env(cfg)
    assert not any(k.endswith("_API_KEY") for k in env), list(env)
    assert "SENSENOVA_API_KEY" not in env and "AGNES_API_KEY" not in env
    assert env.get("PATH")
    assert env.get("HOME")
    assert env["AGENT_ENGINE_TOKEN"] == cfg.token
    # backend admin token 默认不注入（P1-7 B-v0110-P1 #5a）
    assert "HOTSPOT_API_TOKEN" not in env
    # P1 修复: 引擎取数凭据 = scope 受限只读 fetch token (与 admin 不同权)
    assert env["AGENT_ENGINE_FETCH_TOKEN"] == api_token.resolve_fetch_token()
    assert env["AGENT_ENGINE_FETCH_TOKEN"] != "backend-admin-token"
    # token 为空/未配置时 fail-closed 行为保持不变
    cfg2 = load_config({"AGENT_ENGINE_TOKEN": ""})
    assert supervisor._env(cfg2)["AGENT_ENGINE_TOKEN"] == ""


def test_fetch_token_empty_when_backend_auth_disabled(monkeypatch):
    """后端鉴权关闭态 (HOTSPOT_API_TOKEN="") → fetch token 也空 (引擎不带 Bearer)."""
    monkeypatch.setenv("AGENT_ENGINE_TOKEN", "engine-token")
    monkeypatch.setenv("HOTSPOT_API_TOKEN", "")
    assert api_token.resolve_fetch_token() == ""
    assert supervisor._env(load_config({}))["AGENT_ENGINE_FETCH_TOKEN"] == ""
