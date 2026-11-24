"""v1.7 Phase 7 — MCP Server 基础测试.

覆盖:
  - FastApiMCP 启动 / 关闭
  - tools/list 返回 9 个 tool
  - mcp_tool_registry seeding 幂等性
  - feature.mcp_server toggle → /api/mcp/status 反映
"""
from __future__ import annotations

import pytest

from backend.config import config
from backend.repository import db


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    test_db = tmp_path / "test_mcp.db"
    monkeypatch.setattr(config, "db_path", test_db)
    db.close_db()
    db.init_db()
    yield test_db
    db.close_db()


def test_is_mcp_enabled_default():
    """默认 feature.mcp_server=True (Option A 默认开)."""
    from backend.services.feature_flag_service import is_enabled
    assert is_enabled("mcp") is True


def test_mcp_tool_registry_table_exists(temp_db):
    """migration 037 已建 mcp_tool_registry 表."""
    conn = db.get_connection()
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='mcp_tool_registry'"
    ).fetchall()
    assert len(rows) == 1


def test_seed_idempotent(temp_db):
    """重复调用 mcp_tool_registry_seed 不会重复插入 (启动幂等)."""
    from backend.api.mcp_config import mcp_tool_registry_seed
    mcp_tool_registry_seed()
    inserted_second = mcp_tool_registry_seed()
    # 第二次应返回 0 (无新增)
    assert inserted_second == 0
    # 表中应有 21 个 tool (Phase 15 基础 9 + v0.5 §18 wiki_* 4 + wiki_write
    # + Phase 5 kl 3 + v0.8.7 P3-B v1 执行域只读 4; dsh_* 2 随 A5 退役)
    conn = db.get_connection()
    rows = conn.execute("SELECT COUNT(*) AS n FROM mcp_tool_registry").fetchone()
    assert int(rows["n"]) == 21


def test_mcp_status_endpoint(temp_db):
    """GET /api/mcp/status 返回 enabled / transport / tools_count."""
    from backend.api.mcp_config import mcp_tool_registry_seed
    mcp_tool_registry_seed()  # 显式 seed (lifespan 不在 test fixture 跑)

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.api.mcp import router as mcp_router

    app = FastAPI()
    app.include_router(mcp_router)
    client = TestClient(app)
    res = client.get("/api/mcp/status")
    assert res.status_code == 200
    data = res.json()
    assert "enabled" in data
    assert "transport" in data
    assert "tools_count" in data
    assert data["tools_count"] == 21


def test_mcp_tools_endpoint(temp_db):
    """GET /api/mcp/tools 返回全部 tool 元数据 (10 读 + 5 写)."""
    from backend.api.mcp_config import mcp_tool_registry_seed
    mcp_tool_registry_seed()

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.api.mcp import router as mcp_router

    app = FastAPI()
    app.include_router(mcp_router)
    client = TestClient(app)
    res = client.get("/api/mcp/tools")
    assert res.status_code == 200
    data = res.json()
    tools = data.get("tools", [])
    assert len(tools) == 21

    categories = [t["category"] for t in tools]
    # v0.8.7 P3-B 新增 4 read (list_proposals/list_runs/list_artifacts/list_cases)
    # 旧 12 read + 7 write = 19; dsh_* 2 读随 A5 退役 → 14 read + 7 write = 21
    assert categories.count("read") == 14
    assert categories.count("write") == 7


def test_operation_ids_resolve_in_openapi():
    """MCP_TOOL_OPERATION_IDS 每条必须在真实 app OpenAPI 中可解析。

    fastapi-mcp include_operations 对不存在的 operation_id 静默丢弃工具
    (路由函数改名/路径迁移即触发), 本测试防该类静默漂移。
    """
    from fastapi import FastAPI

    from backend.api import register_routers
    from backend.api.mcp_config import MCP_TOOL_OPERATION_IDS

    app = FastAPI()
    register_routers(app)
    spec = app.openapi()
    live_ops = {
        op["operationId"]
        for path_item in spec["paths"].values()
        for op in path_item.values()
        if isinstance(op, dict) and "operationId" in op
    }
    missing = [oid for oid in MCP_TOOL_OPERATION_IDS if oid not in live_ops]
    assert missing == [], (
        f"MCP_TOOL_OPERATION_IDS 含不可解析条目 (工具会被静默丢弃): {missing}"
    )


def test_new_read_tools_bound_to_real_routes():
    """P3-B 4 个只读工具的 fastapi_path+method 与真实路由 1:1 对应。"""
    from fastapi import FastAPI

    from backend.api import register_routers
    from backend.api.mcp_types import MCP_TOOLS

    app = FastAPI()
    register_routers(app)
    spec = app.openapi()

    by_name = {t["name"]: t for t in MCP_TOOLS}
    for name in ("list_proposals", "list_runs", "list_artifacts", "list_cases"):
        tool = by_name[name]
        assert tool["category"] == "read"
        path_item = spec["paths"].get(tool["fastapi_path"])
        assert path_item is not None, f"{name}: {tool['fastapi_path']} 不在 OpenAPI"
        assert tool["method"].lower() in path_item, (
            f"{name}: {tool['method']} 未绑定到 {tool['fastapi_path']}"
        )


def test_toggle_mcp_enabled(temp_db):
    """PUT /api/settings/mcp/enabled 切换 feature.mcp_server (P2: 端点迁 mcp_settings_api)."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend.api.mcp_settings_api import router as mcp_settings_router

    app = FastAPI()
    app.include_router(mcp_settings_router)
    client = TestClient(app)

    # 关闭
    res = client.put("/api/settings/mcp/enabled", json={"enabled": False})
    assert res.status_code == 200
    from backend.services.feature_flag_service import is_enabled
    assert is_enabled("mcp") is False

    # 开启
    res = client.put("/api/settings/mcp/enabled", json={"enabled": True})
    assert res.status_code == 200
    assert is_enabled("mcp") is True
