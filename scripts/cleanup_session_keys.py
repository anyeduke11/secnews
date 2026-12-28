#!/usr/bin/env python3
"""session-keys.json 一次性清理 — 按 ``updated_at`` 保留近 N 天 (默认 dry-run).

背景: 引擎命名会话索引 ``data/agent-engine/session-keys.json``
(``SessionKeyIndex``) 只有 put / remove, **无 TTL**, 长期累积 (2026-12-26 实测
638 键, role 全部 ``intel``)。本脚本做一次性运维清理: 保留 ``updated_at`` 在
近 ``--days`` 天内的条目, 其余剪除。

安全约定 (RAZOR 2026-12-26 §4 范围 4):
- **默认 dry-run** — 只打印将删除/保留的键数与前若干样例, 不写盘;
- ``--apply`` 才真正写回; 写前先在**同目录**生成带时间戳的 ``.bak`` 备份;
- 写回走原子替换 (临时文件 + ``os.replace``, 0600), 与 ``SessionKeyIndex.put`` 同款;
- 并发安全 (2026-12-28): 写回前重读最新索引, 只移除快照判定为 stale 且
  **此刻仍 stale** 的键 — 期间后端 ``SessionKeyIndex.put`` 写入的新键不被
  旧快照覆盖掉 (清理脚本与活后端并行, intel 会话索引是热表);
- 路径经 ``index_for().path`` 解析, 尊重 ``AGENT_ENGINE_SESSION_INDEX`` env 覆盖。

时钟: ``updated_at`` 是 Unix epoch 秒 (float)。判定用 ``now - days*86400`` 为下界,
``updated_at`` 早于下界即剪除 (缺失/非数值的条目按「保留」处理, 不误删)。

用法::

    python scripts/cleanup_session_keys.py                 # dry-run (默认)
    python scripts/cleanup_session_keys.py --days 30       # 改保留窗口
    python scripts/cleanup_session_keys.py --apply         # 真删 (先备份)
    python scripts/cleanup_session_keys.py --json          # 机器可读
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _resolve_index_path() -> Path:
    """经引擎配置解析 session-keys.json 路径 (尊重 env 覆盖), 失败回退默认。"""
    try:
        from backend.agent_engine.sessions import index_for

        return Path(index_for().path)
    except Exception:  # pragma: no cover — 配置不可用时按仓库默认布局回退
        return ROOT / "data" / "agent-engine" / "session-keys.json"


def _load(path: Path) -> dict[str, dict]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _is_stale(entry: object, cutoff: float) -> bool:
    """条目 ``updated_at`` 早于 cutoff 即剪除; 缺失/非数值 → 保留 (不误删)。"""
    if not isinstance(entry, dict):
        return False
    ts = entry.get("updated_at")
    if not isinstance(ts, (int, float)):
        return False
    return float(ts) < cutoff


def _write_atomic(path: Path, table: dict[str, dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".session-keys.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(table, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _pruned(table: dict[str, dict], drop_keys: list[str], cutoff: float) -> dict[str, dict]:
    """从**最新**表里移除快照判定为 stale 的键 (此刻仍 stale 才删, 其余原样保留)。

    并发安全核心: 入参表是写前重读的, 期间 ``SessionKeyIndex.put`` 新写入的
    键不在 drop_keys 里 → 保留。
    """
    keep = dict(table)
    for key in drop_keys:
        if key in keep and _is_stale(keep[key], cutoff):
            del keep[key]
    return keep


def plan(path: Path, days: int, now: float | None = None) -> dict:
    """计算清理方案 (纯函数, 不写盘): {total, keep, drop, drop_keys, cutoff, path}。"""
    now = time.time() if now is None else now
    cutoff = now - days * 86400
    table = _load(path)
    drop_keys = sorted(k for k, v in table.items() if _is_stale(v, cutoff))
    keep_keys = sorted(k for k in table if k not in set(drop_keys))
    return {
        "path": str(path),
        "total": len(table),
        "keep": len(keep_keys),
        "drop": len(drop_keys),
        "drop_keys": drop_keys,
        "keep_keys": keep_keys,
        "cutoff": cutoff,
    }


def apply_cleanup(path: Path, days: int, now: float | None = None) -> dict:
    """执行清理: 先备份原文件为 ``<name>.<ts>.bak``, 再原子写回保留集。

    并发安全: 快照 ``plan`` 只决定「候选剪除键」; 写回前重读最新表, 只删
    仍 stale 的候选键 — 期间 ``SessionKeyIndex.put`` 追加的会话索引不丢。
    """
    result = plan(path, days, now)
    backup = None
    if result["drop"] > 0:
        ts = time.strftime("%Y%m%d-%H%M%S")
        backup = path.with_name(f"{path.name}.{ts}.bak")
        backup.write_text(
            json.dumps(_load(path), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        _write_atomic(path, _pruned(_load(path), result["drop_keys"], result["cutoff"]))
    result["backup"] = str(backup) if backup else None
    result["written"] = result["drop"] > 0
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=30, help="保留窗口天数 (默认 30)")
    ap.add_argument("--apply", action="store_true", help="真删并写回 (默认 dry-run)")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    if args.days <= 0:
        print("--days 必须为正整数", file=sys.stderr)
        return 2

    path = _resolve_index_path()
    if not path.exists():
        msg = f"索引文件不存在, 无需清理: {path}"
        print(json.dumps({"path": str(path), "exists": False}, ensure_ascii=False) if args.json else msg)
        return 0

    if args.apply:
        result = apply_cleanup(path, args.days)
        mode = "apply"
    else:
        result = plan(path, args.days)
        mode = "dry-run"

    payload = {"mode": mode, "days": args.days, **result}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(f"口径: {mode}  (保留近 {args.days} 天, cutoff={result['cutoff']:.0f})")
    print(f"索引: {result['path']}")
    print(f"总键数: {result['total']}  保留: {result['keep']}  剪除: {result['drop']}")
    if result["drop"]:
        sample = result["drop_keys"][:5]
        print(f"剪除样例 (前 5): {sample}")
    if mode == "apply":
        if result.get("written"):
            print(f"已写回, 备份: {result.get('backup')}")
        else:
            print("无可剪除条目, 未写盘")
    else:
        print("(dry-run: 未写盘; 加 --apply 才真删, 会先备份)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
