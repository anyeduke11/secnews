"""P0-1 (F-01) — POST /api/v1/actions/generate 不再 500。

审计实证: GenerateActionRequest 模型缺 submitted_by 字段, 处理函数读取
``req.submitted_by`` → AttributeError → 500 (前端早已发送 submitted_by="user")。
本测试钉三态:
  1. 带 submitted_by → 2xx 且服务层收到透传值;
  2. 省略 submitted_by → 默认 "user" 且仍 2xx (不得 500);
  3. body 非法 → 422 (不得 500)。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import action_ops_api
from backend.exceptions import register_exception_handlers
from backend.services.action_service import ActionService

pytestmark = pytest.mark.usefixtures("temp_db")

_FAKE_ACTION = {
    "id": "act-1", "case_id": "case-1", "judgment_id": "jdg-1", "title": "t",
    "scope": "", "plan": "# Plan", "plan_hash": "h", "status": "planned",
    "revision": 1, "created_at": "2026-12-22T00:00:00Z",
    "updated_at": "2026-12-22T00:00:00Z",
}

_BODY = {
    "case_id": "case-1",
    "judgment_id": "jdg-1",
    "title": "升级 nginx",
    "subject_name": "网关",
    "cve_id": "CVE-2026-0001",
    "scope": "",
    "evidence_materials": [],
}


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(action_ops_api.router)
    register_exception_handlers(app)
    return TestClient(app)


def _stub(monkeypatch) -> list[dict]:
    calls: list[dict] = []

    def fake_create_with_ai(self, **kwargs):
        calls.append(kwargs)
        return {"action": _FAKE_ACTION, "idempotent_replay": False}

    monkeypatch.setattr(ActionService, "create_with_ai", fake_create_with_ai)
    return calls


def test_generate_forwards_submitted_by(monkeypatch) -> None:
    calls = _stub(monkeypatch)
    r = _client().post(
        "/api/v1/actions/generate", json={**_BODY, "submitted_by": "user"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["item"]["id"] == "act-1"
    assert calls and calls[0]["submitted_by"] == "user"


def test_generate_defaults_submitted_by_when_omitted(monkeypatch) -> None:
    calls = _stub(monkeypatch)
    r = _client().post("/api/v1/actions/generate", json=_BODY)
    assert r.status_code == 200, r.text
    assert calls and calls[0]["submitted_by"] == "user"


def test_generate_invalid_body_is_422_not_500() -> None:
    r = _client().post("/api/v1/actions/generate", json={})
    assert r.status_code == 422


def test_generate_real_path_no_event_loop_400(monkeypatch) -> None:
    """不 stub create_with_ai: 真实 _call_ai 的 asyncio.run 路径在 async 路由下不得 400。

    2026-12-28 审计 §4.3: async def 路由同步调用 create_with_ai → asyncio.run()
    cannot be called from a running event loop → 400。修法为路由层 to_thread。
    """
    import json
    from datetime import datetime, timezone

    from backend.repository import db
    from backend.services.ai_hub.service import ai_service

    now = datetime.now(timezone.utc).isoformat()
    conn = db.get_connection()
    conn.execute(
        "INSERT INTO v1_judgments "
        "(id, case_id, claim_type, claim, conditions, confidence, "
        " evidence_refs_json, counter_evidence_refs_json, unknowns_json, status, "
        " content_hash, revision, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("jdg-real-1", "case-1", "finding", "X", "", "high",
         "[]", "[]", "[]", "published", "h" * 64, 1, now, now),
    )
    conn.commit()

    async def _fake_generate_text(**_kwargs):
        return json.dumps({
            "plan": "# Plan\n1. 排查\n2. 验证",
            "expected_artifacts": ["checklist"],
            "success_criteria": "排查完成并验证通过",
            "tool_versions": {"ssh": "1.0"},
            "unknowns": ["缺日志"],
        }, ensure_ascii=False)

    monkeypatch.setattr(ai_service, "generate_text", _fake_generate_text)

    r = _client().post(
        "/api/v1/actions/generate", json={**_BODY, "judgment_id": "jdg-real-1"},
    )
    assert "asyncio.run() cannot be called" not in r.text
    assert r.status_code == 200, r.text
    item = r.json()["item"]
    assert item["status"] == "planned"
    assert item["judgment_id"] == "jdg-real-1"
    row = db.get_connection().execute(
        "SELECT status, plan, judgment_id FROM v1_actions WHERE id = ?", (item["id"],)
    ).fetchone()
    assert row is not None
    assert row["status"] == "planned"
    assert row["judgment_id"] == "jdg-real-1"
