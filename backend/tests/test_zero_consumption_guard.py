"""v0.11.0 R1 零消费接口退役守卫 — 旧 KL legacy 13 转 410 五键信封 (决策卡 1=A)。

原 P2-2 (2026-12-22) 把 13 个旧版同义接口从 OpenAPI 隐藏 (include_in_schema=False,
实现保留); v0.11.0 R1 剃刀批次升级为 410 垫片并删除 handler 实现 —— 语义统一为
「退役 = 410」(可与「从未存在 = 404」区分), replacement 按处置表给全。
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app

# (method, 探测 URL) — 退役的 13 个 legacy operation; 探测 URL 用具体值覆盖 path 参数。
_RETIRED = [
    ("GET", "/api/kl/concepts"),
    ("GET", "/api/kl/graph"),
    ("POST", "/api/kl/import/bookmarks"),
    ("GET", "/api/kl/items/any-id"),
    ("PUT", "/api/kl/items/any-id"),
    ("GET", "/api/kl/liveness"),
    ("POST", "/api/kl/pipeline/advance"),
    ("POST", "/api/kl/pipeline/drain"),
    ("POST", "/api/kl/pipeline/retry"),
    ("GET", "/api/reports/daily"),
    ("GET", "/api/reports/monthly"),
    ("GET", "/api/secnews/feed"),
    ("GET", "/api/secnews/knowledge"),
]

# 退役 operation 对应的 OpenAPI path 模板 (path 参数保留模板占位)
_RETIRED_OPENAPI_PATHS = [
    "/api/kl/concepts",
    "/api/kl/graph",
    "/api/kl/import/bookmarks",
    "/api/kl/items/{item_id}",
    "/api/kl/liveness",
    "/api/kl/pipeline/advance",
    "/api/kl/pipeline/drain",
    "/api/kl/pipeline/retry",
    "/api/reports/daily",
    "/api/reports/monthly",
    "/api/secnews/feed",
    "/api/secnews/knowledge",
]

_KEYS = {"detail", "code", "deprecated_since", "replacement", "sunset_date"}

_DISPOSITION = Path(__file__).resolve().parents[2] / "docs" / "audit" / "zero_consumption_disposition_2026-12-22.md"


@pytest.mark.parametrize("method,url", _RETIRED)
def test_retired_legacy_endpoints_return_410(method: str, url: str):
    """13 条 legacy 全部返回 410 五键信封 (退役可区分, 非 404)。"""
    client = TestClient(app)
    r = client.request(method, url)
    assert r.status_code == 410, f"{method} {url} 应返回 410, 实得 {r.status_code}"
    body = r.json()
    assert set(body) == _KEYS, f"{method} {url} 信封键不符: {sorted(body)}"
    assert body["code"] == "E_GONE"


def test_retired_legacy_endpoints_absent_from_openapi():
    """退役面不再产出 OpenAPI operation (含路径参数模板)。"""
    paths = app.openapi()["paths"]
    for path in _RETIRED_OPENAPI_PATHS:
        assert path not in paths, f"{path} 应已从 OpenAPI 移除"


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


def test_live_kl_endpoints_still_work():
    """存活面未被 410 前缀垫片吞掉 (注册序保证真实路由先于垫片)。"""
    paths = app.openapi()["paths"]
    for path in (
        "/api/kl/import/url",
        "/api/kl/inbox/scan",
        "/api/kl/inbox/list",
        "/api/kl/quarantine/list",
        "/api/kl/pipeline/stats",
        "/api/kl/liveness/sweep",
    ):
        assert path in paths, f"存活 KL 端点被误吞: {path}"


def test_disposition_doc_lists_all_retired_endpoints():
    text = _DISPOSITION.read_text(encoding="utf-8")
    for _method, url in _RETIRED:
        # path 参数占位归一 (探测 URL 的 any-id → {item_id})
        needle = url.replace("/any-id", "/{item_id}")
        assert needle in text, f"处置登记缺少 {needle}"
