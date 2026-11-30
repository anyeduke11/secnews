"""v0.8.10 P5 workflow 投影 — 资讯→情报→知识/建议→Case→Run→产物 链路只读聚合。

口径 (实施计划 P5 C2):
  - ``projection(ref)`` 按 id 逐表探测归属阶段, 再上下游行;
    未知 id 抛 ``WorkflowRefNotFound`` (API 层转 404)。
  - ``funnel()`` 三段转化率 + signal→case 分诊时延 (沿用 kpi_service
    P3-C 口径, 不另立分母)。
  - ``backlog()`` 在途数 + 最老年龄 (小时), 按阶段分组。

本服务跨表只读: 既有仓储无对应查询的链路点用 service 层 SQL
(与 kpi_service 同范式, api 层不直连)。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from backend.repository.action_repo import ActionRepository
from backend.repository.advice_repo import AdviceRepository
from backend.repository.artifact_repo import ArtifactRepository
from backend.repository.case_repo import CaseRepository
from backend.repository.db import get_connection
from backend.repository.intel_repo import IntelRepository
from backend.repository.run_repo import RunRepository
from backend.repository.v1_knowledge_repo import V1KnowledgeRepository
from backend.services.kpi_service import KpiService

PIPELINE_STAGES: tuple[str, ...] = (
    "hotspot",
    "intel",
    "knowledge",
    "advice",
    "case",
    "run",
    "artifact",
    "knowledge_return",
)

_STAGE_LABELS = {
    "hotspot": "资讯",
    "intel": "情报",
    "knowledge": "知识",
    "advice": "建议",
    "case": "Case",
    "run": "执行",
    "artifact": "产物",
    "knowledge_return": "回流知识",
}


class WorkflowRefNotFound(Exception):
    """ref 在 hotspots / intel_items / v1_knowledge / advice_drafts / v1_cases / v1_runs / v1_artifacts 均未命中。"""

    def __init__(self, ref: str) -> None:
        super().__init__(f"workflow ref not found: {ref}")
        self.ref = ref


# ----------------------------------------------------------------------
# 工具
# ----------------------------------------------------------------------
def _dumps_free_parse(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        data = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _parse_ts(raw: Any) -> datetime | None:
    if not raw:
        return None
    text = str(raw).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _age_hours(raw: Any, now: datetime) -> float | None:
    dt = _parse_ts(raw)
    if dt is None:
        return None
    return round(max(0.0, (now - dt).total_seconds() / 3600.0), 1)


def _row_dict(obj: Any) -> Any:
    """sqlite3.Row → dict; dict/None/其它原样返回 (Pydantic 模型保留属性访问)。"""
    if obj is None or isinstance(obj, dict):
        return obj
    try:
        return dict(obj)
    except (TypeError, ValueError):
        return obj


def _node(
    stage: str,
    obj: Any,
    *,
    title: str,
    status: str,
    created_at: str | None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "stage": stage,
        "label": _STAGE_LABELS[stage],
        "id": obj,
        "title": title,
        "status": status,
        "created_at": created_at,
        "present": obj is not None,
        "extra": extra or {},
    }


class WorkflowService:
    """workflow 链路投影 / 漏斗 / 积压 (只读)。"""

    def __init__(
        self,
        *,
        intel_repo: IntelRepository | None = None,
        advice_repo: AdviceRepository | None = None,
        case_repo: CaseRepository | None = None,
        action_repo: ActionRepository | None = None,
        run_repo: RunRepository | None = None,
        artifact_repo: ArtifactRepository | None = None,
        knowledge_repo: V1KnowledgeRepository | None = None,
        kpi: KpiService | None = None,
    ) -> None:
        self._intel = intel_repo or IntelRepository()
        self._advice = advice_repo or AdviceRepository()
        self._case = case_repo or CaseRepository()
        self._action = action_repo or ActionRepository()
        self._run = run_repo or RunRepository()
        self._artifact = artifact_repo or ArtifactRepository()
        self._knowledge = knowledge_repo or V1KnowledgeRepository()
        self._kpi = kpi or KpiService()

    # ------------------------------------------------------------------
    # 投影
    # ------------------------------------------------------------------
    def _probe(self, ref: str, ref_type: str | None) -> tuple[str, Any]:
        """逐表探测归属阶段; 返回 (stage, object)。"""
        order = (
            ("hotspot", lambda: self._load_hotspot(ref)),
            ("intel", lambda: self._intel.get(ref)),
            ("knowledge", lambda: self._knowledge.get(ref)),
            ("advice", lambda: self._advice.get(ref)),
            ("case", lambda: self._case.get(ref)),
            ("run", lambda: self._run.get(ref)),
            ("artifact", lambda: self._artifact.get(ref)),
        )
        wanted = [p for p in order if ref_type in (None, p[0])]
        if not wanted:
            raise WorkflowRefNotFound(ref)
        for stage, loader in wanted:
            obj = loader()
            if obj is not None:
                return stage, obj
        raise WorkflowRefNotFound(ref)

    def _load_hotspot(self, hotspot_id: str) -> dict[str, Any] | None:
        row = get_connection().execute(
            "SELECT id, title, intel_domain, ingested_at FROM hotspots WHERE id = ?",
            (hotspot_id,),
        ).fetchone()
        return dict(row) if row else None

    def _intel_by_hotspot(self, hotspot_id: str) -> Any:
        return get_connection().execute(
            "SELECT * FROM intel_items WHERE anchor_hotspot_id = ? "
            "ORDER BY created_at DESC LIMIT 1",
            (hotspot_id,),
        ).fetchone()

    def _advice_by_case(self, case_id: str) -> Any:
        return get_connection().execute(
            "SELECT * FROM advice_drafts WHERE case_id = ? "
            "AND status != 'dismissed' ORDER BY created_at DESC LIMIT 1",
            (case_id,),
        ).fetchone()

    def _latest_advice(self, intel_id: str) -> Any:
        rows = self._advice.list_drafts(intel_ref=intel_id, limit=5)
        live = [r for r in rows if r["status"] != "dismissed"]
        return (live or rows or [None])[0]

    def _latest_run(self, case_id: str) -> dict[str, Any] | None:
        actions, _ = self._action.list_by_case(case_id, limit=20)
        for action in actions:
            runs, _ = self._run.list_by_action(action["id"], limit=5)
            if runs:
                return runs[0]
        return None

    def _latest_artifact(self, run_id: str) -> dict[str, Any] | None:
        artifacts, _ = self._artifact.list_by_run(run_id, limit=5)
        return artifacts[0] if artifacts else None

    def projection(self, ref: str, ref_type: str | None = None) -> dict[str, Any]:
        stage, seed = self._probe(ref, ref_type)
        ctx: dict[str, Any] = dict.fromkeys(PIPELINE_STAGES)
        returns: list[Any] = []

        # 1) 落种子
        if stage == "hotspot":
            ctx["hotspot"] = seed
        elif stage == "intel":
            ctx["intel"] = seed
        elif stage == "knowledge":
            ctx["knowledge"] = seed
        elif stage == "advice":
            ctx["advice"] = seed
        elif stage == "case":
            ctx["case"] = seed
        elif stage == "run":
            ctx["run"] = seed
        else:
            ctx["artifact"] = seed

        # 2) 向上回填
        if ctx["artifact"] is not None:
            ctx["run"] = self._run.get(ctx["artifact"]["run_id"])
        if ctx["run"] is not None:
            action = self._action.get(ctx["run"]["action_id"])
            if action and not ctx["case"]:
                ctx["case"] = self._case.get(action["case_id"])
        if ctx["case"] is not None:
            if not ctx["advice"]:
                ctx["advice"] = self._advice_by_case(ctx["case"].id)
        if ctx["advice"] is not None:
            if not ctx["intel"]:
                ctx["intel"] = self._intel.get(ctx["advice"]["intel_ref"])
        if ctx["knowledge"] is not None and not ctx["intel"]:
            source = ctx["knowledge"].get("source_intel_id")
            if source:
                ctx["intel"] = self._intel.get(source)
        if ctx["intel"] is not None and not ctx["hotspot"]:
            ctx["hotspot"] = self._load_hotspot(ctx["intel"]["anchor_hotspot_id"])
        if ctx["hotspot"] is not None and not ctx["intel"]:
            ctx["intel"] = self._intel_by_hotspot(ctx["hotspot"]["id"])

        # 3) 向下补齐
        if ctx["intel"] is not None:
            if not ctx["knowledge"]:
                ctx["knowledge"] = self._knowledge.get_by_source_intel(ctx["intel"]["id"])
            if not ctx["advice"]:
                ctx["advice"] = self._latest_advice(ctx["intel"]["id"])
        if ctx["advice"] is not None and not ctx["case"]:
            case_id = ctx["advice"]["case_id"]
            if case_id:
                ctx["case"] = self._case.get(case_id)
        if ctx["case"] is not None:
            returns, _ = self._knowledge.list_by_case(ctx["case"].id, limit=5)
            if not ctx["run"]:
                ctx["run"] = self._latest_run(ctx["case"].id)
        if ctx["run"] is not None and not ctx["artifact"]:
            ctx["artifact"] = self._latest_artifact(ctx["run"]["id"])

        chain = self._chain(ctx, returns)
        return {
            "ref": ref,
            "stage": stage,
            "focus_id": ref,
            "chain": chain,
            "next_hint": self._next_hint(ctx),
        }

    def _chain(self, ctx: dict[str, Any], returns: list[Any]) -> list[dict[str, Any]]:
        hotspot, intel = _row_dict(ctx["hotspot"]), _row_dict(ctx["intel"])
        knowledge, advice = _row_dict(ctx["knowledge"]), _row_dict(ctx["advice"])
        case, run, artifact = ctx["case"], _row_dict(ctx["run"]), _row_dict(ctx["artifact"])
        intel_payload = _dumps_free_parse(intel["payload"]) if intel else {}
        advice_body = _dumps_free_parse(advice["body_json"]) if advice else {}
        return [
            _node(
                "hotspot",
                hotspot["id"] if hotspot else None,
                title=(hotspot or {}).get("title", ""),
                status=(hotspot or {}).get("intel_domain", ""),
                created_at=(hotspot or {}).get("ingested_at"),
                extra={"intel_domain": (hotspot or {}).get("intel_domain")},
            ),
            _node(
                "intel",
                intel["id"] if intel else None,
                title=intel_payload.get("title") or (intel["item_type"] if intel else ""),
                status=(intel or {}).get("status", ""),
                created_at=(intel or {}).get("created_at"),
                extra={
                    "intel_domain": (intel or {}).get("intel_domain"),
                    "severity": intel_payload.get("severity"),
                },
            ),
            _node(
                "knowledge",
                knowledge["id"] if knowledge else None,
                title=(knowledge or {}).get("title", ""),
                status=(knowledge or {}).get("status", ""),
                created_at=(knowledge or {}).get("created_at"),
            ),
            _node(
                "advice",
                advice["id"] if advice else None,
                title=(advice_body.get("title") or (advice["advice_type"] if advice else "")),
                status=(advice or {}).get("status", ""),
                created_at=(advice or {}).get("created_at"),
                extra={"advice_type": (advice or {}).get("advice_type")},
            ),
            _node(
                "case",
                case.id if case else None,
                title=(case.title if case else ""),
                status=(case.status if case else ""),
                created_at=(case.created_at if case else None),
            ),
            _node(
                "run",
                run["id"] if run else None,
                title=(run or {}).get("skill_id", "") or (run or {}).get("protocol", ""),
                status=(run or {}).get("status", ""),
                created_at=(run or {}).get("created_at"),
                extra={"outcome": (run or {}).get("outcome")},
            ),
            _node(
                "artifact",
                artifact["id"] if artifact else None,
                title=(artifact or {}).get("title", ""),
                status=(artifact or {}).get("status", ""),
                created_at=(artifact or {}).get("created_at"),
                extra={"kind": (artifact or {}).get("kind")},
            ),
            _node(
                "knowledge_return",
                returns[0]["id"] if returns else None,
                title=(returns[0].get("title", "") if returns else ""),
                status=(returns[0].get("status", "") if returns else ""),
                created_at=(returns[0].get("created_at") if returns else None),
                extra={"count": len(returns)},
            ),
        ]

    @staticmethod
    def _next_hint(ctx: dict[str, Any]) -> str:
        if not ctx["intel"]:
            return "等待归域与情报确认 (资讯尚未进入情报层)"
        if not ctx["knowledge"] and not ctx["advice"]:
            return "情报已确认: 可沉淀知识或生成场景化建议"
        if not ctx["case"]:
            return "建议待升格: 在 /action 建议队列确认后可发起 Case"
        if not ctx["run"]:
            return "Case 在途: 可在 /action 发起执行"
        if not ctx["artifact"]:
            return "执行中或执行无产物: 检查 run 状态"
        return "链路已产出产物: 可验收并沉淀回流知识"

    # ------------------------------------------------------------------
    # 漏斗
    # ------------------------------------------------------------------
    def funnel(self, *, window_days: int = 30) -> dict[str, Any]:
        conn = get_connection()
        anchor_total = conn.execute(
            "SELECT COUNT(*) FROM hotspots WHERE intel_domain != 'other'"
        ).fetchone()[0]
        intel_total, intel_confirmed = conn.execute(
            "SELECT COUNT(*), SUM(status = 'confirmed') FROM intel_items"
        ).fetchone()
        intel_confirmed = int(intel_confirmed or 0)

        linked = conn.execute(
            "SELECT "
            "COUNT(DISTINCT CASE WHEN k.source_intel_id IS NOT NULL THEN k.source_intel_id END), "
            "COUNT(DISTINCT CASE WHEN a.intel_ref IS NOT NULL THEN a.intel_ref END) "
            "FROM intel_items i "
            "LEFT JOIN v1_knowledge k ON k.source_intel_id = i.id "
            "LEFT JOIN advice_drafts a ON a.intel_ref = i.id AND a.status != 'dismissed' "
            "WHERE i.status = 'confirmed'"
        ).fetchone()
        with_knowledge, with_advice = int(linked[0] or 0), int(linked[1] or 0)
        converted = conn.execute(
            "SELECT COUNT(*) FROM intel_items i WHERE i.status = 'confirmed' AND ("
            "EXISTS (SELECT 1 FROM v1_knowledge k WHERE k.source_intel_id = i.id) OR "
            "EXISTS (SELECT 1 FROM advice_drafts a WHERE a.intel_ref = i.id "
            "AND a.status != 'dismissed'))"
        ).fetchone()[0]

        advice_total, advice_escalated = conn.execute(
            "SELECT COUNT(*), SUM(case_id IS NOT NULL) FROM advice_drafts "
            "WHERE status != 'dismissed'"
        ).fetchone()
        advice_total = int(advice_total or 0)
        advice_escalated = int(advice_escalated or 0)

        def _rate(num: int, den: int) -> float | None:
            return round(num / den, 4) if den else None

        return {
            "window_days": int(window_days),
            "stages": [
                {
                    "from": "hotspot",
                    "to": "intel",
                    "label": "资讯→情报确认率",
                    "numerator": intel_confirmed,
                    "denominator": int(anchor_total or 0),
                    "rate": _rate(intel_confirmed, int(anchor_total or 0)),
                    "note": "分母 = 四域资讯条数 (intel_domain != other), 分子 = confirmed 情报",
                },
                {
                    "from": "intel",
                    "to": "knowledge/advice",
                    "label": "情报→知识或建议转化率",
                    "numerator": int(converted),
                    "denominator": intel_confirmed,
                    "rate": _rate(int(converted), intel_confirmed),
                    "note": f"知识 {with_knowledge} 条 / 建议 {with_advice} 条 (去重情报数)",
                },
                {
                    "from": "advice",
                    "to": "case",
                    "label": "建议→Case 升格率",
                    "numerator": advice_escalated,
                    "denominator": advice_total,
                    "rate": _rate(advice_escalated, advice_total),
                    "note": "分母 = 非 dismissed 建议数",
                },
            ],
            "intel_total": int(intel_total or 0),
            "triage_latency": self._kpi.triage_latency(days=window_days),
        }

    # ------------------------------------------------------------------
    # 积压
    # ------------------------------------------------------------------
    def backlog(self, *, now: datetime | None = None) -> dict[str, Any]:
        now = now or datetime.now(timezone.utc)
        conn = get_connection()
        groups = {
            "pending_intel": conn.execute(
                "SELECT id, created_at FROM intel_items i WHERE i.status = 'confirmed' "
                "AND NOT EXISTS (SELECT 1 FROM v1_knowledge k WHERE k.source_intel_id = i.id) "
                "AND NOT EXISTS (SELECT 1 FROM advice_drafts a WHERE a.intel_ref = i.id "
                "AND a.status != 'dismissed') ORDER BY created_at ASC"
            ).fetchall(),
            "pending_advice": conn.execute(
                "SELECT id, created_at FROM advice_drafts WHERE status != 'dismissed' "
                "AND case_id IS NULL ORDER BY created_at ASC"
            ).fetchall(),
            "open_cases": conn.execute(
                "SELECT id, created_at FROM v1_cases "
                "WHERE status IN ('open', 'in_progress', 'blocked') ORDER BY created_at ASC"
            ).fetchall(),
            "running_runs": conn.execute(
                "SELECT id, created_at FROM v1_runs "
                "WHERE status IN ('queued', 'claimed', 'running') ORDER BY created_at ASC"
            ).fetchall(),
        }
        items = []
        for key, rows in groups.items():
            oldest_age = _age_hours(rows[0]["created_at"], now) if rows else None
            items.append(
                {
                    "key": key,
                    "count": len(rows),
                    "oldest_ref": rows[0]["id"] if rows else None,
                    "oldest_age_hours": oldest_age,
                }
            )
        return {
            "generated_at": now.isoformat(),
            "total_in_flight": sum(i["count"] for i in items),
            "items": items,
        }


_service: WorkflowService | None = None


def get_workflow_service() -> WorkflowService:
    global _service
    if _service is None:
        _service = WorkflowService()
    return _service