"""P0-2 — 根目录卫生守卫: 入库的一级条目只允许白名单名字。

背景 (2026-12-07 核查): 根目录混杂多套 AI 工具配置目录 / 设计导出 / 退役域遗留,
但经复算绝大多数已被 ``.gitignore`` 的 ``.*/`` 通配忽略 (30 个隐藏目录, 本就不入库)。
真正会污染历史的是「被 commit 进根目录的一次性产物」, 本守卫只锁这部分。

维护约定: 新增合法的一级文件/目录时, 在**同一 commit** 更新
``ALLOWED_ROOT_ENTRIES`` 并说明理由; 一次性产物应归档进 ``docs/`` 或加 gitignore,
而不是加白名单。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

# 允许出现在仓库根一级的名字 (文件 + 目录), 2026-12-07 全量盘点后冻结
ALLOWED_ROOT_ENTRIES = frozenset({
    # 目录
    ".github", ".trae", "agent-engine", "assets", "backend", "config", "data",
    "design", "desktop", "docs", "frontend", "reviews", "runtime", "scripts",
    "workspace",
    # 文件
    ".env.example", ".gitignore", ".gitleaks.toml", ".pre-commit-config.yaml",
    ".qoderignore", "AGENTS.md", "CHECK_LOG.md", "CLAUDE.md", "CODE_OF_CONDUCT.md",
    "CONTRIBUTING.md", "DEV_LOG.md", "DEV_LOG_INDEX.md", "LICENSE", "PROGRESS.md",
    "PROJECT.md", "README.md", "SECURITY.md", "core.exclude", "core.include",
    "hotspot-architecture.candidate.json", "hotspot-architecture.html",
    "opencode.json", "ruff.toml", "run.py", "skills-lock.json",
    # HANDOFF.md: 用户级 §2 会话协议固定交接约定 (跨会话/跨机器续跑入口),
    # 长期资产非一次性产物 (v0.11.0 B3 @ DEV-0549 加白, CI 卫生门首触实证)
    "HANDOFF.md",
})

# 根一级禁止出现的产物类文件名特征 (备份/截图/临时副本)
_JUNK_SUFFIXES = (".bak", ".orig", ".swp", ".swo", ".zip", "~", ".tmp")
_JUNK_KEYWORDS = ("backup", "screenshot", "copy of ")


def _tracked_paths() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=REPO_ROOT,
            capture_output=True,
            check=True,
            text=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as e:  # pragma: no cover
        pytest.skip(f"无法读取 git 索引 (无 git 或非仓库): {e}")
    return [p for p in out.split("\0") if p]


def test_root_entries_are_whitelisted():
    """入库的根一级条目必须落在白名单内 (防止一次性产物再次混入)。"""
    unexpected = sorted({
        p.split("/", 1)[0] for p in _tracked_paths()
    } - ALLOWED_ROOT_ENTRIES)
    assert not unexpected, (
        "根目录出现白名单外的一级条目: "
        f"{unexpected}; 一次性产物请归档进 docs/ 或加 gitignore, "
        "确属长期资产的同 commit 更新 ALLOWED_ROOT_ENTRIES"
    )


def test_root_files_not_junk_artifacts():
    """根一级不得存在备份/截图/临时副本类文件 (子目录不受此限)。"""
    junk = [
        p for p in _tracked_paths()
        if "/" not in p
        and (
            p.lower().endswith(_JUNK_SUFFIXES)
            or any(k in p.lower() for k in _JUNK_KEYWORDS)
        )
    ]
    assert not junk, f"根目录存在产物类文件: {junk}"
