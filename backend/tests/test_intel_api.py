"""v0.8.10 P2 情报链 API 契约测试.

断言意图: 五端点契约稳定 — 创建 201 / 重复锚点 409 / 非法域 400 /
不存在 404 / 非 draft 变更 409, 且响应统一携带 version。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.intel_api import router as intel_router
from backend.exceptions import register_exception_handlers


@pytest.fixture()
def client(temp_db, monkeypatch):
    # 驳回负反馈不写真实 interest 表 (该能力已由 service 测试覆盖)
    from backend.services.interest_engine_service import InterestEngineService

    monkeypatch.setattr(InterestEngineService, "record_signal", lambda *a, **k: None)
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(intel_router)
    return TestClient(app)


def _create(client, *, domain="security_tech", anchor="h1", payload=None):
    return client.post("/api/intel/items", json={
        "intel_domain": domain,
        "anchor_hotspot_id": anchor,
        "payload": payload or {"summary": "某安全技术演进"},
    })


def test_create_and_list_contract(client) -> None:
    r = _create(client)
    assert r.status_code == 201
    body = r.json()
    assert body["version"]
    item = body["item"]
    assert item["status"] == "draft"
    assert item["created_by"] == "human"
    assert item["item_type"] == "security_tech"

    listed = client.get("/api/intel/items?status=draft&intel_domain=security_tech").json()
    assert listed["version"]
    assert [i["id"] for i in listed["items"]] == [item["id"]]
    assert listed["counts"]["draft"]["security_tech"] == 1


def test_create_conflicts_and_validation(client) -> None:
    assert _create(client).status_code == 201
    assert _create(client).status_code == 409  # 同锚点
    assert _create(client, domain="other", anchor="h2").status_code == 400
    assert client.post("/api/intel/items", json={
        "intel_domain": "security_tech", "anchor_hotspot_id": "h3", "payload": {},
    }).status_code == 400


def test_confirm_reject_patch_state_machine(client) -> None:
    item = _create(client).json()["item"]
    cid = item["id"]

    patched = client.patch(f"/api/intel/items/{cid}", json={"payload": {"summary": "修正"}})
    assert patched.status_code == 200
    assert patched.json()["item"]["payload"]["summary"] == "修正"

    assert client.post(f"/api/intel/items/{cid}/confirm").json()["item"]["status"] == "confirmed"
    assert client.post(f"/api/intel/items/{cid}/confirm").status_code == 409
    assert client.patch(f"/api/intel/items/{cid}", json={"payload": {"summary": "x"}}).status_code == 409

    other = _create(client, anchor="h4").json()["item"]
    rejected = client.post(f"/api/intel/items/{other['id']}/reject", json={"reason": "误报"})
    assert rejected.status_code == 200
    assert rejected.json()["item"]["status"] == "rejected"
    assert rejected.json()["item"]["reject_reason"] == "误报"


def test_unknown_and_bad_params(client) -> None:
    assert client.post("/api/intel/items/nope/confirm").status_code == 404
    assert client.get("/api/intel/items?status=bogus").status_code == 400
    assert client.get("/api/intel/items?intel_domain=bogus").status_code == 400

# ── v0.11.0 FR-4: 批量处置 + 确认来源留痕 + auto 回退 ──────────────────


def _batch(client, ids, action, **extra):
    return client.post("/api/intel/items/batch",
                       json={"ids": ids, "action": action, **extra})


def test_batch_confirm_partial_results(client) -> None:
    a = _create(client, anchor="hb1").json()["item"]["id"]
    b = _create(client, anchor="hb2").json()["item"]["id"]
    r = _batch(client, [a, b, "no-such-id"], "confirm")
    assert r.status_code == 200
    body = r.json()
    assert (body["ok_count"], body["fail_count"]) == (2, 1)
    assert body["results"][2]["ok"] is False
    assert client.get("/api/intel/items?status=confirmed").json()["counts"]["confirmed"]["security_tech"] == 2


def test_batch_source_is_human_and_revert_guard(client) -> None:
    """API 批量确认留痕 human → 不可 revert (人工动作不可被机器撤销口径的镜像:
    人工确认行不允许「回退人工」, 回退仅针对 auto)。"""
    a = _create(client, anchor="hb3").json()["item"]["id"]
    assert _batch(client, [a], "confirm").json()["ok_count"] == 1
    item = client.get("/api/intel/items?status=confirmed").json()["items"][0]
    assert item["status_source"] == "human"
    r = _batch(client, [a], "revert")
    body = r.json()
    assert body["ok_count"] == 0 and "仅 auto 可回退" in body["results"][0]["error"]


def test_batch_validation(client) -> None:
    assert _batch(client, [], "confirm").status_code == 400
    assert _batch(client, ["x"], "explode").status_code == 400
    assert _batch(client, [f"y{i}" for i in range(51)], "confirm").status_code == 400


def test_revert_auto_flow_service_level(temp_db) -> None:
    from backend.repository.intel_repo import IntelRepository
    from backend.services import intel_service

    item = intel_service.create_manual(
        intel_domain="security_tech", anchor_hotspot_id="hr1",
        payload={"summary": "s"})
    intel_service.confirm(item["id"], source="auto")
    row = IntelRepository().get(item["id"])
    assert (row["status"], row["status_source"]) == ("confirmed", "auto")
    back = intel_service.revert_auto(item["id"])
    assert (back["status"], back["status_source"]) == ("draft", "human")
    # 回退后可再人工确认, 且第二次 revert 被拒 (source 已是 human)
    intel_service.confirm(item["id"])
    with pytest.raises(Exception, match="仅 auto 可回退"):
        intel_service.revert_auto(item["id"])


def test_reverted_rows_protected_from_backlog_sweep(temp_db) -> None:
    """复核 R1-P1 回归: 人工回退件不得被 6h sweep 机器覆写回 confirmed。"""
    from backend.repository.intel_repo import IntelRepository
    from backend.scheduler.jobs.maintenance import _run_intel_backlog_sweep
    from backend.services import intel_service

    hi = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="hsweep",
        payload={"summary": "高置信"}, confidence=0.95)
    intel_service.confirm(hi["id"], source="auto")
    intel_service.revert_auto(hi["id"])  # 人工回退 → draft + human

    # Item #34: 自动确认要求锚点 gate_status='allowed' (读库 fail-closed)
    from backend.repository import db

    conn = db.get_connection()
    conn.execute(
        "INSERT INTO hotspots (id, title, source, url, category, published_at, "
        "fetched_at, ingested_at, intel_domain, gate_status) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("hsweep2", "t", "s", "https://example.com/hsweep2", "security",
         "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00",
         "2026-01-01T00:00:00+00:00", "vulnerability", "allowed"),
    )
    conn.commit()

    # 对照组: 另一条高置信 draft (source NULL 存量) 应被 sweep 自动确认
    other = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="hsweep2",
        payload={"summary": "对照"}, confidence=0.95)
    out = _run_intel_backlog_sweep()
    assert out["confirmed"] >= 1
    row = dict(IntelRepository().get(hi["id"]))
    assert (row["status"], row["status_source"]) == ("draft", "human"), \
        "人工回退件被 sweep 覆写 — FR-4「人工动作不可被机器撤销」失效"
    assert dict(IntelRepository().get(other["id"]))["status"] == "confirmed"
