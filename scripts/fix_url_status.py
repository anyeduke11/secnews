"""One-off script: cleanup bad url_check_status='failed' in hotspots table.

D-6 (DEV-0516): 补 --execute 门 (scripts/AGENTS.md 硬规则 3) —
默认 dry-run 只报告变更面, 加 --execute 才落库。
"""
import argparse
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "backend" / "hotspot.db"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--execute", action="store_true",
        help="真实写入 (默认 dry-run, 只统计 failed 行数)",
    )
    args = ap.parse_args(argv)

    conn = sqlite3.connect(str(DB_PATH))
    try:
        cur = conn.execute(
            "SELECT COUNT(*) FROM hotspots WHERE url_check_status = 'failed'"
        )
        n = cur.fetchone()[0]
        print(f"failed rows: {n}")
        if n == 0:
            print("[fix_url_status] nothing to do (already clean)")
            return 0
        if not args.execute:
            print(f"[fix_url_status] dry-run: {n} 行待改 skipped, 未写入 (加 --execute 落库)")
            return 0
        conn.execute(
            "UPDATE hotspots SET url_check_status = 'skipped' "
            "WHERE url_check_status = 'failed'"
        )
        conn.commit()
        print(f"Updated {n} rows to skipped")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
