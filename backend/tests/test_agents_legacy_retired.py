"""P0-3 (F-03 / D-01=①) — 旧 /api/agents/* 旁路 API 410 退役守卫.

审计实证: agents_api 曾无条件注册 (无 gate / 无 token 面 / 无沙箱), 是绕过
受管 agent_engine 的外部 CLI 执行路径。D-01=① 裁决: 整体退役, 统一 410 垫片;
agent_bridge 仍有非路由调用方 (execution_plan/enforcer.py resolve_workspace),
故服务层保留, 仅移除路由面。

契约:
1. GET /api/agents/available 与 POST /api/agents/run 均 410, 五键迁移说明齐;
2. 生产 app OpenAPI 不含 /api/agents*;
3. 全开 feature gates 下 /api/agents 也不被重新注册 (防无条件注册复活);
4. 已删除的 agents_api 模块不得复活 (回退到路由面即 import 失败)。
"""
from __future__ import annotations

import importlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import register_routers
from backend.api.middleware import TraceIDMiddleware
from backend.exceptions import register_exception_handlers

_FIVE_KEYS = ("detail", "code", "deprecated_since", "replacement", "sunset_date")


@pytest.fixture(scope="module")
def client() -> TestClient:
    """生产同构装配 (routers + 410 垫片), 不驱动 lifespan/scheduler。"""
    from backend.main import register_retired_endpoint_shims

    app = FastAPI()
    app.add_middleware(TraceIDMiddleware)
    register_exception_handlers(app)
    register_routers(app)
    register_retired_endpoint_shims(app)
    return TestClient(app)


class TestAgentsLegacyRetired:
    def test_get_available_is_410(self, client: TestClient):
        r = client.get("/api/agents/available")
        assert r.status_code == 410, r.text
        body = r.json()
        assert body["code"] == "E_GONE"
        assert body["replacement"] == "/api/agent-engine/sessions"
        for k in _FIVE_KEYS:
            assert body.get(k), f"缺迁移说明字段 {k}"

    def test_post_run_is_410(self, client: TestClient):
        r = client.post(
            "/api/agents/run", json={"task_type": "execute", "input": "noop"}
        )
        assert r.status_code == 410, r.text
        assert r.json()["code"] == "E_GONE"

    def test_absent_from_production_openapi(self):
        from backend.main import app as main_app

        paths = main_app.openapi()["paths"]
        assert not [p for p in paths if p.startswith("/api/agents")], (
            "/api/agents* 不应出现在生产 openapi"
        )

    def test_not_reregistered_under_all_gates_on(self, monkeypatch):
        """全开 gates 下注册面也不含 /api/agents (防无条件注册复活)。"""
        from backend.api import register_routers as reg

        gates = {
            "mcp": True, "security_graph": True, "secnews": True,
            "info_filter": True, "interest_engine": True,
            "semantic_filter": True, "ai_classify": True,
            "pipeline_ner": True, "agent_engine": True,
        }
        monkeypatch.setattr(
            "backend.extensions._load_gates", lambda: gates
        )
        app = FastAPI()
        reg(app)
        paths = {getattr(r, "path", "") for r in app.routes}
        assert not [p for p in paths if p.startswith("/api/agents")]

    def test_agents_api_module_not_importable(self):
        with pytest.raises(ModuleNotFoundError):
            importlib.import_module("backend.api.agents_api")