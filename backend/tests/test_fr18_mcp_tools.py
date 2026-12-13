"""FR-18 MCP 产品化后端: 单 tool 启停 + registry 对齐 + 暴露面过滤。

验收 (PRD FR-18): 「/settings MCP 卡: 21 tools 清单+启停+外部 agent 配置
导出」后端三面:
1. repo.update_enabled / prune_except (23 行 vs 21 清单的 dsh_* 残留清理);
2. PUT /api/settings/mcp/tools/{name}/enabled (name 越界 404, 未 seed 409);
3. build_mcp_server 的 include 集合按 registry.enabled 过滤, 且故障/空表
   fail-open 全集 (启停是收敛开关, 不得把异常放大成「MCP 全哑」)。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture()
def client(temp_db) -> TestClient:  # temp_db 来自 conftest (隔离库)
    from backend.api import register_routers
    from backend.api.middleware import TraceIDMiddleware
    from backend.exceptions import register_exception_handlers

    app = FastAPI()
    app.add_middleware(TraceIDMiddleware)
    register_exception_handlers(app)
    register_routers(app)
    return TestClient(app)


@pytest.fixture()
def seeded(temp_db):
    from backend.api.mcp_config import mcp_tool_registry_seed

    mcp_tool_registry_seed()


# ── repo 层 ─────────────────────────────────────────────────────────


def test_update_enabled_and_prune(seeded):
    from backend.api.mcp_types import MCP_TOOLS
    from backend.repository.mcp_tool_registry_repo import mcp_tool_registry_repo

    name = MCP_TOOLS[0]["name"]
    assert mcp_tool_registry_repo.update_enabled(name, False) == 1
    row = next(
        r for r in mcp_tool_registry_repo.list_tools() if r["name"] == name
    )
    assert not row["enabled"]
    # 未知 name rowcount=0 (端点先以 MCP_TOOLS 校验, repo 不抛)
    assert mcp_tool_registry_repo.update_enabled("no_such_tool", True) == 0

    # prune: 塞两条退役行 → seed 清单外全删; 空 keep 防御不清表
    from backend.repository.db import get_connection

    conn = get_connection()
    conn.execute(
        "INSERT INTO mcp_tool_registry (name, category, description,"
        " input_schema, enabled, version, created_at)"
        " VALUES ('dsh_analyze','read','x','{}',1,'v','now'),"
        " ('dsh_session','read','y','{}',1,'v','now')"
    )
    assert mcp_tool_registry_repo.prune_except(
        [t["name"] for t in MCP_TOOLS]) == 2
    assert mcp_tool_registry_repo.prune_except([]) == 0
    assert conn.execute(
        "SELECT COUNT(*) FROM mcp_tool_registry").fetchone()[0] == len(MCP_TOOLS)


def test_seed_prunes_stale_on_startup(seeded):
    """启动 seed 自带 prune — 活库「23 行 vs 21 清单」的 dsh_* 残留自动收敛。"""
    from backend.repository.db import get_connection

    db = get_connection()
    db.execute(
        "INSERT OR IGNORE INTO mcp_tool_registry (name, category, description,"
        " input_schema, enabled, version, created_at)"
        " VALUES ('dsh_analyze','read','x','{}',1,'v','now')"
    )
    db.commit()
    from backend.api.mcp_config import mcp_tool_registry_seed
    from backend.api.mcp_types import MCP_TOOLS

    mcp_tool_registry_seed()
    names = {r["name"] for r in db.execute("SELECT name FROM mcp_tool_registry")}
    assert "dsh_analyze" not in names
    assert names == {t["name"] for t in MCP_TOOLS}


# ── 暴露面过滤 ──────────────────────────────────────────────────────


def test_enabled_operation_ids_filters_and_failopens(seeded):
    from backend.api.mcp_operations import MCP_TOOL_OPERATION_IDS
    from backend.api.mcp_types import MCP_TOOLS
    from backend.repository.db import get_connection
    from backend.services.mcp_registry_service import enabled_operation_ids

    _f = lambda: enabled_operation_ids(  # noqa: E731 — 双清单入参同形, 收个短名
        [t["name"] for t in MCP_TOOLS], MCP_TOOL_OPERATION_IDS)

    # 全 enabled → 全集
    assert _f() == list(MCP_TOOL_OPERATION_IDS)

    # 关第 1 个 → 对应 op id 移除, 其余不动
    disabled_name = MCP_TOOLS[0]["name"]
    get_connection().execute(
        "UPDATE mcp_tool_registry SET enabled=0 WHERE name=?", (disabled_name,)
    )
    kept = _f()
    assert len(kept) == len(MCP_TOOL_OPERATION_IDS) - 1
    assert MCP_TOOL_OPERATION_IDS[0] not in kept

    # registry 空表 → fail-open 全集 (首启 seed 未跑不得把 MCP 打哑)
    get_connection().execute("DELETE FROM mcp_tool_registry")
    assert _f() == list(MCP_TOOL_OPERATION_IDS)

    # 清单错位 (工具数 != op 数) → fail-open 全集
    assert enabled_operation_ids(["a"], MCP_TOOL_OPERATION_IDS) == \
        list(MCP_TOOL_OPERATION_IDS)


# ── 端点 ────────────────────────────────────────────────────────────


def test_tool_toggle_endpoint(client, seeded):
    from backend.api.mcp_types import MCP_TOOLS

    name = MCP_TOOLS[1]["name"]
    r = client.put(f"/api/settings/mcp/tools/{name}/enabled",
                   json={"enabled": False})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["enabled"] is False and body["persisted"] is True
    assert "重启" in body["note"]

    from backend.repository.db import get_connection
    enabled = get_connection().execute(
        "SELECT enabled FROM mcp_tool_registry WHERE name=?", (name,)
    ).fetchone()[0]
    assert enabled == 0

    assert client.put(
        "/api/settings/mcp/tools/not_a_tool/enabled",
        json={"enabled": True}).status_code == 404


def test_tool_toggle_endpoint_unseeded_409(client, temp_db):
    from backend.api.mcp_types import MCP_TOOLS

    r = client.put(
        f"/api/settings/mcp/tools/{MCP_TOOLS[0]['name']}/enabled",
        json={"enabled": False})
    assert r.status_code == 409  # 表无行: registry 未 seed, 提示重启补齐
