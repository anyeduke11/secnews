"""v0.8.12 B2 advice 新端点测试 (adopt / suppressions, DEV-0456)。

断言意图 (Rule 9):
  - adopt 端点透传 service 组合语义: 响应体必须含 ok/phase/retry/error —— B3
    前端「失败重试提示」消费这些字段, 端点吞掉即 AC-09 失效;
  - escalate 失败 = 业务部分成功 → HTTP 200 + ok=False + retry=True (不是 5xx,
    建议已 confirmed 是真实进展);
  - revert 端点置位不删行, GET 按日查询 + reverted 过滤是 B3「已挡条目」区
    的数据契约;
  - 非法日期 → 400: 静默回退今天会让前端把 A 日数据当 B 日归档。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import advice_api
from backend.exceptions import register_exception_handlers
from backend.repository.advice_repo import AdviceRepository
from backend.repository.advice_suppress_repo import AdviceSuppressRepository
from backend.services import advice_service, intel_service, org_profile_service


@pytest.fixture()
def client(temp_db):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(advice_api.router)
    return TestClient(app)


def _seed_draft_advice() -> str:
    """匹配画像 + confirmed 情报 → 一条 protection draft 建议, 返回其 id。"""
    org_profile_service.create_profile(
        name="某银行", industry="金融", tech_stack=["nginx 1.25"],
        compliance_obligations=["等保2.0"],
    )
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-api",
        payload={"summary": "nginx 1.25 在金融行业广泛部署, 存在高危缺陷"},
    )
    intel_service.confirm(item["id"])
    created = advice_service.generate_for_intel(
        item["id"],
        ai_caller=lambda p: (
            '{"protection": {"items": ["升级 nginx"], "rationale": "受影响版本"}}'
        ),
    )
    assert created and len(created) == 1
    return created[0]["id"]


def test_adopt_endpoint_success(client) -> None:
    advice_id = _seed_draft_advice()
    r = client.post(f"/api/v1/advice/{advice_id}/adopt")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True and body["phase"] == "done" and body["retry"] is False
    assert body["advice"]["status"] == "confirmed"
    assert body["advice"]["case_id"]


def test_adopt_endpoint_escalate_failure_reports_retry(client, monkeypatch) -> None:
    advice_id = _seed_draft_advice()

    def _boom(*_a, **_kw):
        raise RuntimeError("case store down")

    monkeypatch.setattr(advice_service, "escalate", _boom)
    r = client.post(f"/api/v1/advice/{advice_id}/adopt")
    assert r.status_code == 200  # 部分成功不是 HTTP 错误
    body = r.json()
    assert body["ok"] is False and body["phase"] == "escalate" and body["retry"] is True
    assert "case store down" in body["error"]
    assert body["advice"]["status"] == "confirmed"
    assert body["advice"]["case_id"] is None
    # confirm 结果已落库 (失败只回滚立项, 不回滚采纳)
    assert AdviceRepository().get(advice_id)["status"] == "confirmed"


def test_adopt_endpoint_unknown_advice_404(client) -> None:
    assert client.post("/api/v1/advice/NOPE123/adopt").status_code == 404


# ---------- E2E D1 裁决 (2026-12-13): generate 端点 failed 标志三面性 ----------


def _seed_confirmed_intel(anchor: str) -> str:
    org_profile_service.create_profile(
        name="某券商", industry="金融", tech_stack=["nginx 1.25"],
        compliance_obligations=["等保2.0"],
    )
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id=anchor,
        payload={"summary": "nginx 1.25 高危缺陷, 金融广泛部署"},
    )
    intel_service.confirm(item["id"])
    return item["id"]


_ALL3 = ('{"protection": {"items": ["a"], "rationale": "r"},'
         '"detection": {"items": ["b"], "rationale": "r"},'
         '"emergency": {"items": ["c"], "rationale": "r"}}')


def test_generate_ai_exception_reports_failed_true(client, monkeypatch) -> None:
    """E2E D1 面①: AI 调用抛异常 → API 必须 failed:true (fail-open 契约的
    呈现面, 此前只在 service 层有语义、端点从未钉过)。"""
    iid = _seed_confirmed_intel("h-d1a")

    def _boom(_prompt):
        raise RuntimeError("all providers down")

    monkeypatch.setattr(advice_service, "_default_ai_caller", _boom)
    r = client.post("/api/v1/advice/generate", json={"intel_ref": iid})
    assert r.status_code == 200
    body = r.json()
    assert body["items"] == [] and body["failed"] is True


def test_generate_unparseable_output_reports_failed_true(client, monkeypatch) -> None:
    """E2E D1 面②: AI 返回不可解析 (含空串, 不抛) → 重试耗尽 → failed:true。"""
    iid = _seed_confirmed_intel("h-d1b")
    monkeypatch.setattr(advice_service, "_default_ai_caller", lambda _p: "not json")
    r = client.post("/api/v1/advice/generate", json={"intel_ref": iid})
    assert r.json()["failed"] is True and r.json()["items"] == []


def test_generate_idempotent_all_anchored_failed_false(client, monkeypatch) -> None:
    """E2E D1 面③ (=E2E 实测所踩路径): 三类锚点已齐 → **不调 AI** →
    items:[] failed:false。这是幂等语义而非契约违背——E2E 报 D1「AI 全挂仍
    failed:false」即此路径 (12 条存量 drafts 命中锚点), 判**不成立**;
    本用例同时钉住「AI 挂时必 failed:true」与「锚齐时必不挂」的分界。"""
    iid = _seed_confirmed_intel("h-d1c")
    calls: list[str] = []
    monkeypatch.setattr(
        advice_service, "_default_ai_caller",
        lambda p: calls.append(p) or _ALL3,
    )
    first = client.post("/api/v1/advice/generate", json={"intel_ref": iid})
    assert first.json()["failed"] is False and len(first.json()["items"]) == 3
    n_calls_first = len(calls)
    monkeypatch.setattr(
        advice_service, "_default_ai_caller",
        lambda _p: (_ for _ in ()).throw(RuntimeError("providers down")),
    )
    second = client.post("/api/v1/advice/generate", json={"intel_ref": iid})
    body = second.json()
    assert body["failed"] is False and body["items"] == []
    assert len(calls) == n_calls_first  # 第二次全程未触 AI (幂等)


def test_suppressions_revert_and_get_endpoints(client) -> None:
    repo = AdviceSuppressRepository()
    sid = repo.record(
        intel_ref="INT-API", decision="no_relevant_profile", judged_by="ai",
        candidate_profiles=["P1"],
    )

    r = client.get("/api/v1/advice/suppressions")
    assert r.status_code == 200
    body = r.json()
    assert [d["id"] for d in body["items"]] == [sid]
    assert body["items"][0]["reverted"] is False
    assert body["items"][0]["candidate_profiles"] == ["P1"]

    r = client.post(f"/api/v1/advice/suppressions/{sid}/revert")
    assert r.status_code == 200
    assert r.json()["reverted"] is True
    assert repo.get(sid) is not None  # 回转置位不删行

    assert client.get(
        "/api/v1/advice/suppressions", params={"include_reverted": "false"}
    ).json()["items"] == []

    assert client.get("/api/v1/advice/suppressions?date=bogus").status_code == 400
    assert client.post("/api/v1/advice/suppressions/987654/revert").status_code == 404


class TestRealAppRegistration:
    """生产装配可达性 (v0.8.12 B4 增强③ / backend/api/AGENTS.md 硬约束 8)。

    WHY: 上方用例走裸 `FastAPI()`, 只证明 handler 口径; 若漏改
    `register_routers` 的 feature gate 守卫或 core 白名单, 全绿而线上 404。
    断言必须走 `app.openapi()["paths"]` — 本版本 `include_router` 生成
    `_IncludedRouter` 节点 (无 `.path`), 以 `app.routes` 取路径会假阴性。
    """

    def test_advice_endpoints_in_production_app(self):
        from backend.main import app

        paths = app.openapi()["paths"]
        assert "/api/v1/advice" in paths, "advice 列表未进入生产 app 装配"
        assert "get" in paths["/api/v1/advice"], "advice 列表必须以 GET 暴露"
        for full in ("/api/v1/advice/generate",
                     "/api/v1/advice/{advice_id}/adopt",
                     "/api/v1/advice/suppressions"):
            assert full in paths, f"{full} 未进入生产 app 装配"
        assert "post" in paths["/api/v1/advice/{advice_id}/adopt"], (
            "adopt 必须以 POST 暴露 (写操作)")
        assert "get" in paths["/api/v1/advice/suppressions"], (
            "suppressions 必须以 GET 暴露 (「已挡条目」区只读)")
