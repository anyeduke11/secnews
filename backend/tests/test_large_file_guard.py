"""单文件行数守卫 (P0-3): 超阈值的源文件必须登记, 且只减不增。

背景 (2026-12-07 复核): 三个巨型文件长期无人拆 —— `services/ai_hub/gateway.py`
1375 行 / `services/ai_hub/prompts.py` 1019 行 / `services/maintenance_service.py`
876 行。口头约定「有空拆」没有约束力, 故此处把阈值写成可失败守卫。

规则:
1. `backend/` 下非测试源文件超过 ``MAX_LINES`` 必须在 ``LARGE_FILE_BASELINE`` 登记;
2. 登记文件的行数**不得超过**登记值 (允许变小, 禁止变大) —— 想继续加代码就得先拆;
3. 拆分收口时在**同一 commit** 下调或删除对应登记项, 否则守卫会提醒"该降基线了"。

豁免: ``backend/tests/`` 与 ``__pycache__`` 不扫 (测试文件天然偏长, 且不在本治理范围)。
"""

from __future__ import annotations

from pathlib import Path

MAX_LINES = 800

# 路径相对仓库根; 值为登记时的逻辑行数上限 (splitlines 口径, 只减不增)
LARGE_FILE_BASELINE: dict[str, int] = {
    # P0-3 本批目标 (拆分完成后下调/删除登记)
    # prompts.py 已拆为 ai_hub/prompts/ 包 (各模块均 < MAX_LINES), 登记已删除
    # 存量债 (本批不拆, 仅锁"不增长"; 拆分需单独批次 + owner 裁决)
    "backend/services/ai_hub/gateway.py": 1375,
    "backend/scheduler/jobs/maintenance.py": 1599,
    "backend/repository/hotspot_repo.py": 1578,
    # DEV-0534: 微信通道退役删掉 wechat/sogou 两条抓取路径 (1043 → 817)。
    # 降基线到 818 留 1 行余量; 拆到 ≤800 时应删除本条登记。
    "backend/collectors/fetchers.py": 818,
    "backend/repository/db.py": 837,
    "backend/repository/knowledge_repo.py": 817,
}

REPO_ROOT = Path(__file__).resolve().parents[2]
SCAN_ROOT = REPO_ROOT / "backend"
_EXCLUDED_PARTS = frozenset({"__pycache__", "tests", ".venv"})


def _scan_large_files() -> dict[str, int]:
    """返回 {相对路径: 行数} — 所有超过 MAX_LINES 的非测试源文件。"""
    found: dict[str, int] = {}
    for path in SCAN_ROOT.rglob("*.py"):
        rel_parts = path.relative_to(REPO_ROOT).parts
        if any(part in _EXCLUDED_PARTS for part in rel_parts):
            continue
        try:
            n = len(path.read_text(encoding="utf-8").splitlines())
        except (OSError, UnicodeDecodeError):  # pragma: no cover
            continue
        if n > MAX_LINES:
            found[path.relative_to(REPO_ROOT).as_posix()] = n
    return found


def test_no_unregistered_large_file():
    """超过阈值的文件必须登记 —— 新长出巨型文件时该用例变红。"""
    found = _scan_large_files()
    unregistered = {p: n for p, n in found.items() if p not in LARGE_FILE_BASELINE}
    assert not unregistered, (
        f"以下文件超过 {MAX_LINES} 行且未登记: {unregistered}; "
        "请按职责拆分, 确需暂留则同 commit 登记到 LARGE_FILE_BASELINE 并说明理由"
    )


def test_registered_large_file_does_not_grow():
    """已登记的巨型文件只能变小 —— 防止「边拆边加」导致基线失效。"""
    found = _scan_large_files()
    grown = [
        (p, found[p], cap)
        for p, cap in LARGE_FILE_BASELINE.items()
        if found.get(p, 0) > cap
    ]
    assert not grown, f"以下文件行数超过登记上限 (路径, 当前, 上限): {grown}"


def test_baseline_entries_still_exist_and_large():
    """登记项必须真实存在且确实超阈值 —— 拆分完成后应删除登记, 而非留空条目。"""
    stale = []
    for rel, cap in LARGE_FILE_BASELINE.items():
        path = REPO_ROOT / rel
        if not path.exists():
            stale.append(f"{rel}: 文件已不存在, 请删除登记")
            continue
        n = len(path.read_text(encoding="utf-8").splitlines())
        if n <= MAX_LINES:
            stale.append(f"{rel}: 现 {n} 行 ≤ {MAX_LINES}, 请删除登记")
    assert not stale, f"失效的基线登记: {stale}"
