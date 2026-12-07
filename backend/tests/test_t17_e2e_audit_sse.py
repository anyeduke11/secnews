"""T17 收口测试 (3 个): audit_log 端点 + LegacyMigrate API.

2026-11-19: E2E-10 启停校验 (skill_runs.version) 与 5 SSE 事件源用例随技能域
整体删除退役 — skill_runs 表 + skill_registry + skill_runner 均已移除。
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.repository import db
from backend.services.legacy_migrate_service import LegacyMigrateService

# LegacyMigrateService 走 dev_data/seed.json (gitignored 本地迁移夹具): 缺失时
# migrate_legacy_knowledge 静默返回空账 → 审计 0 行。该前提在干净 checkout (CI)
# 上不成立, 显式跳过而非伪报通过 (audit actor 断言等语义仍覆盖于本地全量跑)。
_SEED_PATH = Path(__file__).resolve().parents[2] / "dev_data" / "seed.json"
requires_legacy_seed = pytest.mark.skipif(
    not _SEED_PATH.is_file(),
    reason="dev_data/seed.json 为 gitignored 本地夹具，干净 checkout 无该数据",
)


@pytest.fixture()
def app_client(temp_db):
    """FastAPI app + client + initialise DB."""
    db.init_db()
    app = FastAPI()
    from backend.api._registry import register_all
    register_all(app)
    return TestClient(app)


# ---------------------------------------------------------------------------
# T16 收口 — audit_log 端点
# ---------------------------------------------------------------------------
@requires_legacy_seed
def test_audit_log_endpoint_lists_legacy_migrate_events(app_client) -> None:
    """T16 service 写完 audit_log 后, GET /api/observability/audit 返 ≥1 行."""
    # 直接走 service 写 audit_log
    svc = LegacyMigrateService()
    svc.run(apply=True)
    r = app_client.get("/api/observability/audit?action=knowledge.legacy_migrated&limit=50")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 1
    for item in body["items"]:
        assert item["action"] == "knowledge.legacy_migrated"
        # C13 起 T16 service 全权委托 legacy_migrate_v1.migrate_seed(),
        # audit actor 由委托方写入 — 故断言 c13_legacy_migrate (非 t16)
        assert item["actor"] == "c13_legacy_migrate"


@requires_legacy_seed
def test_audit_log_endpoint_filters_by_action(app_client) -> None:
    """?action=knowledge.legacy_migrated 返知识迁移审计 (T16 apply 后 ≥ 15)."""
    svc = LegacyMigrateService()
    svc.run(apply=True)
    r = app_client.get("/api/observability/audit?action=knowledge.legacy_migrated&limit=50")
    assert r.status_code == 200
    assert r.json()["total"] >= 15


# ---------------------------------------------------------------------------
# T16 收口 — LegacyMigrate API (C-5 v0.9.0 R2 退役)
# ---------------------------------------------------------------------------
def test_legacy_migrate_api_retired(app_client) -> None:
    """C-5: legacy migrate HTTP 面已退役 — 裸 app (未挂 410 垫片) 应 404.

    生产 app 的「410 + E_GONE + 迁移说明」语义由
    backend/tests/test_retired_endpoints_410.py 覆盖; 迁移能力保留在
    service 层 (LegacyMigrateService / LegacyMigrateServiceV1) 与 job/CLI。
    """
    r = app_client.post("/api/dsh/legacy/migrate/run?apply=false")
    assert r.status_code == 404
