"""Phase 17 — Attention Events API 端到端测试。

覆盖 (5 用例):
  - POST /api/attention/events 有效数据 → 201
  - POST /api/attention/events 非法 event_type → 400
  - POST /api/attention/events 全部 6 种 event_type
  - POST /api/attention/events 带 detail_json
  - 事件正确持久化到数据库
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import register_routers
from backend.api.middleware import TraceIDMiddleware
from backend.config import config
from backend.exceptions import register_exception_handlers
from backend.repository import db


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    test_db = tmp_path / "test_attention_events.db"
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


@pytest.fixture
def warm_client(monkeypatch: pytest.MonkeyPatch, tmp_path) -> TestClient:
    """生产分库形态：warm.knowledge_items + main.attention_events。"""
    test_db = tmp_path / "test_attention_events.db"
    warm_db = tmp_path / "test-warm.db"
    warm = sqlite3.connect(warm_db)
    warm.execute(
        "CREATE TABLE knowledge_items ("
        "id TEXT PRIMARY KEY, title TEXT NOT NULL, source TEXT NOT NULL, "
        "source_url TEXT, domain TEXT, topic TEXT, type TEXT, difficulty TEXT, "
        "tags TEXT, concepts TEXT, mastery INTEGER DEFAULT 0, compiled INTEGER DEFAULT 0, "
        "ingested_at TEXT NOT NULL, updated_at TEXT NOT NULL, lifecycle TEXT NOT NULL DEFAULT 'signal')"
    )
    warm.commit()
    warm.close()
    monkeypatch.setattr(config, "db_path", test_db)
    monkeypatch.setattr(config, "warm_db_path", warm_db)
    db.close_db()
    db.init_db()
    app = FastAPI()
    app.add_middleware(TraceIDMiddleware)
    register_exception_handlers(app)
    register_routers(app)
    yield TestClient(app)
    db.close_db()


def _insert_knowledge_item(item_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = db.get_connection()
    conn.execute(
        f"""
        INSERT OR REPLACE INTO {db.knowledge_items_table()}
            (id, title, source, domain, topic, type, difficulty, tags, concepts,
             mastery, compiled, ingested_at, updated_at, source_url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (item_id, f"Item {item_id}", "test", "security", "", "article", "beginner",
         "[]", "[]", 0, 0, now, now, f"https://example.com/{item_id}"),
    )


def _insert_v1_knowledge_item(knowledge_id: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = db.get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO v1_knowledge "
        "(id, kind, title, body, status, revision, created_at, updated_at) "
        "VALUES (?, 'principle', ?, 'v1 正文', 'published', 1, ?, ?)",
        (knowledge_id, f"V1 {knowledge_id}", now, now),
    )
    conn.commit()


