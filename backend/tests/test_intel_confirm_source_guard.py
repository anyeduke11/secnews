"""FR-4 留痕守卫 (B2 复核 P1 回归): 自动确认调用点必须显式 source="auto"。

规则: 清单文件里的每个 ``intel_service.confirm`` 引用 (直接调用或经
``asyncio.to_thread`` 传参) 必须在邻近文本携带 ``source="auto"``。
理由: confirm 默认 source="human"; 自动路径漏标 → 污染「循环日只认人工」
口径 (PRD §7), 且 revert_auto 守卫 (仅 confirmed∧auto) 拒绝回退漏标行。
新自动路径出现时: 加入清单并标 auto, 禁止吃默认值。
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# (文件, 期望 confirm 引用数) — 数字由 HEAD 实况钉住, 增删调用点须同步本表
_AUTO_CONFIRM_SITES: list[tuple[str, int]] = [
    ("backend/scheduler/jobs/maintenance.py", 2),
    ("backend/services/workbench_pilot_service.py", 1),
    ("scripts/backfill_intel_extraction.py", 1),
]


def test_auto_confirm_callers_declare_source() -> None:
    violations: list[str] = []
    for rel, expected in _AUTO_CONFIRM_SITES:
        src = (ROOT / rel).read_text(encoding="utf-8")
        refs = list(re.finditer(r"intel_service\.confirm\b", src))
        if len(refs) != expected:
            violations.append(f"{rel}: confirm 引用 {len(refs)} 处 ≠ 清单 {expected} 处")
        for m in refs:
            # 到_thread 形态与直接调用都允许; source= 须在同一语句 (后 200 字符窗口)
            window = src[m.start():m.start() + 200]
            stmt = window.split("\n\n")[0]
            if 'source="auto"' not in stmt and "source='auto'" not in stmt:
                line = src[:m.start()].count("\n") + 1
                violations.append(f"{rel}:{line} 自动路径 confirm 未标 source=\"auto\"")
    assert not violations, "\n".join(violations)
