"""FR-18 MCP 产品化后端: 单 tool 启停 + registry 对齐 + 暴露面过滤。

验收 (PRD FR-18): 「/settings MCP 卡: 21 tools 清单+启停+外部 agent 配置
导出」后端三面:
1. repo.update_enabled / prune_except (23 行 vs 21 清单的 dsh_* 残留清理);
2. PUT /api/settings/mcp/tools/{name}/enabled (name 越界 404, 未 seed 409);
3. build_mcp_server 的 include 集合按 registry.enabled 过滤, 且故障/空表
   fail-open 全集 (启停是收敛开关, 不得把异常放大成「MCP 全哑」)。
"""
from __future__ import annotations

import re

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


def test_gate_gap_warns_loudly(client, seeded, monkeypatch, caplog):
    """R4-api N1 守卫: 声明在册但路由未注册的 op id 必须 loud 告警。

    fastapi-mcp 对 include_operations 里解析不到的 op **静默丢弃** → 默认
    extensions.mcp=false 时「清单 21 / 实暴露 16」无声。测试环境 conftest
    把门全开 (见 test_operation_ids_pair…, 配对测试全绿即证), 故此处
    monkeypatch 门只关 mcp 再重建 app → 差集须命中 5 个入门内路由的 op。

    v0.11.0 P1-6 (D-05=①) 起 MCP 4 个 router 已升 core、默认 21/21 可解析；
    本用例改用「一个 registry enabled 的 op 从 app 移除」构造差集, 不再依赖
    mcp gate=false 的旧语义。
    """
    import logging

    from backend.api import register_routers
    from backend.api.mcp_operations import MCP_TOOL_OPERATION_IDS
    from backend.api.mcp_types import MCP_TOOLS

    # 找一个会被 MCP include 的已注册路径，从 app 的 OpenAPI 中移除模拟“未注册”
    from backend.api.mcp_types import MCP_TOOLS as _TOOLS
    from backend.services.mcp_registry_service import enabled_operation_ids
    target_path = next(
        (t["fastapi_path"] for t in _TOOLS if t["fastapi_path"].endswith("/api/profile")),
        None,
    )
    if target_path is None:
        target_path = next(
            (t["fastapi_path"] for t in _TOOLS if "profile" in t["fastapi_path"]), None
        )
    assert target_path, "MCP_TOOLS 缺少 profile 适配端点"

    class _AppProxy:
        def __init__(self, inner):
            self._inner = inner

        def openapi(self):
            spec = self._inner.openapi()
            spec = {**spec, "paths": dict(spec["paths"])}
            spec["paths"].pop(target_path, None)
            return spec

    app = _AppProxy(FastAPI())
    register_routers(app._inner)
    with caplog.at_level(logging.WARNING, logger="hotspot.mcp_registry"):
        kept = enabled_operation_ids(
            [t["name"] for t in MCP_TOOLS], MCP_TOOL_OPERATION_IDS, app=app
        )
    assert kept == list(MCP_TOOL_OPERATION_IDS)  # 返回值不变 (fail-open 语义)
    gaps = [r for r in caplog.records if "exposure gap" in r.getMessage()]
    assert len(gaps) == 1, [r.getMessage() for r in caplog.records]
    msg = gaps[0].getMessage()
    assert "1/21" in msg
    assert "get_personal_profile_api_profile_get" in msg


def test_no_gap_warning_when_all_registered(client, seeded, caplog):
    """门全开 (测试默认态): 21 op 全可解析 → 不得误报差集告警。"""
    import logging

    from backend.api.mcp_operations import MCP_TOOL_OPERATION_IDS
    from backend.api.mcp_types import MCP_TOOLS
    from backend.services.mcp_registry_service import enabled_operation_ids

    with caplog.at_level(logging.WARNING, logger="hotspot.mcp_registry"):
        enabled_operation_ids(
            [t["name"] for t in MCP_TOOLS], MCP_TOOL_OPERATION_IDS,
            app=client.app,
        )
    assert not [r for r in caplog.records if "exposure gap" in r.getMessage()]


# ── 端点 ────────────────────────────────────────────────────────────


def test_operation_ids_pair_with_mcp_tools_order(client):
    """R2-P3-1 回改: 等长换序静默关错工具——双清单 index 配对必须逐位钉死。

    enabled_operation_ids 按位置过滤 (tool_names ↔ operation_ids zip), 两表
    等长但换序 → 关 A 实际摘 B 的 op, 全链路无告警。本测试用真实 app 的
    OpenAPI 文档把 MCP_TOOL_OPERATION_IDS[i] 解析到 path+method, 断言与
    MCP_TOOLS[i].fastapi_path/method 一致 (既有 resolve 测试只查存在性)。
    """
    from backend.api.mcp_config import MCP_TOOL_OPERATION_IDS
    from backend.api.mcp_types import MCP_TOOLS

    assert len(MCP_TOOLS) == len(MCP_TOOL_OPERATION_IDS)
    id2loc = {
        op["operationId"]: (path, method.upper())
        for path, methods in client.app.openapi()["paths"].items()
        for method, op in methods.items()
        if isinstance(op, dict) and op.get("operationId")
    }
    for tool, op_id in zip(MCP_TOOLS, MCP_TOOL_OPERATION_IDS, strict=True):
        loc = id2loc.get(op_id)
        assert loc is not None, f"{op_id} 不在 OpenAPI (漂移)"
        # 路径模板归一化 ({参数名} 差异不算失配), method 严格一致
        norm = re.sub(r"\{[^}]+\}", "{}", loc[0])
        declared = re.sub(r"\{[^}]+\}", "{}", tool["fastapi_path"])
        assert (norm, loc[1]) == (declared, tool["method"].upper()), (
            f"清单换序嫌疑: MCP_TOOLS[{tool['name']}] 声明 "
            f"{tool['fastapi_path']} {tool['method']} 但 op {op_id} 解析为 {loc}"
        )


def test_settings_mcp_tools_ungated_endpoint(client, seeded):
    """R2-P1-1: /api/settings/mcp/tools (ungated) 返回 registry 清单 + server_enabled。

    清单读面不依赖 extensions.mcp 调试门 (默认 false), 否则 /settings 卡在
    默认配置下渲染 0 工具 (B5 复核断链修复)。
    """
    from backend.api.mcp_types import MCP_TOOLS
    from backend.config import config

    r = client.get("/api/settings/mcp/tools")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["count"] == len(MCP_TOOLS)
    assert {t["name"] for t in body["tools"]} == {t["name"] for t in MCP_TOOLS}
    assert body["server_enabled"] == bool(config.feature_mcp)


def test_settings_mcp_tools_unseeded_falls_back_to_code(client, temp_db):
    """R2-P1-1: registry 空表 → 回退代码 MCP_TOOLS 清单 (note 如实声明)。"""
    from backend.api.mcp_types import MCP_TOOLS

    r = client.get("/api/settings/mcp/tools")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["count"] == len(MCP_TOOLS)
    assert body.get("note"), "空表回退必须带 note 声明"
    assert all(t["enabled"] for t in body["tools"])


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
