#!/usr/bin/env python3
"""DEV_LOG ↔ git 提交差集核对 (只读, 无副作用).

以 ``DEV-xxxx`` 为唯一键做三向核对:

1. 已对账 — DEV_LOG 有条目, git log 有提交引用同一编号
2. documented_only — DEV_LOG 有条目, git log 无提交引用 → 未提交(会话进行中) 或提交信息漏写编号
3. unlogged_commit — git 提交引用了编号, DEV_LOG 无对应条目 → 台账漏记 (真实漂移)

台账编号集 = ``DEV_LOG.md`` (最近条目) + ``DEV_LOG_INDEX.md`` (全量索引)。历史已归档到
``docs/devlog/`` 的条目不再单独出现在主文件, 但仍在索引里, 故必须以索引为准, 否则会把
已归档的历史提交误判为漏记。

「unlogged」仅在提交**时间晚于**最近一条已登记提交时才算 —— 会话进行中(条目已写、
提交尚未带上编号)的条目不应误报。

用法::

    python scripts/check_devlog_coverage.py               # 人类可读
    python scripts/check_devlog_coverage.py --format json # 机器消费
    python scripts/check_devlog_coverage.py --limit 20    # 明细行数上限

退出码: 0 = 无 unlogged_commit; 1 = 存在 unlogged_commit; 2 = DEV_LOG / git 不可用。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEV_LOG = ROOT / "DEV_LOG.md"
DEV_LOG_INDEX = ROOT / "DEV_LOG_INDEX.md"

# DEV_LOG 条目标题: `## [DEV-0383] fix: ...`
_ENTRY = re.compile(r"^##\s+\[DEV-(\d+)\]", re.MULTILINE)
# 索引行内编号: `| [DEV-0590] |` / `| [DEV-0482-0487] |` / `DEV-0257..0262`
_INDEX_REF = re.compile(r"DEV-(\d+)")
# 提交信息内引用: `(DEV-0383)` / `DEV-0383`
_REF = re.compile(r"DEV-(\d+)")


def _devlog_ids() -> tuple[list[str], list[str]]:
    """返回 (按出现顺序的编号列表, 重复出现的编号).

    编号集 = 主文件条目 + 全量索引里的所有 ``DEV-\\d+`` 引用 (含归档条目)。
    重复判定只在主文件内做 (索引是汇总, 天然会重复)。
    """
    text = DEV_LOG.read_text(encoding="utf-8")
    main_ids = [f"DEV-{m}" for m in _ENTRY.findall(text)]
    dupes = sorted({i for i in main_ids if main_ids.count(i) > 1})

    ids = list(main_ids)
    seen = set(main_ids)
    if DEV_LOG_INDEX.exists():
        idx = DEV_LOG_INDEX.read_text(encoding="utf-8")
        for m in _INDEX_REF.findall(idx):
            key = f"DEV-{m}"
            if key not in seen:
                ids.append(key)
                seen.add(key)
    return ids, dupes


def _commits() -> list[tuple[str, str, int]]:
    """返回 [(短 hash, 提交标题, 提交时间戳)]; 非 git 仓库 / git 缺失时抛 RuntimeError."""
    out = subprocess.run(
        ["git", "log", "--format=%h\x1f%ct\x1f%s", "--no-color"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split("\x1f")
        if len(parts) == 3:
            sha, ts, subject = parts
            rows.append((sha, subject, int(ts)))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="DEV_LOG 与 git 提交差集核对 (只读)")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--limit", type=int, default=10, help="各分区明细行数上限")
    args = parser.parse_args()

    if not DEV_LOG.exists():
        print(f"DEV_LOG 缺失: {DEV_LOG}", file=sys.stderr)
        return 2
    try:
        commits = _commits()
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"git log 不可用: {exc}", file=sys.stderr)
        return 2

    logged, dupes = _devlog_ids()
    logged_set = set(logged)

    commit_ids: dict[str, list[str]] = {}
    # 最近一条已登记提交的时间戳 = 已对账提交的最大时间; 只有晚于它的未登记提交才可能算「漏记」
    latest_logged_ts = 0
    for sha, subject, ts in commits:
        refs = {f"DEV-{num}" for num in set(_REF.findall(subject))}
        if refs & logged_set:
            latest_logged_ts = max(latest_logged_ts, ts)
        for ref in refs:
            commit_ids.setdefault(ref, []).append((ts, sha))

    # 解包为纯 sha 列表, 仅保留「时间晚于最近已登记提交」的未登记引用
    recent_unlogged: dict[str, list[str]] = {}
    for ref, rows in commit_ids.items():
        if ref in logged_set:
            continue
        shas = [sha for ts, sha in rows if ts > latest_logged_ts]
        if shas:
            recent_unlogged[ref] = shas
    commit_ids = {ref: [sha for _ts, sha in rows] for ref, rows in commit_ids.items()}

    reconciled = [i for i in logged if i in commit_ids]
    documented_only = [i for i in logged if i not in commit_ids]
    unlogged = sorted(recent_unlogged)
    unlogged_rows = [{"dev_id": i, "commits": recent_unlogged[i][:5]} for i in unlogged]
    historical_unlogged = sorted(i for i in commit_ids if i not in logged_set and i not in recent_unlogged)

    payload = {
        "devlog_entries": len(logged),
        "devlog_range": [min(logged), max(logged)] if logged else [],
        "commits_scanned": len(commits),
        "reconciled": len(reconciled),
        "documented_only": documented_only,
        "unlogged_commits": unlogged_rows,
        "historical_unlogged_count": len(historical_unlogged),
        "duplicate_entries": dupes,
        "exit_code": 1 if unlogged else 0,
    }

    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return int(payload["exit_code"])

    print("DEV_LOG ↔ git 差集核对")
    print(f"  DEV_LOG 条目 {len(logged)}  (范围 {payload['devlog_range'][0]} ~ "
          f"{payload['devlog_range'][1]})" if logged else "  DEV_LOG 无条目")
    print(f"  git 提交扫描 {len(commits)} 条, 命中编号 {len(commit_ids)} 个")
    print("-" * 52)
    print(f"[OK]   已对账 {len(reconciled)}")
    print(f"[WARN] 仅台账未提交 {len(documented_only)}"
          + (f" → {', '.join(documented_only[:args.limit])}" if documented_only else ""))
    print(f"[FAIL] 提交未落台账 (晚于最近已登记提交) {len(unlogged)}")
    for row in unlogged_rows[:args.limit]:
        print(f"       {row['dev_id']}: {', '.join(row['commits'])}")
    if historical_unlogged:
        print(f"[INFO] 历史未登记编号 {len(historical_unlogged)} (早于最近已登记提交, 不计失败) → "
              + ", ".join(historical_unlogged[:args.limit]))
    if dupes:
        print(f"[WARN] DEV_LOG 重复编号 {len(dupes)} → {', '.join(dupes[:args.limit])}")
    print("-" * 52)
    print("结论: " + ("存在提交未落台账, 补 DEV_LOG 条目" if unlogged else "无台账漏记"))
    return 0 if not unlogged else 1


if __name__ == "__main__":
    sys.exit(main())
