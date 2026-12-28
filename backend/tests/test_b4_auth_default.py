"""v0.9.0 B-4 (DEV-0518) — 鉴权默认态全量落地验收守卫.

验收口径 (docs/audit/FULLSITE_AUDIT_2026-12-05.md §5 卡 1 / L333):
1. 未带凭据写请求 100% 被拒 (TestNoCredentialWrites);
2. 越界读写用例 ≥12 个全拒 (TestCrossBoundaryMatrix, 401/403/415/400);
3. 响应 token 命中 = 0 (各拒绝断言附带 token 不回显检查)。

另覆盖 token 三态契约 (§8 回滚口径: env 显式 "" = 全直通; 未设置 = 默认启用
并 0600 落盘)、凭据双通道 (X-Hotspot-Token 优先 / Bearer 回退)、来源守卫
(Host 回环 + Origin/Sec-Fetch-Site + 写接口强制 JSON) 与引擎凭据链
(agentdir apiKey / supervisor env 注入)。

基线说明: conftest 无条件设 ``HOTSPOT_API_TOKEN=""`` (既有 4937 用例直通);
本文件用 monkeypatch 覆写为启用态 / 默认态, 结束自动还原。
"""
from __future__ import annotations

import stat

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

import backend.api.api_token as atk
import backend.api.token_auth_middleware as tam
from backend.api.request_guard_middleware import (
    LOOPBACK_HOSTS,
    _host_name,
    trusted_hosts,
)
from backend.main import app

TOKEN = "t-b4-guard-0518"


@pytest.fixture
def live_client(monkeypatch: pytest.MonkeyPatch, temp_db) -> TestClient:
    """真实 app 装配 + token 启用 + TestClient 默认 Host 列入可信.

    temp_db 隔离 SQLite; HOTSPOT_TRUSTED_HOSTS=testserver 仅为让 TestClient
    合成 Host 通过 Host 回环守卫 (守卫本体用独立 base_url 客户测拒绝路径)。
    """
    monkeypatch.setenv("HOTSPOT_API_TOKEN", TOKEN)
    monkeypatch.setenv("HOTSPOT_TRUSTED_HOSTS", "testserver")
    with TestClient(app) as client:
        yield client


def auth(tok: str = TOKEN) -> dict[str, str]:
    return {"X-Hotspot-Token": tok}


# ===========================================================================
# 验收口径①: 未带凭据写请求 100% 被拒
# ===========================================================================


class TestNoCredentialWrites:
    WRITE_TARGETS = [
        ("post", "/api/annotations"),
        ("put", "/api/annotations/1"),
        ("patch", "/api/todos/1"),
        ("delete", "/api/todos/1"),
        ("post", "/api/knowledge/inbox"),
        ("put", "/api/settings/profile"),
    ]

    def test_all_write_methods_rejected(self, live_client: TestClient):
        blocked = 0
        for method, path in self.WRITE_TARGETS:
            call = getattr(live_client, method)
            r = call(path) if method == "delete" else call(path, json={})
            assert r.status_code == 401, (method, path, r.status_code)
            assert TOKEN not in r.text
            blocked += 1
        assert blocked == len(self.WRITE_TARGETS)

    def test_bearer_wrong_token_still_401(self, live_client: TestClient):
        r = live_client.post(
            "/api/annotations", json={}, headers={"Authorization": "Bearer almost-" + TOKEN}
        )
        assert r.status_code == 401
        assert TOKEN not in r.text


# ===========================================================================
# 验收口径②: 越界读写用例 ≥12 个全拒
# ===========================================================================


