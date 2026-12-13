"""MCP 设置 API (ungated 基础设施, 2026-09-22 设置重构 P2)。

路由清单
--------
- ``GET /api/settings/mcp/config``    stdio/SSE 配置 (依赖 server 本体, feature_mcp=false 时 404)
- ``PUT /api/settings/mcp/enabled``   切换 server 本体旗标 (kv 键 feature.mcp)

生效语义 (如实): kv 持久化 (经 SettingsService, 写入即审计) + ``config.feature_mcp``
旗标进程内立即生效; 但 ``/mcp/sse`` transport 挂载在启动期 (lifespan) —
重启后完整生效。

背景: 原两端点住在 gated mcp.py (extensions.mcp TOML 默认 false → 404),
UI 永远无法开启 MCP 的自锁; toggle 且只改进程内单例重启即丢。本文件双修。
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.config import config
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/settings", tags=["mcp-settings"])


class ToggleEnabledRequest(BaseModel):
    enabled: bool = Field(..., description="true=启用, false=停用 MCP server")


def _toggle(enabled: bool) -> dict:
    from backend.services.feature_flag_service import disable, enable

    ok = enable("mcp") if enabled else disable("mcp")
    if not ok:
        raise HTTPException(status_code=400, detail={"message": "未知 feature flag: mcp"})
    return {
        "version": API_VERSION,
        "enabled": enabled,
        "applied": ok,
        "persisted": True,
        "note": "kv 已持久化 (重启回读), config.feature_mcp 旗标即时生效; "
                "/mcp/sse transport 挂载在启动期 — 重启后完整生效",
    }


@router.get("/mcp/config")
async def get_mcp_config():
    """MCP 端点 + AI Agent settings.json 示例 (server 本体关闭时 404)。"""
    from backend.api.mcp import build_mcp_config_payload

    if not config.feature_mcp:
        raise HTTPException(status_code=404, detail={"message": "MCP server is disabled"})
    return await asyncio.to_thread(build_mcp_config_payload)


@router.put("/mcp/enabled")
async def toggle_mcp_enabled(req: ToggleEnabledRequest):
    """切换 server 本体旗标 kv 键 feature.mcp (旗标即时生效 + kv 持久化; transport 重启后完整生效)。"""
    return await asyncio.to_thread(_toggle, req.enabled)


class ToolEnabledRequest(BaseModel):
    enabled: bool = Field(..., description="true=暴露该 tool, false=从 MCP 面移除")


def _schema_of(tool: dict) -> dict:
    """Pydantic input_model → JSON Schema; 无模型/序列化失败 → {} (seed 同款)。"""
    try:
        return tool["input_model"].model_json_schema()
    except Exception:
        return {}


@router.get("/mcp/tools")
async def list_mcp_tools():
    """FR-18 清单读面 (ungated): /api/mcp/* 属 extensions.mcp 调试路由
    (默认 false → 404), 设置卡不得依赖它 (B5 复核 R2-P1-1 断链修复)。

    registry-first; 空表 (首启 seed 未跑/expired 态未 seed) 回退代码清单
    并以 note 如实声明。server_enabled 供卡片三态徽章 (未知≠已启用)。
    """
    from backend.api.mcp_config import list_mcp_tools_from_db
    from backend.api.mcp_types import MCP_TOOLS
    from backend.config import config

    tools = await asyncio.to_thread(list_mcp_tools_from_db)
    note = None
    if not tools:
        # 与 mcp_tool_registry_seed 同款序列化 (kl_status 无 input_model → {})
        tools = [
            {
                "name": t["name"], "category": t["category"],
                "description": t["description"], "enabled": True,
                "input_schema": _schema_of(t),
            }
            for t in MCP_TOOLS
        ]
        note = "registry 未 seed — 返回代码清单; 启停将在重启 seed 后落账"
    return {
        "version": API_VERSION,
        "count": len(tools),
        "tools": tools,
        "server_enabled": bool(getattr(config, "feature_mcp", True)),
        "note": note,
    }


@router.put("/mcp/tools/{tool_name}/enabled")
async def toggle_mcp_tool_enabled(tool_name: str, req: ToolEnabledRequest):
    """FR-18 单 tool 启停: 写 mcp_tool_registry.enabled。

    name 必须在代码注册表 MCP_TOOLS 内 (404 拒越界写); 暴露面在
    ``build_mcp_server`` 启动期按 registry 过滤 —— 改动**重启后生效**
    (与全局 feature.mcp 同一时序语义, 响应 note 如实声明)。
    """
    from backend.api.mcp_types import MCP_TOOLS
    from backend.services.mcp_registry_service import set_tool_enabled

    if tool_name not in {t["name"] for t in MCP_TOOLS}:
        raise HTTPException(
            status_code=404,
            detail={"message": f"unknown MCP tool: {tool_name}"},
        )
    n = await asyncio.to_thread(set_tool_enabled, tool_name, req.enabled)
    if n == 0:
        raise HTTPException(
            status_code=409,
            detail={"message": "registry 未 seed (tool 行不存在), 重启后自动补齐"},
        )
    return {
        "version": API_VERSION,
        "name": tool_name,
        "enabled": req.enabled,
        "persisted": True,
        "note": "registry 已持久化; MCP 暴露面在启动期过滤 — 重启后生效",
    }


__all__ = ["router"]
