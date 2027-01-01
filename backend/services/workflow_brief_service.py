"""v0.8.10 P5 Watchdog 日报 — 统计聚合 + AI 摘要 + 5 期回填。

流程 (实施计划 P5 C4, owner 裁决 Q1=A / Q2=A / Q4=A):
  1. ``generate_daily``: 聚合当日漏斗 / 积压 / SLA 统计, ai_hub 同步直调
     (``task="workflow_watchdog"`` + ``reporter.md``) 写摘要; AI 失败走
     确定性统计模板, 正文首行标注「AI 摘要不可用, 以下为确定性统计」。
  2. ``backfill(days=5)``: 逐日回填, brief_date 已存在则幂等返回既有行。
  3. period_no = MAX(period_no) + 1, 单调递增; 一天一期 (唯一索引)。

本服务不依赖 ``agent_engine`` gate — 手动/定时触发均可直调 ai_hub。
"""
from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.exceptions import InvalidParamException
from backend.logging_config import logger
from backend.repository.db import get_connection
from backend.repository.workflow_brief_repo import (
    WorkflowBriefRepository,
    row_to_brief,
)
from backend.services.sla_tracker_service import SlaTrackerService
from backend.services.workflow_service import WorkflowService

_log = logger.bind(component="workflow_brief")

REPORTER_SKILL_PATH = (
    Path(__file__).resolve().parents[1] / "config" / "workflow_skills" / "reporter.md"
)
AI_Caller = Callable[[str], str]
FALLBACK_NOTICE = "**AI 摘要不可用，以下为确定性统计**"


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _parse_day(value: Any, field: str) -> date:
    """严格校验 YYYY-MM-DD; 非法 → 400, 不静默回退今天、不落脏行。"""
    if not isinstance(value, str):
        raise InvalidParamException(f"{field} 格式须为 YYYY-MM-DD")
    text = value.strip()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        raise InvalidParamException(f"{field} 格式须为 YYYY-MM-DD: {value}")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise InvalidParamException(f"{field} 格式须为 YYYY-MM-DD: {value}") from None


def _stats_for(brief_date: str) -> dict[str, Any]:
    """确定性统计: 漏斗 / 积压 / SLA / 当日动作。"""
    day = brief_date
    funnel = WorkflowService().funnel()
    backlog = WorkflowService().backlog()
    sla = SlaTrackerService().summary()
    today = get_connection().execute(
        "SELECT "
        "(SELECT COUNT(*) FROM intel_items WHERE status = 'confirmed' "
        " AND date(created_at) = ?) AS intel_confirmed, "
        "(SELECT COUNT(*) FROM advice_drafts WHERE date(created_at) = ?) AS advice_created, "
        "(SELECT COUNT(*) FROM v1_cases WHERE date(created_at) = ?) AS cases_created, "
        "(SELECT COUNT(*) FROM v1_runs WHERE status = 'succeeded' "
        " AND date(created_at) = ?) AS runs_succeeded, "
        "(SELECT COUNT(*) FROM v1_artifacts WHERE date(created_at) = ?) AS artifacts_created",
        (day, day, day, day, day),
    ).fetchone()
    # v0.8.9 观测窗加固 (F4): 七段主干 span 近 24h 增量 — 观测中断次日即知
    # (单机服务停机/未跑批时窗口空转, 此前无人知晓; 纯 SELECT, 零新表)。
    # 定宽 strftime 保证与 audit_log.occurred_at (_now_iso) 字典序可比。
    cutoff_24h = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime(
        "%Y-%m-%dT%H:%M:%S.%f+00:00"
    )
    trunk_span_24h = get_connection().execute(
        "SELECT COUNT(*) FROM audit_log "
        "WHERE actor = 'trunk' AND occurred_at >= ?",
        (cutoff_24h,),
    ).fetchone()[0]
    return {
        "brief_date": day,
        "funnel": funnel,
        "backlog": backlog,
        "sla": sla,
        "today": dict(today) if today else {},
        "trunk_span_24h": int(trunk_span_24h),
    }


def _sections(stats: dict[str, Any]) -> str:
    funnel = stats["funnel"]
    backlog = stats["backlog"]
    sla = stats["sla"]

    def _rate(value: Any) -> str:
        return "—" if value is None else f"{float(value) * 100:.1f}%"

    latency = funnel.get("triage_latency") or {}
    lines = [
        "## 链路漏斗",
        f"- 资讯→情报确认率: {_rate(funnel['stages'][0]['rate'])} "
        f"({funnel['stages'][0]['numerator']}/{funnel['stages'][0]['denominator']})",
        f"- 情报→知识或建议转化率: {_rate(funnel['stages'][1]['rate'])} "
        f"({funnel['stages'][1]['numerator']}/{funnel['stages'][1]['denominator']})",
        f"- 建议→Case 升格率: {_rate(funnel['stages'][2]['rate'])} "
        f"({funnel['stages'][2]['numerator']}/{funnel['stages'][2]['denominator']})",
        f"- signal→case 分诊时延: P50 {latency.get('p50_seconds')} / "
        f"P90 {latency.get('p90_seconds')} 秒 (样本 {latency.get('samples', 0)})",
        "",
        "## 在途积压",
    ]
    for item in backlog["items"]:
        age = item["oldest_age_hours"]
        lines.append(
            f"- {item['key']}: {item['count']} 项"
            + (f"，最老 {age} 小时 ({item['oldest_ref']})" if age is not None else "")
        )
    lines.extend(
        [
            "",
            "## SLA",
            "- 状态分布: "
            + (", ".join(f"{k} {v}" for k, v in sorted(sla.items())) or "无跟踪项"),
            "",
            "## 当日动作",
            f"- confirmed 情报 {stats['today'].get('intel_confirmed', 0)} / "
            f"新增建议 {stats['today'].get('advice_created', 0)} / "
            f"新建 Case {stats['today'].get('cases_created', 0)}",
            f"- 成功执行 {stats['today'].get('runs_succeeded', 0)} / "
            f"新增产物 {stats['today'].get('artifacts_created', 0)}",
            "",
            "## 观测心跳",
            f"- trunk span 近 24h 增量: {stats.get('trunk_span_24h', 0)}"
            + (" ⚠️ 主干链路无活动 (观测中断或空转)"
               if not stats.get("trunk_span_24h") else ""),
        ]
    )
    return "\n".join(lines)


