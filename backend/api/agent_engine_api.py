"""引擎控制面 API (v0.8.10 P0-b B2, gate ``agent_engine`` 默认关)。

路由清单
--------
- ``GET  /api/agent-engine/status``                 进程快照 (running/last_error/token_configured)
- ``GET  /api/agent-engine/health``                 引擎 /health 直连探测 (网络不可达 → 502)
- ``POST /api/agent-engine/start``                  幂等启动受管子进程 (前置不满足 → 409)
- ``POST /api/agent-engine/stop``                   终止受管子进程
- ``GET  /api/agent-engine/sessions``               会话列表
- ``POST /api/agent-engine/sessions``               新建会话 {role} → 201
- ``GET  /api/agent-engine/sessions/{sid}``         会话详情 (含 events)
- ``POST /api/agent-engine/sessions/{sid}/prompt``  回合输入 → 202 running
- ``DELETE /api/agent-engine/sessions/{sid}``       删除会话 (running → 409)

失败语义: 网络层不可达 → 502; 引擎 HTTP 状态码原样透传; token 未配置 → 503。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/agent-engine", tags=["agent-engine"])


class CreateSessionRequest(BaseModel):
    role: str = Field(..., min_length=1, max_length=200, description="会话角色 (prompt 角色卡)")


class PromptRequest(BaseModel):
    text: str = Field(..., min_length=1, description="本回合输入文本")


def _call(method: str, *args: Any, need_token: bool = True) -> Any:
    """在客户端会话内调用一个引擎端点, 统一映射错误 (阻塞调用, 由路由放入线程)。"""
    from backend.agent_engine.client import EngineClientError, client_from_config
    from backend.agent_engine.config import load_config

    if need_token and not load_config().token_configured:
        raise HTTPException(
            status_code=503,
            detail={"message": "AGENT_ENGINE_TOKEN 未配置, 引擎 API 不可用"},
        )
    try:
        with client_from_config() as client:
            return getattr(client, method)(*args)
    except EngineClientError as exc:
        raise HTTPException(
            status_code=exc.status_code or 502,
            detail={"message": str(exc)},
        ) from exc


def _audit(action: str, snap: dict[str, Any]) -> None:
    from backend.observability_records import record_audit

    record_audit(
        "web",
        action,
        target="agent_engine",
        detail={
            "running": snap.get("running"),
            "pid": snap.get("pid"),
            "last_error": snap.get("last_error"),
        },
    )


@router.get("/status")
async def engine_status() -> dict[str, Any]:
    from backend.agent_engine import supervisor
    from backend.config import config
    from backend.extensions import is_extension_enabled

    snap = await asyncio.to_thread(supervisor.status)
    # V4-2 (PRD §3.6 #2): 两套开关并列暴露 — gate 是控制面 (路由/autostart/job),
    # pi_executor_enabled 是执行体二次确认 (execution_runner), 同时为真才实际执行。
    snap["gate_enabled"] = is_extension_enabled("agent_engine")
    snap["pi_executor_enabled"] = bool(config.pi_executor_enabled)
    return snap


@router.get("/health")
async def engine_health() -> dict[str, Any]:
    return await asyncio.to_thread(_call, "health_check", need_token=False)


@router.post("/start")
async def engine_start() -> dict[str, Any]:
    from backend.agent_engine import supervisor

    snap = await asyncio.to_thread(supervisor.start)
    await asyncio.to_thread(_audit, "engine.start", snap)
    if not snap.get("running"):
        raise HTTPException(
            status_code=409,
            detail={"message": snap.get("last_error") or "引擎未能启动", "status": snap},
        )
    return snap


@router.post("/stop")
async def engine_stop() -> dict[str, Any]:
    from backend.agent_engine import supervisor

    snap = await asyncio.to_thread(supervisor.stop, 5.0)
    await asyncio.to_thread(_audit, "engine.stop", snap)
    return snap


@router.get("/sessions")
async def list_sessions() -> dict[str, Any]:
    return await asyncio.to_thread(_call, "list_sessions")


@router.post("/sessions", status_code=201)
async def create_session(req: CreateSessionRequest) -> dict[str, Any]:
    return await asyncio.to_thread(_call, "create_session", req.role)


@router.get("/sessions/{session_id}")
async def get_session(session_id: str) -> dict[str, Any]:
    return await asyncio.to_thread(_call, "get_session", session_id)


@router.post("/sessions/{session_id}/prompt", status_code=202)
async def send_prompt(session_id: str, req: PromptRequest) -> dict[str, Any]:
    return await asyncio.to_thread(_call, "send_prompt", session_id, req.text)


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: str) -> None:
    await asyncio.to_thread(_call, "delete_session", session_id)


__all__ = ["router"]
