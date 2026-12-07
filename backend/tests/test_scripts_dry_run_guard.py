"""D-6 守卫测试 (DEV-0516) — scripts/ 破坏性脚本必须带 dry-run 门.

依据:
- scripts/AGENTS.md 硬规则 3: cleanup/fix/backfill 类脚本必须支持 --dry-run
- docs/audit/FULLSITE_AUDIT_2026-12-05.md §6.2 T1: 规则写成可执行守卫测试,
  不靠口头约定
- 计划 D-6 验收: 对应扫描 0 命中

范围 (与计划点名一致, 不外扩到 audit/drill 一次性脚本):
scripts/*.py 中文件名匹配 ``^(cleanup|fix|backfill)_`` 或含 ``cleanup`` 的脚本。

规则: 文件含写操作标记 (DELETE FROM / UPDATE x SET / DROP TABLE / INSERT /
write_text / unlink / shutil.move) → 必须同时含 dry-run 门标记
(--execute / --dry-run / --apply / dry_run), 否则违规。
"""
from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"

# 计划 D-6 点名的 6 个脚本 (锁定存在性, 防止改名绕守卫)
NAMED_SCRIPTS = [
    "backfill_krebs_articles.py",
    "backfill_quality_checked_at.py",
    "cleanup_dead_css_families.py",
    "phase1j_task1007_cleanup_pending.py",
    "fix_url_status.py",
    "cleanup_v3_dead_tables.py",
]

_IN_SCOPE = re.compile(r"^(cleanup|fix|backfill)_|cleanup")
_WRITE_OP = re.compile(
    r"DELETE\s+FROM|UPDATE\s+\w+\s+SET|DROP\s+TABLE|INSERT\s+(?:OR\s+REPLACE\s+)?INTO"
    r"|\.write_text\(|\.unlink\(|shutil\.(?:move|copy|rmtree)"
)
_DRY_RUN_GATE = re.compile(r"--execute|--dry-run|--apply|dry_run")


def _scope_files() -> list[Path]:
    files = [
        p
        for p in SCRIPTS_DIR.glob("*.py")
        if _IN_SCOPE.search(p.name) and not p.name.startswith("test_")
    ]
    assert files, "scripts/ 下未扫描到任何 cleanup/fix/backfill 脚本 — glob 失效"
    return files


def test_named_scripts_present() -> None:
    """计划点名的 6 脚本仍在 scripts/ (未静默删除/改名逃逸守卫)。"""
    missing = [n for n in NAMED_SCRIPTS if not (SCRIPTS_DIR / n).exists()]
    assert not missing, f"D-6 点名脚本缺失: {missing}"


def test_write_scripts_have_dry_run_gate() -> None:
    """范围内含写操作的脚本必须有 dry-run 门 (D-6 验收: 扫描 0 命中)。"""
    violations: list[str] = []
    for path in _scope_files():
        text = path.read_text(encoding="utf-8")
        # 去注释/docstring 粗过滤: 只按整文件匹配 (保守, docstring 提及也算门)
        if _WRITE_OP.search(text) and not _DRY_RUN_GATE.search(text):
            violations.append(path.name)
    assert not violations, (
        "以下破坏性脚本缺 dry-run 门 (加 --execute/--dry-run/--apply, "
        f"写操作置于门后): {violations}"
    )


def test_named_scripts_gate_marker() -> None:
    """6 个点名脚本逐一确认带门标记 (守卫的最小回归面)。"""
    for name in NAMED_SCRIPTS:
        path = SCRIPTS_DIR / name
        if not path.exists():
            continue  # 存在性由上一个用例负责
        text = path.read_text(encoding="utf-8")
        assert _DRY_RUN_GATE.search(text), f"{name} 缺 dry-run 门标记"
