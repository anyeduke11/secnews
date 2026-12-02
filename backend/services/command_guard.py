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

B2 黑名单 (v0.9.0 V2, ``docs/v0.9.0/V0.9.0_PI_SCOPE.md`` §1 B2):
- ``deny_reason_argv(argv)`` / ``deny_reason_command(raw)`` — 命中即返回原因串,
  否则 ``None``; ``validate_command_exec(argv)`` 为对应抛错入口。
- **与白名单互不干扰**: 本段只新增 API, 不改 ``validate_command_argv`` 语义
  (既有消费方 execution_plan/enforcer、agent_bridge、triggers 行为不变)。
- 名单以 ``exec_deny_policy_payload()`` 导出为**单一权威源**, 由
  ``backend/agent_engine/agentdir.py`` 物化进 ``tool-policy.json``, 引擎侧
  (``agent-engine/src/toolguard.ts``) 只消费不再造一份规则 —— 两侧各自实现
  分词/匹配, 漂移风险由 ``backend/tests/test_agent_engine_policy.py`` 断言锁住。

> Rule 7 冲突留痕: PI_SCOPE §1 B2 原文称「复用 ``command_guard.py`` 黑名单」,
> 但 2026-12-02 实测该模块**只有 argv[0] 白名单, 无黑名单**。处置 = 在同一
> commit 内于该模块**新增** deny 规则集 (本节), 而非另起炉灶, 并如实记录该
> 文档与代码的偏差 (见 DEV-0463), 不做「其实早就有」的解释性粉饰。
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


# --------------------------------------------------------------------------
# B2: 引擎 bash 黑名单 (v0.9.0 V2)
# --------------------------------------------------------------------------


class CommandDeniedError(ValueError):
    """命令命中 B2 黑名单 (破坏性 / 不可静态解析), 拒绝执行。"""


#: 直接删除/覆盖类可执行文件 —— 一律拒绝 (无「安全参数」组合可推断)
DENIED_BASENAMES: frozenset[str] = frozenset({
    "rm", "unlink", "shred", "del", "erase", "rd", "rmdir", "ri",
    "kill", "killall", "pkill",
    "chmod", "chown", "chgrp",
    "mkfs", "dd", "truncate",
    "mv", "ren", "move",
    "sudo", "su", "doas",
    "shutdown", "reboot", "halt", "poweroff", "init",
})
#: git 破坏性子命令 (写操作/历史重写), 与 DENIED_GIT_FLAGS 组合判定
DENIED_GIT_SUBCOMMANDS: frozenset[str] = frozenset({
    "push", "reset", "clean", "rebase", "filter-branch", "filter-repo",
    "checkout", "switch", "restore", "stash", "branch", "tag", "remote",
    "gc", "prune", "commit", "merge", "am", "apply", "cherry-pick", "revert",
})
#: git 危险参数: 出现任一即拒 (force/hard/delete 语义)
DENIED_GIT_FLAGS: frozenset[str] = frozenset({
    "-f", "--force", "--force-with-lease", "--hard", "--merge", "--theirs",
    "-D", "-d", "--delete", "-FD", "--no-verify", "--bare",
})
#: 包安装/卸载 (改变运行环境, 引擎不该自助装依赖)
DENIED_PACKAGE_SUBCOMMANDS: dict[str, frozenset[str]] = {
    "pip": frozenset({"install", "uninstall", "download", "wheel"}),
    "pip3": frozenset({"install", "uninstall", "download", "wheel"}),
    "uv": frozenset({"add", "remove", "sync", "pip"}),
    "poetry": frozenset({"add", "remove", "install", "update", "self"}),
    "npm": frozenset({"install", "i", "add", "uninstall", "remove", "rm", "update", "ci", "link", "publish"}),
    "pnpm": frozenset({"add", "remove", "install", "i", "rm", "update", "publish"}),
    "yarn": frozenset({"add", "remove", "install", "upgrade", "publish"}),
    "brew": frozenset({"install", "uninstall", "upgrade", "update", "tap", "upgrade-python"}),
    "apt": frozenset({"install", "remove", "purge", "update", "upgrade", "add-repository"}),
    "apt-get": frozenset({"install", "remove", "purge", "update", "upgrade"}),
    "cargo": frozenset({"install", "add", "remove", "update"}),
    "go": frozenset({"install", "get"}),
    "gem": frozenset({"install", "uninstall", "update"}),
}
#: 外联工具 (引擎出网必须只经后端出站网关 D1=a; 直连外网 = 绕过 TLP/脱敏)
DENIED_NETWORK_BASENAMES: frozenset[str] = frozenset({
    "curl", "wget", "nc", "ncat", "telnet", "ssh", "scp", "sftp", "rsync",
    "ftp", "http", "https", "aria2c", "socat", "nmap", "masscan",
})
#: DB 客户端 (绕过 repo 层直改数据); 需连库时由后端 API 承担
DENIED_DB_BASENAMES: frozenset[str] = frozenset({
    "mysql", "mariadb", "psql", "sqlplus", "sqlcmd", "mongo", "mongosh",
    "redis-cli", "cqlsh", "hbase", "influx", "clickhouse-client", "sqlite3",
})
#: 命令替换/进程替换等语法标记 (子串命中即不可解析)
DYNAMIC_SYNTAX_MARKERS: tuple[str, ...] = ("$(", "`", "<(", ">(")
#: 动态执行类 token (任一分段首词或裸 token 命中即不可解析)
DYNAMIC_EXEC_TOKENS: tuple[str, ...] = ("eval", "exec", "source", "trap")
#: 解释器 -c/-e 内联代码 (argv 校验看不到内部破坏性调用)
DENIED_INTERPRETER_INLINE_FLAGS: dict[str, frozenset[str]] = {
    "python": frozenset({"-c", "-m"}),
    "python3": frozenset({"-c", "-m"}),
    "node": frozenset({"-e", "--eval", "-p", "--print"}),
    "perl": frozenset({"-e"}),
    "ruby": frozenset({"-e"}),
    "php": frozenset({"-r"}),
    "osascript": frozenset({"-e"}),
}
#: shell 分段符 (引擎侧同表, 见 toolguard.ts)
_SHELL_SEPARATORS: tuple[str, ...] = ("&&", "||", ";", "|", "\n", "&")


