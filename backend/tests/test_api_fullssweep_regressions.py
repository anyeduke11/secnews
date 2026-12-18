"""API_FULLSWEEP 2026-12-16 D1/D2/D3 回归钉（P0-1）。

三条历史线上 5xx 各自独立成测：
- D1 `/api/cache/stats` 恒 500（`TTLCache.size()` 不存在）
- D2 `/api/security/entities/{缺失 id}` 返回 500 而非 404（NotFoundException 被吞）
- D3 `/api/knowledge/search?q=` 非字符串 frontmatter title 触发 AttributeError → 500
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.exceptions import register_exception_handlers


def _client(*routers):
    # 缺 register_exception_handlers 时 NotFoundException 无处理器 → TestClient 得 500
    app = FastAPI()
    register_exception_handlers(app)
    for r in routers:
        app.include_router(r)
    return TestClient(app, raise_server_exceptions=False)


def test_cache_stats_returns_200(temp_db):
    from backend.api.cache import router

    r = _client(router).get("/api/cache/stats")
    assert r.status_code == 200, r.text
    assert "list_cache" in r.json()


def test_missing_entity_returns_404_not_500(temp_db):
    from backend.api.security import router

    r = _client(router).get("/api/security/entities/nope-does-not-exist")
    assert r.status_code == 404, r.text


def test_federation_search_tolerates_non_string_title(tmp_path, monkeypatch):
    from backend.services import federation_service as fs

    items = tmp_path / "items"
    items.mkdir()
    (items / "x.md").write_text("---\ntitle: 123\n---\n\nbody 安全\n", encoding="utf-8")
    monkeypatch.setattr(fs, "KNOWLEDGE_DIR", tmp_path)
    res = fs.search("安全")
    assert "results" in res and "total" in res
