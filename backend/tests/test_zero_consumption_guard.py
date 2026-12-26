"""P2-2 零消费接口处置守卫：13 个旧版同义接口从 OpenAPI 隐藏、实现保留兼容。"""
from __future__ import annotations

from pathlib import Path

from backend.main import app

_HIDDEN = [
    ("GET", "/api/kl/concepts"),
    ("GET", "/api/kl/graph"),
    ("POST", "/api/kl/import/bookmarks"),
    ("GET", "/api/kl/items/{item_id}"),
    ("PUT", "/api/kl/items/{item_id}"),
    ("GET", "/api/kl/liveness"),
    ("POST", "/api/kl/pipeline/advance"),
    ("POST", "/api/kl/pipeline/drain"),
    ("POST", "/api/kl/pipeline/retry"),
    ("GET", "/api/reports/daily"),
    ("GET", "/api/reports/monthly"),
    ("GET", "/api/secnews/feed"),
    ("GET", "/api/secnews/knowledge"),
]

_DISPOSITION = Path(__file__).resolve().parents[2] / "docs" / "audit" / "zero_consumption_disposition_2026-12-22.md"


def test_hidden_legacy_endpoints_absent_from_openapi():
    paths = app.openapi()["paths"]
    for method, path in _HIDDEN:
        item = paths.get(path, {})
        assert method.lower() not in item, f"{method} {path} 应已从 OpenAPI 隐藏"


def test_replacement_overview_endpoints_still_visible():
    paths = app.openapi()["paths"]
    for path in (
        "/api/reports/daily/overview",
        "/api/reports/monthly/overview",
        "/api/knowledge/items",
        "/api/kl/pipeline/stats",
        "/api/secnews/stats",
    ):
        assert path in paths, f"替代入口缺失: {path}"


def test_legacy_kl_router_kept_for_compatibility():
    """隐藏不等于删除：旧 router 仍保留，兼容既有客户端/安全回归。"""
    from backend.api.kl_pipeline_api import router

    paths = {getattr(r, "path", "") for r in router.routes}
    assert "/api/kl/items/{item_id}" in paths
    assert "/api/kl/concepts" in paths


def test_disposition_doc_lists_all_hidden_endpoints():
    text = _DISPOSITION.read_text(encoding="utf-8")
    for _method, path in _HIDDEN:
        assert path in text, f"处置登记缺少 {path}"
