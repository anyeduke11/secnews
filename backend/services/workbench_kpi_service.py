"""工作台 KPI 面板服务 (v0.8.12 B4.1 / FR-P1-02 / AC-15) — K1~K5 日粒度聚合。

口径基线 = B1 离线 harness (scripts/ablation_workbench.py 的 _item_decision 五桶
case/suppressed/config_or_error/open/fail 与 _aggregate 的 K1~K3)。生产侧只有
advice_drafts / advice_suppressions 落库痕迹 (无阶段台账), 与 harness 的差异
逐条写进返回的 notes —— 前端 tooltip 原样透传, 禁止静默漂移。

- 实体: 条目 = 建议链情报条目 (advice_drafts.intel_ref / advice_suppressions.intel_ref)
- 日界: created_at 的 UTC 日期; 存储为固定格式 ISO (+00:00 定宽), 前缀字典序可比,
  区间取法与 advice_suppress_repo.list_by_date 同款
- 只读: 纯 SELECT, 不写任何表; 无缓存 (不过度设计)
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.repository.db import get_connection

DEFAULT_DAYS = 7
MAX_DAYS = 90

# K4 代理口径需剔除的自动联动标记 (情报 rejected 联动建议 dismissed, 非人工决策)
_AUTO_DISMISS_REASON = "intel_rejected"

NOTES: dict[str, str] = {
    "unit": "条目=建议链情报条目 (advice_drafts/advice_suppressions 的 intel_ref); "
            "日界=created_at 的 UTC 日期; 与 harness 五桶 (case/suppressed/"
            "config_or_error/open/fail) 对齐, 差异逐项见下。",
    "k1": "K1 决策完成率 = (当日建建议且已回填 case_id 的条目 ∪ 当日 AI 判无关阻断条目) "
          "÷ 当日参与判定条目数。阻断计入分子仅 decision=no_relevant_profile 且 judged_by=ai "
          "(= harness suppressed「AI 显式判无关」); literal_fallback 字面兜底阻断与 "
          "no_profile (对应 harness config_or_error) 只计分母不计分子。差异: harness 分母="
          "语料全量 n (含生成失败等无痕项), 生产分母=有落库痕迹条目 (无痕项不可见 → 生产值偏"
          "乐观); case_id 按条目创建日归属并读当前态, 后续立项会让历史日 K1 追溯上升 (快照非事件流)。",
    "k2": "K2 建议覆盖率 = 当日有建议条目 ÷ 当日参与判定条目数; 分母即 harness "
          "judged_n (advice 阶段真实执行) 同款集合。生成失败/全候选去重跳过当日无痕迹, "
          "不进分母 → 与 harness「有 skipped 判定」的边界不同, 见 notes.unit。",
    "k3": "K3 可执行度 = 每条目先取其建议行的最高 match_score, 再对条目求均值 (非行级均值); "
          "overall (无建议条目计 0, 分母=参与判定条目) 与 with_advice (仅建议条目, "
          "面板主列取 with_advice。⚠️ 生产 match_score 为画像词面命中确定性分 "
          "(tick 兜底路径), harness K3 为 grader LLM 评分 —— 量纲不同, 数值不可直接互比。",
    "k4": "K4 人工干预频次 = 当日决策动作数 ÷ 当日参与判定条目数 (次/条, 可 >1)。"
          "⚠️ 分子/分母不同池: 分子按 updated_at 归日 (含窗口前创建、当日才被人工改动的行), "
          "分母按 created_at 归日 (当日新增参与者), 两者不一一对应 → 比值非「每条平均动作数」。"
          "代理口径: 无人工动作台账, 取 advice_drafts 中 updated_at 落在当日且 "
          "updated_at≠created_at 且非 intel_rejected 自动联动的状态变迁行数 "
          "(confirm/dismiss/escalate 均经 set_status/set_case_id 刷 updated_at)。低估面: "
          "每行只留最后痕迹, 同日 adopt(confirm+escalate) 合并计 1; 盲区: "
          "advice_suppressions 回转 reverted 无时间列, 不计入。",
    "k5": "K5 阻断可审计率 = 当日 advice_suppressions 中 decision 与 reason_summary "
          "均非空的行 ÷ 当日阻断行总数。B1 (migration 145) 起阻断必落 decision+reason "
          "→ 理论 100%; B1 前阻断不落库, 基线从 0 起算; 当日 0 行 → value=null。",
    "harness": "scripts/ablation_workbench.py — K1~K3 离线口径基准 (PRD §10.1)。",
}


def _day_keys(days: int) -> list[str]:
    """近 N 天 UTC 日期, 新→旧 (items 返回顺序同此, 面板最新在上)。"""
    today = datetime.now(timezone.utc).date()
    return [(today - timedelta(days=i)).isoformat() for i in range(days)]


def _rate(numerator: float, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def _is_auto_dismiss(body_json: str | None) -> bool:
    """intel_rejected 自动联动 dismiss 非人工决策 (k4_proxy 剔除依据)。"""
    try:
        body = json.loads(body_json or "")
    except (ValueError, TypeError):
        return False
    return isinstance(body, dict) and body.get("dismiss_reason") == _AUTO_DISMISS_REASON


def _draft_age_days() -> int:
    """draft 过期天数 — 与 ``scheduler.jobs.maintenance._intel_backlog_age_days``
    同源（env ``HOTSPOT_INTEL_BACKLOG_AGE_DAYS``，默认 7），避免两处口径漂移。"""
    raw = os.environ.get("HOTSPOT_INTEL_BACKLOG_AGE_DAYS")
    try:
        return max(1, int(raw)) if raw is not None else 7
    except (TypeError, ValueError):
        return 7


def _object_items(
    conn, sql: str, params: tuple, *, url: str,
    title_from: str | None = None,
) -> list[dict[str, Any]]:
    """对象链接: COUNT 之外必须返回可下钻的 id/title/url（PRD FR-1 验收）。"""
    rows = conn.execute(sql, params).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        title = row[title_from] if title_from else None
        if not title and "payload" in row.keys():
            try:
                payload = json.loads(row["payload"] or "{}")
                if isinstance(payload, dict):
                    title = payload.get("title") or payload.get("summary")
            except (TypeError, ValueError):
                title = None
        out.append({
            "id": row["id"],
            "title": str(title or row["id"]),
            "url": url.format(id=row["id"]),
        })
    return out


def daily_cockpit() -> dict[str, Any]:
    """v0.10.0 FR-1: 今日三件事 — 待研判 / 待执行 / 待复用。

    口径（PRD §7，一列一 SQL，不做二次加工）:
    - 待研判: ``intel_items.status='draft'`` 且 ``updated_at`` 在过期窗内
      （与 intel_backlog_sweep 的 ``HOTSPOT_INTEL_BACKLOG_AGE_DAYS`` 同源）
    - 待执行: ``v1_actions.status='approved'`` 且尚无任何 run（含失败/取消 run 也算已执行过）
    - 待复用: ``v1_knowledge.status='published'`` 且 ``review_at`` 已到期；
      比较走 SQLite ``datetime()``，兼容 ``Z`` / ``+00:00`` / ``+08:00`` 混合偏移

    返回计数 + 数据源说明 + 可下钻对象（最多 10 条）；前端三列必须原样展示,
    不得用 mock 或常量。
    """
    now = datetime.now(timezone.utc).isoformat()
    age_days = _draft_age_days()
    conn = get_connection()
    cutoff = f"-{age_days} days"
    triage_where = (
        "FROM intel_items WHERE status = 'draft' "
        "AND datetime(updated_at) >= datetime('now', ?)"
    )
    triage = int(conn.execute(
        f"SELECT COUNT(*) {triage_where}", (cutoff,)
    ).fetchone()[0])
    execute_where = (
        "FROM v1_actions a WHERE a.status = 'approved' "
        "AND NOT EXISTS (SELECT 1 FROM v1_runs r WHERE r.action_id = a.id)"
    )
    execute = int(conn.execute(f"SELECT COUNT(*) {execute_where}").fetchone()[0])
    reuse_where = (
        "FROM v1_knowledge WHERE status = 'published' "
        "AND review_at IS NOT NULL AND datetime(review_at) <= datetime(?)"
    )
    reuse = int(conn.execute(f"SELECT COUNT(*) {reuse_where}", (now,)).fetchone()[0])
    return {
        "as_of": now,
        "triage": {
            "count": triage,
            "source": f"intel_items.status='draft' AND updated_at within {age_days}d",
            "items": _object_items(
                conn,
                f"SELECT id, payload, updated_at {triage_where} "
                "ORDER BY datetime(updated_at) DESC LIMIT 10",
                (cutoff,), url="/",
                title_from=None,
            ),
        },
        "execute": {
            "count": execute,
            "source": "v1_actions.status='approved' AND NOT EXISTS run",
            "items": _object_items(
                conn,
                f"SELECT a.id, a.title, a.created_at {execute_where} "
                "ORDER BY datetime(a.created_at) DESC LIMIT 10",
                (), url="/action", title_from="title",
            ),
        },
        "reuse": {
            "count": reuse,
            "source": "v1_knowledge.status='published' AND datetime(review_at) <= now",
            "items": _object_items(
                conn,
                f"SELECT id, title, review_at {reuse_where} "
                "ORDER BY datetime(review_at) ASC LIMIT 10",
                (now,), url="/knowledge/v1?due=1#knowledge-{id}",
                title_from="title",
            ),
        },
    }


def get_daily_kpi(days: int = DEFAULT_DAYS) -> dict[str, Any]:
    """近 N 天逐日 K1~K5, 含各指标分子/分母与口径 notes。空库返回全零日, 不报错。"""
    days = max(1, min(int(days), MAX_DAYS))
    day_keys = _day_keys(days)
    start = f"{day_keys[-1]}T00:00:00"
    end = (datetime.strptime(day_keys[0], "%Y-%m-%d")
           + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")

    conn = get_connection()
    # 当日建出的建议行 (K1 case 分子 / K2 / K3) 与当日阻断行 (K1 sup 分子 / K5)
    drafts = conn.execute(
        "SELECT intel_ref, match_score, case_id, created_at FROM advice_drafts "
        "WHERE created_at >= ? AND created_at < ?", (start, end)).fetchall()
    # 当日发生过状态变迁的行 (K4); created_at 可能在窗口外, 单独按 updated_at 取
    changed = conn.execute(
        "SELECT id, body_json, created_at, updated_at FROM advice_drafts "
        "WHERE updated_at >= ? AND updated_at < ?", (start, end)).fetchall()
    suppressions = conn.execute(
        "SELECT intel_ref, decision, reason_summary, judged_by, reverted, created_at "
        "FROM advice_suppressions WHERE created_at >= ? AND created_at < ?",
        (start, end)).fetchall()

    items: list[dict[str, Any]] = []
    for day in day_keys:
        jd = [r for r in drafts if r["created_at"][:10] == day]
        sp = [r for r in suppressions if r["created_at"][:10] == day]
        judged = {r["intel_ref"] for r in jd} | {r["intel_ref"] for r in sp}
        n = len(judged)

        case_entries = {r["intel_ref"] for r in jd if r["case_id"]}
        suppressed_ai = {r["intel_ref"] for r in sp
                         if r["decision"] == "no_relevant_profile"
                         and r["judged_by"] == "ai"}
        k1_num = case_entries | suppressed_ai

        best: dict[str, float] = {}
        for r in jd:  # 同条目多建议取最高分 (条目级可执行度)
            score = float(r["match_score"] or 0.0)
            ref = r["intel_ref"]
            if score > best.get(ref, -1.0):
                best[ref] = score
        score_sum = sum(best.values())

        k4_rows = [r for r in changed
                   if r["updated_at"][:10] == day
                   and r["updated_at"] != r["created_at"]
                   and not _is_auto_dismiss(r["body_json"])]
        k4_auto_excluded = len([r for r in changed
                                if r["updated_at"][:10] == day
                                and r["updated_at"] != r["created_at"]
                                and _is_auto_dismiss(r["body_json"])])

        k5_rows = len(sp)
        k5_audited = len([r for r in sp
                          if (r["decision"] or "").strip()
                          and (r["reason_summary"] or "").strip()])

        items.append({
            "date": day,
            "entries_judged": n,
            "drafts_created": len(jd),
            "suppressions_created": k5_rows,
            "k1": {"value": _rate(len(k1_num), n), "numerator": len(k1_num),
                   "denominator": n, "case_entries": len(case_entries),
                   "suppressed_ai_entries": len(suppressed_ai)},
            "k2": {"value": _rate(len(best), n), "numerator": len(best),
                   "denominator": n},
            "k3": {"value": _rate(score_sum, len(best)),  # 主列 = with_advice
                   "overall": _rate(score_sum, n),
                   "with_advice": _rate(score_sum, len(best)),
                   "numerator": round(score_sum, 4), "denominator": len(best),
                   "judged_entries": n},
            "k4": {"value": _rate(len(k4_rows), n), "numerator": len(k4_rows),
                   "denominator": n, "auto_excluded": k4_auto_excluded},
            "k5": {"value": _rate(k5_audited, k5_rows), "numerator": k5_audited,
                   "denominator": k5_rows,
                   "reverted_rows": len([r for r in sp if r["reverted"]])},
        })

    return {"days": days, "window": {"start": day_keys[-1], "end": day_keys[0]},
            "items": items, "notes": NOTES}
