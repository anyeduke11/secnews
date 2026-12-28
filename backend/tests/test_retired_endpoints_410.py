"""C-5 (v0.9.0 R2) — 死接口退役统一 410 垫片守卫.

退役面 (计划 §3 R2 C-5):
- alerts v1 (11 端点): 规则 CRUD + 告警实例处置 + 手动评估
- catchup (5 端点): manual run/status/abort + auto + runs/{id}
- legacy migrate 三路由 (8 端点): /api/dsh/legacy/*
- CommandBarService / /api/commands (DEV-0494 删路由, 本批删服务与 command_log 表)
- todos (历史 410 垫片, 本批并入统一表)

第二批 (v0.9.0 C-5, 15 端点 / 6 路由文件, 全部零消费 strict 实证):
- tech_stack (5): /api/tech-stack 列表/新增/详情/更新/删除 — 扩展域整体退役 (gate 键同批删除)
- image (2): /api/image/generate + /understand → 能力收敛 ai_hub.image_service 内部调用
- kl_metrics_api (4): /api/kl/metrics(+counters/+stage-counts) → 进程内 kl_metrics 单例;
  /api/kl/health → 统一走 /api/health
- kl_rollback (1): POST /api/kl/rollback/{item_id} → services/triggers.T5Trigger.rollback
- knowledge_classify (2): batch / stats → knowledge_classify_job 管线自动执行
- ops_kpi (1): /api/ops/kpi → kpi_service 内部消费

契约:
1. 退役前缀必须 410 (≠ 从未存在的 404), 响应体五键:
   detail / code(=E_GONE) / deprecated_since / replacement / sunset_date;
2. 存活端点不被垫片吞掉: GET /api/alerts/v2/unread-count 仍 200;
3. 生产 app 装配面 (backend.main.app.openapi) 不含退役真实路径;
4. 退役路由/服务模块不得复活 (import 即 ModuleNotFoundError)。
"""
from __future__ import annotations

import importlib

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import register_routers
from backend.api.middleware import TraceIDMiddleware
from backend.exceptions import register_exception_handlers

# 前缀 → 期望 replacement (统一垫片表的核心契约)
RETIRED_PREFIXES = {
    "/api/alerts": "/api/alerts/v2/unread-count",
    "/api/catchup": "scheduler: catchup watchdog",
    "/api/dsh/legacy": None,
    "/api/commands": "/",
    "/api/todos": "/action",
    # C-5 第二批 (v0.9.0) — replacement 与 backend/main.py 垫片表逐字一致
    "/api/tech-stack": None,
    "/api/image": "internal: services/ai_hub.image_service",
    "/api/kl/metrics": "internal: backend/metrics/kl_metrics",
    "/api/kl/health": "/api/health",
    "/api/kl/rollback": "internal: services/triggers.T5Trigger.rollback",
    "/api/knowledge/classify": "job: knowledge_classify_job",
    "/api/ops/kpi": "internal: services/kpi_service",
}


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


class TestRetiredShims:
    def test_all_retired_prefixes_return_410(self, client):
        for prefix, replacement in RETIRED_PREFIXES.items():
            for path in (prefix, f"{prefix}/probe"):
                r = client.get(path)
                assert r.status_code == 410, f"{path} 应 410, 实际 {r.status_code}"
                body = r.json()
                assert body["code"] == "E_GONE", f"{path} code 应为 E_GONE"
                assert body["replacement"] == replacement
                for key in ("detail", "deprecated_since", "sunset_date"):
                    assert body.get(key), f"{path} 缺迁移说明字段 {key}"

    def test_retired_write_methods_covered(self, client):
        assert client.post("/api/alerts/rules", json={}).status_code == 410
        assert client.put("/api/alerts/1/read").status_code == 410
        assert client.post("/api/catchup/run", json={}).status_code == 410
        assert client.delete("/api/dsh/legacy/migrate/run").status_code == 410
        # 第二批写方法覆盖 (原路由为 POST 语义)
        assert client.post("/api/knowledge/classify/batch", json={}).status_code == 410
        assert client.post("/api/kl/rollback/probe", json={}).status_code == 410
        assert client.post("/api/image/generate", json={}).status_code == 410

    def test_unread_count_survives_shim(self, client):
        """真实路由先于垫片注册 — 存活端点不被前缀垫片吞掉。"""
        r = client.get("/api/alerts/v2/unread-count")
        assert r.status_code == 200
        assert "count" in r.json()

    def test_wrong_method_on_live_endpoint_returns_405_not_410(self, client):
        """活端点错方法 = 405 + Allow, 不得被前缀垫片接成 410 (2026-12-28)."""
        live = [
            ("POST", "/api/alerts/v2/unread-count", "GET"),   # live GET, 错方法 POST
            ("POST", "/api/reports/daily/overview", "GET"),
            ("POST", "/api/reports/monthly/overview", "GET"),
            ("POST", "/api/reports/monthly/available", "GET"),
            ("GET", "/api/kl/liveness/sweep", "POST"),        # live POST, 错方法 GET
        ]
        for method, path, allow in live:
            r = client.request(method, path)
            assert r.status_code == 405, (
                f"{method} {path} 应 405 (活端点错方法), 实得 {r.status_code}"
            )
            headers = r.headers
            allow_hdr = headers.get("allow") or headers.get("Allow") or ""
            assert allow in allow_hdr, f"{path} Allow 头缺 {allow}: {headers}"

    def test_retired_paths_absent_from_production_openapi(self):
        """生产 app 装配面 (非裸 FastAPI) 不含退役路径 — 防「测试绿而线上复活」。"""
        from backend.main import app as main_app

        paths = main_app.openapi()["paths"]
        retired_real = [
            "/api/alerts",
            "/api/alerts/rules",
            "/api/alerts/evaluate/{hotspot_id}",
            "/api/catchup/run",
            "/api/catchup/status",
            "/api/dsh/legacy/migrate/run",
            "/api/dsh/legacy/items/migrate/run",
            "/api/dsh/legacy/migrate/v1/run",
            "/api/commands",
            # 第二批 (v0.9.0)
            "/api/tech-stack",
            "/api/tech-stack/{tech_id}",
            "/api/image/generate",
            "/api/image/understand",
            "/api/kl/metrics",
            "/api/kl/metrics/counters",
            "/api/kl/metrics/stage-counts",
            "/api/kl/health",
            "/api/kl/rollback/{item_id}",
            "/api/knowledge/classify/batch",
            "/api/knowledge/classify/stats",
            "/api/ops/kpi",
        ]
        for p in retired_real:
            assert p not in paths, f"退役路径 {p} 不应出现在生产 openapi"
        assert "/api/alerts/v2/unread-count" in paths

    def test_retired_modules_not_importable(self):
        """删除的 router/service/repo 模块不得复活 (410 垫片是唯一入口)。"""
        for mod in (
            "backend.api.alerts",
            "backend.api.catchup",
            "backend.api.legacy_migrate_api",
            "backend.api.legacy_items_migrate_api",
            "backend.api.legacy_migrate_v1_api",
            "backend.services.command_bar_service",
            "backend.repository.command_repo",
            # 第二批 (v0.9.0 C-5)
            "backend.api.tech_stack",
            "backend.api.image",
            "backend.api.kl_metrics_api",
            "backend.api.kl_rollback_api",
            "backend.api.knowledge_classify_api",
            "backend.api.kpi_api",
        ):
            with pytest.raises(ModuleNotFoundError):
                importlib.import_module(mod)
