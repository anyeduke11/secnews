"""A6 守卫: weekly-m2-verify 的报告模式失败要聚合进 job summary (always 步),
且不得把「新 CVE 不硬阻断」的报告模式口径一刀切改阻断.
"""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CI_YAML = ROOT / ".github" / "workflows" / "ci.yml"


def _weekly_job() -> dict:
    doc = yaml.safe_load(CI_YAML.read_text(encoding="utf-8"))
    return doc["jobs"]["weekly-m2-verify"]


def test_weekly_has_always_summary_step() -> None:
    steps = _weekly_job()["steps"]
    summary = [
        s for s in steps
        if s.get("if") == "always()" and "GITHUB_STEP_SUMMARY" in (s.get("run") or "")
    ]
    assert summary, "weekly-m2-verify 缺 always() job-summary 聚合步 (A6)"


def test_weekly_report_steps_feed_summary_file() -> None:
    steps = _weekly_job()["steps"]
    feeders = [s for s in steps if "/tmp/weekly-summary.md" in (s.get("run") or "")]
    assert len(feeders) >= 4, f"喂 summary 文件的 weekly step 过少: {len(feeders)}"


def test_weekly_new_cve_still_report_mode_not_block() -> None:
    steps = _weekly_job()["steps"]
    audit = next(s for s in steps if "Dependency vulnerability audit" in (s.get("name") or ""))
    run = audit.get("run") or ""
    assert "::warning::pip-audit" in run
    assert "::error::pip-audit" not in run
