#!/usr/bin/env python3
"""v0.8.10 P1: hotspots.intel_domain 存量回填 (三级规则, 可重复执行)。

用法 (破坏性脚本: 默认 dry-run, 对齐 scripts/AGENTS.md 硬约束 3):
    python3 scripts/backfill_intel_domain.py                  # 只统计 (默认)
    python3 scripts/backfill_intel_domain.py --apply          # 真实落库
    python3 scripts/backfill_intel_domain.py --apply --no-llm # 只走 ①② 并落库
    python3 scripts/backfill_intel_domain.py --apply --max 500

先手动执行迁移 (139_intel_domain.sql 随服务启动自动 apply), 再跑本脚本。
未定域的行保持 'other', 由 6h 兜底 job 持续消化。
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.services.intel_domain_service import backfill_other_domains


async def main() -> int:
    parser = argparse.ArgumentParser(description="四域归域存量回填")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="只统计不落库 (默认)")
    parser.add_argument("--apply", action="store_true",
                        help="真实落库 (覆盖默认 dry-run)")
    parser.add_argument("--no-llm", action="store_true", help="跳过 ③ LLM 兜底")
    parser.add_argument("--batch", type=int, default=100, help="每批行数 (默认 100)")
    parser.add_argument("--max", type=int, default=1000, help="总行数上限 (默认 1000)")
    args = parser.parse_args()
    dry_run = args.dry_run and not args.apply

    totals = {"examined": 0, "source": 0, "keyword": 0, "llm": 0, "unresolved": 0}
    done = 0
    while done < args.max:
        batch = min(args.batch, args.max - done)
        stats = await backfill_other_domains(
            limit=batch, allow_llm=not args.no_llm, dry_run=dry_run,
        )
        for k in totals:
            totals[k] += stats[k]
        done += stats["examined"]
        if dry_run or stats["examined"] == 0 or \
                stats["source"] + stats["keyword"] + stats["llm"] == 0:
            # dry-run 不落库, 行仍为 other, 再跑会重复同一批 → 单批采样即停
            break

    print(f"backfill_intel_domain{' (dry-run)' if dry_run else ''}: {totals}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))