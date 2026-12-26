#!/usr/bin/env python3
"""audit_observation_snapshot — v0.11.0 观察窗逐日只读快照 (审计类, DB 只读).

背景: `docs/v0.11.0/V0.11.0_PRD.md` §8 观察窗规则要求「每日记录研判动作 /
生产 run / adoption / provider 状态 / 告警 ack / KPI 快照入
`reviews/v0.11.0-observation/`」。手工只读 SQL 易漂移且难复算, 本脚本把
Day-1 用到的查询固化为**单次只读快照**, 输出 markdown + JSON 两份工件。

口径 (全部对齐 PRD §7 指标表, 不新造判据):
  - 生产 run = `trigger_source ∈ {system,user}` 且 `idempotency_key`
    非 `drill-*` / `v2-live-*`;
  - 三件套 = 同一 run_id 的 `v1_runs` + `v1_run_receipts`(receipt_hash 非空)
    + `v1_artifacts`(content_hash 非空);
  - K1 主口径 = `v1_knowledge.created_at` 窗口新增 ÷ `hotspots.published_at`
    窗口内且 `COALESCE(quality_score,0) >= 60` (D-04), 旧 `ingested_at` 同比列;
  - adoption 只计 `decided_by <> 'demo_user'`;
  - 告警存量与新增观察窗**分列**, 不混算 (FR-9)。

安全: 只读 (`file:...?mode=ro` URI), 绝不写活库; 不打印任何凭据值。

用法::

    .venv/bin/python3 scripts/audit_observation_snapshot.py
    .venv/bin/python3 scripts/audit_observation_snapshot.py --json-out /tmp/snap.json
    .venv/bin/python3 scripts/audit_observation_snapshot.py --db backend/hotspot.db
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = REPO_ROOT / "backend" / "hotspot.db"


def _connect(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        raise SystemExit(f"db not found: {db_path}")
    # 只读 URI —— 与 docs/audit 审计惯例一致 (macOS 无 sqlite3 -readonly)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _scalar(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> int:
    row = conn.execute(sql, params).fetchone()
    return int(row[0] or 0) if row else 0


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return row is not None


def observe(db_path: Path, *, now: datetime | None = None) -> dict:
    """采集一次只读快照 (纯函数式: 不写库, 返回可 JSON 序列化 dict)。"""
    now = now or datetime.now(timezone.utc)
    since_7d = (now - timedelta(days=7)).isoformat()
    since_24h = (now - timedelta(hours=24)).isoformat()
    conn = _connect(db_path)
    try:
        snap: dict = {
            "snapshot_at": now.isoformat(),
            "db_path": str(db_path),
            "tables": {},
            "k1": {},
            "runs": {},
            "alerts": {},
            "jobs": [],
        }

        # 各表的时间列不同 (created_at / published_at / fired_at / adopted_at);
        # 显式映射避免 `last_7d` 静默为 None (Day-1 实测踩到)。
        time_column = {
            "hotspots": "published_at",
            "observability_alerts": "fired_at",
            "v1_knowledge_adoptions": "adopted_at",
        }
        for name in (
            "hotspots", "intel_items", "v1_knowledge", "advice_drafts",
            "v1_runs", "v1_run_receipts", "v1_artifacts",
            "v1_knowledge_adoptions", "attention_events",
            "observability_alerts", "advice_suppressions", "org_profiles",
        ):
            if not _table_exists(conn, name):
                snap["tables"][name] = None
                continue
            col = time_column.get(name, "created_at")
            snap["tables"][name] = {
                "total": _scalar(conn, f"SELECT COUNT(*) FROM {name}"),
                "last_7d": _scalar(
                    conn,
                    f"SELECT COUNT(*) FROM {name} WHERE {col} >= ?",
                    (since_7d,),
                ) if _has_column(conn, name, col) else None,
                "time_column": col,
            }

        # K1 转化率 (D-04 主口径 + ingested_at 对照)
        if _table_exists(conn, "v1_knowledge") and _table_exists(conn, "hotspots"):
            num = _scalar(
                conn,
                "SELECT COUNT(*) FROM v1_knowledge WHERE created_at >= ?",
                (since_7d,),
            )
            den_pub = _scalar(
                conn,
                "SELECT COUNT(*) FROM hotspots WHERE published_at >= ? "
                "AND COALESCE(quality_score, 0) >= 60",
                (since_7d,),
            )
            den_ing = _scalar(
                conn,
                "SELECT COUNT(*) FROM hotspots WHERE ingested_at >= ?",
                (since_7d,),
            )
            snap["k1"] = {
                "numerator_7d": num,
                "denominator_published_quality60_7d": den_pub,
                "denominator_ingested_7d": den_ing,
                "value_primary": round(num / den_pub, 6) if den_pub else None,
                "value_legacy_ingested": round(num / den_ing, 6) if den_ing else None,
                "formula": "num ÷ den_published (quality≥60, D-04 主口径)",
            }

        # 生产 run 与三件套
        if _table_exists(conn, "v1_runs"):
            prod_rows = conn.execute(
                "SELECT id, trigger_source, idempotency_key, status, created_at "
                "FROM v1_runs "
                "WHERE trigger_source IN ('system','user') "
                "  AND idempotency_key NOT LIKE 'drill-%' "
                "  AND idempotency_key NOT LIKE 'v2-live-%' "
                "ORDER BY created_at DESC"
            ).fetchall()
            prod_ids = [r["id"] for r in prod_rows]
            triple = []
            for rid in prod_ids:
                receipt_ok = _scalar(
                    conn,
                    "SELECT COUNT(*) FROM v1_run_receipts "
                    "WHERE run_id = ? AND COALESCE(receipt_hash,'') <> ''",
                    (rid,),
                ) if _table_exists(conn, "v1_run_receipts") else 0
                artifact_ok = _scalar(
                    conn,
                    "SELECT COUNT(*) FROM v1_artifacts "
                    "WHERE run_id = ? AND COALESCE(content_hash,'') <> ''",
                    (rid,),
                ) if _table_exists(conn, "v1_artifacts") else 0
                triple.append({
                    "run_id": rid,
                    "receipt_rows": receipt_ok,
                    "artifact_rows": artifact_ok,
                    "complete": bool(receipt_ok and artifact_ok),
                })
            snap["runs"] = {
                "production_count": len(prod_rows),
                "production_rows": [dict(r) for r in prod_rows],
                "triple_kit": triple,
                "triple_kit_complete": sum(1 for t in triple if t["complete"]),
            }

        # 告警: 存量 vs 新增观察窗分列 (FR-9)
        if _table_exists(conn, "observability_alerts"):
            snap["alerts"] = {
                "critical_total": _scalar(
                    conn, "SELECT COUNT(*) FROM observability_alerts "
                          "WHERE level='critical'"),
                "critical_unacked": _scalar(
                    conn, "SELECT COUNT(*) FROM observability_alerts "
                          "WHERE level='critical' AND COALESCE(acked,0)=0"),
                "critical_unacked_before_24h": _scalar(
                    conn, "SELECT COUNT(*) FROM observability_alerts "
                          "WHERE level='critical' AND COALESCE(acked,0)=0 "
                          "  AND fired_at < ?", (since_24h,)),
                "critical_unacked_last_24h": _scalar(
                    conn, "SELECT COUNT(*) FROM observability_alerts "
                          "WHERE level='critical' AND COALESCE(acked,0)=0 "
                          "  AND fired_at >= ?", (since_24h,)),
                "unacked_critical_by_metric": {
                    r["metric"]: r["n"] for r in conn.execute(
                        "SELECT metric, COUNT(*) AS n FROM observability_alerts "
                        "WHERE level='critical' AND COALESCE(acked,0)=0 "
                        "GROUP BY metric ORDER BY n DESC")
                },
            }

        # 供给型 job 最近一轮 meta (区分 candidates=0 与 supply_failed)
        if _table_exists(conn, "job_runs"):
            for job in ("intel_extraction", "knowledge_intake",
                        "advice_auto_tick"):
                row = conn.execute(
                    "SELECT job_type, status, started_at, meta_json FROM job_runs "
                    "WHERE job_type = ? ORDER BY started_at DESC LIMIT 1",
                    (job,),
                ).fetchone()
                if row:
                    try:
                        meta = json.loads(row["meta_json"] or "{}")
                    except ValueError:
                        meta = {"_raw": (row["meta_json"] or "")[:200]}
                    snap["jobs"].append({
                        "job_type": row["job_type"], "status": row["status"],
                        "started_at": row["started_at"], "meta": meta,
                    })

        if _table_exists(conn, "org_profiles"):
            snap["org_profiles"] = {
                "active": _scalar(
                    conn,
                    "SELECT COUNT(*) FROM org_profiles WHERE status='active'"),
            }
        if _table_exists(conn, "v1_knowledge_adoptions"):
            snap["adoptions"] = {
                "total": _scalar(conn, "SELECT COUNT(*) FROM v1_knowledge_adoptions"),
                "real_user": _scalar(
                    conn,
                    "SELECT COUNT(*) FROM v1_knowledge_adoptions "
                    "WHERE COALESCE(decided_by,'') <> '' "
                    "  AND decided_by <> 'demo_user'"),
            }
        return snap
    finally:
        conn.close()


def _has_column(conn: sqlite3.Connection, table: str, column: str) -> bool:
    return any(r[1] == column for r in conn.execute(f"PRAGMA table_info({table})"))


def _render_markdown(snap: dict) -> str:
    t = snap["tables"]
    lines = [
        "# 观察窗只读快照",
        "",
        f"- 采集时刻 (UTC): `{snap['snapshot_at']}`",
        f"- 数据源: `{snap['db_path']}` (只读 `mode=ro`)",
        f"- 生成命令: `.venv/bin/python3 scripts/audit_observation_snapshot.py`",
        "",
        "## 表规模",
        "",
        "| 表 | 总数 | 近 7 日新增 |",
        "|---|---|---|",
    ]
    for name, v in t.items():
        if v is None:
            lines.append(f"| `{name}` | (表不存在) | — |")
        else:
            lines.append(f"| `{name}` | {v['total']} | {v['last_7d']} |")

    k1 = snap.get("k1") or {}
    if k1:
        lines += [
            "",
            "## K1 转化率 (D-04 主口径)",
            "",
            f"- 分子 (`v1_knowledge` 近 7 日): **{k1['numerator_7d']}**",
            f"- 分母 (`hotspots.published_at` 近 7 日 且 quality≥60): "
            f"**{k1['denominator_published_quality60_7d']}**",
            f"- 主值: **{k1['value_primary']}** （{k1['formula']}）",
            f"- `ingested_at` 旧口径对照: {k1['value_legacy_ingested']} "
            f"（分母 {k1['denominator_ingested_7d']}，不参与主值）",
        ]

    runs = snap.get("runs") or {}
    if runs:
        lines += [
            "",
            "## 生产 run 与三件套 (FR-6)",
            "",
            f"- 生产 run 数: **{runs['production_count']}**",
            f"- 三件套齐全: **{runs['triple_kit_complete']}** / "
            f"{len(runs['triple_kit'])}",
        ]
        for r in runs["production_rows"]:
            lines.append(
                f"  - `{r['id']}` · trigger={r['trigger_source']} · "
                f"key=`{r['idempotency_key']}` · {r['status']}")
        for tk in runs["triple_kit"]:
            mark = "完整" if tk["complete"] else "缺件"
            box = "x" if tk["complete"] else " "
            lines.append(
                f"  - [{box}] {mark} `{tk['run_id']}` receipts={tk['receipt_rows']} "
                f"artifacts={tk['artifact_rows']}")

    al = snap.get("alerts") or {}
    if al:
        lines += [
            "",
            "## 告警 (存量与新增观察窗分列)",
            "",
            f"- critical 总数: **{al['critical_total']}**",
            f"- critical 未 ack: **{al['critical_unacked']}**"
            f"（其中 24h 前存量 {al['critical_unacked_before_24h']} / "
            f"近 24h 新增 {al['critical_unacked_last_24h']}）",
            f"- 按 metric: `{json.dumps(al['unacked_critical_by_metric'], ensure_ascii=False)}`",
        ]

    jobs = snap.get("jobs") or []
    if jobs:
        lines += ["", "## 供给型 job 最近一轮", ""]
        for j in jobs:
            lines.append(
                f"- `{j['job_type']}` · {j['status']} · `{j['started_at']}` · "
                f"meta=`{json.dumps(j['meta'], ensure_ascii=False)[:300]}`")

    org = snap.get("org_profiles") or {}
    ad = snap.get("adoptions") or {}
    if org or ad:
        lines += [
            "",
            "## 画像与采用 (FR-7 / 画像覆盖)",
            "",
            f"- active org_profiles: **{org.get('active')}**",
            f"- adoptions: **{ad.get('total')}**（真实用户 "
            f"`decided_by≠demo_user`: **{ad.get('real_user')}**）",
        ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=str(DEFAULT_DB), help="活库路径 (默认 backend/hotspot.db)")
    ap.add_argument("--json-out", help="JSON 快照输出路径 (省略则只打印 markdown)")
    ap.add_argument("--md-out", help="markdown 输出路径 (省略则只打印)")
    ap.add_argument("--quiet", action="store_true", help="不打印 markdown 到 stdout")
    args = ap.parse_args(argv)

    snap = observe(Path(args.db))
    md = _render_markdown(snap)

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
