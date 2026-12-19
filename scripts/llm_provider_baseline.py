#!/usr/bin/env python3
"""llm_provider_baseline.py — provider 凭据/端点轮换后的评估基线 CLI。

背景: 路由门禁按 `llm_usage_log` 近 7 日失败率排除 provider。更换 API key /
base_url / 模型后, 旧配置累积的失败仍留在窗口内, 新配置会被历史拖住无法参与
路由。本脚本为指定 provider 记录评估基线 (settings 键 `llm_provider_baseline`):
聚合只看基线时刻之后的调用, 历史行保留在 llm_usage_log 不删除; 记录含
reason/basis/配置指纹/密钥指纹 (sha256 截断, 不落明文), 并写 audit_log。

用法 (单用户机器, owner/运维执行):
  .venv/bin/python3 scripts/llm_provider_baseline.py --status
  .venv/bin/python3 scripts/llm_provider_baseline.py \
      --provider agnes --provider sensenova \
      --reason "更换 API key / base_url / 模型" \
      --basis  "owner 2026-12-19 提供三通道 + 通道快照 2026-12-19"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _cmd_status() -> int:
    from backend.services.llm_usage_stats import (
        get_provider_baselines,
        provider_stats_7d,
    )

    baselines = get_provider_baselines()
    stats = provider_stats_7d()
    out = {
        "baselines": baselines,
        "stats_7d": {
            name: {
                k: agg.get(k)
                for k in (
                    "total", "failures", "success_rate", "baseline_at",
                    "excluded_pre_baseline_total", "excluded_pre_baseline_failures",
                )
            }
            for name, agg in sorted(stats.items())
        },
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--provider", action="append", default=[],
                    help="要记录基线的 provider (可重复, 如 --provider agnes)")
    ap.add_argument("--reason", help="轮换原因 (写入基线记录, 必填)")
    ap.add_argument("--basis", help="依据/裁决时点 (写入基线记录, 必填)")
    ap.add_argument("--status", action="store_true", help="只读查看当前基线与 7 日统计")
    args = ap.parse_args()

    if args.status:
        return _cmd_status()
    if not args.provider:
        ap.error("需要 --provider (或 --status)")
    if not (args.reason and args.basis):
        print("--reason 与 --basis 必须同时提供 (审计留痕完整性)", file=sys.stderr)
        return 2

    from backend.services.llm_usage_stats import set_provider_baseline

    failed = False
    for name in args.provider:
        try:
            rec = set_provider_baseline(
                name, reason=args.reason, basis=args.basis,
            )
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            failed = True
            continue
        print(json.dumps(rec, ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())