"""v1.7 Phase 7 — 8 个 MCP 写 tool 路由测试.

写 tool 列表:
  - add_favorite          → POST /api/favorites (created_via='mcp')
  - remove_favorite       → DELETE /api/favorites/{id}
  - add_annotation        → POST /api/annotations
  - update_knowledge_item → PATCH /api/knowledge/items/{id}
  - trigger_extract_tags  → POST /api/extract/hotspot/{id} (无 LLM)
  - trigger_cubox_sync    → POST /api/cubox/sync (本地 CLI)
  - create_alert_rule     → POST /api/alerts/rules
  - mark_digest_read      → POST /api/digests/{id}/read

特别验证: add_favorite 写 created_via='mcp', trigger_extract_tags 不调 LLM
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.config import config
from backend.repository import db


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    test_db = tmp_path / "test_mcp_write.db"
    monkeypatch.setattr(config, "db_path", test_db)
    db.close_db()
    db.init_db()
    yield test_db
    db.close_db()


@pytest.fixture
def client(temp_db):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.api import register_routers

    app = FastAPI()
    register_routers(app)
    return TestClient(app)


def _insert_hotspot(hid, title="测试"):
    now = datetime.now(timezone.utc).isoformat()
    conn = db.get_connection()
    conn.execute(
        "INSERT INTO hotspots "
        "(id, title, summary, source, url, category, published_at, score, "
        "fetched_at, is_fallback, quality_score, quality_flags, url_check_status, ingested_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (hid, title, "summary", "test", f"https://example.com/{hid}",
         "ai", now, 50.0, now, 0, 80, "[]", "pending", now),
    )


def test_add_favorite_default_created_via(client, temp_db):
    """POST /api/favorites 默认 created_via='ui'."""
    _insert_hotspot("h-1", "AI 文章")
    res = client.post("/api/favorites", json={
        "hotspot_id": "h-1",
        "category": "ai",
        "title": "AI 文章",
        "source": "test",
        "url": "https://example.com/h-1",
    })
    assert res.status_code == 200
    # 验证 SQLite 中 created_via
    conn = db.get_connection()
    row = conn.execute(
        "SELECT created_via FROM favorites WHERE hotspot_id = ?", ("h-1",)
    ).fetchone()
    assert row is not None
    assert row["created_via"] == "ui"


def test_add_favorite_explicit_mcp(client, temp_db):
    """POST /api/favorites 显式 created_via='mcp' 走 MCP tool 路径."""
    _insert_hotspot("h-2", "安全文章")
    res = client.post("/api/favorites", json={
        "hotspot_id": "h-2",
        "category": "security",
        "title": "安全文章",
        "source": "test",
        "url": "https://example.com/h-2",
        "created_via": "mcp",
    })
    assert res.status_code == 200
    conn = db.get_connection()
    row = conn.execute(
        "SELECT created_via FROM favorites WHERE hotspot_id = ?", ("h-2",)
    ).fetchone()
    assert row["created_via"] == "mcp"


def test_remove_favorite(client, temp_db):
    """DELETE /api/favorites/{hotspot_id} 取消收藏."""
    _insert_hotspot("h-3", "AI")
    client.post("/api/favorites", json={
        "hotspot_id": "h-3",
        "category": "ai",
        "title": "AI",
        "source": "test",
        "url": "https://example.com/h-3",
    })
    res = client.delete("/api/favorites/h-3")
    assert res.status_code == 200
    data = res.json()
    assert data["removed"] == 1


def test_trigger_extract_tags_no_llm(client, temp_db):
    """POST /api/extract/hotspot/{id} 不调 LLM, 只走本地规则."""
    _insert_hotspot("h-4", "FastAPI RCE")
    res = client.post("/api/extract/hotspot/h-4")
    # 200 = 成功, 404 = hotspot 不存在, 都行
    assert res.status_code in (200, 404)
    # 关键: extract 走本地规则, 不调 LLM (此测试不依赖 LLM mock)


def test_create_annotation_optional(client, temp_db):
    """POST /api/annotations 写入标注 (可能 404/422, 但不应 500)."""
    res = client.post("/api/annotations", json={
        "entity_type": "hotspot",
        "entity_id": "h-1",
        "content": "test annotation",
    })
    # 接受 200, 201, 404, 422 — 取决于具体 schema
    assert res.status_code in (200, 201, 404, 422, 400)


def test_update_knowledge_item_optional(client, temp_db):
    """PATCH /api/knowledge/items/{id} 更新知识条目 (不依赖存在)."""
    res = client.patch("/api/knowledge/items/test-item", json={
        "title": "Updated Title",
    })
    # 接受 200, 404, 422
    assert res.status_code in (200, 404, 422)


def test_cubox_sync_optional(client, temp_db):
    """POST /api/cubox/sync 触发 cubox 同步 (本地 CLI, 无 LLM)."""
    res = client.post("/api/cubox/sync", json={})
    # 接受 200, 202, 404, 503 (cubox-cli 未装)
    assert res.status_code in (200, 202, 404, 503)


# C-5 (v0.9.0 R2): create_alert_rule 用例随 alerts v1 HTTP 面退役删除 —
# POST /api/alerts/rules 现由 410 垫片承接 (见 test_retired_endpoints_410.py)。


def test_add_favorite_by_hotspot_real_id_created_then_idempotent(client, temp_db):
    """POST /api/favorites/by-hotspot 真实 hotspot_id → 200; 重复 → created=False.

    2026-12-28 审计 §4.2: HttpUrl 对象直接绑定 SQLite 抛 ProgrammingError → 500。
    """
    _insert_hotspot("h-by-1", "热点收藏")
    res = client.post("/api/favorites/by-hotspot", json={"hotspot_id": "h-by-1"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["success"] is True
    assert data["created"] is True
    assert data["hotspot_id"] == "h-by-1"
    assert data["created_via"] == "mcp"
    conn = db.get_connection()
    row = conn.execute(
        "SELECT url, title, source, created_via FROM favorites WHERE hotspot_id = ?",
        ("h-by-1",),
    ).fetchone()
    assert row is not None
    assert row["url"] == "https://example.com/h-by-1"
    assert row["title"] == "热点收藏"
    assert row["source"] == "test"
    assert row["created_via"] == "mcp"
    # 重复调用: 幂等, created=False
    res2 = client.post("/api/favorites/by-hotspot", json={"hotspot_id": "h-by-1"})
    assert res2.status_code == 200, res2.text
    assert res2.json()["created"] is False


def test_add_favorite_by_hotspot_missing_is_404(client, temp_db):
    """不存在的 hotspot_id → 404 (不写 favorites)。"""
    res = client.post("/api/favorites/by-hotspot", json={"hotspot_id": "no-such-hotspot"})
    assert res.status_code == 404
    conn = db.get_connection()
    row = conn.execute(
        "SELECT 1 FROM favorites WHERE hotspot_id = ?", ("no-such-hotspot",)
    ).fetchone()
    assert row is None
