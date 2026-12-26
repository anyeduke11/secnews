"""P1-6 守卫：MCP 工具清单在三种 gate 组合下默认面均为 21/21 可解析。

计划文件写的 `test_mcp_tool_operation_resolution.py` 即本文件（替代新建重复文件）；
同时复核 default / all-on / mcp-only-false / core-only 四种装配。
"""
from __future__ import annotations

from backend.api.mcp_operations import MCP_TOOL_OPERATION_IDS
from backend.api.mcp_types import MCP_TOOLS
from backend.services.mcp_registry_service import mcp_exposure_snapshot


def _app_with_gates(monkeypatch, gates: dict):
    from fastapi import FastAPI

    import backend.extensions as extensions
    from backend.api import register_routers

    extensions.reset_gates()
    monkeypatch.setattr(extensions, "_load_gates", lambda *_a, **_k: dict(gates))
    app = FastAPI()
    register_routers(app)
    return app


def _snap(app):
    return mcp_exposure_snapshot(
        [t["name"] for t in MCP_TOOLS], MCP_TOOL_OPERATION_IDS, app
    )


def test_default_gates_21_of_21(monkeypatch):
    from backend.extensions import reset_gates
    monkeypatch.delenv("HOTSPOT_FEATURE_GATES", raising=False)
    reset_gates()
    app = _app_with_gates(monkeypatch, {})
    snap = _snap(app)
    assert snap["declared"] == 21 and snap["resolvable"] == 21, snap["missing"]


def test_mcp_false_compat_gate_keeps_core_routes_21_of_21(monkeypatch):
    """extensions.mcp=false 仅影响 server 本体/兼容键；4 个 MCP router 已 core 化。"""
    app = _app_with_gates(monkeypatch, {"extensions": {"mcp": False}})
    snap = _snap(app)
    assert snap["resolvable"] == 21, snap["missing"]


def test_all_on_and_core_only_21_of_21(monkeypatch):
    for gates in (
        {"extensions": {"mcp": True, "agent_engine": True, "security_graph": True, "secnews": True}},
        {"extensions": dict.fromkeys(("mcp", "agent_engine", "security_graph", "secnews"), False)},
    ):
        app = _app_with_gates(monkeypatch, gates)
        snap = _snap(app)
        assert snap["resolvable"] == 21, (gates, snap["missing"])


def test_mcp_server_body_still_follows_feature_mcp(monkeypatch):
    """server 本体开关仍是 config.feature_mcp；route 可解析与 server 挂载分离。"""
    from backend.api import mcp_config
    from backend.config import config

    monkeypatch.setattr(config, "feature_mcp", False)
    assert mcp_config.is_mcp_enabled() is False
    monkeypatch.setattr(config, "feature_mcp", True)
    assert mcp_config.is_mcp_enabled() is True
