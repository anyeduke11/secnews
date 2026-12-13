"""FR-14③⑤ 活库数据卫生: kl_dead_letters 处置 + ai_scores 孤儿快照清理。

用法:
    .venv/bin/python3 scripts/fr14_data_hygiene.py --dry-run   # 只报告
    .venv/bin/python3 scripts/fr14_data_hygiene.py --apply     # 执行

处置口径 (docs/v0.11.0/FR14_DATA_HYGIENE.md):
- dead_letters「修复重试 / 标注原因 / 退役」三选一: 本库未处置 2 条的重试
  前提已不存在 (引用条目在 hotspots/knowledge_items/v1_knowledge 均查无),
  故走「标注原因 + 退役」; 原始 error_msg 保留, 处置说明追加而非覆盖。
- ai_scores 孤儿: hotspot_id 在 hotspots / v1_knowledge / knowledge_items
  三域均无引用 (实测 kl- 前缀为 kl_pipeline 旧 id 方案遗存, 0 命中)。
  先 CSV 快照到 backups/, 再 DELETE。idempotent: 重跑 0 变化。
"""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DB = REPO / "backend" / "hotspot.db"
SNAPSHOT = REPO / "backups" / "fr14_aiscores_orphans_2026-12-13.csv"

ORPHAN_WHERE = """
    NOT EXISTS (SELECT 1 FROM hotspots h WHERE h.id = a.hotspot_id)
    AND NOT EXISTS (SELECT 1 FROM v1_knowledge v WHERE v.id = a.hotspot_id)
    AND NOT EXISTS (SELECT 1 FROM knowledge_items k WHERE k.id = a.hotspot_id)
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    print(f"db={DB}")

    # ── ⑤ ai_scores 孤儿 ────────────────────────────────────────────
    orphans = conn.execute(
        f"SELECT a.* FROM ai_scores a WHERE {ORPHAN_WHERE} ORDER BY a.id"
    ).fetchall()
    print(f"[ai_scores] total={conn.execute('SELECT COUNT(*) FROM ai_scores').fetchone()[0]}"
          f" orphans={len(orphans)}")
    if args.apply and orphans:
        SNAPSHOT.parent.mkdir(exist_ok=True)
        target = SNAPSHOT
        if target.exists():
            # R1 复核 F8: 固定名快照不覆盖既有取证 (重跑出现新孤儿 → 带时间后缀)
            target = SNAPSHOT.with_name(
                SNAPSHOT.stem + "_rerun-" + datetime.now().strftime("%Y%m%dT%H%M%S") + ".csv"
            )
        with open(target, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(orphans[0].keys())
            for row in orphans:
                w.writerow(list(row))
        print(f"[ai_scores] snapshot → {target.name} ({len(orphans)} rows)")
        deleted = conn.execute(
            f"DELETE FROM ai_scores WHERE id IN "
            f"(SELECT a.id FROM ai_scores a WHERE {ORPHAN_WHERE})"
        ).rowcount
        conn.commit()
        left = conn.execute(
            f"SELECT COUNT(*) FROM ai_scores a WHERE {ORPHAN_WHERE}"
        ).fetchone()[0]
        print(f"[ai_scores] deleted={deleted} remaining_orphans={left}")
    elif not args.apply:
        print("[ai_scores] dry-run: 将快照并删除以上孤儿行" if orphans
              else "[ai_scores] dry-run: 无孤儿")

    # ── ③ kl_dead_letters 处置 ─────────────────────────────────────
    pending = conn.execute(
        "SELECT * FROM kl_dead_letters WHERE resolved = 0"
    ).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM kl_dead_letters").fetchone()[0]
    resolved = conn.execute(
        "SELECT COUNT(*) FROM kl_dead_letters WHERE resolved = 1").fetchone()[0]
    print(f"[dead_letters] total={total} resolved={resolved} pending={len(pending)}")
    reasons = {
        1: "引用条目 e98cf9d2a6fc 在 hotspots/knowledge_items 已不存在 (2026-12-13 实测 0 行),"
           " 原因为 database is locked 瞬时故障; 重试前提缺失 → 标注退役",
        319: "引用条目 664775643243 在 v1_knowledge 已不存在 (实测 0 行); UnicodeDecodeError"
             " (0x91 非法 utf-8) attempts=319 恒失败, 不可修复 → 标注退役",
    }
    for r in pending:
        why = reasons.get(r["id"], "引用条目已不存在, 重试不可行 → 标注退役")
        print(f"[dead_letters] id={r['id']} trigger={r['trigger_name']} "
              f"item={r['item_id']} → 处置: {why[:40]}…")
        if args.apply:
            conn.execute(
                "UPDATE kl_dead_letters SET resolved = 1, "
                "last_retry_at = datetime('now'), "
                # R1 复核 F8: error_msg 可为 NULL, `NULL || x` 仍 NULL 会吞处置
                # 原因 → COALESCE 兜底
                "error_msg = COALESCE(error_msg, '') || ' | FR-14处置: ' || ? "
                "WHERE id = ? AND resolved = 0",
                (why, r["id"]),
            )
            conn.commit()
    if args.apply:
        done = conn.execute(
            "SELECT COUNT(*) FROM kl_dead_letters WHERE resolved = 1").fetchone()[0]
        print(f"[dead_letters] 处置后 resolved={done}/{total} "
              f"处置率={100.0 * done / total:.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
