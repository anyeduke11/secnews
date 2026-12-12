"""attention_events_service — 注意力事件写入/查询服务 (Batch 2 SQL 下沉).

把 /api/attention/events 路由内 3 处直连 SQL 收敛到服务层:
- INSERT attention_events (事件写入)
- SELECT knowledge_items 存在性检查 (SM-2 复习转化前置)
- 天×小时聚合 (前端 AttentionHeatmap 热力图数据源)

attention_events 表暂无 repo (Batch 3 补 AttentionEventRepository),
本服务为过渡宿主; 与 attention_scorer (只读评分) 职责分离.
依赖方向: 仅 import backend.repository.db / backend.services.review_service,
不触碰 backend.api. FR-13 学习回路快照为本服务追加的只读聚合
(联查 v1_knowledge_adoptions / job_runs / kl_dead_letters + wiki 产出目录),
boost 口径复用 kernel_kpi_service.k3_boost 同源.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.exceptions import NotFoundException
from backend.logging_config import logger
from backend.repository.db import get_connection, knowledge_items_table

# 与 API 层共享的合法事件类型 (API 保留 400 校验, 此处为单一事实源)
VALID_EVENT_TYPES = frozenset({
    "view",
    "dwell",
    "scroll",
    "favorite",
    "annotation",
    "share",
})


def record_event(item_id: str, event_type: str, detail_json: dict) -> int:
    """写入一条注意力事件, 返回 event_id (lastrowid)。

    knowledge_items 生产态位于 warm，而 attention_events 保留在 HOT main；
    SQLite 跨库 FK 不可成立，故在写入前显式校验知识条目存在性。
    """
    if not knowledge_item_exists(item_id):
        raise NotFoundException(f"knowledge item {item_id} not found")

    detail_text = json.dumps(detail_json, ensure_ascii=False)
    created_at = datetime.now(timezone.utc).isoformat()

    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO attention_events "
        "(item_id, event_type, detail_json, created_at) "
        "VALUES (?, ?, ?, ?)",
        (item_id, event_type, detail_text, created_at),
    )
    return cursor.lastrowid


def maybe_create_sm2_review(
    event_type: str, item_id: str, detail_json: dict[str, Any]
) -> None:
    """P3-1: view/dwell/favorite 事件 → 自动创建 SM-2 复习记录 (幂等).

    v0.4.3 复利驱动器④: dwell 事件需 dwell_seconds > 30 才转化 (深度阅读
    判定), view/favorite 保持原有即时转化; create_review 内部幂等 (已存在
    则返回现有). item 不在 knowledge_items 时静默跳过, 任何失败仅告警不阻断.
    """
    dwell_seconds = int(detail_json.get("dwell_seconds", 0) or 0)
    if event_type == "dwell" and dwell_seconds <= 30:
        return
    if event_type not in ("view", "dwell", "favorite"):
        return
    try:
        if not knowledge_item_exists(item_id):
            return
        from backend.services.review_service import create_review

        create_review(entity_type="knowledge_item", entity_id=item_id)
    except Exception as e:
        logger.warning(f"auto-create sm2 review failed: {e}")


def knowledge_item_exists(item_id: str) -> bool:
    """知识条目是否存在 (SM-2 复习转化的前置检查)."""
    row = get_connection().execute(
        f"SELECT 1 FROM {knowledge_items_table()} WHERE id = ?",
        (item_id,),
    ).fetchone()
    return row is not None


def list_orphan_events(limit: int = 100) -> list[dict]:
    """List attention events whose knowledge item no longer exists."""
    conn = get_connection()
    rows = conn.execute(
        f"SELECT ae.id, ae.item_id, ae.event_type, ae.detail_json, ae.created_at "
        f"FROM attention_events ae LEFT JOIN {knowledge_items_table()} ki "
        "ON ki.id = ae.item_id WHERE ki.id IS NULL "
        "ORDER BY ae.created_at DESC, ae.id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def cleanup_orphan_events(dry_run: bool = True) -> dict[str, int | bool]:
    """Delete orphan attention events; dry-run is the default."""
    conn = get_connection()
    row = conn.execute(
        f"SELECT COUNT(*) FROM attention_events ae "
        f"LEFT JOIN {knowledge_items_table()} ki ON ki.id = ae.item_id "
        "WHERE ki.id IS NULL"
    ).fetchone()
    count = int(row[0]) if row else 0
    if dry_run or count == 0:
        return {"dry_run": dry_run, "orphan_count": count, "deleted": 0}
    cur = conn.execute(
        f"DELETE FROM attention_events WHERE item_id NOT IN "
        f"(SELECT id FROM {knowledge_items_table()})"
    )
    return {"dry_run": False, "orphan_count": count, "deleted": cur.rowcount}


def heatmap_by_day_hour(days: int) -> list[dict]:
    """最近 N 天按 天×小时 聚合的事件计数 (热力图数据源).

    返回 ``[{date: "YYYY-MM-DD", hour: 0-23, count: N}]``, 按 date, hour 升序.
    """
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    rows = get_connection().execute(
        """
        SELECT substr(created_at, 1, 10) AS date,
               CAST(substr(created_at, 12, 2) AS INTEGER) AS hour,
               COUNT(*) AS count
        FROM attention_events
        WHERE created_at >= ?
        GROUP BY date, hour
        ORDER BY date, hour
        """,
        (cutoff,),
    ).fetchall()
    return [
        {"date": r["date"], "hour": r["hour"], "count": r["count"]}
        for r in rows
    ]


# ---------------------------------------------------------------------------
# FR-13 学习回路面板聚合 (v0.11.0 B5)
# ---------------------------------------------------------------------------

#: 空产出目录逐个登记「恢复或退役」的目录清单 (docs/v0.11.0/FR13_OUTPUT_DIRS.md)
_LOOP_OUTPUT_DIRS = ("digest", "sources", "summaries", "feed")

#: K3 三态 → 面板徽标文案 (PRODUCT_DESIGN §5.2: 未落账 / 无 boost / 正常)
K3_STATE_LABELS = {
    "not_recorded": "未落账",
    "no_boost": "无 boost",
    "normal": "正常",
}


def _output_dirs_stat() -> dict[str, dict]:
    """产出目录现状 (文件数 / 最新文件), 诚实反映空目录; 目录缺失记 exists=False."""
    from backend.services.knowledge_sync import KNOWLEDGE_DIR

    out: dict[str, dict] = {}
    for name in _LOOP_OUTPUT_DIRS:
        d = KNOWLEDGE_DIR / name
        try:
            files = sorted(
                (p for p in d.iterdir() if p.is_file() and p.name != ".gitkeep"),
                key=lambda p: p.stat().st_mtime,
            )
            out[name] = {
                "exists": d.is_dir(),
                "files": len(files),
                "newest": files[-1].name if files else None,
            }
        except OSError:
            out[name] = {"exists": False, "files": 0, "newest": None}
    return out


def learning_loop_snapshot(days: int = 30) -> dict[str, Any]:
    """学习回路面板聚合快照 — GET /api/attention/learning-loop 数据面.

    口径 (V0.11.0_PRD FR-13 / PRODUCT_DESIGN §5.2):
    - attention: 窗口内 日×类型 聚合 (阅读回流复活度量, 空表如实返回 0)
    - k3 三态: real adoption 数=0 → not_recorded; 有 real adoption 但窗口内
      advice_auto_tick meta 无 boost_applied>0 → no_boost; 否则 normal.
      real = decided_by 非空且非 'demo_user' (demo 单列诚实披露, 不计入 real)
    - boost 复用 kernel_kpi_service.k3_boost 同源口径, 不另写 SQL
    - dead_letters: kl_dead_letters 总量/未处置/最后写入 (处置动作属 FR-14)
    """
    days = max(1, min(int(days), 365))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    conn = get_connection()

    # ── 注意力回流: 日聚合 + 类型分布 + 首末事件 ──
    daily_rows = conn.execute(
        "SELECT substr(created_at, 1, 10) AS date, COUNT(*) AS count "
        "FROM attention_events WHERE created_at >= ? "
        "GROUP BY date ORDER BY date ASC",
        (cutoff,),
    ).fetchall()
    by_type_rows = conn.execute(
        "SELECT event_type, COUNT(*) AS count FROM attention_events "
        "WHERE created_at >= ? GROUP BY event_type ORDER BY event_type",
        (cutoff,),
    ).fetchall()
    span = conn.execute(
        "SELECT MIN(created_at) AS first_at FROM attention_events"
    ).fetchone()
    last = conn.execute(
        "SELECT MAX(created_at) AS last_at FROM attention_events WHERE created_at >= ?",
        (cutoff,),
    ).fetchone()
    attention = {
        "window_days": days,
        "total_events": sum(int(d["count"]) for d in daily_rows),
        "active_days": len(daily_rows),
        # first_event_at = 全表首事件 (观察窗审计锚点, 不受窗口截断);
        # last_event_at / total / daily / by_type = 窗口内口径
        "first_event_at": span["first_at"],
        "last_event_at": last["last_at"],
        "by_type": {r["event_type"]: int(r["count"]) for r in by_type_rows},
        "daily": [{"date": r["date"], "count": int(r["count"])} for r in daily_rows],
    }

    # ── K3 adoption 台账 (全局, 不受 days 窗口截断历史总量; recent 取 10 条) ──
    adm = conn.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN decided_by IS NOT NULL AND decided_by != 'demo_user' "
        "    THEN 1 ELSE 0 END) AS real "
        "FROM v1_knowledge_adoptions"
    ).fetchone()
    dec_rows = conn.execute(
        "SELECT decision, COUNT(*) AS count FROM v1_knowledge_adoptions "
        "GROUP BY decision ORDER BY decision"
    ).fetchall()
    recent_rows = conn.execute(
        "SELECT a.knowledge_id, a.case_id, a.decision, a.outcome, "
        "a.adopted_at, a.decided_by, k.title AS knowledge_title "
        "FROM v1_knowledge_adoptions a "
        "LEFT JOIN v1_knowledge k ON k.id = a.knowledge_id "
        "ORDER BY a.adopted_at DESC, a.id DESC LIMIT 10"
    ).fetchall()

    from backend.services.kernel_kpi_service import k3_boost

    boost = k3_boost(days)
    real_adoptions = int(adm["real"] or 0)
    if real_adoptions == 0:
        state = "not_recorded"
    elif int(boost.get("sum_boost_applied") or 0) > 0:
        state = "normal"
    else:
        state = "no_boost"

    k3 = {
        "state": state,
        "state_label": K3_STATE_LABELS[state],
        "adoptions": {
            "total": int(adm["total"] or 0),
            "real": real_adoptions,
            "demo": int(adm["total"] or 0) - real_adoptions,
            "by_decision": {r["decision"]: int(r["count"]) for r in dec_rows},
        },
        "recent": [dict(r) for r in recent_rows],
        "boost": boost,
    }

    # ── 死信队列现状 (只读; 处置属 FR-14) ──
    dl = conn.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN resolved = 0 THEN 1 ELSE 0 END) AS unresolved, "
        "MAX(created_at) AS last_created_at FROM kl_dead_letters"
    ).fetchone()
    dead_letters = {
        "total": int(dl["total"] or 0),
        "unresolved": int(dl["unresolved"] or 0),
        "last_created_at": dl["last_created_at"],
    }

    return {
        "window_days": days,
        "attention": attention,
        "k3": k3,
        "dead_letters": dead_letters,
        "output_dirs": _output_dirs_stat(),
    }