def _norm_base(exe: str) -> str:
    """argv[0] 归一: 取 basename, 绝对路径也只看 basename (python3.12 → python3)。"""
    return os.path.basename(exe.replace("\\", "/"))


def _interp_family(base: str) -> str:
    """python3.12 / python3.11 → python3; 其余原样返回。"""
    stem = base.split(".")[0]
    return stem if stem in ("python", "python3") else base


def split_command_segments(raw: str) -> list[list[str]]:
    """按 shell 分段符切成 argv 段 (每段 shlex 解析); 解析失败的段返回空段。

    空段 = 引号不闭合之类无法解析, 由 ``deny_reason_command`` 的逐段校验跳过,
    但此类命令通常已被 ``_has_unanalyzable_form`` 或 shlex 异常提前拦住。
    """
    segments: list[list[str]] = []
    for chunk in _split_on_separators(raw):
        token = chunk.strip()
        if not token:
            continue
        try:
            argv = shlex.split(token)
        except ValueError:
            continue
        if argv:
            segments.append(argv)
    return segments


def _split_on_separators(raw: str) -> list[str]:
    """把 ``a && b | c`` 拆成 ["a ", " b ", " c"]; 引号内的分隔符不拆。"""
    parts: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if raw[i:i + 2] in ("&&", "||"):
            parts.append("".join(buf))
            buf = []
            i += 2
            continue
        if ch in ("|", ";", "\n", "&"):
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def _has_unanalyzable_form(raw: str) -> str | None:
    """命令替换 / 动态执行 / 进程替换 —— 返回原因或 None。

    这些形态下 argv 黑名单看不到真正执行的命令, 按 fail-closed 直接拒绝。
    """
    for marker in DYNAMIC_SYNTAX_MARKERS:
        if marker in raw:
            return f"{marker!r} 动态语法无法静态解析"
    for seg in _split_on_separators(raw):
        toks = [t for t in seg.replace("\n", " ").split() if t]
        for idx, tok in enumerate(toks):
            if tok in DYNAMIC_EXEC_TOKENS:
                return f"{tok} 动态执行无法静态解析"
            if tok == "." and idx == 0:
                return "dot-source (. file) 动态加载无法静态解析"
    return None


