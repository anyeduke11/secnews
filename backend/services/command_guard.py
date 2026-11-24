"""命令白名单守卫 — 受管子进程启动命令的 argv[0] 校验 (v0.8.10 P0-a 迁出)。

来源: 原 ``backend/services/dsh/supervisor.py`` 的 P0-A RCE 加固段
(FIRST_PRINCIPLES_ANALYSIS_2026-09-11 §0.1 — dsh.command 曾可填任意 shell
字符串并经 shlex + subprocess.Popen 执行, 等价 RCE)。dsh 退役
(2026-11-21 A5) 后本守卫是**通用件**, 消费方:

- ``backend/services/execution_plan/enforcer.py`` (v0.8.9 L2 边界协议 argv 校验)
- 后续 ``backend/agent_engine/`` (Pi 引擎受管子进程, P0-b)

契约:
- ``validate_command_argv(argv)`` — argv[0] 命中白名单才放行 (空 argv 直通);
- ``validate_command_string(raw)`` — shlex 解析 + 校验, 非法抛
  ``CommandNotAllowedError``;
- 白名单 = 内建默认 + env 追加 (逗号分隔; ``/`` 开头视为绝对路径)。
  env 优先 ``HOTSPOT_COMMAND_ALLOWLIST``, 兼容读旧名
  ``HOTSPOT_DSH_COMMAND_ALLOWLIST`` (dsh 退役前的 ops 约定, 只读合并)。
"""
from __future__ import annotations

import logging
import os
import shlex

logger = logging.getLogger("hotspot.command_guard")

# 内建默认白名单 (dsh 已退役移除; pi/解释器族/容器族保留)
_DEFAULT_COMMAND_ALLOWLIST: tuple[str, ...] = ("pi", "python", "python3", "node", "npx")
# 新名优先, 旧名兼容 (只读合并, 不写回)
_ALLOWLIST_ENV = "HOTSPOT_COMMAND_ALLOWLIST"
_LEGACY_ALLOWLIST_ENV = "HOTSPOT_DSH_COMMAND_ALLOWLIST"


class CommandNotAllowedError(ValueError):
    """受管子进程启动命令 argv[0] 未命中白名单 (拒绝执行/写入)。"""


def _command_allowlist() -> tuple[set[str], set[str]]:
    """返回 (允许的 basename 集合, 允许的绝对路径集合)。

    env 条目以 ``/`` 开头视为绝对路径白名单, 否则视为可执行文件 basename。
    """
    basenames = set(_DEFAULT_COMMAND_ALLOWLIST)
    abspaths: set[str] = set()
    for env_name in (_ALLOWLIST_ENV, _LEGACY_ALLOWLIST_ENV):
        for entry in os.getenv(env_name, "").split(","):
            entry = entry.strip()
            if not entry:
                continue
            if entry.startswith("/"):
                abspaths.add(os.path.normpath(entry))
            else:
                basenames.add(entry)
    return basenames, abspaths


def _basename_allowed(exe: str, basenames: set[str]) -> bool:
    """basename 精确匹配; python 族 (python3.12 等) 按去版本号 stem 匹配。"""
    base = os.path.basename(exe)
    if base in basenames:
        return True
    stem = base.split(".")[0]
    return stem in ("python", "python3") and stem in basenames


def validate_command_argv(argv: list[str]) -> list[str]:
    """校验 argv[0] 命中白名单; 未命中抛 CommandNotAllowedError (空 argv 直通)。"""
    if not argv:
        return argv
    exe = argv[0]
    basenames, abspaths = _command_allowlist()
    if os.path.isabs(exe) and os.path.normpath(exe) in abspaths:
        return argv
    if _basename_allowed(exe, basenames):
        return argv
    raise CommandNotAllowedError(
        f"受管子进程启动命令被拒绝: 可执行文件 {exe!r} 不在白名单 "
        f"{sorted(basenames)} 内 (绝对路径白名单 {sorted(abspaths)}); "
        f"如确需放行, 设置 env {_ALLOWLIST_ENV} 追加。"
    )


def validate_command_string(raw: str) -> list[str]:
    """shlex 解析 + 白名单校验命令字符串; 非法抛 CommandNotAllowedError。"""
    return validate_command_argv(_shlex_argv(raw))


def _shlex_argv(raw: str | None) -> list[str]:
    """把命令字符串解析为 argv; 空串/None → []; shlex 失败 → [] + warning。"""
    if not raw or not raw.strip():
        return []
    try:
        return shlex.split(raw.strip())
    except ValueError as e:
        logger.warning("command parse failed (%s): %s", raw, e)
        return []


__all__ = [
    "CommandNotAllowedError",
    "validate_command_argv",
    "validate_command_string",
]