def _default_ai_caller(prompt: str) -> str:
    from backend.services.ai_hub.service import ai_service

    return asyncio.run(
        ai_service.generate_text(
            messages=[{"role": "user", "content": prompt}],
            task="workflow_watchdog",
            max_tokens=600,
            temperature=0.2,
        )
    )


def _build_prompt(stats: dict[str, Any]) -> str:
    try:
        template = REPORTER_SKILL_PATH.read_text(encoding="utf-8")
    except OSError:
        template = "根据统计数据写一段中文工作流日报摘要。"
    return template.replace("{{STATS}}", json.dumps(stats, ensure_ascii=False))


def generate_daily(
    *,
    brief_date: str | None = None,
    repo: WorkflowBriefRepository | None = None,
    ai_caller: AI_Caller | None = None,
    source_tag: str | None = None,
) -> dict[str, Any]:
    """生成一期日报; 同日已存在则幂等返回既有行。

    ``source_tag`` 仅覆盖 AI 成功时的来源标记 (backfill 传 "backfill");
    AI 失败时仍如实标记 "deterministic" (Q4=A 决策口径)。
    """
    brief_repo = repo or WorkflowBriefRepository()
    if brief_date in (None, ""):
        day = _today().isoformat()
    else:
        day = _parse_day(brief_date, "brief_date").isoformat()
    existing = brief_repo.get_by_date(day)
    if existing is not None:
        return {**row_to_brief(existing), "created": False}

    stats = _stats_for(day)
    period = brief_repo.next_period()
    summary = None
    try:
        summary = (ai_caller or _default_ai_caller)(_build_prompt(stats)).strip()
    except Exception as e:
        _log.warning(f"brief ai summary failed: {e}")

    header = f"# 工作流日报 {day} (第 {period} 期)"
    if summary:
        body = f"{header}\n\n## 摘要\n{summary[:2000]}\n\n{_sections(stats)}"
        source = source_tag or "watchdog"
    else:
        body = f"{FALLBACK_NOTICE}\n\n{header}\n\n## 摘要\n本期 AI 摘要不可用。\n\n{_sections(stats)}"
        source = "deterministic"
    brief = {
        "id": f"wb-{day}",
        "brief_date": day,
        "period_no": period,
        "body_md": body,
        "stats": stats,
        "status": "published",
        "source": source,
    }
    brief_repo.insert(brief)
    return {**brief, "created": True}


def backfill(
    *,
    days: int = 5,
    end_date: str | None = None,
    repo: WorkflowBriefRepository | None = None,
    ai_caller: AI_Caller | None = None,
) -> list[dict[str, Any]]:
    """从 end_date 往前回填 days 期 (含当日); 已存在日期幂等复用。"""
    brief_repo = repo or WorkflowBriefRepository()
    if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 30:
        raise InvalidParamException("days must be an integer in [1, 30]")
    end = _today() if end_date in (None, "") else _parse_day(end_date, "end_date")
    # 先整体计算并校验日期窗口, 再开始落库: 合法但极小的 ISO 日期 (如 0001-01-01)
    # 往前回填会触发 date 下溢 (OverflowError) → 统一转 400, 且不产生部分写入。
    try:
        dates = [
            (end - timedelta(days=offset)).isoformat()
            for offset in range(days - 1, -1, -1)
        ]
    except OverflowError:
        raise InvalidParamException(
            f"end_date 回填 {days} 天超出可表示日期范围 (下界 0001-01-01): {end_date}"
        ) from None
    results = []
    for day in dates:
        results.append(
            generate_daily(
                brief_date=day, repo=brief_repo, ai_caller=ai_caller, source_tag="backfill"
            )
        )
    return results


def list_briefs(*, limit: int = 10, repo: WorkflowBriefRepository | None = None) -> list[dict[str, Any]]:
    brief_repo = repo or WorkflowBriefRepository()
    return [row_to_brief(r) for r in brief_repo.list_briefs(limit=limit)]


def get_brief(brief_id: str, *, repo: WorkflowBriefRepository | None = None) -> dict[str, Any] | None:
    brief_repo = repo or WorkflowBriefRepository()
    row = brief_repo.get(brief_id)
    return row_to_brief(row) if row else None


__all__ = [
    "FALLBACK_NOTICE",
    "backfill",
    "generate_daily",
    "get_brief",
    "list_briefs",
]
