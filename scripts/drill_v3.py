#!/usr/bin/env python3
"""v0.9.0 V3 出口演练: K1 知识转化率四项可数判据 + 台账一致性 (只读)。

判据 (对齐 docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md §4 V3 行):
  1. 7 日滚动转化率 >= 1%            (§1.2 唯一验收口径: 近 7 日新增知识 ÷ 近 7 日新增资讯;
                                     存量口径仅作披露)
  2. v1_knowledge 近 7 日增量 > 0    且 knowledge_intake job 已注册
  3. 溯源率 100%                     (source_intel_id 非空的知识, evidence_refs 必须
                                     非空且 material_id 全部能在 v1_materials 解析)
  4. 发布台账一致                    (published → published_at 非空 + md 文件存在 + revision>=1)
  5. 采纳/复用落在 v1_knowledge      (v1_knowledge_adoptions 的 knowledge_id 全部可解析)

附带披露 (不影响退出码): intel_items draft 积压率 —— V1 遗留 40.8% > 30% 出口线,
按 Rule 12 在 V3 出口显式披露。

用法::

    .venv/bin/python3 scripts/drill_v3.py          # 人类可读, 任一 FAIL → exit 1
    .venv/bin/python3 scripts/drill_v3.py --json   # 机器可读
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = REPO_ROOT / "backend" / "hotspot.db"
WIKI_ITEMS = REPO_ROOT / "llm-wiki-2.0" / "items"
SCHEDULER = REPO_ROOT / "backend" / "scheduler" / "jobs" / "maintenance.py"

CONVERSION_FLOOR = 0.01


def _connect(db: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def _evidence_material_ids(raw: str | None) -> list[str]:
    try:
        refs = json.loads(raw or "[]")
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(refs, list):
        return []
    return [r.get("material_id") for r in refs if isinstance(r, dict) and r.get("material_id")]


def run(db: Path) -> dict:
    conn = _connect(db)
    checks: list[dict] = []

    hotspots = conn.execute("SELECT COUNT(*) FROM hotspots").fetchone()[0]
    knowledge_total = conn.execute("SELECT COUNT(*) FROM v1_knowledge").fetchone()[0]
    since = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    hotspots_7d = conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE ingested_at >= ?", (since,)
    ).fetchone()[0]
    new_7d = conn.execute(
        "SELECT COUNT(*) FROM v1_knowledge WHERE created_at >= ?", (since,)
    ).fetchone()[0]
    # §1.2 定义: 7 日滚动转化率 = 近 7 日新增知识 ÷ 近 7 日新增资讯 (唯一验收口径)
    rate_7d = new_7d / hotspots_7d if hotspots_7d else 0.0
    checks.append(
        {
            "id": "conversion_rate_7d",
            "ok": rate_7d >= CONVERSION_FLOOR,
            "detail": f"{new_7d}/{hotspots_7d} = {rate_7d:.4%} (门槛 {CONVERSION_FLOOR:.0%})",
        }
    )

    job_registered = SCHEDULER.exists() and "knowledge_intake" in SCHEDULER.read_text(
        encoding="utf-8"
    )
    via_intake = conn.execute(
        "SELECT COUNT(*) FROM v1_knowledge WHERE created_at >= ? AND source_intel_id IS NOT NULL",
        (since,),
    ).fetchone()[0]
    checks.append(
        {
            "id": "weekly_increment",
            "ok": new_7d > 0 and job_registered and via_intake > 0,
            "detail": f"近 7 日新增 {new_7d} 条, 其中 intel 沉淀路径 {via_intake} 条; "
            f"job 注册={'是' if job_registered else '否'} "
            "(注册只证可调度性, 实跑证据见 DEV_LOG 的 knowledge_intake 日志)",
        }
    )

    rows = conn.execute(
        "SELECT id, evidence_refs_json FROM v1_knowledge WHERE source_intel_id IS NOT NULL"
    ).fetchall()
    known = {r[0] for r in conn.execute("SELECT id FROM v1_materials")}
    traced = sum(
        1 for _, raw in rows if _evidence_material_ids(raw) and all(
            m in known for m in _evidence_material_ids(raw)
        )
    )
    trace_rate = traced / len(rows) if rows else 0.0
    checks.append(
        {
            "id": "traceability",
            "ok": bool(rows) and trace_rate == 1.0,
            "detail": f"{traced}/{len(rows)} 条 intel 来源知识溯源可解析",
        }
    )

    published = conn.execute(
        "SELECT id, published_at, revision, wiki_path FROM v1_knowledge WHERE status='published'"
    ).fetchall()
    broken = [
        r[0]
        for r in published
        if not r[1]
        or int(r[2] or 0) < 1
        or not (WIKI_ITEMS / f"knowledge_{r[0]}.md").exists()
    ]
    checks.append(
        {
            "id": "publish_ledger",
            "ok": bool(published) and not broken,
            "detail": f"published {len(published)} 条, 台账/文件不一致 {len(broken)} 条"
            + (f": {broken[:3]}" if broken else ""),
        }
    )

    adoptions = conn.execute(
        "SELECT a.knowledge_id FROM v1_knowledge_adoptions a"
    ).fetchall()
    knowledge_ids = {r[0] for r in conn.execute("SELECT id FROM v1_knowledge")}
    orphan_adoptions = [r[0] for r in adoptions if r[0] not in knowledge_ids]
    checks.append(
        {
            "id": "adoption_on_knowledge",
            "ok": bool(adoptions) and not orphan_adoptions,
            "detail": f"采纳回执 {len(adoptions)} 条, 指向不存在知识 {len(orphan_adoptions)} 条",
        }
    )

    intel = dict(conn.execute("SELECT status, COUNT(*) FROM intel_items GROUP BY 1"))
    intel_total = sum(intel.values())
    draft_ratio = intel.get("draft", 0) / intel_total if intel_total else 0.0
    # V3-2 停写披露: 采集桥 (已删除) 贡献的行数 vs 近 7 日新增, 用于复查停写是否真生效
    signals_total, bridge_signals, signals_7d = conn.execute(
        "SELECT (SELECT COUNT(*) FROM v1_signals), "
        "(SELECT COUNT(*) FROM v1_signals WHERE admission_rule_version='info-filter@hotspot-bridge'), "
        "(SELECT COUNT(*) FROM v1_signals WHERE created_at >= ?)",
        (since,),
    ).fetchone()

    conn.close()
    return {
        "ok": all(c["ok"] for c in checks),
        "checks": checks,
        "disclosure": {
            "conversion_total": f"{knowledge_total}/{hotspots} = "
            f"{(knowledge_total / hotspots if hotspots else 0.0):.4%} "
            "(存量口径, 非 §1.2 验收口径, 仅披露)",
            "intel_draft_backlog": f"{intel.get('draft', 0)}/{intel_total} = {draft_ratio:.1%}"
            f" (V1 出口线 30%, 超出 {draft_ratio - 0.30:+.1%})" if draft_ratio > 0.30
            else f"{intel.get('draft', 0)}/{intel_total} = {draft_ratio:.1%} (在 30% 线内)",
            "intel_status": intel,
            "v1_signals_write": f"总 {signals_total} 行, 采集桥来源 {bridge_signals} 行; "
            f"近 7 日新增 {signals_7d} 行 (采集桥已删, 不再自动增长; 显式 intent-commit 路径保留)",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="v0.9.0 V3 出口演练 (只读)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = run(args.db)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for c in result["checks"]:
            print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}: {c['detail']}")
        print(f"[披露] intel draft 积压: {result['disclosure']['intel_draft_backlog']}")
        print(f"[披露] v1_signals 写入: {result['disclosure']['v1_signals_write']}")
        print("RESULT:", "PASS" if result["ok"] else "FAIL")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
