"""安全 AI 工作台输入校验与错误态契约测试 (2027-01-01 全栈收口批)。

断言意图:
  - 工作台写接口的参数错误必须 400 (统一 envelope), 不得 500;
  - 非法 brief_date 不得落库 (此前 "not-a-date" 入库后会污染 /work 简报卡);
  - 查无情报 → 404, 未确认情报 → 409 (业务异常映射, 不是 500);
  - 列表过滤非法枚举 → 400 (不再静默返回空列表, 让用户误以为「没有数据」);
  - 合法参数路径不回退 (生成日报 / 回填 / 批量生成 / SLA 过滤 200)。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import advice_api, workflow_api
from backend.exceptions import InvalidParamException, register_exception_handlers
from backend.services import intel_service, workflow_brief_service


@pytest.fixture()
def client(temp_db, monkeypatch):
    monkeypatch.setattr(
        workflow_brief_service, "_default_ai_caller", lambda prompt: "测试摘要"
    )
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(workflow_api.router)
    app.include_router(advice_api.router)
    return TestClient(app)


def _assert_invalid(resp, needle: str) -> None:
    assert resp.status_code == 400, resp.text
    body = resp.json()
    assert body["code"] == "INVALID_PARAM"
    assert needle in body["message"]


class TestWorkflowBriefValidation:
    def test_generate_rejects_non_string_brief_date(self, client) -> None:
        r = client.post("/api/v1/workflow/briefs/generate", json={"brief_date": 123})
        _assert_invalid(r, "brief_date")
        assert workflow_brief_service.list_briefs(limit=10) == []

    @pytest.mark.parametrize(
        "bad", ["not-a-date", "2026-13-40", "2026/12/31", "20261231", "   "]
    )
    def test_generate_rejects_malformed_date_without_persisting(
        self, client, bad: str
    ) -> None:
        r = client.post("/api/v1/workflow/briefs/generate", json={"brief_date": bad})
        _assert_invalid(r, "brief_date")
        assert workflow_brief_service.list_briefs(limit=10) == []

    def test_generate_accepts_valid_date_and_default_today(self, client) -> None:
        ok = client.post(
            "/api/v1/workflow/briefs/generate", json={"brief_date": "2026-12-31"}
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["brief"]["id"] == "wb-2026-12-31"
        today = client.post("/api/v1/workflow/briefs/generate", json={})
        assert today.status_code == 200, today.text
        assert today.json()["brief"]["created"] is True

    def test_backfill_rejects_bad_end_date(self, client) -> None:
        r = client.post(
            "/api/v1/workflow/briefs/backfill",
            json={"days": 2, "end_date": "bad-date"},
        )
        _assert_invalid(r, "end_date")
        assert workflow_brief_service.list_briefs(limit=10) == []

    def test_backfill_rejects_invalid_days(self, client) -> None:
        for bad in (0, 31, "abc", True):
            r = client.post("/api/v1/workflow/briefs/backfill", json={"days": bad})
            _assert_invalid(r, "days")

    def test_backfill_accepts_valid_window(self, client) -> None:
        r = client.post(
            "/api/v1/workflow/briefs/backfill",
            json={"days": 2, "end_date": "2026-12-30"},
        )
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        assert [i["id"] for i in items] == ["wb-2026-12-29", "wb-2026-12-30"]

    def test_backfill_accepts_lower_bound_single_day(self, client) -> None:
        """days=1, end_date=0001-01-01: 最小合法日期不向前推算, 可用且不越界。"""
        r = client.post(
            "/api/v1/workflow/briefs/backfill",
            json={"days": 1, "end_date": "0001-01-01"},
        )
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        assert [i["id"] for i in items] == ["wb-0001-01-01"]
        assert items[0]["created"] is True

    def test_backfill_accepts_minimum_safe_window(self, client) -> None:
        """days=2, end_date=0001-01-02: 恰好覆盖 0001-01-01..0001-01-02 的安全下界。"""
        r = client.post(
            "/api/v1/workflow/briefs/backfill",
            json={"days": 2, "end_date": "0001-01-02"},
        )
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        assert [i["id"] for i in items] == ["wb-0001-01-01", "wb-0001-01-02"]
        assert all(i["created"] is True for i in items)

    @pytest.mark.parametrize("days", [2, 3])
    def test_backfill_rejects_date_underflow_without_partial_writes(
        self, client, days: int
    ) -> None:
        """合法格式但回填窗口越过 0001-01-01 → 400 INVALID_PARAM, 不落任何行。"""
        r = client.post(
            "/api/v1/workflow/briefs/backfill",
            json={"days": days, "end_date": "0001-01-01"},
        )
        _assert_invalid(r, "end_date")
        assert workflow_brief_service.list_briefs(limit=10) == []

    def test_backfill_rejects_underflow_at_service_layer(self, temp_db) -> None:
        with pytest.raises(InvalidParamException):
            workflow_brief_service.backfill(days=3, end_date="0001-01-01")
        assert workflow_brief_service.list_briefs(limit=10) == []

    def test_service_raises_invalid_param_for_bad_date(self) -> None:
        with pytest.raises(InvalidParamException):
            workflow_brief_service.generate_daily(brief_date="not-a-date")


class TestAdviceValidation:
    def test_generate_rejects_non_string_intel_ref(self, client) -> None:
        r = client.post("/api/v1/advice/generate", json={"intel_ref": 123})
        _assert_invalid(r, "intel_ref")

    def test_generate_rejects_blank_intel_ref(self, client) -> None:
        r = client.post("/api/v1/advice/generate", json={"intel_ref": "   "})
        _assert_invalid(r, "intel_ref")

    def test_generate_rejects_non_string_profile_ref(self, client) -> None:
        r = client.post(
            "/api/v1/advice/generate", json={"intel_ref": "x", "profile_ref": 7}
        )
        _assert_invalid(r, "profile_ref")

    def test_generate_unknown_intel_is_404(self, client) -> None:
        r = client.post("/api/v1/advice/generate", json={"intel_ref": "NOPE"})
        assert r.status_code == 404, r.text
        assert r.json()["code"] == "NOT_FOUND"

    def test_generate_non_confirmed_intel_is_409(self, client) -> None:
        item = intel_service.create_manual(
            intel_domain="vulnerability",
            anchor_hotspot_id="h-unconfirmed",
            payload={"summary": "nginx 1.25 漏洞"},
        )
        r = client.post("/api/v1/advice/generate", json={"intel_ref": item["id"]})
        assert r.status_code == 409, r.text
        assert r.json()["code"] == "CONFLICT"

    def test_list_rejects_unknown_status_and_type(self, client) -> None:
        _assert_invalid(client.get("/api/v1/advice", params={"status": "bogus"}), "status")
        _assert_invalid(
            client.get("/api/v1/advice", params={"advice_type": "bogus"}), "advice_type"
        )

    def test_list_accepts_known_filters(self, client) -> None:
        r = client.get(
            "/api/v1/advice", params={"status": "draft", "advice_type": "detection"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["items"] == []

    @pytest.mark.parametrize("bad", ["abc", 1.5, True])
    def test_generate_batch_rejects_non_integer_limit(self, client, bad) -> None:
        r = client.post("/api/v1/advice/generate-batch", json={"limit": bad})
        _assert_invalid(r, "limit")

    def test_generate_batch_rejects_non_string_profile_ref(self, client) -> None:
        r = client.post("/api/v1/advice/generate-batch", json={"profile_ref": 9})
        _assert_invalid(r, "profile_ref")

    def test_generate_batch_defaults_ok(self, client) -> None:
        r = client.post("/api/v1/advice/generate-batch", json={})
        assert r.status_code == 200, r.text
        assert r.json()["processed"] == 0


class TestSlaValidation:
    def test_list_rejects_unknown_filters(self, client) -> None:
        _assert_invalid(
            client.get("/api/v1/workflow/slas", params={"status": "bogus"}), "status"
        )
        _assert_invalid(
            client.get("/api/v1/workflow/slas", params={"sla_type": "bogus"}), "sla_type"
        )

    def test_list_accepts_known_filters(self, client) -> None:
        r = client.get(
            "/api/v1/workflow/slas", params={"status": "active", "sla_type": "vuln_fix"}
        )
        assert r.status_code == 200, r.text
        assert r.json()["items"] == []
