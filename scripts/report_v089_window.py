"""report_v089_window.py — v0.8.9 观测窗判定四件套只读报告 (修复方案 F2)。

满窗 (2026-12-14) 判定当天直接跑本脚本, 输出可归档的逐项读数:
  1. M-9 七段 n/p50/p95/max (nearest-rank; n<100 段自动标「低置信」——
     覆盖口径判「七段全可测」, 薄样本段 p95 仅作参考不判 PASS/FAIL)
  2. status 分布 (ok/failed)
  3. G1 活体计数 (v1_runs / v1_artifacts / done-run / yield_ratio)
  4. 观测连续性 (max(occurred_at) 距今 gap; >2 天标红「观测中断」)

只读: `file:<db>?mode=ro`, 零写入。退出码恒 0 (报告器不判定, 判定留归档)。
用法: .venv/bin/python3 scripts/report_v089_window.py [--t0 2026-11-14]
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGES = ("item", "signal", "case", "claim", "run", "artifact", "knowledge")
LOW_CONF_N = 100


def _pct(rows: list[int], q: int) -> int:
    rows.sort()
    return rows[min(len(rows) - 1, len(rows) * q // 100)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "backend" / "hotspot.db"))
    ap.add_argument("--t0", default="2026-11-14")
    args = ap.parse_args()

    db = Path(args.db)
    if not db.exists():
        print(f"环境阻塞: 库不存在 {db}", file=sys.stderr)
        return 2
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    now = datetime.now(timezone.utc)

    print(f"# v0.8.9 观测窗读数 @ {now.isoformat(timespec='seconds')} (t0={args.t0})\n")

    # ── 1. M-9 ──
    print("## M-9 七段耗时 (ok span, ms, nearest-rank)")
    print(f"{'stage':<10}{'n':>6}{'p50':>9}{'p95':>9}{'max':>9}  置信")
    covered = 0
    for st in STAGES:
        rows = [
            r for (r,) in c.execute(
                "SELECT CAST(json_extract(detail,'$.duration_ms') AS INTEGER) "
                "FROM audit_log WHERE actor='trunk' AND action=? "
                "AND occurred_at>=? AND json_extract(detail,'$.status')='ok'",
                ("stage." + st, args.t0))
            if r is not None
        ]
        if not rows:
            print(f"{st:<10}{0:>6}{'-':>9}{'-':>9}{'-':>9}  ✗ 无数据")
            continue
        covered += 1
        conf = "ok" if len(rows) >= LOW_CONF_N else f"低置信(n<{LOW_CONF_N})"
        print(f"{st:<10}{len(rows):>6}{_pct(rows, 50):>9}{_pct(rows, 95):>9}"
              f"{max(rows):>9}  {conf}")
    print(f"\nM-9 覆盖口径: {covered}/7 段可测 → "
          f"{'达标(七段全可测)' if covered == 7 else '未达标(存在无数据段)'}; "
          f"低置信段数值仅作参考, 不判 PASS/FAIL\n")

    # ── 2. status 分布 ──
    print("## status 分布")
    for act, stat, cnt in c.execute(
            "SELECT action, json_extract(detail,'$.status'), COUNT(*) "
            "FROM audit_log WHERE actor='trunk' AND action LIKE 'stage.%' "
            "AND occurred_at>=? GROUP BY action, json_extract(detail,'$.status') "
            "ORDER BY action", (args.t0,)):
        print(f"  {act:<16}{stat:<8}{cnt}")

    # ── 3. G1 活体计数 ──
    print("\n## G1 活体计数")
    def _count(tbl: str, where: str = "") -> str:
        try:
            return str(c.execute(f"SELECT COUNT(*) FROM {tbl} {where}").fetchone()[0])
        except sqlite3.OperationalError:
            return "N/A"

    runs = _count("v1_runs")
    done = _count("v1_runs", "WHERE status='succeeded'")
    artifacts = _count("v1_artifacts")
    print(f"  v1_runs      = {runs}  (目标 ≥10, {'✅' if runs.isdigit() and int(runs) >= 10 else '❌'})")
    print(f"  v1_artifacts = {artifacts}  (目标 ≥5, {'✅' if artifacts.isdigit() and int(artifacts) >= 5 else '❌'})")
    if done.isdigit() and artifacts.isdigit() and int(done) > 0:
        print(f"  yield_ratio  = {artifacts}/{done} = {int(artifacts) / int(done):.2f} "
              f"(分母 outcome=done 口径已修, 非恒 None ✅)")
    else:
        print(f"  yield_ratio  = 分母 done={done} — 不可出数")

    # ── 4. 观测连续性 ──
    print("\n## 观测连续性")
    latest = c.execute(
        "SELECT max(occurred_at) FROM audit_log WHERE actor='trunk'"
    ).fetchone()[0]
    if latest:
        try:
            dt = datetime.fromisoformat(latest)
            gap = (now - dt).total_seconds() / 86400.0
            flag = "🔴 观测中断" if gap > 2 else "ok"
            print(f"  最近 span: {latest} (距今 {gap:.1f} 天) — {flag}")
        except ValueError:
            print(f"  最近 span: {latest} (无法解析时间)")
    else:
        print("  🔴 窗口内无任何 trunk span")
    first = c.execute(
        "SELECT min(occurred_at) FROM audit_log WHERE actor='trunk' AND occurred_at>=?",
        (args.t0,)).fetchone()[0]
    print(f"  窗口首 span: {first}")
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
