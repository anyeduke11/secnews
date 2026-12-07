"""C-7 (v0.9.0 R2): 引擎进程 L3 沙箱装配 — 复用 execution_runner/sandbox.py 的 Seatbelt 原语。

边界 (与 docs/v0.9.0/V0.9.0_PI_SCOPE.md §B2 一致):
- **写**: 仅 B1 allowlist (``AGENT_ENGINE_ALLOWED_PATHS``) + 引擎运行目录
  (sessions / agentDir / 审计 / 快照 / 策略文件所在目录), 其余路径写一律被内核拒;
- **读**: blanket 放行 (node 运行时依赖复杂), 仓库根/backend 一层凭据载体
  (``.env`` / ``*.db`` / ``*.key`` / ``*.pem``) 定向禁读;
- **网**: 仅 loopback — 引擎 HTTP server 与后端出站网关都在本机, 不出公网;
- **降级**: 非 macOS 或缺 ``sandbox-exec`` → 不包装并返回 ``unavailable``
  (调用方如实回报, 不假装有沙箱); ``HOTSPOT_ENGINE_SANDBOX=0`` → ``disabled``。
"""
from __future__ import annotations

import os

from backend.services.execution_runner.sandbox import (
    build_engine_profile,
    credential_paths,
    sandbox_supported,
    wrap_engine_argv,
)

from .config import EngineConfig, repo_root

#: 回滚开关: "0" → 不加沙箱 (排障/不兼容平台逃生门)
ENGINE_SANDBOX_ENV = "HOTSPOT_ENGINE_SANDBOX"


def _credential_deny_paths() -> list[str]:
    """仓库根 + backend 一层的凭据载体 (DB / .env / 密钥)。"""
    root = repo_root()
    paths = set(credential_paths(str(root)))
    backend = root / "backend"
    if backend.is_dir():
        paths.update(credential_paths(str(backend)))
    return sorted(paths)


def _write_paths(cfg: EngineConfig) -> list[str]:
    """B1 allowlist + 引擎运行目录 (须全部可写, 否则会话/审计/快照落盘 EPERM)。"""
    paths = {str(p) for p in cfg.allowed_paths}
    paths.update(
        {
            str(cfg.sessions_dir),
            str(cfg.agent_dir),
            str(cfg.agent_dir.parent),
            str(cfg.audit_log.parent),
            str(cfg.snapshots_dir),
        }
    )
    # 策略/registry 可能被 env 指到别处 (默认在 agent_dir 内, 已在上面覆盖)
    for p in (cfg.tool_policy_path, cfg.tool_registry_path, cfg.session_index_path):
        paths.add(str(p.parent))
    return sorted({os.path.abspath(p) for p in paths})


def engine_sandbox_mode() -> str:
    """当前生效形态: disabled / unavailable / sandbox-exec。"""
    if os.environ.get(ENGINE_SANDBOX_ENV) == "0":
        return "disabled"
    return "sandbox-exec" if sandbox_supported() else "unavailable"


def build_spawn_command(cfg: EngineConfig) -> tuple[list[str], str]:
    """返回 ``(spawn argv, sandbox mode)`` — argv 未包装时就是 ``node <entry>``。"""
    mode = engine_sandbox_mode()
    base = ["node", str(cfg.entry)]
    if mode != "sandbox-exec":
        return base, mode
    profile = build_engine_profile(
        write_paths=_write_paths(cfg),
        deny_read_paths=_credential_deny_paths(),
        allow_loopback_net=True,
    )
    return wrap_engine_argv(base, profile), mode


__all__ = ["ENGINE_SANDBOX_ENV", "build_spawn_command", "engine_sandbox_mode"]
