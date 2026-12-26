"""P1-6 (FR-18 / D-05=①): 默认 gates 下 MCP 21/21 可解析守卫。"""
from __future__ import annotations

from backend.api.mcp_operations import MCP_TOOL_OPERATION_IDS
from backend.api.mcp_types import MCP_TOOLS
from backend.services.mcp_registry_service import mcp_exposure_snapshot


def _default_app():
    from fastapi import FastAPI

    from backend.api import register_routers
    app = FastAPI()
    register_routers(app)
    return app


def test_default_gates_expose_all_21_mcp_ops():
    app = _default_app()
    snap = mcp_exposure_snapshot([t["name"] for t in MCP_TOOLS], MCP_TOOL_OPERATION_IDS, app)
    assert snap["declared"] == 21
    assert snap["resolvable"] == 21, snap["missing"]
    assert snap["missing"] == []


def test_mcp_gate_default_true_and_env_override_still_works(monkeypatch):
    from backend.extensions import is_extension_enabled, reset_gates
    reset_gates()
    monkeypatch.delenv("HOTSPOT_FEATURE_GATES", raising=False)
    assert is_extension_enabled("mcp") is True
    monkeypatch.setenv("HOTSPOT_FEATURE_GATES", '{"extensions": {"mcp": false}}')
    reset_gates()
    assert is_extension_enabled("mcp") is False
    reset_gates()
