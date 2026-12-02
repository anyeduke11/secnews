#!/usr/bin/env python3
"""v0.9.0 V3-3 死表处置 — WARM 孤儿表 DROP (一次性运维脚本)。

背景
----
``weekly_reports`` / ``trend_daily_snapshots`` 由 migration 017 创建, 周报能力
v0.7.0 已删除, 全仓零 Python 读/写引用, 仅 ``backend/hotspot-warm.db`` 保留
3 / 175 行历史快照 (无任何报表消费者)。HOT 侧的 6 张真死表由 migration
147_drop_dead_tables.sql 处置; WARM 表**不能**放迁移 — 全新安装 / warm 文件
缺失时该库未 ATTACH, ``DROP TABLE warm.x`` 会报 "unknown database"。

用法
----
    python3 scripts/cleanup_v3_dead_tables.py            # 干跑: 只打印行数
    python3 scripts/cleanup_v3_dead_tables.py --apply    # 真删两张 WARM 表
    python3 scripts/cleanup_v3_dead_tables.py --warm-db /path/to/hotspot-warm.db

幂等: 表已不存在时跳过 (不报错)。删除后 ``scripts/retention.json`` 也不再登记
这两张表, ``migrate_temp_layers.py`` 不会重新复制其 DDL。
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WARM_DB = REPO_ROOT / "backend" / "hotspot-warm.db"

DEAD_WARM_TABLES = ("weekly_reports", "trend_daily_snapshots")


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return row is not None


def main() -> int:
    parser = argparse.ArgumentParser(description="V3-3: DROP WARM 孤儿表")
    parser.add_argument("--apply", action="store_true", help="真正执行 DROP (默认干跑)")
    parser.add_argument("--warm-db", type=Path, default=DEFAULT_WARM_DB)
    args = parser.parse_args()

    if not args.warm_db.exists():
        print(f"SKIP: {args.warm_db} 不存在 (warm 层可缺失), 无需处置")
        return 0

    conn = sqlite3.connect(args.warm_db)
    try:
        existing = [t for t in DEAD_WARM_TABLES if _table_exists(conn, t)]
        missing = [t for t in DEAD_WARM_TABLES if t not in existing]
        for t in missing:
            print(f"SKIP: warm.{t} 已不存在")
        for t in existing:
            n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            print(f"{'DROP' if args.apply else 'WOULD DROP'}: warm.{t} ({n} rows)")
        if not args.apply:
            if existing:
                print("干跑结束, 未修改。加 --apply 执行删除。")
            return 0
        for t in existing:
            conn.execute(f'DROP TABLE IF EXISTS "{t}"')
        conn.commit()
        print(f"OK: 已删除 {len(existing)} 张 WARM 死表")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
