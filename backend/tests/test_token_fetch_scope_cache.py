"""Item 27 — fetch token 取数白名单缓存 + 轮换/失效守卫 (2026-12-30).

背景: ``TokenAuthMiddleware.dispatch`` 此前每次带 token 的 GET 都调
``_fetch_scoped_paths()`` 重建 frozenset (并排序 registry) —— 每请求一次无谓
分配。修复: 以 registry 版本号缓存路径集, registry 变更即失效。
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import backend.api.token_auth_middleware as tam
from backend.agent_engine import tools_registry as tr
from backend.api.api_token import resolve_fetch_token
from backend.main import app

TOKEN_A = "{{SECRET_rot_a}}"
TOKEN_B = "{{SECRET_rot_b}}"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, temp_db):
    monkeypatch.setenv("HOTSPOT_API_TOKEN", TOKEN_A)
    monkeypatch.setenv("HOTSPOT_TRUSTED_HOSTS", "testserver")
    tam.reset_fetch_scope_cache()
    with TestClient(app) as c:
        yield c
    tam.reset_fetch_scope_cache()


# --------------------------------------------------------------- 白名单缓存
def test_fetch_scoped_paths_cached_between_calls(monkeypatch):
    """连续两次调用只重建一次白名单 (缓存命中返回同一对象)."""
    tam.reset_fetch_scope_cache()
    calls = {"n": 0}
    real = tr.registry

    def counting():
        calls["n"] += 1
        return real()

    monkeypatch.setattr(tr, "registry", counting)
    first = tam._fetch_scoped_paths()
    second = tam._fetch_scoped_paths()
    assert first is second
    assert calls["n"] == 1
    assert "/api/hotspots" in first


def test_fetch_scope_cache_invalidates_on_registry_change():
    """registry 变更 (登记/清空) → 版本号变 → 缓存失效, 不跨配置泄漏."""
    tam.reset_fetch_scope_cache()
    before = tam._fetch_scoped_paths()
    assert "/api/__item27_probe__" not in before
    saved = tr.registry()
    try:
        tr.add_endpoint(id="item27.probe", path="/api/__item27_probe__", description="probe")
        after = tam._fetch_scoped_paths()
        assert after is not before
        assert "/api/__item27_probe__" in after
    finally:
        tr.reset()
        for ep in saved:
            tr.add_endpoint(id=ep.id, path=ep.path, description=ep.description, params=ep.params)
        tam.reset_fetch_scope_cache()
    restored = tam._fetch_scoped_paths()
    assert "/api/__item27_probe__" not in restored


def test_reset_fetch_scope_cache_clears():
    tam.reset_fetch_scope_cache()
    first = tam._fetch_scoped_paths()
    tam.reset_fetch_scope_cache()
    assert tam._fetch_scoped_paths() is not first


# --------------------------------------------------------------- token 轮换
def test_fetch_token_rotation_old_rejected_new_accepted(client: TestClient, monkeypatch):
    """轮换 HOTSPOT_API_TOKEN 后: 新 fetch token 生效, 旧 fetch token 拒绝."""
    fetch_a = resolve_fetch_token()
    assert client.get("/api/hotspots", headers={"Authorization": f"Bearer {fetch_a}"}).status_code == 200

    monkeypatch.setenv("HOTSPOT_API_TOKEN", TOKEN_B)
    fetch_b = resolve_fetch_token()
    assert fetch_b and fetch_b != fetch_a

    # 旧 fetch token → 401; 新 fetch token → 200 (仍限 GET 白名单)
    assert client.get("/api/hotspots", headers={"Authorization": f"Bearer {fetch_a}"}).status_code == 401
    assert client.get("/api/hotspots", headers={"Authorization": f"Bearer {fetch_b}"}).status_code == 200
    # 只读 scope 不因轮换放宽: 写方法仍 401
    assert client.post("/api/annotations", json={}, headers={"Authorization": f"Bearer {fetch_b}"}).status_code == 401
    # 白名单外 GET 仍 401
    assert client.get("/api/profile", headers={"Authorization": f"Bearer {fetch_b}"}).status_code == 401


def test_admin_token_rotation_old_rejected_new_accepted(client: TestClient, monkeypatch):
    """轮换后: 旧 admin token 拒绝, 新 admin token 生效."""
    assert client.get("/api/hotspots", headers={"X-Hotspot-Token": TOKEN_A}).status_code == 200
    monkeypatch.setenv("HOTSPOT_API_TOKEN", TOKEN_B)
    assert client.get("/api/hotspots", headers={"X-Hotspot-Token": TOKEN_A}).status_code == 401
    assert client.get("/api/hotspots", headers={"X-Hotspot-Token": TOKEN_B}).status_code == 200


def test_invalid_and_empty_tokens_rejected(client: TestClient):
    """未知 token / 空凭据一律 401 (校验语义不变)."""
    assert client.get("/api/hotspots", headers={"X-Hotspot-Token": "not-a-real-token"}).status_code == 401
    assert client.get("/api/hotspots", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.get("/api/hotspots").status_code == 401


def test_cache_does_not_hold_or_leak_tokens(client: TestClient, monkeypatch):
    """白名单缓存只存路径, 不含任何 token 明文 (轮换后不残留)."""
    monkeypatch.setenv("HOTSPOT_API_TOKEN", TOKEN_B)
    paths = tam._fetch_scoped_paths()
    joined = "|".join(sorted(paths))
    for tok in (TOKEN_A, TOKEN_B, resolve_fetch_token()):
        assert tok not in joined
