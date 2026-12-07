"""Phase 10 一次性脚本: 补标历史 quality_checked_at

D-6 (DEV-0516): 补 --execute 门 (scripts/AGENTS.md 硬规则 3) —
默认 dry-run 只报告变更面, 加 --execute 才落库。
"""
import argparse
import sqlite3
from datetime import datetime, timezone


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--execute", action="store_true",
        help="真实写入 (默认 dry-run, 只统计待补标行数)",
    )
    args = ap.parse_args(argv)

    conn = sqlite3.connect("backend/hotspot.db")
    try:
        n = conn.execute(
            "SELECT COUNT(*) FROM hotspots "
            "WHERE quality_checked_at IS NULL OR quality_checked_at = ''"
        ).fetchone()[0]
        print(f"待补标 quality_checked_at: {n} 行")
        if n == 0:
            print("[backfill] nothing to do (already clean)")
            return 0
        if not args.execute:
            print(f"[backfill] dry-run: {n} 行待补标, 未写入 (加 --execute 落库)")
            return 0
        now = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            "UPDATE hotspots SET quality_checked_at = ? "
            "WHERE quality_checked_at IS NULL OR quality_checked_at = ''",
            (now,),
        )
        conn.commit()
        print(f"补标 quality_checked_at: {cur.rowcount} 行")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
