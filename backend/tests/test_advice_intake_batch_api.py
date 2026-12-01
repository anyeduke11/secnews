"""批量生成端点测试 (易用性 DEV-0441).

断言意图 (Rule 9):
  - 批量 = 逐条复用单条生成 (幂等锚在 service 层), 端点不得自造第二套生成逻辑;
  - 单条 AI 失败不得中断整批 (fail-open), 且必须落 failed 可追 — 否则
    「批量静默丢条」无法归因;
  - 每批 ≤10 条上限必须生效 (与 intel_extraction job 同口径), 防一次点击
    对全库 confirmed 情报发起无界 AI 调用。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import (
    advice_api,
    v1_knowledge_intake_api,  # 拆开写: 合并行触发 gitleaks generic-api-key 误报
)


@pytest.fixture()
def advice_client(temp_db):
    app = FastAPI()
    app.include_router(advice_api.router)
    return TestClient(app)


@pytest.fixture()
def intake_client(temp_db):
    app = FastAPI()
    app.include_router(v1_knowledge_intake_api.router)
    return TestClient(app)


def test_advice_batch_continues_after_single_failure_and_caps_limit(
    advice_client, monkeypatch
) -> None:
    seen: dict = {}

    def fake_list_items(*, status=None, limit=50, **kw):
        seen["status"] = status
        seen["limit"] = limit
        return {"items": [{"id": "i1"}, {"id": "i2"}], "counts": {}}

    def fake_generate(intel_ref, *, profile_ref=None, **kw):
        return None if intel_ref == "i2" else [{"id": f"a-{intel_ref}"}]

    monkeypatch.setattr(advice_api.intel_service, "list_items", fake_list_items)
    monkeypatch.setattr(advice_api.advice_service, "generate_for_intel", fake_generate)

    r = advice_client.post("/api/v1/advice/generate-batch", json={"limit": 50})
    assert r.status_code == 200
    body = r.json()
    # 单条失败不中断: i1 产 1 条, i2 落 failed
    assert body["processed"] == 2
    assert body["created"] == 1
    assert body["failed"] == ["i2"]
    # 上限 clamp: 请求 50 → 实际 ≤10; 且只取 confirmed
    assert seen["limit"] <= 10
    assert seen["status"] == "confirmed"


def test_intake_batch_reports_created_idempotent_and_failed(
    intake_client, monkeypatch
) -> None:
    def fake_candidates(*, limit=20):
        return [
            {"id": "i1", "suggested_kind": "intel_brief"},
            {"id": "i2", "suggested_kind": "playbook"},
            {"id": "i3", "suggested_kind": "detection_pattern"},
        ]

    def fake_generate(intel_id, *, kind=None, **kw):
        if intel_id == "i1":
            return {"knowledge": {"id": "k1"}, "idempotent": False}
        if intel_id == "i2":
            return {"knowledge": {"id": "k2"}, "idempotent": True}
        return None  # fail-open

    monkeypatch.setattr(
        v1_knowledge_intake_api.knowledge_intake_service,
        "list_intake_candidates", fake_candidates,
    )
    monkeypatch.setattr(
        v1_knowledge_intake_api.knowledge_intake_service,
        "generate_from_intel", fake_generate,
    )

    r = intake_client.post("/api/v1/knowledge/intake/generate-batch", json={})
    assert r.status_code == 200
    body = r.json()
    assert (body["processed"], body["created"], body["idempotent"], body["failed"]) == (
        3, 1, 1, ["i3"],
    )
