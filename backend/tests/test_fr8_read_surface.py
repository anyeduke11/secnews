"""v0.11.0 FR-8 — Pi 态势读取面扩展 (builtin_fetch 3→11) 守卫测试.

钉三件事 (PRD §5 FR-8 验收「端点 ≥8 且各有守卫测试」):
1. **白名单清单** — registry 恰 11 个静态 GET 端点, 全部进入生产 app 装配
   (防白名单指向不存在的路径 — 漂移即红);
2. **intel.detail** — 新静态读端点: 命中 200 / 缺失 404 统一 envelope;
3. **run.receipt** — 新静态读端点: run 缺失 404 / 未落账诚实 null / 已落账带行。

越权拒 (非 GET / 路径模板 / 越白名单) 由 test_agent_engine_b1.py +
test_agent_engine_v2_boundary.py 既有守卫覆盖, 本文件不重复。
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient


# ------------------------------------------------------------- 白名单装配守卫
def test_registry_eleven_endpoints():
    from backend.agent_engine import tools_registry as tr

    eps = tr.registry()
    assert len(eps) == 11, f"FR-8 验收钉值 11 (PRD 10 + action.list 链闭环补登), 实得 {len(eps)}"
    assert all(e.method == "GET" for e in eps)


def test_registry_paths_in_production_app():
    """每个白名单路径必须真实存在于生产 app 路由表且以 GET 暴露。

    include_router 生成 _IncludedRouter 节点 (无 .path) — 必须走 openapi()
    (先例: test_advice_api.py 生产装配断言)。
    """
    from backend.agent_engine import tools_registry as tr
    from backend.main import app

    paths = app.openapi()["paths"]
    for ep in tr.registry():
        assert ep.path in paths, f"{ep.id} 白名单路径 {ep.path} 不在生产 app"
        assert "get" in paths[ep.path], f"{ep.path} 未以 GET 暴露"


# ---------------------------------------------------------------- intel detail
def _intel_app(temp_db: Path) -> TestClient:
    from backend.api.intel_api import router
    from backend.exceptions import register_exception_handlers

    app = FastAPI()
    app.include_router(router)
    register_exception_handlers(app)
    return TestClient(app)


def test_intel_detail_hit_and_missing(temp_db: Path):
    from backend.services import intel_service

    client = _intel_app(temp_db)
    item = intel_service.create_manual(
        intel_domain="security_tech", anchor_hotspot_id="hfr8",
        payload={"summary": "FR-8 读面"})
    r = client.get("/api/intel/detail", params={"id": item["id"]})
    assert r.status_code == 200
    body = r.json()
    assert body["item"]["id"] == item["id"]
    assert body["item"]["status"] == "draft"
    # 缺失 → 404 (NotFoundException 全局 envelope)
    r = client.get("/api/intel/detail", params={"id": "nope1234567890"})
    assert r.status_code == 404


# ---------------------------------------------------------------- run receipt
def _seed_run_chain(temp_db: Path) -> str:
    """judgment→action→run 最小链 (test_run_receipt 同形), 返回 run_id。"""
    from backend.repository.action_repo import ActionRepository
    from backend.repository.judgment_repo import JudgmentRepository
    from backend.repository.run_repo import RunRepository

    JudgmentRepository().insert({
        "id": "jd-fr8", "case_id": "case-fr8", "claim_type": "finding",
        "claim": "c", "confidence": "medium", "evidence_refs": [],
        "unknowns": [], "status": "published", "wiki_path": "items/jd-fr8.md",
        "published_at": "2026-01-01T00:00:00+00:00",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    })
    ActionRepository().insert({
        "id": "act-fr8", "case_id": "case-fr8", "judgment_id": "jd-fr8",
        "title": "FR-8 读面", "plan": "p", "plan_hash": "h", "status": "planned",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    })
    RunRepository().insert({
        "id": "run-fr8", "action_id": "act-fr8", "attempt": 1,
        "protocol": "direct", "idempotency_key": "idem-fr8",
        "trigger_source": "user",
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    })
    return "run-fr8"


def _receipt_app() -> TestClient:
    from backend.api.run_receipt_api import router
    from backend.exceptions import register_exception_handlers

    app = FastAPI()
    app.include_router(router)
    register_exception_handlers(app)
    return TestClient(app)


def test_run_receipt_missing_run_404(temp_db: Path):
    _seed_run_chain(temp_db)
    r = _receipt_app().get("/api/v1/run-receipts", params={"run_id": "run-nope"})
    assert r.status_code == 404


def test_run_receipt_honest_empty_then_booked(temp_db: Path):
    """未落账 = 诚实 null (非 404, run 存在); upsert 后带行 + has_artifacts。"""
    from backend.repository.run_receipt_repo import RunReceiptRepository

    run_id = _seed_run_chain(temp_db)
    client = _receipt_app()
    r = client.get("/api/v1/run-receipts", params={"run_id": run_id})
    assert r.status_code == 200
    body = r.json()
    assert body["receipt"] is None
    assert body["has_artifacts"] is False
    assert body["run_status"] == "queued"

    RunReceiptRepository().upsert_receipt(
        run_id=run_id, artifact_id="art-fr8", receipt_hash="sha256:fr8")
    r = client.get("/api/v1/run-receipts", params={"run_id": run_id})
    assert r.status_code == 200
    body = r.json()
    assert body["receipt"]["artifact_id"] == "art-fr8"
    assert body["receipt"]["run_id"] == run_id
