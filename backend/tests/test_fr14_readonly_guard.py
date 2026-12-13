"""FR-14④⑦ 守卫: v1_signals 只读化 + _now_iso 本地定义归零。

FR-14④ 口径 (继承 v0.10.0 FR-10/D6=a): v1_signals 是只读投影 —
「自动写入 = 0」: 调度 job/采集器/API 层禁止直接写; 唯一保留写点是
用户授意取证链 C05 R01 (v1_evidence_repo.insert_signal ← evidence commit
API, 非自动触发)。谁写谁读与退役口径登记 docs/v0.11.0/FR14_DATA_HYGIENE.md。

FR-14⑦ 口径: v0.10.0 时生产代码有 7 个 `_now_iso` 本地副本, 统一工具迁移后
已归零; 本守卫防新增副本回潮 (tests/ 内构造时间戳的 fixture 辅助函数不属
重复工具函数, 不在口径内)。
"""

from __future__ import annotations

import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

WRITE_RE = re.compile(
    r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|REPLACE\s+INTO)\s+v1_signals\b",
    re.IGNORECASE,
)
# v1_signals 写语句白名单: C05 R01 用户授意取证链唯一插入点 (见模块 docstring)
WRITE_WHITELIST = {"repository/v1_evidence_repo.py"}

NOW_ISO_DEF = re.compile(r"^\s*def\s+_now_iso\s*\(")


def _py_files(*, skip_tests: bool) -> list[Path]:
    out = []
    for p in BACKEND.rglob("*.py"):
        rel = p.relative_to(BACKEND)
        if skip_tests and rel.parts and rel.parts[0] == "tests":
            continue
        out.append(p)
    return out


def test_v1_signals_writers_only_whitelisted():
    """除白名单模块外, backend 生产代码不得含任何 v1_signals 写语句。"""
    hits: list[str] = []
    for p in _py_files(skip_tests=True):
        rel = str(p.relative_to(BACKEND))
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if WRITE_RE.search(line) and rel not in WRITE_WHITELIST:
                hits.append(f"{rel}:{i}: {line.strip()}")
    assert not hits, "v1_signals 出现白名单外写点 (只读化 D6=a 被破坏):\n" + "\n".join(hits)


def test_scheduler_collectors_never_touch_v1_signals():
    """自动写入面独立断言: scheduler/ 与 collectors/ 不得引用 v1_signals 写 SQL
    (即使未来白名单调整, 定时任务也必须保持零写入)。"""
    for sub in ("scheduler", "collectors"):
        for p in (BACKEND / sub).rglob("*.py"):
            src = p.read_text(encoding="utf-8")
            assert not WRITE_RE.search(src), (
                f"{p.relative_to(BACKEND)} 含 v1_signals 自动写 SQL — 违反 FR-14④"
            )


def test_now_iso_local_defs_zero_in_production():
    """生产代码 (tests 之外) `_now_iso` 本地定义 = 0。"""
    offenders = []
    for p in _py_files(skip_tests=True):
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if NOW_ISO_DEF.match(line):
                offenders.append(f"{p.relative_to(BACKEND)}:{i}")
    assert not offenders, "_now_iso 出现本地副本 (统一工具旁落):\n" + "\n".join(offenders)
