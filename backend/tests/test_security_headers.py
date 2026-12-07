"""v0.9.0 B-4 守卫测试 — 后端安全响应头。

依据: docs/audit/FULLSITE_AUDIT_2026-12-05.md §5「SPA 无 CSP、后端无
X-Content-Type-Options / X-Frame-Options / Referrer-Policy」。
规则写成守卫 (技术原则 T1): 任何改动删掉这三个头或缩小 CSP 都会让本测试失败。
"""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_basic_security_headers_on_api(temp_db):
    from backend.main import app

    with TestClient(app) as client:
        r = client.get("/api/health")
    assert r.status_code == 200
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"


def test_csp_policy_covers_frame_ancestors_and_same_origin():
    from backend.main import _SECURITY_CSP

    assert "default-src 'self'" in _SECURITY_CSP
    assert "frame-ancestors 'none'" in _SECURITY_CSP
    assert "base-uri 'self'" in _SECURITY_CSP