def deny_reason_argv(argv: list[str]) -> str | None:
    """单段 argv 的 B2 拒绝原因; 放行返回 ``None``。"""
    if not argv:
        return None
    base = _norm_base(argv[0])
    stem = _interp_family(base)
    if base in DENIED_BASENAMES:
        return f"可执行文件 {base!r} 属破坏性命令 (删除/覆盖/提权/进程控制), B2 拒绝"
    if base in DENIED_NETWORK_BASENAMES:
        return f"外联工具 {base!r} 被 B2 拒绝: 引擎出网只经后端出站网关 (D1=a)"
    if base in DENIED_DB_BASENAMES:
        return f"数据库客户端 {base!r} 被 B2 拒绝: 写库必须经 repo/API, 不允许直连"
    if base == "git":
        lowered = [t.lower() for t in argv[1:]]
        sub = next((t for t in lowered if not t.startswith("-")), "")
        if sub in DENIED_GIT_SUBCOMMANDS:
            hit = next((f for f in lowered if f in DENIED_GIT_FLAGS), "")
            # 无危险参数时仍拒绝历史重写类 (filter-branch/rebase/reset) 与推送
            if sub in ("filter-branch", "filter-repo", "push", "reset", "clean", "stash"):
                return f"git {sub} 属历史/远端破坏性写操作, B2 拒绝"
            if hit:
                return f"git {sub} 携带 {hit} 强制作废参数, B2 拒绝"
    denied_sub = DENIED_PACKAGE_SUBCOMMANDS.get(base) or DENIED_PACKAGE_SUBCOMMANDS.get(stem)
    if denied_sub:
        sub = next((t for t in argv[1:] if not t.startswith("-")), "")
        if sub.lower() in denied_sub:
            return f"{base} {sub} 改变运行环境 (包安装/卸载), B2 拒绝"
    inline = DENIED_INTERPRETER_INLINE_FLAGS.get(base) or DENIED_INTERPRETER_INLINE_FLAGS.get(stem)
    if inline:
        hit = next((t for t in argv[1:] if t in inline), "")
        if hit:
            return f"{base} {hit} 内联代码绕过 argv 静态分析, B2 拒绝"
    return None


def deny_reason_command(raw: str | None) -> str | None:
    """整条 shell 命令的 B2 拒绝原因 (先查不可解析形态, 再逐段查名单)。"""
    if raw is None or not raw.strip():
        return None
    unanalyzable = _has_unanalyzable_form(raw)
    if unanalyzable:
        return f"{unanalyzable}, 无法保证不越过黑名单 (fail-closed)"
    for seg in split_command_segments(raw):
        reason = deny_reason_argv(seg)
        if reason:
            return reason
    return None


def validate_command_exec(argv: list[str]) -> list[str]:
    """B2 黑名单校验入口 (argv 形态); 命中抛 CommandDeniedError。

    与 ``validate_command_argv`` 独立: 白名单答「这个可执行文件允许启动吗」,
    本函数答「这条命令内容允许执行吗」。
    """
    reason = deny_reason_argv(list(argv))
    if reason:
        raise CommandDeniedError(f"命令被 B2 黑名单拒绝: {reason}")
    return argv


def validate_command_exec_string(raw: str) -> list[str]:
    """B2 黑名单校验入口 (shell 字符串形态); 命中抛 CommandDeniedError。"""
    reason = deny_reason_command(raw)
    if reason:
        raise CommandDeniedError(f"命令被 B2 黑名单拒绝: {reason}")
    return split_command_segments(raw)


def exec_deny_policy_payload() -> dict[str, object]:
    """导出 B2 名单给引擎 (``tool-policy.json`` 的 commandDeny 段)。

    排序输出保证物化文件内容稳定 (``_write_if_changed`` 依赖字节级一致)。
    """
    return {
        "version": 1,
        "deniedBasenames": sorted(DENIED_BASENAMES),
        "deniedNetworkBasenames": sorted(DENIED_NETWORK_BASENAMES),
        "deniedDatabaseBasenames": sorted(DENIED_DB_BASENAMES),
        "gitDeniedSubcommands": sorted(DENIED_GIT_SUBCOMMANDS),
        "gitDeniedFlags": sorted(DENIED_GIT_FLAGS),
        "gitHardDeniedSubcommands": ["filter-branch", "filter-repo", "push", "reset", "clean", "stash"],
        "packageDeniedSubcommands": {k: sorted(v) for k, v in sorted(DENIED_PACKAGE_SUBCOMMANDS.items())},
        "interpreterInlineFlags": {k: sorted(v) for k, v in sorted(DENIED_INTERPRETER_INLINE_FLAGS.items())},
        "dynamicSyntaxMarkers": list(DYNAMIC_SYNTAX_MARKERS),
        "dynamicExecTokens": list(DYNAMIC_EXEC_TOKENS),
        "shellSeparators": list(_SHELL_SEPARATORS),
    }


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
    "DENIED_BASENAMES",
    "DENIED_DB_BASENAMES",
    "DENIED_GIT_FLAGS",
    "DENIED_GIT_SUBCOMMANDS",
    "DENIED_NETWORK_BASENAMES",
    "DENIED_PACKAGE_SUBCOMMANDS",
    "DYNAMIC_EXEC_TOKENS",
    "DYNAMIC_SYNTAX_MARKERS",
    "CommandDeniedError",
    "CommandNotAllowedError",
    "deny_reason_argv",
    "deny_reason_command",
    "exec_deny_policy_payload",
    "split_command_segments",
    "validate_command_argv",
    "validate_command_exec",
    "validate_command_exec_string",
    "validate_command_string",
]