class TestCrossBoundaryMatrix:
    def test_matrix_all_rejected(self, live_client: TestClient):
        c = live_client
        cases: list[tuple[str, object, int]] = [
            # --- 凭据缺失/错误 (401) ---
            ("GET 无凭据", lambda: c.get("/api/hotspots"), 401),
            ("GET 错 X-Hotspot-Token", lambda: c.get("/api/hotspots", headers=auth("nope")), 401),
            ("GET 错 Bearer", lambda: c.get("/api/hotspots", headers={"Authorization": "Bearer nope"}), 401),
            ("POST 无凭据", lambda: c.post("/api/annotations", json={}), 401),
            ("PUT 无凭据", lambda: c.put("/api/annotations/1", json={}), 401),
            ("PATCH 无凭据", lambda: c.patch("/api/todos/1", json={}), 401),
            ("DELETE 无凭据", lambda: c.delete("/api/todos/1"), 401),
            ("/docs 无凭据", lambda: c.get("/docs"), 401),
            ("/openapi.json 无凭据", lambda: c.get("/openapi.json"), 401),
            ("/mcp/sse 无凭据", lambda: c.get("/mcp/sse"), 401),
            # --- 来源守卫 (403 / 415) — 带合法 token 也先拒 ---
            ("跨站 Origin 写", lambda: c.post(
                "/api/annotations", json={}, headers={**auth(), "Origin": "https://evil.test"}), 403),
            ("Sec-Fetch-Site cross-site 写", lambda: c.post(
                "/api/annotations", json={}, headers={**auth(), "Sec-Fetch-Site": "cross-site"}), 403),
            ("form-urlencoded 写", lambda: c.post(
                "/api/annotations", data="a=1",
                headers={**auth(), "Content-Type": "application/x-www-form-urlencoded"}), 415),
            ("text/plain 写", lambda: c.post(
                "/api/annotations", data="hello",
                headers={**auth(), "Content-Type": "text/plain"}), 415),
            ("multipart 写", lambda: c.post(
                "/api/annotations", files={"f": ("x.txt", "1")}, headers=auth()), 415),
        ]
        assert len(cases) >= 12, "越界用例数量即验收口径"
        for desc, call, expected in cases:
            r = call()
            assert r.status_code == expected, (desc, r.status_code, r.text[:120])
            assert TOKEN not in r.text, desc

    def test_untrusted_host_rejected(self, monkeypatch: pytest.MonkeyPatch, temp_db):
        """Host 非可信 (DNS rebinding 面) → 400, 独立 base_url 客户端."""
        monkeypatch.setenv("HOTSPOT_API_TOKEN", TOKEN)
        monkeypatch.setenv("HOTSPOT_TRUSTED_HOSTS", "testserver")
        hostile = TestClient(app, base_url="http://evil.test")
        r = hostile.get("/api/hotspots", headers=auth())
        assert r.status_code == 400
        assert TOKEN not in r.text


# ===========================================================================
# 合法通道不受影响 + 豁免/公共资产
# ===========================================================================


class TestLegitimateChannels:
    def test_header_channel_read(self, live_client: TestClient):
        r = live_client.get("/api/hotspots", headers=auth())
        assert r.status_code == 200

    def test_bearer_channel_read(self, live_client: TestClient):
        r = live_client.get(
            "/api/hotspots", headers={"Authorization": f"Bearer {TOKEN}"}
        )
        assert r.status_code == 200

    def test_json_write_passes_guard(self, live_client: TestClient):
        """带凭据 JSON 写请求放行至路由层 (非鉴权/守卫拒绝码)."""
        r = live_client.post("/api/__b4_probe__", json={"x": 1}, headers=auth())
        assert r.status_code not in (400, 401, 403, 415)

    def test_health_exempt_without_token(self, live_client: TestClient):
        assert live_client.get("/api/health").status_code == 200

    def test_public_assets_without_token(self, live_client: TestClient):
        assert live_client.get("/").status_code != 401
        assert live_client.get("/favicon.ico").status_code != 401


# ===========================================================================
# token 三态契约 (§8 回滚口径 + 默认启用落盘)
# ===========================================================================


