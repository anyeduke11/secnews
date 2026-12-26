"""v0.11.0 R1: `/api/v1/signals` 退役为 410 五键信封守卫 (决策卡 3 前半).

原 T15 端点已于 R1 剃刀批次转 410 (v1_signals 停写 24 天+, 前端零调用);
本测试改断「退役可区分」: 生产 app 对 `/api/v1/signals` 及其子路径返回 410 +
五键信封, replacement 指 `/api/hotspots`。
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from backend.main import app

_KEYS = {"detail", "code", "deprecated_since", "replacement", "sunset_date"}


def test_signals_endpoint_returns_410_gone() -> None:
    client = TestClient(app)
    r = client.get("/api/v1/signals")
    assert r.status_code == 410
    body = r.json()
    assert set(body) == _KEYS
    assert body["code"] == "E_GONE"
    assert body["replacement"] == "/api/hotspots"
    assert body["deprecated_since"] == "0.11.0"


def test_signals_endpoint_absent_from_openapi() -> None:
    assert "/api/v1/signals" not in app.openapi()["paths"]
