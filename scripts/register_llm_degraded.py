#!/usr/bin/env python3
"""register_llm_degraded.py — v0.11.0 FR-2 降级模式显式注册 CLI (owner 豁免留痕)。

owner 在无 ≥1 通道 7 日成功率 ≥80% 时, 批准系统以降级模式运行并落机器可读记录
(settings 键 llm_degraded_mode), 全站横幅与审计均可查。这是「显式注册」半边唯一
产品入口 (复核 R1-P6), 走 service 层, 不占 api 路由行数门禁。

用法 (owner 亲执行, 单用户机器):
  .venv/bin/python3 scripts/register_llm_degraded.py --status
  .venv/bin/python3 scripts/register_llm_degraded.py \
      --reason "pi 7日成功率36.8%<80%, agnes 49.5%, sensenova 43.0%, 无通道达标" \
      --basis  "PRD §10.2 D17=a + owner 2026-12-12 裁决"
  .venv/bin/python3 scripts/register_llm_degraded.py --revoke
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--reason", help="降级成因 (含实测成功率数字, 诚实可审计)")
    ap.add_argument("--basis", help="豁免依据 (决策台账条目/裁决时点)")
    ap.add_argument("--status", action="store_true", help="只查当前注册与实时判定, 不写")
    ap.add_argument("--revoke", action="store_true", help="撤销当前注册 (回落实时判定)")
    args = ap.parse_args()

    from backend.repository.settings_repo import SettingsRepository
    from backend.services.llm_degraded_mode import (
        DEGRADED_MODE_KEY,
        get_degraded_status,
        register_degraded_mode,
    )
    from backend.services.observability_llm_health import llm_health_snapshot

    snap = llm_health_snapshot()
    repo = SettingsRepository()

    if args.revoke:
        cur = repo.get(DEGRADED_MODE_KEY)
        if not cur:
            print("no registration to revoke")
            return 0
        repo.set(DEGRADED_MODE_KEY, {**cur, "revoked": True,
                                     "revoked_at": __import__("datetime").datetime.now(
                                         __import__("datetime").timezone.utc
                                     ).isoformat(timespec="seconds")})
        print("revoked")
        return 0

    if args.reason or args.basis:
        if not (args.reason and args.basis):
            print("--reason 与 --basis 必须同时给 (豁免留痕完整性)", file=sys.stderr)
            return 2
        record = register_degraded_mode(
            reason=args.reason, basis=args.basis, snapshot=snap, settings_repo=repo
        )
        print("registered:", json.dumps(record, ensure_ascii=False, indent=2))
        return 0

    status = get_degraded_status(snap, settings_repo=repo)
    print(json.dumps(status, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
