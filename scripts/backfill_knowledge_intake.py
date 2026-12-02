#!/usr/bin/env python3
"""v0.9.0 V3-1: 已确认情报 → 知识 draft → publish 存量回填 (可重复执行)。

用法 (破坏性脚本: 默认 dry-run, 对齐 scripts/AGENTS.md 硬约束 3):
    python3 scripts/backfill_knowledge_intake.py                      # 只列候选 (默认)
    python3 scripts/backfill_knowledge_intake.py --apply --max 200    # 真实生成并发布
    python3 scripts/backfill_knowledge_intake.py --apply --no-publish  # 只生成 draft

与 1h job ``knowledge_intake`` 共用 ``run_publish_tick``, 口径完全一致 —— 本脚本
只为把存量已确认情报一次性追平 (job 每轮 5 条), 不引入第二套转化逻辑。

真实 AI 调用: ``--apply`` 每条情报 1 次 ai_hub 直调 (失败自动重试 ≤2 次并留档
``ai_failure_archive``), 连续失败 3 条由服务层熔断本轮。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.services.knowledge_intake_service import (
    list_intake_candidates,
    run_publish_tick,
)

_BATCH_DEFAULT = 10
_MAX_DEFAULT = 200


def main() -> int:
    parser = argparse.ArgumentParser(description="已确认情报 → 知识 draft → publish 回填")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="只列候选不落库 (默认)")
    parser.add_argument("--apply", action="store_true",
                        help="真实生成并发布 (覆盖默认 dry-run)")
    parser.add_argument("--no-publish", action="store_true",
                        help="只生成 knowledge draft, 不 publish 落 wiki")
    parser.add_argument("--batch", type=int, default=_BATCH_DEFAULT,
                        help=f"每批条数 (默认 {_BATCH_DEFAULT})")
    parser.add_argument("--max", type=int, default=_MAX_DEFAULT,
                        help=f"总条数上限 (默认 {_MAX_DEFAULT})")
    args = parser.parse_args()
    dry_run = args.dry_run and not args.apply
    publish = not args.no_publish

    if dry_run:
        candidates = list_intake_candidates(limit=args.max)
        by_domain: dict[str, int] = {}
        no_kind = 0
        for cand in candidates:
            if not cand.get("suggested_kind"):
                no_kind += 1
                continue
            domain = str(cand.get("intel_domain") or "?")
            by_domain[domain] = by_domain.get(domain, 0) + 1
        print(
            f"backfill_knowledge_intake (dry-run): 候选 {len(candidates)} 条 "
            f"{by_domain}, 无 kind 映射跳过 {no_kind}; 加 --apply 真实执行"
        )
        return 0

    totals = {
        "candidates": 0, "generated": 0, "published": 0, "idempotent": 0,
        "skipped_no_kind": 0, "skipped_invalid": 0, "failed": 0,
    }
    errors: list[str] = []
    done = 0
    while done < args.max:
        batch = min(args.batch, args.max - done)
        stats = run_publish_tick(limit=batch, publish=publish)
        for key in totals:
            totals[key] += stats[key]
        errors.extend(stats["errors"][:3])
        done += stats["candidates"]
        # 无候选 / 本轮无任何进展 → 停止 (避免全被 skip 时死循环)
        if stats["candidates"] == 0 or (
            stats["generated"] == 0 and stats["idempotent"] == 0 and stats["failed"] == 0
        ):
            break
        if stats["failed"] and stats["generated"] == 0:
            break  # 熔断

    print(
        f"backfill_knowledge_intake{' (no-publish)' if not publish else ''}: {totals}"
    )
    if errors:
        print(f"errors (前 {len(errors)} 条): {errors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
