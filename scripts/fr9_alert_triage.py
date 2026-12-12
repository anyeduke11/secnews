#!/usr/bin/env python3
"""v0.11.0 FR-9 存量告警处置 — 逐条标注 + ack (清零或标注 的「标注」路线)。

背景: 活库 observability_alerts 有 critical 90 条全未 ack (PRD 写 263 为 12-10
快照口径, 实测漂移已登记 DEV)。本脚本按确定性规则逐条处置:

  executor.boundary_violation → class=drill_test  (仅 detail.drill=true 的演练
      源告警, 或无 drill 键但命中 tmp/pytest 路径特征的历史存量; drill=false
      的真实越界一律拒绝归类 → 人工介入)
  api.p95_latency_ms          → class=test_load   (单机回环 + 测试/CI 负载窗口)
  api.error_rate_pct          → 按 fired_at 分段: >= 2026-12-08 → llm_outage
      (R1 LLM 供应崩塌窗口), 之前 → collector_errors (历史采集失败窗口)
  其余 metric                 → 拒绝执行 (需人工介入, 不静默归类)

纪律:
  - 默认 dry-run 只打印; --apply 才写库。
  - --apply 前自动导出全字段快照到 data/fr9-triage/fr9-triage-snapshot-<UTC>.json,
    --rollback <快照> 可完整还原 (acked/detail/acked_at/acked_by)。
  - 不删行 (追溯链保留), acked_by 固定 "fr9-triage" 便于事后区分人工 ack。

用法:
  python3 scripts/fr9_alert_triage.py                 # 预览
  python3 scripts/fr9_alert_triage.py --apply         # 处置 + 快照
  python3 scripts/fr9_alert_triage.py --rollback <快照文件>
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DB = REPO / "backend" / "hotspot.db"
SNAP_DIR = REPO / "data" / "fr9-triage"
LLM_OUTAGE_FROM = "2026-12-08"  # R1 供应崩塌起点 (12-08 后 pi 成功率 9.3%)
ACKED_BY = "fr9-triage"

CLASSIFY = {
    "api.p95_latency_ms": ("test_load", "单机回环 API 在测试/CI 负载窗口的 P95 越界, 非生产流量"),
}
LLM_OUTAGE_REASON = "R1 LLM 供应崩塌窗口 (>=2026-12-08) 的 API 错误率越界"
COLLECTOR_REASON = "历史采集源失败窗口的 API 错误率越界"
# R1 复核回改 (F-I→复验 N-1): boundary_violation 不再无条件归 drill_test。
# 产生器 runner.py::_fire_boundary_alert 每条 detail 都带 "drill" 布尔键
# (v0.10.0 FR-7), 子串匹配会恒命中键名 → 真实越界 (drill:false) 被静默归类。
# 判定序: detail.drill 真值优先 (true=演练源 / false=真实越界拒跑);
# 无 drill 键的历史存量才退回路径特征判定。
DRILL_TEST_MARKERS = ("/var/folders/", "tmp", "pytest")


def _detail_json(detail: str) -> dict | None:
    try:
        dj = json.loads(detail) if detail else {}
    except ValueError:
        return None
    return dj if isinstance(dj, dict) else None


def classify(metric: str, fired_at: str, detail: str = "") -> tuple[str, str] | None:
    if metric == "executor.boundary_violation":
        dj = _detail_json(detail)
        if dj is None:
            return None  # detail 非 JSON dict, 无法判定 → 人工
        if "drill" in dj:  # 现行产生器形态: 布尔真值即权威 (源头 HOTSPOT_DRILL)
            if dj["drill"]:
                return ("drill_test", "detail.drill=true (HOTSPOT_DRILL 演练源), 非生产越界")
            return None  # drill=false = 产生器明示真实越界 → 拒绝静默归类
        low = (detail or "").lower()  # 历史存量 (无 drill 键) → 路径特征兜底
        if any(m in low for m in DRILL_TEST_MARKERS):
            return ("drill_test", "演练/测试路径特征命中 (无 drill 键的历史存量告警)")
        return None
    if metric in CLASSIFY:
        return CLASSIFY[metric]
    if metric == "api.error_rate_pct":
        if fired_at[:10] >= LLM_OUTAGE_FROM:
            return ("llm_outage", LLM_OUTAGE_REASON)
        return ("collector_errors", COLLECTOR_REASON)
    return None


def preview(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    rows = conn.execute(
        "SELECT * FROM observability_alerts WHERE level='critical' AND acked=0 "
        "ORDER BY fired_at"
    ).fetchall()
    unclassifiable = [r for r in rows if classify(r["metric"], r["fired_at"], r["detail"] or "") is None]
    if unclassifiable:
        print(f"[拒绝] {len(unclassifiable)} 条 metric 无可归类规则, 需人工介入:", file=sys.stderr)
        for r in unclassifiable:
            print(f"  id={r['id']} metric={r['metric']} fired_at={r['fired_at']}", file=sys.stderr)
        sys.exit(2)
    counts: dict[str, int] = {}
    for r in rows:
        cls, _ = classify(r["metric"], r["fired_at"], r["detail"] or "")  # type: ignore[misc]
        counts[cls] = counts.get(cls, 0) + 1
    print(f"critical 未 ack: {len(rows)} 条")
    for cls, n in sorted(counts.items()):
        print(f"  {cls}: {n}")
    return rows


def apply_(conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> None:
    now = datetime.now(timezone.utc).isoformat()
    snap = {
        "taken_at": now,
        "source_db": str(DB),
        "rows": [dict(r) for r in rows],  # 全字段原值
    }
    SNAP_DIR.mkdir(exist_ok=True)
    snap_path = SNAP_DIR / f"fr9-triage-snapshot-{now[:19].replace(':', '').replace('T', '-')}.json"
    snap_path.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"快照: {snap_path} ({len(rows)} 行)")
    for r in rows:
        cls, reason = classify(r["metric"], r["fired_at"], r["detail"] or "")  # type: ignore[misc]
        try:
            detail = json.loads(r["detail"] or "{}")
        except ValueError:
            detail = {}
        if not isinstance(detail, dict):
            detail = {"_raw_detail": detail}
        if cls == "drill_test" and "drill" not in detail:
            # 仅历史存量 (无键) 补标; 产生器已带 drill:true 的行保留原布尔值
            # ——覆写会抹掉 v0.10.0 FR-7 演练/真实分离标记 (复验 N-1)
            detail["drill"] = 1
        detail["triage"] = {"class": cls, "reason": reason, "at": now}
        conn.execute(
            "UPDATE observability_alerts SET acked=1, acked_at=?, acked_by=?, detail=? WHERE id=?",
            (now, ACKED_BY, json.dumps(detail, ensure_ascii=False), r["id"]),
        )
    print(f"已处置: {len(rows)} 条 (acked=1, acked_by={ACKED_BY}, 不删行)")


def rollback(conn: sqlite3.Connection, snap_file: str) -> None:
    snap = json.loads(Path(snap_file).read_text(encoding="utf-8"))
    n = 0
    for row in snap["rows"]:
        conn.execute(
            "UPDATE observability_alerts SET acked=?, acked_at=?, acked_by=?, detail=? WHERE id=?",
            (row["acked"], row["acked_at"], row["acked_by"], row["detail"], row["id"]),
        )
        n += 1
    print(f"已还原 {n} 行 (来自 {snap_file})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="写库处置 (默认 dry-run)")
    ap.add_argument("--rollback", metavar="SNAPSHOT", help="从快照文件还原")
    ap.add_argument("--db", default=str(DB), help="数据库路径 (默认活库)")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    try:
        if args.rollback:
            rollback(conn, args.rollback)
        else:
            rows = preview(conn)
            if args.apply:
                apply_(conn, rows)
            else:
                print("dry-run: 未写库 (--apply 生效)")
    finally:
        conn.commit()
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