class TestTokenTriState:
    def test_explicit_empty_full_passthrough(self, monkeypatch: pytest.MonkeyPatch, temp_db):
        """env 显式 "" → token 与守卫全部直通 (§8 回滚态, 测试基线)."""
        monkeypatch.setenv("HOTSPOT_API_TOKEN", "")
        monkeypatch.delenv("HOTSPOT_TRUSTED_HOSTS", raising=False)
        hostile = TestClient(app, base_url="http://evil.test")
        # Host 非回环不 400, 无凭据不 401, 表单 CT 不 415 — 直达路由 404
        assert hostile.get("/api/__b4_probe__").status_code == 404
        r = TestClient(app).post(
            "/api/__b4_probe__", data="a=1",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert r.status_code == 404

    def test_default_enabled_persists_0600(self, monkeypatch: pytest.MonkeyPatch, tmp_path):
        from backend.config import config

        monkeypatch.delenv("HOTSPOT_API_TOKEN", raising=False)
        monkeypatch.setattr(atk, "_cached_default_token", None)
        monkeypatch.setattr(config, "data_dir", tmp_path)
        token = atk.resolve_api_token()
        assert len(token) >= 32
        path = tmp_path / "api_token"
        assert path.is_file()
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert path.read_text(encoding="utf-8").strip() == token
        # 二次解析幂等: 复用同一文件值, 不重新生成
        monkeypatch.setattr(atk, "_cached_default_token", None)
        assert atk.resolve_api_token() == token

    def test_default_enabled_reuses_stored_file(self, monkeypatch: pytest.MonkeyPatch, tmp_path):
        from backend.config import config

        (tmp_path / "api_token").write_text("stored-token-xyz\n", encoding="utf-8")
        monkeypatch.delenv("HOTSPOT_API_TOKEN", raising=False)
        monkeypatch.setattr(atk, "_cached_default_token", None)
        monkeypatch.setattr(config, "data_dir", tmp_path)
        assert atk.resolve_api_token() == "stored-token-xyz"

    def test_default_enabled_concurrent_single_token(self, monkeypatch: pytest.MonkeyPatch, tmp_path):
        """F5 复核 Minor 回归: 全新安装冷启动并发解析只产生一个 token (锁 + 原子落盘)."""
        from concurrent.futures import ThreadPoolExecutor

        from backend.config import config

        monkeypatch.delenv("HOTSPOT_API_TOKEN", raising=False)
        monkeypatch.setattr(atk, "_cached_default_token", None)
        monkeypatch.setattr(config, "data_dir", tmp_path)
        with ThreadPoolExecutor(max_workers=8) as pool:
            tokens = list(pool.map(lambda _: atk.resolve_api_token(), range(32)))
        assert len(set(tokens)) == 1
        assert (tmp_path / "api_token").read_text(encoding="utf-8").strip() == tokens[0]
        assert not list(tmp_path.glob("api_token.*.tmp"))
        monkeypatch.setattr(atk, "_cached_default_token", None)

    def test_default_enabled_app_enforces_token(self, monkeypatch: pytest.MonkeyPatch, temp_db):
        """默认态端到端: env 未设置 → 请求无凭据 401 / 落盘 token 放行."""
        from backend.config import config

        tmp_data = temp_db.parent
        monkeypatch.delenv("HOTSPOT_API_TOKEN", raising=False)
        monkeypatch.setattr(atk, "_cached_default_token", None)
        monkeypatch.setattr(config, "data_dir", tmp_data)
        monkeypatch.setenv("HOTSPOT_TRUSTED_HOSTS", "testserver")
        with TestClient(app) as client:
            assert client.get("/api/hotspots").status_code == 401
            r = client.get("/api/hotspots?limit=1", headers=auth(atk.resolve_api_token()))
            assert r.status_code == 200
        monkeypatch.setattr(atk, "_cached_default_token", None)


# ===========================================================================
# 凭据提取 (双通道) 与守卫纯函数单元
# ===========================================================================


def _request(headers: dict[str, str]) -> Request:
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/x",
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
    }
    return Request(scope)


class TestCredentialExtraction:
    def test_header_priority(self):
        req = _request({"X-Hotspot-Token": "a", "Authorization": "Bearer b"})
        assert tam.TokenAuthMiddleware._supplied_token(req, "X-Hotspot-Token") == "a"

    def test_bearer_fallback(self):
        req = _request({"Authorization": "Bearer b"})
        assert tam.TokenAuthMiddleware._supplied_token(req, "X-Hotspot-Token") == "b"

    def test_bearer_case_insensitive(self):
        req = _request({"Authorization": "bearer B"})
        assert tam.TokenAuthMiddleware._supplied_token(req, "X-Hotspot-Token") == "B"

    def test_non_bearer_auth_ignored(self):
        req = _request({"Authorization": "Basic dXNlcjpwdw=="})
        assert tam.TokenAuthMiddleware._supplied_token(req, "X-Hotspot-Token") == ""