# ===========================================================================
# 1. POST /api/attention/events — 基本
# ===========================================================================
class TestCreateAttentionEvent:
    def test_valid_event_returns_201(self, client):
        _insert_knowledge_item("k-1")
        resp = client.post(
            "/api/attention/events",
            json={"item_id": "k-1", "event_type": "view"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert isinstance(data["event_id"], int)
        assert data["event_id"] > 0

    def test_valid_warm_knowledge_item_returns_201(self, warm_client):
        _insert_knowledge_item("warm-k-1")
        assert db.knowledge_items_table() == "warm.knowledge_items"
        resp = warm_client.post(
            "/api/attention/events",
            json={"item_id": "warm-k-1", "event_type": "view"},
        )
        assert resp.status_code == 201
        assert resp.json()["success"] is True

    def test_valid_v1_knowledge_item_returns_201(self, client):
        """v0.11.0 FR-13: 生产知识在 v1_knowledge，深读事件不得 404。"""
        _insert_v1_knowledge_item("V1APIATTENTION0000000000001")
        resp = client.post(
            "/api/attention/events",
            json={"item_id": "V1APIATTENTION0000000000001", "event_type": "view"},
        )
        assert resp.status_code == 201
        assert resp.json()["success"] is True

    def test_attention_table_has_no_cross_schema_fk(self, client):
        conn = db.get_connection()
        assert conn.execute(
            "PRAGMA foreign_key_list(attention_events)"
        ).fetchall() == []
        assert [tuple(row) for row in conn.execute(
            "PRAGMA index_info(idx_ae_item_time)"
        )] == [(0, 1, "item_id"), (1, 4, "created_at")]
        assert [tuple(row) for row in conn.execute(
            "PRAGMA index_info(idx_ae_type_time)"
        )] == [(0, 2, "event_type"), (1, 4, "created_at")]

    def test_unknown_knowledge_item_returns_404(self, client):
        resp = client.post(
            "/api/attention/events",
            json={"item_id": "missing-item", "event_type": "view"},
        )
        assert resp.status_code == 404
        assert resp.json()["error_code"] == "NOT_FOUND"

    def test_invalid_event_type_returns_400(self, client):
        _insert_knowledge_item("k-1")
        resp = client.post(
            "/api/attention/events",
            json={"item_id": "k-1", "event_type": "invalid_type"},
        )
        assert resp.status_code == 400
        # D13: 扁平 envelope (无嵌套 detail)
        assert "event_type" in resp.json()["message"]

    def test_all_six_event_types_accepted(self, client):
        _insert_knowledge_item("k-all")
        valid_types = ["view", "dwell", "scroll", "favorite", "annotation", "share"]
        for et in valid_types:
            resp = client.post(
                "/api/attention/events",
                json={"item_id": "k-all", "event_type": et},
            )
            assert resp.status_code == 201, f"Failed for event_type={et!r}"
            data = resp.json()
            assert data["success"] is True

    def test_with_detail_json(self, client):
        _insert_knowledge_item("k-detail")
        resp = client.post(
            "/api/attention/events",
            json={
                "item_id": "k-detail",
                "event_type": "dwell",
                "detail_json": {"dwell_seconds": 42, "page": "test"},
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True

        # Verify detail_json was persisted correctly
        conn = db.get_connection()
        row = conn.execute(
            "SELECT detail_json FROM attention_events WHERE id = ?",
            (data["event_id"],),
        ).fetchone()
        assert row is not None
        detail = json.loads(row["detail_json"])
        assert detail["dwell_seconds"] == 42
        assert detail["page"] == "test"

    def test_event_is_persisted_in_database(self, client):
        _insert_knowledge_item("k-persist")
        resp = client.post(
            "/api/attention/events",
            json={"item_id": "k-persist", "event_type": "view"},
        )
        assert resp.status_code == 201
        event_id = resp.json()["event_id"]

        # Direct DB query to verify persistence
        conn = db.get_connection()
        row = conn.execute(
            "SELECT id, item_id, event_type, detail_json, created_at "
            "FROM attention_events WHERE id = ?",
            (event_id,),
        ).fetchone()
        assert row is not None
        assert row["item_id"] == "k-persist"
        assert row["event_type"] == "view"
        # created_at should be a valid ISO timestamp
        assert datetime.fromisoformat(row["created_at"]) is not None

    def test_orphan_audit_and_cleanup_defaults_to_dry_run(self, client):
        _insert_knowledge_item("orphan-item")
        created = client.post(
            "/api/attention/events",
            json={"item_id": "orphan-item", "event_type": "view"},
        ).json()
        db.get_connection().execute(
            "DELETE FROM knowledge_items WHERE id = ?", ("orphan-item",)
        )
        db.get_connection().commit()

        audit = client.get("/api/attention/orphans")
        assert audit.status_code == 200
        assert audit.json()["count"] == 1
        assert audit.json()["items"][0]["id"] == created["event_id"]

        preview = client.post("/api/attention/orphans/cleanup")
        assert preview.status_code == 200
        assert preview.json() == {"dry_run": True, "orphan_count": 1, "deleted": 0}
        assert client.get("/api/attention/orphans").json()["count"] == 1
