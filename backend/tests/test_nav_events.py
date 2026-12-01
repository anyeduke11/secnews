"""v0.8.11 B3 导航埋点 — repo / service / API / retention 台账测试。

覆盖意图 (Rule 9):
  - 批量写入 → 落库条数 + 非法 event 丢弃 (event 四类契约)。
  - stats 聚合: 各 event 分布 / menu(layer) / chip(target) 分布 /
    路径数 / CTR — 导航效率卡数据契约。
  - 时间窗: 超过窗口的旧事件不计入 (与 90 天 retention 语义对齐)。
  - API 端到端: POST 接收 (201) / 非法 event (422) / 超批量上限 (422) /
    GET 聚合回读。
  - retention 台账: nav_events 已登记 90d / truncate / telemetry_window
    (spec 漂移防线 — 埋点窗口变更须同步台账与本断言)。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import register_routers
from backend.api.middleware import TraceIDMiddleware
from backend.config import config
from backend.exceptions import register_exception_handlers
from backend.repository import db
from backend.repository.nav_repo import NavRepository
from backend.services import nav_service
from backend.services.maintenance_service import load_telemetry_specs


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    test_db = tmp_path / "test_nav_events.db"
    monkeypatch.setattr(config, "db_path", test_db)
    db.close_db()
    db.init_db()
    yield test_db
    db.close_db()


@pytest.fixture
def client(temp_db) -> TestClient:
    app = FastAPI()
    app.add_middleware(TraceIDMiddleware)
    register_exception_handlers(app)
    register_routers(app)
    return TestClient(app)


def _iso(days_ago: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()


# ---------------------------------------------------------------------------
# repo: 写入 + 聚合
# ---------------------------------------------------------------------------
class TestNavRepo:
    def test_record_events_persists_and_counts(self, temp_db):
        repo = NavRepository(db.get_connection())
        rows = [
            {"event": "page_view", "path": "/", "meta": {"layer": "home"}, "ts": _iso(1)},
            {"event": "chip_click", "path": "/", "meta": {"layer": "home", "target": "chip:cve"}, "ts": _iso(1)},
        ]
        assert repo.record_events(rows) == 2
        assert db.get_connection().execute(
            "SELECT COUNT(*) FROM nav_events"
        ).fetchone()[0] == 2

    def test_empty_batch_is_noop(self, temp_db):
        assert NavRepository(db.get_connection()).record_events([]) == 0

    def test_stats_aggregation(self, temp_db):
        repo = NavRepository(db.get_connection())
        repo.record_events([
            {"event": "page_view", "path": "/", "meta": {"layer": "home"}, "ts": _iso(1)},
            {"event": "page_view", "path": "/", "meta": {"layer": "home"}, "ts": _iso(1)},
            {"event": "page_view", "path": "/knowledge", "meta": {"layer": "knowledge"}, "ts": _iso(1)},
            {"event": "tab_click", "path": "/", "meta": {"layer": "home", "target": "tab:cve"}, "ts": _iso(1)},
            {"event": "card_click", "path": "/", "meta": {"layer": "home", "target": "card:a"}, "ts": _iso(1)},
            {"event": "card_click", "path": "/", "meta": {"layer": "home", "target": "card:a"}, "ts": _iso(1)},
        ])
        s = repo.stats(_iso(30))
        assert s["total_events"] == 6
        assert s["by_event"]["page_view"] == 3
        assert s["by_event"]["card_click"] == 2
        assert s["page_views"] == 3
        assert s["clicks"] == 3
        assert s["unique_paths"] == 2
        # CTR = clicks / page_views = 3/3 = 1.0
        assert s["ctr"] == 1.0
        # event_buckets 固定四类顺序
        assert [b["key"] for b in s["event_buckets"]] == [
            "page_view", "chip_click", "tab_click", "card_click"]
        # menu(layer) 分布: home 3 次点击, knowledge 0 (仅 pv)
        menu = {b["key"]: b["count"] for b in s["menu_buckets"]}
        assert menu["home"] == 3
        # chip(target) 分布: card:a 2 次最高
        chip = {b["key"]: b["count"] for b in s["chip_buckets"]}
        assert chip["card:a"] == 2
        # 路径 PV 排序: "/" 居首 (2 次 page_view pv; click 不计入 pv)
        assert s["top_paths"][0]["path"] == "/"
        assert s["top_paths"][0]["pv"] == 2
        assert s["top_paths"][0]["clicks"] == 3  # tab_click + 2×card_click 同在 "/"

    def test_stats_window_excludes_old_events(self, temp_db):
        repo = NavRepository(db.get_connection())
        repo.record_events([
            {"event": "page_view", "path": "/", "meta": {}, "ts": _iso(120)},  # 窗外
            {"event": "page_view", "path": "/", "meta": {}, "ts": _iso(2)},   # 窗内
        ])
        s = repo.stats(_iso(90))
        assert s["total_events"] == 1
        assert s["page_views"] == 1


# ---------------------------------------------------------------------------
# service: 归一 + 校验 + 时间窗 clamp
# ---------------------------------------------------------------------------
class TestNavService:
    def test_record_drops_invalid_event(self, temp_db):
        n = nav_service.record_events([
            {"event": "page_view", "path": "/"},
            {"event": "bogus_event", "path": "/"},
        ])
        assert n == 1  # 非法 event 被丢弃

    def test_record_folds_layer_target_into_meta(self, temp_db):
        nav_service.record_events([
            {"event": "chip_click", "path": "/", "layer": "home", "target": "chip:x"},
        ])
        s = nav_service.stats(30)
        assert {b["key"] for b in s["chip_buckets"]} >= {"chip:x"}
        assert {b["key"] for b in s["menu_buckets"]} >= {"home"}

    def test_stats_clamps_days(self, temp_db):
        assert nav_service.stats(0)["days"] == 1
        assert nav_service.stats(9999)["days"] == 365


# ---------------------------------------------------------------------------
# API 端到端
# ---------------------------------------------------------------------------
class TestNavApi:
    def test_post_events_returns_201(self, client):
        resp = client.post("/api/v1/nav/events", json={"events": [
            {"event": "page_view", "path": "/knowledge", "layer": "knowledge"},
            {"event": "card_click", "path": "/", "target": "card:1", "meta": {"intel_id": "i1"}},
        ]})
        assert resp.status_code == 201
        assert resp.json()["recorded"] == 2

    def test_post_invalid_event_rejected_422(self, client):
        resp = client.post("/api/v1/nav/events", json={"events": [
            {"event": "nav_click", "path": "/"},  # 不在四类 CHECK 内
        ]})
        assert resp.status_code == 422

    def test_post_over_batch_limit_rejected_422(self, client):
        batch = [{"event": "page_view", "path": "/"} for _ in range(nav_service.MAX_BATCH + 1)]
        resp = client.post("/api/v1/nav/events", json={"events": batch})
        assert resp.status_code == 422

    def test_post_empty_batch_ok(self, client):
        resp = client.post("/api/v1/nav/events", json={"events": []})
        assert resp.status_code == 201
        assert resp.json()["recorded"] == 0

    def test_get_stats_roundtrip(self, client):
        client.post("/api/v1/nav/events", json={"events": [
            {"event": "page_view", "path": "/", "layer": "home"},
            {"event": "tab_click", "path": "/", "target": "tab:cve", "layer": "home"},
        ]})
        resp = client.get("/api/v1/nav/stats?days=30")
        assert resp.status_code == 200
        body = resp.json()
        assert body["days"] == 30
        assert body["by_event"]["page_view"] == 1
        assert body["by_event"]["tab_click"] == 1

    def test_get_stats_default_days(self, client):
        resp = client.get("/api/v1/nav/stats")
        assert resp.status_code == 200
        assert resp.json()["days"] == 30


# ---------------------------------------------------------------------------
# retention 台账 (spec 漂移防线)
# ---------------------------------------------------------------------------
def test_nav_events_registered_in_telemetry_ledger():
    """nav_events 必须以 90d / truncate / telemetry_window 登记 (spec §7)。"""
    specs = {s["table"]: s for s in load_telemetry_specs()}
    assert "nav_events" in specs, "nav_events 未进入 telemetry_window 台账"
    s = specs["nav_events"]
    assert s["retention_days"] == 90
    assert s["action"] == "truncate"
    assert s["ts_column"] == "ts"
    assert s["ts_format"] == "iso"