class TestGuardHelpers:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("127.0.0.1:8000", "127.0.0.1"),
            ("[::1]:8000", "::1"),
            ("https://evil.test/x", "evil.test"),
            ("LocalHost:1234", "localhost"),
            ("", ""),
        ],
    )
    def test_host_name(self, value: str, expected: str):
        assert _host_name(value) == expected

    def test_trusted_hosts_default_loopback_only(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delenv("HOTSPOT_TRUSTED_HOSTS", raising=False)
        assert trusted_hosts() == LOOPBACK_HOSTS

    def test_trusted_hosts_env_appended(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv("HOTSPOT_TRUSTED_HOSTS", "A.test, b.test ")
        assert trusted_hosts() >= {"a.test", "b.test"} | LOOPBACK_HOSTS


# ===========================================================================
# 引擎凭据链 (方案 α: 三态统一解析, builtin_fetch / 出站网关不断链)
# ===========================================================================


class TestEngineCredentialChain:
    def test_gateway_api_key_states(self, monkeypatch: pytest.MonkeyPatch):
        from backend.agent_engine import agentdir

        monkeypatch.setenv("HOTSPOT_API_TOKEN", "eng-tok")
        assert agentdir._gateway_api_key() == "eng-tok"
        monkeypatch.setenv("HOTSPOT_API_TOKEN", "")
        assert agentdir._gateway_api_key() == agentdir.API_KEY_PLACEHOLDER

    def test_supervisor_env_injects_resolved_token_only_when_opted_in(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        from types import SimpleNamespace

        from backend.agent_engine.supervisor import _env

        monkeypatch.setenv("HOTSPOT_API_TOKEN", "sup-tok")
        monkeypatch.delenv("AGENT_ENGINE_INJECT_BACKEND_TOKEN", raising=False)
        cfg = SimpleNamespace(
            token="engine-token",
            port=9,
            sessions_dir="/s",
            agent_dir="/a",
            tool_registry_path="/r",
            backend_base_url="http://127.0.0.1:8000",
            audit_log="/l",
            tool_policy_path="/p",
        )
        # P1-7: 默认不透传后端全权 token（即使宿主 env 已设置）
        assert "HOTSPOT_API_TOKEN" not in _env(cfg)
        # 显式 opt-in 才回填解析后的 token
        monkeypatch.setenv("AGENT_ENGINE_INJECT_BACKEND_TOKEN", "1")
        assert _env(cfg)["HOTSPOT_API_TOKEN"] == "sup-tok"


# ===========================================================================
# v0.11.0 P1 修复: 引擎 builtin_fetch 取数凭据 (只读 scope) — 默认不再全 401
# ===========================================================================


class TestEngineFetchTokenScope:
    def test_fetch_token_allows_whitelisted_get_only(self, live_client: TestClient):
        from backend.agent_engine.tools_registry import registry
        from backend.api.api_token import resolve_fetch_token

        fetch = resolve_fetch_token()
        assert fetch and fetch != TOKEN
        whitelist = {e.path for e in registry() if e.method == "GET"}
        assert "/api/hotspots" in whitelist
        # builtin_fetch 形态 = GET 白名单路径 + Bearer fetch token → 放行 (非 401)
        r = live_client.get(
            "/api/hotspots", headers={"Authorization": f"Bearer {fetch}"}
        )
        assert r.status_code == 200, (r.status_code, r.text[:120])
        # 白名单外 GET → 401
        r = live_client.get(
            "/api/profile", headers={"Authorization": f"Bearer {fetch}"}
        )
        assert r.status_code == 401
        # 写方法 → 401 (只读 scope)
        r = live_client.post(
            "/api/annotations", json={},
            headers={"Authorization": f"Bearer {fetch}"},
        )
        assert r.status_code == 401

    def test_fetch_token_survives_supervisor_env_to_app(
        self, live_client: TestClient, monkeypatch: pytest.MonkeyPatch
    ):
        from types import SimpleNamespace

        from backend.agent_engine.supervisor import _env

        monkeypatch.delenv("AGENT_ENGINE_INJECT_BACKEND_TOKEN", raising=False)
        cfg = SimpleNamespace(
            token="engine-token",
            port=9,
            sessions_dir="/s",
            agent_dir="/a",
            tool_registry_path="/r",
            backend_base_url="http://127.0.0.1:8000",
            audit_log="/l",
            tool_policy_path="/p",
        )
        env = _env(cfg)
        assert "HOTSPOT_API_TOKEN" not in env
        tok = env["AGENT_ENGINE_FETCH_TOKEN"]
        r = live_client.get(
            "/api/hotspots", headers={"Authorization": f"Bearer {tok}"}
        )
        assert r.status_code == 200, (r.status_code, r.text[:120])
