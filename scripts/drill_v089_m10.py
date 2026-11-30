"""drill_v089_m10.py — v0.8.9 观测窗 M-10 埋点开销开关对照测量 (修复方案 F1)。

口径 (V0.8.8_REFACTOR_PRD §5.2):
  M-10 = 埋点耗时 / 段耗时, 采集方式 = **开关对照**
  (trunk_trace_enabled on/off 跑同一负载), 硬指标 ≤2%; >5% 触发 RA-7 降采样预案。

隔离性:
  - 临时库 (HOTSPOT_DB_PATH/HOTSPOT_DATA_DIR → tempfile.mkdtemp), 零生产库写入;
  - 只读探测生产库拿 item 段真实 p50 作第二口径分母 (mode=ro, 失败则跳过该口径)。

判据 (双口径, 任一超 5% 即不达标, ≤2% 才 PASS):
  A. A/B 墙钟: overhead = (T_on − T_off) / T_on  (同负载, 5 轮交错取中位)
  B. 单次写均值 / 生产 item p50 (真实段耗时口径)

用法:
  .venv/bin/python3 scripts/drill_v089_m10.py [--iters 400] [--rounds 5]
退出码: 0=PASS(≤2%) / 1=不达标(>2%) / 2=环境阻塞
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ── 隔离: 临时库必须先于 backend import ──
_tmp = tempfile.mkdtemp(prefix="m10_drill_")
os.environ.setdefault("HOTSPOT_DB_PATH", str(Path(_tmp) / "hotspot.db"))
os.environ.setdefault("HOTSPOT_DATA_DIR", str(Path(_tmp) / "data"))
sys.path.insert(0, str(ROOT))


def _busy(body_us: int = 2000) -> None:
    """固定 ~2ms 体操作 (单调时钟忙等, 避免 sleep 抖动主导)。"""
    deadline = time.perf_counter() + body_us / 1_000_000
    while time.perf_counter() < deadline:
        pass


def _probe_prod_item_p50() -> float | None:
    """只读生产库取窗口内 stage.item ok span 的 p50 (第二口径分母)。"""
    prod = ROOT / "backend" / "hotspot.db"
    if not prod.exists():
        return None
    import sqlite3

    try:
        c = sqlite3.connect(f"file:{prod}?mode=ro", uri=True)
        rows = [
            r
            for (r,) in c.execute(
                "SELECT CAST(json_extract(detail,'$.duration_ms') AS INTEGER) "
                "FROM audit_log WHERE actor='trunk' AND action='stage.item' "
                "AND json_extract(detail,'$.status')='ok' AND occurred_at>='2026-11-14'"
            )
            if r is not None
        ]
        c.close()
        if not rows:
            return None
        rows.sort()
        return float(rows[min(len(rows) - 1, len(rows) * 50 // 100)])
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--iters", type=int, default=400, help="每轮 span 次数")
    ap.add_argument("--rounds", type=int, default=5, help="on/off 交错轮数")
    args = ap.parse_args()

    from backend.config import config
    from backend.observability_records import stage_span
    from backend.repository.db import init_db

    init_db()  # 临时库建表 (含 audit_log)

    # 预热 (连接/JIT 噪声)
    for i in range(20):
        with stage_span("item", target=f"item:warm_{i}"):
            _busy()

    def run_block(on: bool, tag_prefix: str) -> float:
        config.trunk_trace_enabled = on
        t0 = time.perf_counter()
        for i in range(args.iters):
            with stage_span("item", target=f"item:{tag_prefix}_{i}"):
                _busy()
        return (time.perf_counter() - t0) * 1000.0  # ms

    ratios: list[float] = []
    per_iter_on: list[float] = []
    per_iter_off: list[float] = []
    for rd in range(args.rounds):
        t_off = run_block(False, f"off{rd}")
        t_on = run_block(True, f"on{rd}")
        ratios.append((t_on - t_off) / t_on)
        per_iter_on.append(t_on / args.iters)
        per_iter_off.append(t_off / args.iters)
    config.trunk_trace_enabled = True

    med = statistics.median(ratios)
    span_overhead_ms = statistics.median(per_iter_on) - statistics.median(per_iter_off)
    print(f"轮数={args.rounds} 每轮 iters={args.iters}")
    print(f"每轮单次均耗 off={statistics.median(per_iter_off):.3f}ms "
          f"on={statistics.median(per_iter_on):.3f}ms "
          f"→ 埋点净增 ≈{span_overhead_ms:.3f}ms/span")
    print(f"[口径A] A/B 墙钟开销比 = {med * 100:.2f}%  "
          f"(逐轮: {', '.join(f'{r * 100:.2f}%' for r in ratios)})")

    p50 = _probe_prod_item_p50()
    if p50 is not None:
        ratio_b = span_overhead_ms / p50 if p50 > 0 else None
        if ratio_b is None:
            print(f"[口径B] 生产 item p50={p50}ms → 分母为 0, 无法判定")
            verdict_b = None
        else:
            print(f"[口径B] 净增 {span_overhead_ms:.3f}ms / 生产 item p50 {p50}ms "
                  f"= {ratio_b * 100:.2f}%")
            verdict_b = ratio_b
    else:
        print("[口径B] 生产库不可读/无 item span — 跳过 (仅按口径A判定)")
        verdict_b = None

    hard_fail = med > 0.05 or (verdict_b is not None and verdict_b > 0.05)
    passed = med <= 0.02 and (verdict_b is None or verdict_b <= 0.02)
    if hard_fail:
        print("M-10: FAIL — 开销 >5%, 触发 RA-7 预案 (降采样/批量写)")
        return 1
    if passed:
        print("M-10: PASS — 开销 ≤2% (满窗判定可直接引用本读数)")
        return 0
    print("M-10: 未达标区间 2%~5% — 如实记录, 待 owner 裁决口径")
    return 1


if __name__ == "__main__":
    sys.exit(main())
