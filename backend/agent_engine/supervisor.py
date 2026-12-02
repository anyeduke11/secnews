"""引擎进程监督 — 复用 ``process_supervisor.ProcessSupervisor`` 启停受管子进程。

- 启动命令固定 ``node agent-engine/dist/main.js``, argv[0] 经 command_guard 白名单
- token / 端口 / 会话目录 / agentDir / 端点白名单经 env 注入子进程 (与 ``src/config.ts::loadConfig`` 同名)
- 启动前 ``ensure_agent_dir`` 物化 models.json/settings.json (D1=a: 模型指向本机出站网关)
- token 缺失或引擎产物缺失时不 spawn, 由 ``last_error`` 如实回报 (fail-loud)
- gate ``agent_engine`` 关闭时 autostart 为 no-op (路由本身也不注册)
"""
from __future__ import annotations

import logging
import os
from typing import Any

from backend.extensions import is_extension_enabled
from backend.services.command_guard import validate_command_argv
from backend.services.process_supervisor import ProcessSupervisor

from .agentdir import ensure_agent_dir
from .config import EngineConfig, load_config

log = logging.getLogger(__name__)

SUPERVISED_NAME = "agent_engine"

_proc = ProcessSupervisor(max_restarts=3)


def _command(cfg: EngineConfig) -> list[str]:
    return ["node", str(cfg.entry)]


def _env(cfg: EngineConfig) -> dict[str, str]:
    env = dict(os.environ)
    env["AGENT_ENGINE_TOKEN"] = cfg.token
    env["AGENT_ENGINE_PORT"] = str(cfg.port)
    env["AGENT_ENGINE_SESSIONS_DIR"] = str(cfg.sessions_dir)
    env["AGENT_ENGINE_AGENT_DIR"] = str(cfg.agent_dir)
    # B1: builtin_fetch 端点白名单 / 取数基址 / 审计通道 (与 agent-engine/src/config.ts 同名)
    env["AGENT_ENGINE_TOOL_REGISTRY"] = str(cfg.tool_registry_path)
    env["AGENT_ENGINE_BACKEND_BASE_URL"] = cfg.backend_base_url
    env["AGENT_ENGINE_AUDIT_LOG"] = str(cfg.audit_log)
    # B1~B4: 策略文件 (agentdir.write_tool_policy 物化) — 引擎只读, 缺失即 fail-closed
    env["AGENT_ENGINE_TOOL_POLICY"] = str(cfg.tool_policy_path)
    # T3 ① fail-closed: 后端默认不向引擎放行任何工具; 需要时由 operator 显式设白名单覆盖
    env.setdefault("AGENT_ENGINE_TOOLS", "none")
    return env


def _snapshot(cfg: EngineConfig, snap: dict[str, Any]) -> dict[str, Any]:
    out = dict(snap)
    out["ok"] = bool(out.get("running"))
    out["token_configured"] = cfg.token_configured
    out["base_url"] = cfg.base_url
    out["entry_exists"] = cfg.entry.is_file()
    return out


def _refuse(cfg: EngineConfig, reason: str) -> dict[str, Any]:
    """不满足启动前置条件: 不 spawn, 如实回报原因。"""
    snap = _snapshot(cfg, _proc.status(SUPERVISED_NAME))
    snap["running"] = False
    snap["ok"] = False
    snap["last_error"] = reason
    return snap


def status() -> dict[str, Any]:
    """状态快照; token 已配置时顺带做意外退出检测 (崩溃则有限自动重启)。"""
    cfg = load_config()
    if cfg.token_configured:
        snap = _proc.poll(SUPERVISED_NAME, command=_command(cfg),
                          cwd=str(cfg.cwd), env=_env(cfg))
    else:
        snap = _proc.status(SUPERVISED_NAME)
    return _snapshot(cfg, snap)


def start() -> dict[str, Any]:
    """幂等启动 (已运行则直接返回现状)。"""
    cfg = load_config()
    if not cfg.token_configured:
        return _refuse(cfg, "AGENT_ENGINE_TOKEN 未配置 (引擎 fail-closed, 拒绝启动)")
    if not cfg.entry.is_file():
        return _refuse(cfg, f"引擎产物缺失: {cfg.entry} (先 cd agent-engine && pnpm build)")
    try:
        ensure_agent_dir(cfg)
    except OSError as e:
        return _refuse(cfg, f"agentDir 物化失败: {cfg.agent_dir} ({e})")
    command = _command(cfg)
    try:
        validate_command_argv(command)
    except ValueError as e:
        return _refuse(cfg, str(e))
    return _snapshot(cfg, _proc.start(SUPERVISED_NAME, command,
                                      cwd=str(cfg.cwd), env=_env(cfg)))


def stop(timeout: float = 5.0) -> dict[str, Any]:
    return _snapshot(load_config(), _proc.stop(SUPERVISED_NAME, timeout=timeout))


def restart() -> dict[str, Any]:
    stop()
    return start()


def autostart_if_enabled() -> dict[str, Any] | None:
    """startup 钩子: gate 关闭时 no-op (返回 None)。"""
    if not is_extension_enabled("agent_engine"):
        return None
    snap = start()
    if not snap.get("running"):
        log.warning("agent_engine autostart skipped: %s", snap.get("last_error"))
    return snap


__all__ = ["SUPERVISED_NAME", "autostart_if_enabled", "restart", "start", "status", "stop"]
