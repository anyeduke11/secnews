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
from .sandbox import build_spawn_command, engine_sandbox_mode
from .write_ops_registry import WRITE_OPS_ENV, WRITEBACK_ENV, write_ops_enabled

log = logging.getLogger(__name__)

SUPERVISED_NAME = "agent_engine"

_proc = ProcessSupervisor(max_restarts=3)


def _command(cfg: EngineConfig) -> list[str]:
    """逻辑命令 (不含沙箱包装) — 供 command_guard argv 白名单校验。"""
    return ["node", str(cfg.entry)]


def _spawn_command(cfg: EngineConfig) -> list[str]:
    """实际 spawn 命令 — C-7: macOS 下套 sandbox-exec (写/网络/凭据读边界),
    非 macOS 降级为原 argv (mode=unavailable, 由状态快照如实回报)。"""
    argv, _mode = build_spawn_command(cfg)
    return argv


def _env(cfg: EngineConfig) -> dict[str, str]:
    # v0.11.0 P1-7 (F-10): 子进程 env 最小化 — 只透传启动必需的宿主变量，
    # 不透传 provider key / 后端全权 token；受管引擎需要的 AGENT_ENGINE_* 显式注入。
    _allow_prefixes = (
        "PATH", "HOME", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL", "LC_CTYPE",
        "LC_MESSAGES", "USER", "LOGNAME", "SHELL", "PWD", "TERM",
        "NODE_OPTIONS", "NODE_PATH",
    )
    env = {k: v for k, v in os.environ.items() if k in _allow_prefixes}
    # 受管引擎自身显式配置（AGENT_ENGINE_*）原样透传（非凭据，除下面重新注入的 token）
    for k, v in os.environ.items():
        if k.startswith("AGENT_ENGINE_") and k != "AGENT_ENGINE_TOKEN":
            env[k] = v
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
    # FR-9 写回白名单: 仅在显式开启 (=1) 时下发开关与文件路径; 未开启则从子进程
    # env 移除两键 —— 引擎自行读 os.environ 也拿不到 (与 agentdir 物化同一判定源)
    if write_ops_enabled():
        env[WRITE_OPS_ENV] = str(cfg.write_ops_path)
        env[WRITEBACK_ENV] = "1"
    else:
        env.pop(WRITE_OPS_ENV, None)
        env.pop(WRITEBACK_ENV, None)
    # T3 ① fail-closed: 后端默认不向引擎放行任何工具; 需要时由 operator 显式设白名单覆盖
    env.setdefault("AGENT_ENGINE_TOOLS", "none")
    # v0.9.0 B-4 (DEV-0518): 已解析后端 token (三态在此统一解析一次)。
    # v0.11.0 P1 修复 (2026-12-28 自动审查 item 11): builtin_fetch 取数凭据 =
    # scope 受限只读令牌 (由后端 token 派生; TokenAuthMiddleware 只放行 GET +
    # builtin_fetch 白名单路径) — P1-7 后默认不注 admin token 导致重启后全 401,
    # 现改注只读令牌, 不再依赖 admin opt-in。
    from backend.api.api_token import (
        ENGINE_FETCH_TOKEN_ENV,
        resolve_api_token,
        resolve_fetch_token,
    )

    env[ENGINE_FETCH_TOKEN_ENV] = resolve_fetch_token()
    # v0.11.0 P1-7 (B-v0110-P1 #5a): 白名单模式下不再回填后端全权 admin token；
    # 显式 opt-in 才回填 (builtin_act 写回等需要; 高风险, 见 RUNBOOK)。
    if os.environ.get("AGENT_ENGINE_INJECT_BACKEND_TOKEN") == "1":
        env["HOTSPOT_API_TOKEN"] = resolve_api_token()
    return env


def _snapshot(cfg: EngineConfig, snap: dict[str, Any]) -> dict[str, Any]:
    out = dict(snap)
    out["ok"] = bool(out.get("running"))
    out["token_configured"] = cfg.token_configured
    out["base_url"] = cfg.base_url
    out["entry_exists"] = cfg.entry.is_file()
    # C-7: 如实回报 L3 沙箱形态 (disabled / unavailable / sandbox-exec)
    out["sandbox"] = engine_sandbox_mode()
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
        snap = _proc.poll(SUPERVISED_NAME, command=_spawn_command(cfg),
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
    # C-7: 校验通过后再套 L3 沙箱 (sandbox-exec 不在 command_guard 白名单内,
    # 故白名单校验针对逻辑命令 node <entry>, 包装只发生在 spawn 层)
    return _snapshot(cfg, _proc.start(SUPERVISED_NAME, _spawn_command(cfg),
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
