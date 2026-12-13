"""FR-14① 守卫: 未解释的立即 pass 归零且禁止回潮。

背景: v0.11.0 PRD FR-14 要求 backend 65 处 try-except-pass 逐条
「修复 / 带原因标注 / 降级为日志」。落点为逐条 `# noqa: S110  # 原因`
+ ruff.toml 将 S110 纳入 select (新增裸吞异常 CI 直接红)。

本测试补 ruff 做不到的两件事:
1. 断言 S110 清零复跑口径本身 (ruff --select S110, 不依赖 select 配置);
2. 每条 `# noqa: S110` 必须带原因注释 (ruff 允许无原因 noqa, 守卫不收债)。

scripts/ 属运维/演练脚本, ruff.toml per-file-ignores 显式豁免, 不在口径内。
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"

# `# noqa: S110` 后必须跟 `# 非空原因` (允许同码多规则列表)
NOQA_RE = re.compile(r"#\s*noqa\s*:\s*S110(?:\s*,\s*[A-Z]+[0-9]+)*\s+#\s*\S")


def _ruff() -> str | None:
    cand = shutil.which("ruff")
    if cand:
        return cand
    local = Path(sys.executable).with_name("ruff")
    return str(local) if local.exists() else None


def test_silent_pass_zero():
    """未解释立即 pass = 0: ruff S110 全清单退出码 0。"""
    ruff = _ruff()
    if ruff is None:
        pytest.skip("ruff not available")
    proc = subprocess.run(
        [ruff, "check", str(BACKEND), "--select", "S110",
         "--output-format", "concise", "-q"],
        capture_output=True, text=True, cwd=REPO, timeout=120,
    )
    assert proc.returncode == 0, (
        f"存在未标注的立即 pass (S110):\n{proc.stdout}"
    )


def test_every_s110_noqa_has_reason():
    """每条 S110 noqa 必须带原因: `# noqa: S110  # <原因文本>`。"""
    offenders: list[str] = []
    count = 0
    for py in BACKEND.rglob("*.py"):
        if "tests" in py.relative_to(BACKEND).parts:
            continue
        for i, line in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
            if "noqa" in line and "S110" in line:
                count += 1
                if not NOQA_RE.search(line):
                    offenders.append(f"{py.relative_to(REPO)}:{i}: {line.strip()}")
    assert count > 0, "S110 noqa 标注整体丢失, 守卫失去监控对象"
    assert not offenders, "以下 noqa: S110 缺原因注释:\n" + "\n".join(offenders)


def test_s110_enabled_in_ruff_config():
    """防「配置回退」: S110 必须在 ruff.toml 主 select 中且不在主 ignore 中,
    否则 noqa 会被 RUF100 判 unused、新增裸吞也不会被 CI 拦截。
    (per-file-ignores 里 tests/scripts 的 S110 豁免不在此断言范围)"""
    cfg = (REPO / "ruff.toml").read_text(encoding="utf-8")
    lint_block = cfg.split("[lint]", 1)[1].split("[lint.per-file-ignores]", 1)[0]
    select_part, _, ignore_part = lint_block.partition("ignore = [")
    assert '"S110"' in select_part, "ruff.toml select 缺 S110 (FR-14① 守卫失效)"
    assert '"S110"' not in ignore_part, "ruff.toml ignore 重新加回 S110"
