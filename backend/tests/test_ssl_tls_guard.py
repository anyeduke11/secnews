"""C-6 (v0.9.0 R2): 全仓 TLS 校验守卫 — 生产代码不得出现 `ssl=False`。

验收 (审计 C-6): ``ssl=False`` 调用 = 0；恶意信源 302 → 内网用例被拒。

范围: ``backend/**/*.py`` 排除 ``backend/tests/`` — 测试里为验证 helper 的
``ssl`` 参数而显式传 False 不算违规 (fixture 语义)。
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]

# P0-1: 重定向守卫用例会走 safe_aiohttp_connector 的预解析, 用离线假解析器。
pytestmark = pytest.mark.usefixtures("offline_dns")


def _production_files() -> list[Path]:
    return [
        p for p in BACKEND.rglob("*.py")
        if "tests" not in p.parts and "__pycache__" not in p.parts
    ]


def test_no_ssl_false_kwarg_in_production_code() -> None:
    violations: list[str] = []
    for path in _production_files():
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for kw in node.keywords:
                if kw.arg != "ssl":
                    continue
                if isinstance(kw.value, ast.Constant) and kw.value.value is False:
                    violations.append(f"{path.relative_to(BACKEND)}:{node.lineno}")
    assert violations == [], f"生产代码仍在禁用 TLS 校验: {violations}"


def test_ssl_helper_defaults_are_secure() -> None:
    """url_safety 的连接器/GET helper 默认必须校验证书 (默认 False 等于全站关闭)。"""
    import inspect

    from backend.utils import url_safety

    for fn in (url_safety.safe_aiohttp_connector, url_safety.safe_aiohttp_get):
        assert inspect.signature(fn).parameters["ssl"].default is True, fn.__name__


def test_redirect_to_internal_is_blocked() -> None:
    """恶意信源 302 → 内网: 逐跳校验必须在连接前拒绝 (C-6 验收)。"""
    from backend.utils.url_safety import UrlSafetyError, redirect_target

    with pytest.raises(UrlSafetyError, match=r"SSRF blocked|回环|私有|loopback|private"):
        redirect_target("https://evil.example.com/a", "http://127.0.0.1:8000/api/health")

    with pytest.raises(UrlSafetyError):
        redirect_target("https://evil.example.com/a", "http://localhost/admin")

    # 相对 Location 按当前 URL 解析后仍走同一校验 (公网目标放行)
    assert redirect_target("https://example.com/a", "/b") == "https://example.com/b"


@pytest.mark.asyncio
async def test_fetch_title_302_to_internal_blocked(monkeypatch) -> None:
    """端到端 (fake session): 信源返回 302 → 内网时, _fetch_title 在连接下一跳前拒绝。"""
    from backend.quality import url_content_gate as g

    # 初始 URL 校验置为 no-op (避免测试依赖真实 DNS); 逐跳校验走真实 redirect_target
    monkeypatch.setattr(g, "validate_url", lambda u: u)
    monkeypatch.setattr(g, "safe_aiohttp_connector", lambda host, ssl=True: None)

    class _FakeResp:
        status = 302
        headers = {"Location": "http://127.0.0.1:8000/api/health"}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc) -> bool:
            return False

    class _FakeSession:
        def __init__(self, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc) -> bool:
            return False

        def get(self, *args, **kwargs):
            return _FakeResp()

    monkeypatch.setattr(g.aiohttp, "ClientSession", _FakeSession)

    title, err = await g._fetch_title("https://example.com/a", 2)
    assert title == ""
    assert err is not None and err.startswith("SSRF blocked: redirect")
