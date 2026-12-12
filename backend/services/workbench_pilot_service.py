"""AI 原生工作台自动推进器 (v0.8.12)。

第一性原理定位: 工作台的核心价值是「资讯 → 结构化情报 → 知识沉淀 → 可落地
行动指南」的转化效率。v0.8.11 的链路上每一步都能跑, 但状态推进 (情报确认 /
建议确认 / 立项) 全部依赖人工点击, ``/work`` 页面只读。本服务把这条链做成
**无人工介入**的自动推进器: 每个阶段的判断与写操作均由 AI 决策 + 脚本执行。

链路 (单条热点):
1. ``extraction``: 热点 → 结构化情报 payload (LLM 提炼, 失败回退规则抽取)
2. 写 intel_items (created_by=agent) 并**自动 confirm** (无人工)
3. ``knowledge``: 已确认情报 → 知识 draft (knowledge_intake_service)
4. ``advice``: 情报 → 建议 draft (advice_service), 自动 confirm
5. ``action``: 建议 → Case 草稿 (advice_service.escalate)

四个阶段可通过 :class:`PilotConfig` 独立开关, 供消融实验逐一关闭验证贡献。
所有 LLM 调用走可注入的 ``ai_caller`` (默认 v0.8.12 的 pi 适配层)。
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from backend.domain.enums import IntelDomain, IntelItemCreatedBy, IntelItemStatus, IntelItemType
from backend.logging_config import logger

AI_Caller = Callable[[str], str]

STAGES: tuple[str, ...] = ("extraction", "knowledge", "advice", "action")


@dataclass
class PilotConfig:
    """阶段开关 (消融实验用): 关闭阶段 = 该环节不产出, 其余照常。"""

    enable_extraction: bool = True
    enable_knowledge: bool = True
    enable_advice: bool = True
    enable_action: bool = True


@dataclass
class StageResult:
    stage: str
    ok: bool
    skipped: bool = False
    detail: str = ""
    artifact_id: str | None = None
    latency_ms: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "ok": self.ok,
            "skipped": self.skipped,
            "detail": self.detail,
            "artifact_id": self.artifact_id,
            "latency_ms": self.latency_ms,
        }


@dataclass
class PilotResult:
    hotspot_id: str
    intel_domain: str
    stages: dict[str, StageResult] = field(default_factory=dict)
    payload: dict[str, Any] | None = None
    knowledge_text: str = ""
    advice_text: str = ""
    case_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "hotspot_id": self.hotspot_id,
            "intel_domain": self.intel_domain,
            "stages": {k: v.as_dict() for k, v in self.stages.items()},
            "payload": self.payload,
            "knowledge_text": self.knowledge_text,
            "advice_text": self.advice_text,
            "case_id": self.case_id,
        }


# --------------------------------------------------------------------------- #
# LLM 调用 + 抽取
# --------------------------------------------------------------------------- #
def _default_caller(prompt: str) -> str:
    from backend.services import llm_pi_service

    return llm_pi_service.call(prompt)


def _llm_extract(hotspot: dict[str, Any], domain: str, caller: AI_Caller) -> dict[str, Any]:
    """LLM 提炼结构化情报; 复用 intel_service 的分型 skill 模板与解析器。"""
    from backend.services import intel_service

    template = intel_service.load_skill_template(domain)
    summary = str(hotspot.get("summary") or "").strip()
    prompt = (
        f"{template}\n\n"
        "## 待提炼资讯\n"
        f"标题: {hotspot.get('title') or ''}\n"
        f"来源: {hotspot.get('source') or ''}\n"
        f"链接: {hotspot.get('url') or ''}\n"
        f"摘要: {summary[:2000]}\n"
    )
    raw = caller(prompt)
    payload = intel_service._extract_json_object(raw)
    if not payload:
        raise ValueError("LLM 未返回可解析 JSON")
    return payload


def _rule_extract(hotspot: dict[str, Any]) -> dict[str, Any]:
    """无 LLM 的确定性基线抽取 (消融对照组): 仅 copy 摘要, 不产生实体。"""
    summary = str(hotspot.get("summary") or "").strip()
    title = str(hotspot.get("title") or "").strip()
    return {
        "summary": (title + " " + summary).strip()[:400] or title,
        "confidence": 0.3,
    }


_RELEVANCE_TMPL = """你是安全运营决策助手。判断下列组织是否应针对该情报生成处置建议。
情报:
{intel}
候选组织画像:
{profiles}
判断标准: 技术栈/合规义务/行业与情报内容确有实质关联才相关; 仅新闻热度不算。
只输出 JSON: {{"profile_ids":["相关画像id"]}}; 全不相关则输出空数组。"""


def ai_relevant_profile_ids(intel: dict[str, Any], caller: AI_Caller) -> set[str]:
    """一次 LLM 调用选出与该情报相关的画像 id (替代过窄的字面匹配)。"""
    import json as _json

    from backend.repository.org_profile_repo import OrgProfileRepository
    from backend.services import intel_service

    rows = OrgProfileRepository().list_profiles(status="active")
    if not rows:
        return set()
    lines = []
    for row in rows:
        lines.append(
            f"- id={row['id']} 名称={row['name']} 行业={row['industry'] or ''} "
            f"技术栈={row['tech_stack_json']} 合规={row['compliance_obligations_json']}"
        )
    prompt = _RELEVANCE_TMPL.format(
        intel=_json.dumps({"payload": intel.get("payload") or {},
                           "item_type": intel.get("item_type")}, ensure_ascii=False)[:1500],
        profiles="\n".join(lines),
    )
    raw = caller(prompt)
    parsed = intel_service._extract_json_object(raw)
    ids = parsed.get("profile_ids") if isinstance(parsed, dict) else None
    valid = {str(row["id"]) for row in rows}
    return {str(i) for i in (ids or []) if str(i) in valid}


def _clamp_conf(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.5


# --------------------------------------------------------------------------- #
# 单阶段执行
# --------------------------------------------------------------------------- #
def _stage_extraction(
    hotspot: dict[str, Any], domain: str, config: PilotConfig, caller: AI_Caller
) -> tuple[StageResult, dict[str, Any] | None]:
    t0 = time.monotonic()
    try:
        payload = _llm_extract(hotspot, domain, caller) if config.enable_extraction else _rule_extract(hotspot)
    except Exception as e:
        logger.warning("pilot extraction 回退规则: {}", e)
        payload = _rule_extract(hotspot)
        return StageResult("extraction", True, detail=f"fallback_rule:{type(e).__name__}",
                           latency_ms=int((time.monotonic() - t0) * 1000)), payload
    detail = "llm" if config.enable_extraction else "rule"
    return StageResult("extraction", True, detail=detail,
                       latency_ms=int((time.monotonic() - t0) * 1000)), payload


def _persist_intel(hotspot: dict[str, Any], domain: str, payload: dict[str, Any]) -> str:
    """写入情报 (created_by=agent) 并自动 confirm, 返回 intel_id。"""
    import uuid

    from backend.repository.intel_repo import IntelRepository
    from backend.services import intel_service

    repo = IntelRepository()
    anchor = str(hotspot["id"])
    if repo.exists_for_anchor(anchor):
        raise ValueError(f"锚点 {anchor} 已有情报")

    dom = IntelDomain.from_str(domain)
    cleaned, reasons = intel_service.validate_entities(dom.value, payload)
    item_id = uuid.uuid4().hex
    repo.insert({
        "id": item_id,
        "intel_domain": dom.value,
        "item_type": IntelItemType.from_str(dom.value).value,
        "anchor_hotspot_id": anchor,
        "hotspot_ids": [anchor],
        "payload": cleaned,
        "confidence": _clamp_conf(cleaned.get("confidence", payload.get("confidence"))),
        "match_score": 0.0,
        "match_reasons": ["AI 自动抽取"] + reasons[:3],
        "status": IntelItemStatus.DRAFT.value,
        "created_by": IntelItemCreatedBy.AGENT.value,
    })
    # v0.11.0 FR-4: 自动推进器的确认非人工 —— 留痕 auto (循环日口径/可回退)
    intel_service.confirm(item_id, repo=repo, source="auto")
    return item_id


def _text_of(row: Any) -> str:
    """从返回行里尽量拼出可读文本, 供评测/展示。

    advice 草稿的正文在 ``body`` dict (``items`` 列表 + ``rationale``), 其余行是
    扁平字符串字段; 两路都拼, 保证 advice_text 非空可评。
    """
    if not isinstance(row, dict):
        return str(row or "")
    parts: list[str] = []
    for key in ("title", "summary", "content", "steps_json", "detail"):
        val = row.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val.strip())
    body = row.get("body")
    if isinstance(body, dict):
        items = body.get("items")
        if isinstance(items, list):
            parts.extend(str(i).strip() for i in items if str(i).strip())
        rationale = body.get("rationale")
        if isinstance(rationale, str) and rationale.strip():
            parts.append(rationale.strip())
    return "\n".join(parts)[:2000]


def _run_chain(
    hotspot: dict[str, Any],
    *,
    domain: str,
    config: PilotConfig,
    caller: AI_Caller,
) -> PilotResult:
    res = PilotResult(hotspot_id=str(hotspot["id"]), intel_domain=domain)

    # -- 1. 抽取 + 情报落库/自动确认 --------------------------------------
    t0 = time.monotonic()
    stage, payload = _stage_extraction(hotspot, domain, config, caller)
    res.payload = payload
    intel_id: str | None = None
    if payload:
        try:
            intel_id = _persist_intel(hotspot, domain, payload)
            stage.artifact_id = intel_id
            stage.ok = True
        except Exception as e:
            stage.ok = False
            stage.detail = f"{stage.detail}|persist_fail:{e}"
    else:
        stage.ok = False
    stage.latency_ms = int((time.monotonic() - t0) * 1000)
    res.stages["extraction"] = stage
    if not intel_id:
        for s in ("knowledge", "advice", "action"):
            res.stages[s] = StageResult(s, ok=False, skipped=True, detail="no_intel")
        return res

    # -- 2. 知识沉淀 ------------------------------------------------------
    t0 = time.monotonic()
    if not config.enable_knowledge:
        res.stages["knowledge"] = StageResult("knowledge", ok=True, skipped=True, detail="disabled")
    else:
        try:
            from backend.services import knowledge_intake_service

            out = knowledge_intake_service.generate_from_intel(intel_id, ai_caller=caller)
            if out is None:
                res.stages["knowledge"] = StageResult(
                    "knowledge", ok=False, detail="ai_fail",
                    latency_ms=int((time.monotonic() - t0) * 1000))
            else:
                krow = out.get("knowledge") or {}
                res.knowledge_text = _text_of(krow)
                res.stages["knowledge"] = StageResult(
                    "knowledge", ok=True, detail="idempotent" if out.get("idempotent") else "created",
                    artifact_id=str(krow.get("id") or "") or None,
                    latency_ms=int((time.monotonic() - t0) * 1000))
        except Exception as e:
            res.stages["knowledge"] = StageResult(
                "knowledge", ok=False, detail=f"error:{e}",
                latency_ms=int((time.monotonic() - t0) * 1000))

    # -- 3. 建议生成 + 自动确认 -------------------------------------------
    t0 = time.monotonic()
    advice_ids: list[str] = []
    # 复核 R2-N1 (2026-12-12): 只有 confirm 成功的草稿才可升格 — trial 草稿
    # (low_relevance=1) 留在队列待人工研判, escalate 目标必须从 confirmed_ids 取。
    confirmed_ids: list[str] = []
    if not config.enable_advice:
        res.stages["advice"] = StageResult("advice", ok=True, skipped=True, detail="disabled")
    else:
        try:
            from backend.repository.org_profile_repo import OrgProfileRepository
            from backend.services import advice_service

            # 三成因显式区分 (F5-B1 问题1): 无画像 / AI 判无关 / 判定异常 ——
            # 判定异常必须经 relevance_caller 抛出, 才不会把 literal_fallback 误标成 ai。
            active_rows = OrgProfileRepository().list_profiles(status="active")
            selected: set[str] = set()
            relevance_exc: Exception | None = None
            if not active_rows:
                def relevance_caller(_p, _i):  # 命中 advice_service no_profile 写点
                    return True
            else:
                # AI 语义相关性选画像 (替代过窄的字面匹配; 一次调用覆盖全部画像)
                try:
                    selected = ai_relevant_profile_ids(
                        {"payload": payload, "item_type": domain}, caller)
                except Exception as e:  # fail-closed 且留痕 literal_fallback
                    relevance_exc = e
                if relevance_exc is None:
                    _sel = frozenset(selected)

                    def relevance_caller(p, _i, _s=_sel):
                        return p.id in _s
                else:
                    def relevance_caller(_p, _i, _e=relevance_exc):
                        raise _e
            drafts = advice_service.generate_for_intel(
                intel_id,
                ai_caller=caller,
                relevance_caller=relevance_caller,
            )
            if drafts is None:
                res.stages["advice"] = StageResult(
                    "advice", ok=False, detail="ai_fail",
                    latency_ms=int((time.monotonic() - t0) * 1000))
            else:
                for d in drafts:
                    did = str(d.get("id"))
                    advice_ids.append(did)
                    # 复核 R1-P2 (2026-12-12): trial 草稿 (low_relevance=1) 不代确认 —
                    # 「低相关」的定位是供人工研判 (FR-3/K3 可见), pilot 自动 confirm
                    # 会让它绕过队列, 徽标形同虚设。
                    if d.get("low_relevance"):
                        continue
                    advice_service.confirm(did)
                    confirmed_ids.append(did)
                if drafts:
                    res.advice_text = _text_of(drafts[0])
                res.stages["advice"] = StageResult(
                    "advice", ok=bool(drafts),
                    detail=(f"drafts={len(drafts)} profiles={len(selected)}"
                            + (" no_active_profile" if not active_rows else "")
                            + (" judge_error" if relevance_exc else "")),
                    artifact_id=(confirmed_ids or advice_ids)[0] if advice_ids else None,
                    latency_ms=int((time.monotonic() - t0) * 1000))
        except Exception as e:
            res.stages["advice"] = StageResult(
                "advice", ok=False, detail=f"error:{e}",
                latency_ms=int((time.monotonic() - t0) * 1000))

    # -- 4. 行动指南 (升格 Case) ------------------------------------------
    t0 = time.monotonic()
    if not config.enable_action:
        res.stages["action"] = StageResult("action", ok=True, skipped=True, detail="disabled")
    elif not advice_ids:
        res.stages["action"] = StageResult("action", ok=False, skipped=True, detail="no_advice")
    elif not confirmed_ids:
        # 复核 R2-N1: 全部草稿均为 trial (待人工研判) — 显式 skipped 留痕,
        # 不拿未确认草稿去 escalate 制造假错误。
        res.stages["action"] = StageResult(
            "action", ok=False, skipped=True, detail="all_trial_pending_manual")
    else:
        try:
            from backend.services import advice_service

            case = advice_service.escalate(confirmed_ids[0])
            # 复核 R2-N1 伴生修正: escalate 返回的是草稿 dict (回填后),
            # Case 主键取 case_id 字段 —— 旧代码取 "id" 会把草稿 id 当 Case id。
            res.case_id = str((case or {}).get("case_id") or "") or None
            res.stages["action"] = StageResult(
                "action", ok=bool(res.case_id), detail="escalated",
                artifact_id=res.case_id,
                latency_ms=int((time.monotonic() - t0) * 1000))
        except Exception as e:
            res.stages["action"] = StageResult(
                "action", ok=False, detail=f"error:{e}",
                latency_ms=int((time.monotonic() - t0) * 1000))

    return res


# --------------------------------------------------------------------------- #
# 对外入口
# --------------------------------------------------------------------------- #
def run_hotspot(
    hotspot: dict[str, Any],
    *,
    domain: str,
    config: PilotConfig | None = None,
    caller: AI_Caller | None = None,
) -> PilotResult:
    """单条热点跑完整自动推进链; 每阶段 fail-open, 失败不中断后续可控阶段。"""
    return _run_chain(
        hotspot, domain=domain, config=config or PilotConfig(),
        caller=caller or _default_caller,
    )


def run_batch(
    hotspots: list[dict[str, Any]],
    *,
    domain_of: Callable[[dict[str, Any]], str],
    config: PilotConfig | None = None,
    caller: AI_Caller | None = None,
) -> list[dict[str, Any]]:
    """批量推进; 返回每条结果 dict (供实验汇总)。"""
    cfg = config or PilotConfig()
    cb = caller or _default_caller
    out: list[dict[str, Any]] = []
    for h in hotspots:
        try:
            out.append(run_hotspot(h, domain=domain_of(h), config=cfg, caller=cb).as_dict())
        except Exception as e:  # 单条炸不拖垮整批
            logger.warning("pilot run_hotspot 异常 {}: {}", h.get("id"), e)
            out.append({"hotspot_id": str(h.get("id")), "intel_domain": domain_of(h),
                        "stages": {}, "payload": None, "knowledge_text": "",
                        "advice_text": "", "case_id": None, "error": str(e)})
    return out