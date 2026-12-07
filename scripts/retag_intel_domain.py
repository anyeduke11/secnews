#!/usr/bin/env python3
"""v0.9.0 R0.5 (DEV-0519): intel_domain 存量错标 re-tag + 无威胁词占比度量。

背景: `FULLSITE_AUDIT_2026-12-05` A-5 确认旧词表 (TTP⊂http 等无边界假阳性)
使存量 threat_intel ≈99% 「无威胁词」; 而 `backfill_intel_domain.py` 只消化
`other` 行, 无法翻正已错标的存量。本脚本用金标热修后的确定性规则重判并回写。

用法 (破坏性脚本: 默认 dry-run, 对齐 scripts/AGENTS.md 硬约束 3):
    python3 scripts/retag_intel_domain.py --measure   # 只读: 现状无词占比
    python3 scripts/retag_intel_domain.py             # dry-run: 转移矩阵 + 模拟 after
    python3 scripts/retag_intel_domain.py --apply     # 真实落库 + after 实测
    python3 scripts/retag_intel_domain.py --apply --domains threat_intel

验收口径 (审计 L321): 存量 threat_intel 中「标题+摘要不含 TI 词表命中」的行
占比 re-tag 后须 <10%; re-tag 只走确定性规则, 不触发 LLM。
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.repository.hotspot_repo import HotspotRepository
from backend.services.intel_domain_service import (
    has_domain_keyword,
    retag_existing_domains,
    retag_row,
)


def _ratio(rows: list[dict]) -> tuple[int, int]:
    """(threat_intel 行数, 其中标题/摘要无 TI 词表命中的行数)。"""
    ti = [r for r in rows if (r.get("intel_domain") or "other") == "threat_intel"]
    nokw = [
        r for r in ti
        if not has_domain_keyword("threat_intel", r.get("title"), r.get("summary"))
    ]
    return len(ti), len(nokw)


def _print_ratio(label: str, total: int, nokw: int) -> None:
    pct = nokw / total * 100 if total else 0.0
    print(f"{label}: threat_intel={total} no_ti_keyword={nokw} ratio={pct:.1f}%")


async def main() -> int:
    parser = argparse.ArgumentParser(description="intel_domain 存量错标 re-tag")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="只模拟不落库 (默认)")
    parser.add_argument("--apply", action="store_true",
                        help="真实落库 (覆盖默认 dry-run)")
    parser.add_argument("--measure", action="store_true",
                        help="只读度量当前 threat_intel 无威胁词占比, 不做 re-tag")
    parser.add_argument("--domains", default="",
                        help="仅 re-tag 这些域 (逗号分隔); 默认全量重判")
    parser.add_argument("--max", type=int, default=20000,
                        help="扫描行数上限 (默认 20000, 覆盖当前存量)")
    args = parser.parse_args()
    dry_run = args.dry_run and not args.apply
    domains = tuple(d.strip() for d in args.domains.split(",") if d.strip()) or None

    repo = HotspotRepository()
    rows = repo.list_intel_domain_rows(domains, args.max)
    if args.measure:
        _print_ratio("CURRENT", *_ratio(rows))
        return 0

    _print_ratio("BEFORE", *_ratio(rows))
    stats = await retag_existing_domains(
        args.max, domains=domains, dry_run=dry_run,
    )
    mode = " (dry-run)" if dry_run else " (applied)"
    print(f"retag{mode}: examined={stats['examined']} changed={stats['changed']} "
          f"unchanged={stats['unchanged']}")
    for key, n in sorted(stats["transitions"].items(), key=lambda kv: -kv[1]):
        print(f"  {key}: {n}")

    if dry_run:
        sim = [
            dict(r, intel_domain=retag_row(r) or r.get("intel_domain"))
            for r in rows
        ]
        _print_ratio("AFTER(simulated)", *_ratio(sim))
    else:
        _print_ratio("AFTER", *_ratio(repo.list_intel_domain_rows(None, args.max)))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
