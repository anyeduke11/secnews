#!/usr/bin/env python3
"""v0.9.0 V3-1: 历史资讯 → 情报草案 存量回填 (K1 漏斗扩量, 可重复执行)。

背景: ``intel_extraction`` job 只消费近 2h 资讯 ⇒ 停机/低频时段的存量资讯永远
进不了情报链 (当前 10,123 条热点零情报)。本脚本按「最新优先」分批补提取, 并沿用
与 job 相同的置信门槛自动确认 (env ``HOTSPOT_INTEL_AUTO_CONFIRM_CONF``, 默认 0.9),
使存量资讯可以继续走 intel → knowledge 主线。

用法 (破坏性脚本: 默认 dry-run, 对齐 scripts/AGENTS.md 硬约束 3):
    python3 scripts/backfill_intel_extraction.py                     # 只统计候选 (默认)
    python3 scripts/backfill_intel_extraction.py --apply --max 100   # 真实提取+自动确认

真实 AI 调用: 每条资讯 1 次提取 (轮询窗口 max_polls × poll_interval 秒), 单条失败
仅记录后继续; 全批结束后打印 created / confirmed / failed 供归因。
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.repository.intel_repo import IntelRepository
from backend.services import intel_service

_AUTO_CONFIRM_DEFAULT = 0.9  # v0.9.0 A-6: 与 intel_extraction_job 同口径 (0.6→0.9)
_BATCH_DEFAULT = 10
_MAX_DEFAULT = 100
_SINCE_DAYS_DEFAULT = 365


def _auto_confirm_conf() -> float:
    """与 job 同口径的自动确认门槛 (``HOTSPOT_INTEL_AUTO_CONFIRM_CONF``)。"""
    raw = os.environ.get("HOTSPOT_INTEL_AUTO_CONFIRM_CONF")
    try:
        return max(0.0, min(1.0, float(raw))) if raw is not None else _AUTO_CONFIRM_DEFAULT
    except (TypeError, ValueError):
        return _AUTO_CONFIRM_DEFAULT


def _pending_count(since_iso: str) -> int:
    row = IntelRepository()._c().execute(
        "SELECT COUNT(*) AS n FROM hotspots h "
        "WHERE h.intel_domain != 'other' AND h.ingested_at >= ? "
        "AND NOT EXISTS (SELECT 1 FROM intel_items i WHERE i.anchor_hotspot_id = h.id)",
        (since_iso,),
    ).fetchone()
    return int(row["n"] if row else 0)


def main() -> int:
    parser = argparse.ArgumentParser(description="历史资讯 → 情报草案 回填")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="只统计不落库 (默认)")
    parser.add_argument("--apply", action="store_true",
                        help="真实提取并自动确认 (覆盖默认 dry-run)")
    parser.add_argument("--batch", type=int, default=_BATCH_DEFAULT,
                        help=f"每批条数 (默认 {_BATCH_DEFAULT})")
    parser.add_argument("--max", type=int, default=_MAX_DEFAULT,
                        help=f"总条数上限 (默认 {_MAX_DEFAULT})")
    parser.add_argument("--since-days", type=int, default=_SINCE_DAYS_DEFAULT,
                        help=f"历史窗口天数 (默认 {_SINCE_DAYS_DEFAULT})")
    args = parser.parse_args()
    dry_run = args.dry_run and not args.apply

    since_iso = (
        datetime.now(timezone.utc) - timedelta(days=max(1, args.since_days))
    ).isoformat()
    if dry_run:
        print(
            f"backfill_intel_extraction (dry-run): 近 {args.since_days} 天待提取资讯 "
            f"{_pending_count(since_iso)} 条; 加 --apply 真实执行"
        )
        return 0

    auto_conf = _auto_confirm_conf()
    done = created = confirmed = failed = 0
    while done < args.max:
        batch = min(args.batch, args.max - done)
        candidates = intel_service.list_hotspot_candidates(since_iso=since_iso, limit=batch)
        if not candidates:
            break
        for hotspot in candidates:
            done += 1
            try:
                item = intel_service.create_draft_from_hotspot(
                    hotspot, poll_interval=1.0, max_polls=90
                )
            except Exception as exc:  # 单条失败不中断整批
                failed += 1
                print(f"  ! {hotspot.get('id')} 提取失败: {exc}")
                continue
            if item is None:
                continue
            created += 1
            try:
                conf = float(item.get("confidence") or 0.0)
            except (TypeError, ValueError):
                conf = 0.0
            if conf >= auto_conf:
                try:
                    # FR-4 留痕: 门槛自动确认必须标 auto (与 tick/pilot 同口径),
                    # 否则污染「循环日只认人工」判定且 revert_auto 不可回退
                    intel_service.confirm(item["id"], source="auto")
                    confirmed += 1
                except Exception as exc:  # 确认失败 → 留 draft 待 backlog sweep
                    print(f"  ! {item.get('id')} 自动确认失败: {exc}")
    print(
        f"backfill_intel_extraction: scanned={done} created={created} "
        f"confirmed={confirmed} failed={failed} (门槛 {auto_conf})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
