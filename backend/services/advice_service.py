"""v0.8.10 P4 场景化建议服务 — 确定性匹配 + 三类建议生成 + 确认/升格。

流程 (实施计划 P4 C2):
  1. ``generate_for_intel``: 仅 confirmed 情报 × active 画像;
  2. ``match_score`` 确定性计分 (tech_stack / industry /
     compliance_obligations 命中情报 payload 文本), ≥ MATCH_THRESHOLD 才生成;
  3. ai_hub ``task="scenario_advice"`` + ``backend/config/advice_skills/advisor.md``
     生成 protection / detection / emergency 三类, 每类独立落一行;
  4. 幂等锚点 (intel_ref, profile_ref, advice_type) — dismissed 后可重生成;
  5. AI 失败 fail-open 返回 None (不阻断确认链路), 由 API 层呈现;
  6. ``escalate`` 仅 confirmed → CaseService.create_case(source="advice") → 回填 case_id;
  7. v0.8.12 FR-P0-03: 「判定无相关画像 → 不生成建议」落 ``advice_suppressions``
     阻断记录 (judged_by ∈ ai / literal_fallback), 记录失败 fail-soft 不阻断主链;
  8. v0.8.12 B2 FR-P0-08: ``dismiss_for_intel`` — 情报驳回联动, 引用它的非 dismissed
     建议全部转 dismissed (留痕 ``intel_rejected``, 闭合 E-10);
  9. v0.8.12 B2 FR-P1-01: ``adopt`` — 「采纳并立项」= 先 confirm 后 escalate,
     escalate 失败保留 confirmed + 可重试标记 (AC-09); ``revert_suppression`` — 阻断记录「我不同意」回转 (置位不删行)。
  10. v0.9.0 V1-3: 生成前**回读** ``advice_suppressions`` — 存在未回转的
     ``no_relevant_profile`` 记录即跳过生成 (``active_suppression`` 为唯一判定口,
     回转后自动恢复); ``no_profile`` 属环境态, 不永久封禁。
"""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
import string
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.domain.v1_0_models import AdviceStatus, AdviceType, OrgProfile
from backend.exceptions import ConflictException, InvalidParamException, NotFoundException
from backend.logging_config import logger
from backend.repository.advice_repo import AdviceRepository
from backend.repository.advice_suppress_repo import AdviceSuppressRepository
from backend.repository.advice_suppress_repo import (
    row_to_dict as suppress_row_to_dict,
)
from backend.repository.intel_repo import IntelRepository
from backend.repository.org_profile_repo import OrgProfileRepository
from backend.repository.v1_knowledge_repo import V1KnowledgeRepository
from backend.services.advice_validation import normalize_generate_refs, validate_list_filters
from backend.services.ai_failure_archive import archive_failure
from backend.services.org_profile_service import row_to_model as profile_row_to_model

# 确定性匹配阈值 (owner 裁决 Q4=A; 命中词数 / 画像词数 ≥ 0.5 视为相关)
MATCH_THRESHOLD = 0.5
# v0.11.0 FR-3 门禁三态化 (D14=d): [TRIAL_THRESHOLD, MATCH_THRESHOLD) 区间
# 不再静默丢弃, 改为照常生成并标 low_relevance=1 (带低相关标注); 低于
# TRIAL_THRESHOLD 才落阻断记录。阈值本身不降——trial 不是「确信生成」。
TRIAL_THRESHOLD = 0.3
ADVICE_TYPES: tuple[str, ...] = (
    AdviceType.protection.value,
    AdviceType.detection.value,
    AdviceType.emergency.value,
)
# 强制风险标注 (PRD §4.5): detection 需验证 / emergency 限授权环境; protection 无。
_RISK_NOTICE: dict[str, str] = {
    AdviceType.detection.value: "AI 草稿，需验证",
    AdviceType.emergency.value: "仅限授权环境",
}
ADVISOR_SKILL_PATH = (
    Path(__file__).resolve().parents[1] / "config" / "advice_skills" / "advisor.md"
)
_SPLIT_RE = re.compile(r"[\s,;/|、，；／]+")

AI_Caller = Callable[[str], str]
# v0.8.12: 确定性匹配不足时由 AI 判定「该画像是否应关注此情报」的注入点
RelevanceCaller = Callable[[OrgProfile, dict[str, Any]], bool]


# ---------------------------------------------------------------------------
# 确定性匹配 (Q4=A)
# ---------------------------------------------------------------------------
def _collect_text(value: Any, out: list[str]) -> None:
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            _collect_text(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect_text(item, out)


def match_score(
    profile: OrgProfile, intel_payload: dict[str, Any], item_type: str | None = None
) -> float:
    """命中画像词数 / 画像词数; 无画像词返回 0.0。

    ASCII 词按词边界匹配 (避免 "ai" 命中 "said" 之类子串误判); 中文词组按
    子串匹配。多词条目 (如 "Windows 10") 命中任一长 token 即视为命中。
    """
    terms: list[str] = []
    terms.extend(profile.tech_stack)
    terms.extend(profile.compliance_obligations)
    if profile.industry:
        terms.append(profile.industry)
    unique = list(dict.fromkeys(t.strip() for t in terms if t and t.strip()))
    if not unique:
        return 0.0
    texts: list[str] = []
    _collect_text(intel_payload, texts)
    if item_type:
        texts.append(item_type)
    haystack = " ".join(texts).lower()
    matched = 0
    for term in unique:
        lowered = term.lower()
        tokens = [
            tok
            for tok in _SPLIT_RE.split(lowered)
            if tok and (len(tok) >= 3 or _is_cjk(tok))
        ]
        if _term_matches(lowered, haystack) or any(
            _term_matches(tok, haystack) for tok in tokens
        ):
            matched += 1
    return round(matched / len(unique), 4)


def _is_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def _term_matches(term: str, haystack: str) -> bool:
    """ASCII 按词边界匹配, CJK 按子串匹配 (haystack 已小写)。"""
    if _is_cjk(term):
        return term in haystack
    return (
        re.search(rf"(?<![0-9a-z]){re.escape(term)}(?![0-9a-z])", haystack)
        is not None
    )


# ---------------------------------------------------------------------------
# 生成
# ---------------------------------------------------------------------------
def load_advisor_template() -> str:
    return ADVISOR_SKILL_PATH.read_text(encoding="utf-8")


def _build_prompt(
    template: str, intel: dict[str, Any], profile: OrgProfile
) -> str:
    intel_view = {
        "id": intel["id"],
        "intel_domain": intel.get("intel_domain"),
        "item_type": intel.get("item_type"),
        "payload": intel.get("payload") or {},
        "confidence": intel.get("confidence"),
    }
    profile_view = profile.model_dump(mode="json", exclude={"id", "created_at", "updated_at"})
    return "\n\n".join(
        [
            template,
            "## 输入情报\n" + json.dumps(intel_view, ensure_ascii=False, indent=2),
            "## 组织画像\n" + json.dumps(profile_view, ensure_ascii=False, indent=2),
            "只输出 JSON 对象。",
        ]
    )


def _extract_json_object(text: str) -> dict[str, Any] | None:
    raw = text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        parsed = json.loads(raw[start : end + 1])
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _default_ai_caller(prompt: str) -> str:
    from backend.services.ai_hub.service import ai_service

    return asyncio.run(
        ai_service.generate_text(
            messages=[{"role": "user", "content": prompt}],
            task="scenario_advice",
            max_tokens=2000,
            temperature=0.2,
        )
    )


def _normalize_body(advice_type: str, section: Any) -> dict[str, Any] | None:
    """校验 AI 单类输出 → body; 无有效条目返回 None。"""
    if not isinstance(section, dict):
        return None
    raw_items = section.get("items")
    if not isinstance(raw_items, list):
        return None
    items: list[str] = []
    for raw in raw_items:
        if not isinstance(raw, str):
            continue
        text = raw.strip()
        if text:
            items.append(text[:500])
    if not items:
        return None
    rationale = section.get("rationale")
    return {
        "type": advice_type,  # 三类强制标注
        "items": items,
        "rationale": rationale.strip() if isinstance(rationale, str) else None,
        "notice": _RISK_NOTICE.get(advice_type),
    }


def _row_to_draft(row: Any) -> dict[str, Any]:
    payload = dict(row)
    body = json.loads(payload.get("body_json") or "{}")
    return {
        "id": payload["id"],
        "profile_ref": payload["profile_ref"],
        "intel_ref": payload["intel_ref"],
        "knowledge_refs": json.loads(payload.get("knowledge_refs_json") or "[]"),
        "advice_type": payload["advice_type"],
        "body": body,
        "match_score": payload["match_score"],
        "low_relevance": payload.get("low_relevance", 0),
        "provider": payload.get("provider"),
        "status": payload["status"],
        "case_id": payload.get("case_id"),
        "created_at": payload["created_at"],
        "updated_at": payload["updated_at"],
        "allowed_actions": _allowed_actions(payload["status"]),
    }


def _allowed_actions(status: str) -> list[str]:
    if status == AdviceStatus.draft.value:
        return ["confirm", "dismiss"]
    if status == AdviceStatus.confirmed.value:
        # v0.11.0 FR-5: escalate 端点退役 410, 立项重试契约改指 adopt (组合幂等)
        return ["adopt", "dismiss"]
    return []


def _record_suppression(
    intel_ref: str,
    *,
    decision: str,
    judged_by: str,
    candidate_profiles: list[str],
    reason_summary: str,
    repo: AdviceSuppressRepository | None = None,
) -> None:
    """FR-P0-03 阻断记录落库 (migration 145); 写失败 fail-soft 不阻断主链。

    仅落画像 **id** 列表与人可读摘要 — 不落 LLM prompt / 原文响应 (PRD §5.3)。
    """
    try:
        (repo or AdviceSuppressRepository()).record(
            intel_ref=intel_ref,
            decision=decision,
            judged_by=judged_by,
            candidate_profiles=candidate_profiles,
            reason_summary=reason_summary[:300],
        )
    except Exception as exc:  # 审计记录失败不得影响建议生成 (fail-soft)
        logger.warning("阻断记录写入失败 intel={}: {}", intel_ref, exc)


def _active_profile_ids(
    profile_repo: OrgProfileRepository | None,
) -> set[str] | None:
    """当前 active 画像 id 集; 读取失败返回 None (按「不过期」处理, fail-open)。"""
    try:
        return {
            str(row["id"])
            for row in (profile_repo or OrgProfileRepository()).list_profiles(status="active")
        }
    except Exception as exc:
        logger.warning("active 画像集读取失败, 阻断记录按未过期处理: {}", exc)
        return None


def active_suppression(
    intel_ref: str,
    *,
    repo: AdviceSuppressRepository | None = None,
    profile_repo: OrgProfileRepository | None = None,
) -> dict[str, Any] | None:
    """回读该情报的**活跃阻断记录** (v0.9.0 V1-3, K3 学习回路闭合点)。

    修复前 ``advice_suppressions`` 在生成路径上只 INSERT 不回读 (PRD §3.6 #2),
    「判定无相关画像」这一学习信号对下一轮生成毫无影响。本函数是唯一的回读判定口:

      - 仅 ``decision='no_relevant_profile'`` 构成阻断 —— 它是对「画像×情报」
        相关性的**判定结论**; ``no_profile`` 属环境态 (尚未配置 active 画像),
        配置补齐后必须能立即生成, 故不永久封禁;
      - 仅 ``reverted=0`` 生效 —— ``revert_suppression`` (「我不同意」回转) 置位后
        自动恢复生成, 回转链路由此获得真实语义;
      - **画像集覆盖判定** (V1-3 追加): 记录只覆盖判定时那批 active 画像
        (写入侧 ``len(blocked) == len(profiles)``, 见 ``generate_for_intel``
        内 ``_record_suppression`` 调用点), 若之后新增了画像,
        旧结论对新画像无发言权 → 记录过期, 不阻断。没有这一条, 「先挡 13 条,
        后配新画像」会让这些情报永久静默 —— 正是本版本要消灭的静默失败;
      - 返回最近一条活跃阻断记录 (供 tick 计数 / API 呈现), 无则 None。
    """
    try:
        rows = (repo or AdviceSuppressRepository()).list_by_intel(intel_ref)
    except Exception as exc:  # 回读失败不得阻断生成 (fail-open, 与写侧对称)
        logger.warning("阻断记录回读失败 intel={}: {}", intel_ref, exc)
        return None
    live = []
    for row in rows:  # list_by_intel 已按 created_at DESC
        rec = suppress_row_to_dict(row)
        if not rec.get("reverted") and rec.get("decision") == "no_relevant_profile":
            live.append(rec)
    if not live:
        return None
    current: set[str] | None = None
    for rec in live:
        judged = {str(p) for p in rec.get("candidate_profiles") or []}
        if not judged:  # 无画像锚点的历史/兜底记录 → 按原语义阻断
            return rec
        if current is None:
            current = _active_profile_ids(profile_repo)
        if current is None or current <= judged:
            return rec
        logger.info(
            "advice: intel={} 阻断记录 id={} 已过期 (判定后画像集变化, 现 {} 个 / "
            "记录覆盖 {} 个), 不阻断",
            intel_ref, rec.get("id"), len(current), len(judged),
        )
    return None


def generate_for_intel(
    intel_ref: str,
    *,
    profile_ref: str | None = None,
    repo: AdviceRepository | None = None,
    profile_repo: OrgProfileRepository | None = None,
    intel_repo: IntelRepository | None = None,
    knowledge_repo: V1KnowledgeRepository | None = None,
    suppress_repo: AdviceSuppressRepository | None = None,
    ai_caller: AI_Caller | None = None,
    relevance_caller: RelevanceCaller | None = None,
) -> list[dict[str, Any]] | None:
    """为一条 confirmed 情报生成建议; AI 失败返回 None (fail-open)。

    ``relevance_caller`` (v0.8.12 AI 原生自动推进): 确定性 ``match_score`` 低于
    阈值时, 由 AI 判断该画像是否仍应生成建议 (语义相关 > 字面命中)。缺省 None
    时维持原行为 (仅确定性匹配), 不影响既有调用方。

    ``suppress_repo`` (v0.8.12 FR-P0-03): 整条情报因「无画像 / 判定均无关」而未产出
    任何建议时, 向 ``advice_suppressions`` 落一条可审计阻断记录。v0.9.0 V1-3 起
    同一仓储也用于**回读** (``active_suppression``) — 注入点两侧一致。
    """
    intel_ref, profile_ref = normalize_generate_refs(intel_ref, profile_ref)
    advice_repo = repo or AdviceRepository()
    profiles_repo = profile_repo or OrgProfileRepository()
    intel_repository = intel_repo or IntelRepository()
    knowledge_repository = knowledge_repo or V1KnowledgeRepository()

    intel_row = intel_repository.get(intel_ref)
    if intel_row is None:
        raise NotFoundException(f"intel item {intel_ref} not found")
    intel = dict(intel_row)
    if intel.get("status") != "confirmed":
        raise ConflictException("advice can only be generated for confirmed intel")
    # V1-3: 活跃阻断记录 → 跳过生成 (回转后可再生成); 修复生成路径「只写不读」。
    _blocked = active_suppression(intel_ref, repo=suppress_repo, profile_repo=profiles_repo)
    if _blocked is not None:
        logger.info(
            "advice: intel={} 命中活跃阻断记录 id={} (judged_by={}), 跳过生成 "
            "— 需再生成请对该记录做回转",
            intel_ref, _blocked.get("id"), _blocked.get("judged_by"),
        )
        return []
    try:
        intel["payload"] = json.loads(intel.get("payload") or "{}")
    except ValueError:
        intel["payload"] = {}

    if profile_ref:
        profile_row = profiles_repo.get(profile_ref)
        if profile_row is None:
            raise NotFoundException(f"org profile {profile_ref} not found")
        profiles = [profile_row_to_model(profile_row)]
    else:
        profiles = [
            profile_row_to_model(row)
            for row in profiles_repo.list_profiles(status="active")
        ]
    if not profiles:
        # B2 分支: 无 active 画像 → 建议阶段整体跳过 (判定来自确定性代码, 非 LLM)
        _record_suppression(
            intel_ref,
            decision="no_profile",
            judged_by="literal_fallback",
            candidate_profiles=[],
            reason_summary="未配置 active 组织画像, 无法判定相关性",
            repo=suppress_repo,
        )
        return []

    knowledge_row = knowledge_repository.get_by_source_intel(intel_ref)
    knowledge_refs = [knowledge_row["id"]] if knowledge_row else []

    caller = ai_caller or _default_ai_caller
    created: list[dict[str, Any]] = []
    blocked: list[str] = []      # 相关性判定挡下的画像 id (FR-P0-03)
    trial_ids: set[str] = set()  # v0.11.0 FR-3: trial 区间画像 (生成但标低相关)
    blocked_by_ai = True         # 挡下是否全部出自 AI 语义判定
    fallback_note = ""           # 非 AI 挡下的具体成因 (F5-B1 问题1: 判定异常不得含糊记成 AI)
    for profile in profiles:
        score = match_score(profile, intel["payload"], intel.get("item_type"))
        if score < MATCH_THRESHOLD:
            relevant = False
            judged = False  # AI 是否给出明确语义判定 (成功返回, 非异常兜底)
            if relevance_caller is not None:
                try:
                    relevant = bool(relevance_caller(profile, intel))
                    judged = True
                except Exception as exc:  # fail-open: AI 判定异常按字面分数兜底
                    logger.warning("AI 相关性判定失败 intel={} profile={}: {}", intel_ref, profile.id, exc)
                    relevant = False
                    # 判定异常按字面兜底口径留痕 (PRD §7 E-03)
                    blocked_by_ai = False
                    fallback_note = "AI 相关性判定异常, 按字面分数兜底"
            if not relevant:
                # 复核 R1-P1 (2026-12-12): trial 只在「AI 未参与判定」时由字面分数
                # 触发 —— AI 明确判无关 = 语义否决, 直接阻断 (设计文档 §3.2
                # 「与所有画像明确无关 → 不生成」); 不得让字面分反向推翻 AI 判定。
                if judged:
                    blocked.append(profile.id)
                    continue
                if score >= TRIAL_THRESHOLD:
                    # FR-3 trial 态: 不阻断, 继续生成并标低相关 (K3 学习回路可见)
                    trial_ids.add(profile.id)
                else:
                    blocked.append(profile.id)
                    if relevance_caller is None:
                        blocked_by_ai = False
                        fallback_note = f"字面 match_score (<{TRIAL_THRESHOLD})"
                    continue
        missing = [
            advice_type
            for advice_type in ADVICE_TYPES
            if advice_repo.find_active_anchor(
                intel_ref=intel_ref,
                profile_ref=profile.id,
                advice_type=advice_type,
            )
            is None
        ]
        if not missing:
            continue
        prompt = _build_prompt(load_advisor_template(), intel, profile)
        parsed = None
        # v0.11.0 FR-2: 本轮生成前清空 provider 快照, 生成后读取真实 provider
        # (来自 ai_hub 统一记录入口的线程局部快照); 注入 caller 无真实调用则留 None。
        from backend.services.ai_hub.usage import (
            clear_last_llm_provider,
            get_last_llm_provider,
        )

        clear_last_llm_provider()
        prov: str | None = None
        for attempt in range(2):  # 一次重试: LLM 偶发非严格 JSON, 重试可减少假失败
            try:
                raw = caller(prompt)
            except Exception as exc:  # fail-open, 不阻断确认链路
                logger.warning("scenario_advice 生成失败 intel={} profile={}: {}", intel_ref, profile.id, exc)
                archive_failure("advice", f"{intel_ref}/{profile.id}", prompt, None, exc)
                return None
            parsed = _extract_json_object(raw or "")
            if parsed is not None:
                last = get_last_llm_provider()
                prov = last[0] if last else None
                break
            logger.warning(
                "scenario_advice 输出不可解析 (尝试 {}/2) intel={} profile={}",
                attempt + 1, intel_ref, profile.id,
            )
        if parsed is None:
            # FR-P1-03: 重试耗尽仍不可解析 → 失败样本留档 (语义不变, 仍返回 None)
            archive_failure(
                "advice", f"{intel_ref}/{profile.id}", prompt, raw, "json_unparseable"
            )
            return None
        for advice_type in missing:
            body = _normalize_body(advice_type, parsed.get(advice_type))
            if body is None:
                continue
            draft = {
                "id": _new_advice_id(),
                "profile_ref": profile.id,
                "intel_ref": intel_ref,
                "knowledge_refs": knowledge_refs,
                "advice_type": advice_type,
                "body": body,
                "match_score": score,
                "low_relevance": 1 if profile.id in trial_ids else 0,
                "provider": prov,
                "status": AdviceStatus.draft.value,
            }
            try:
                advice_repo.insert(draft)
            except sqlite3.IntegrityError as exc:  # UNIQUE 兜底: 并发已写入, 跳过
                logger.warning("advice insert skipped intel={} profile={} type={}: {}", intel_ref, profile.id, advice_type, exc)
                continue
            row = advice_repo.get(draft["id"])
            if row is not None:
                created.append(_row_to_draft(row))
    # B3 分支: 全部候选画像均被判无关 → 整条情报进「已挡」区 (可查、可回转)
    if not created and len(blocked) == len(profiles) and blocked:
        _record_suppression(
            intel_ref,
            decision="no_relevant_profile",
            judged_by="ai" if blocked_by_ai else "literal_fallback",
            candidate_profiles=blocked,
            reason_summary=(
                f"{len(blocked)} 个画像经"
                + ("AI 语义判定" if blocked_by_ai else (fallback_note or "兜底判定"))
                + " 均判与本情报无关"
            ),
            repo=suppress_repo,
        )
    return created


_ULID_ALPHABET = string.ascii_uppercase + "234567"


def _new_advice_id() -> str:
    raw = uuid.uuid4().hex.upper()
    return "".join(
        _ULID_ALPHABET[(ord(c) + i) % 32] for i, c in enumerate(raw[:26])
    ).ljust(26, "A")[:26]


# ---------------------------------------------------------------------------
# 查询 / 状态流转 / 升格
# ---------------------------------------------------------------------------
def list_drafts(
    *,
    status: str | None = None,
    advice_type: str | None = None,
    profile_ref: str | None = None,
    intel_ref: str | None = None,
    limit: int = 50,
    offset: int = 0,
    repo: AdviceRepository | None = None,
) -> dict[str, Any]:
    validate_list_filters(status, advice_type)
    advice_repo = repo or AdviceRepository()
    rows = advice_repo.list_drafts(
        status=status,
        advice_type=advice_type,
        profile_ref=profile_ref,
        intel_ref=intel_ref,
        limit=limit,
        offset=offset,
    )
    counts: dict[str, int] = {}
    for row in advice_repo.count_by_status_type():
        counts[f"{row['status']}:{row['advice_type']}"] = row["cnt"]
    return {"items": [_row_to_draft(row) for row in rows], "counts": counts}


def get_draft(advice_id: str, *, repo: AdviceRepository | None = None) -> dict[str, Any]:
    advice_repo = repo or AdviceRepository()
    row = advice_repo.get(advice_id)
    if row is None:
        raise NotFoundException(f"advice {advice_id} not found")
    return _row_to_draft(row)


def confirm(
    advice_id: str, *, repo: AdviceRepository | None = None
) -> dict[str, Any]:
    """draft → confirmed; 非 draft 状态 409 (二次确认)."""
    advice_repo = repo or AdviceRepository()
    row = advice_repo.get(advice_id)
    if row is None:
        raise NotFoundException(f"advice {advice_id} not found")
    if row["status"] != AdviceStatus.draft.value:
        raise ConflictException(
            f"advice {advice_id} is {row['status']}, only draft can be confirmed"
        )
    advice_repo.set_status(advice_id, AdviceStatus.confirmed.value)
    return get_draft(advice_id, repo=advice_repo)


def dismiss(
    advice_id: str, *, reason: str | None = None, repo: AdviceRepository | None = None
) -> dict[str, Any]:
    """draft|confirmed → dismissed; 已 dismissed 409。

    B3.1 (AC-07 入口): 可选人工理由, 留痕 body_json (dismiss_reason='manual');
    不传理由时行为与旧版一致 (仅转状态)。
    """
    advice_repo = repo or AdviceRepository()
    row = advice_repo.get(advice_id)
    if row is None:
        raise NotFoundException(f"advice {advice_id} not found")
    if row["status"] == AdviceStatus.dismissed.value:
        raise ConflictException(f"advice {advice_id} is already dismissed")
    advice_repo.dismiss_manual(advice_id, reason=reason)
    return get_draft(advice_id, repo=advice_repo)


def escalate(
    advice_id: str,
    *,
    repo: AdviceRepository | None = None,
    case_service: Any | None = None,
) -> dict[str, Any]:
    """confirmed → 升格 Case, 回填 case_id; 重复调用幂等返回既有结果。"""
    advice_repo = repo or AdviceRepository()
    row = advice_repo.get(advice_id)
    if row is None:
        raise NotFoundException(f"advice {advice_id} not found")
    if row["status"] != AdviceStatus.confirmed.value:
        raise ConflictException(
            f"advice {advice_id} is {row['status']}, only confirmed can be escalated"
        )
    if row["case_id"]:
        return _row_to_draft(row)

    draft = _row_to_draft(row)
    body = draft["body"] or {}
    items = body.get("items") or []
    first = items[0] if items else "建议落地"
    title = f"建议升格: {first}"[:120]
    question = (
        f"围绕情报 {draft['intel_ref']} 的{draft['advice_type']}建议如何落地并验证效果?"
    )[:500]
    goal = body.get("rationale")
    scope = f"profile:{draft['profile_ref']}"

    service = case_service
    if service is None:
        from backend.services.case_service import CaseService

        service = CaseService()
    case = service.create_case(
        title=title,
        question=question,
        goal=goal,
        scope=scope,
        priority="p2",
        tags=[draft["advice_type"], draft["intel_ref"]],
        related_signal_ids=[],
        source="advice",
    )
    advice_repo.set_case_id(advice_id, case.id)
    return get_draft(advice_id, repo=advice_repo)


# ---------------------------------------------------------------------------
# v0.8.12 B2 — 联动与决策动作
# ---------------------------------------------------------------------------
INTEL_REJECTED_REASON = "intel_rejected"
INTEL_REJECTED_NOTE = "依据情报已被驳回"


def dismiss_for_intel(
    intel_ref: str,
    *,
    reason: str = INTEL_REJECTED_REASON,
    repo: AdviceRepository | None = None,
) -> int:
    """FR-P0-08 (E-10): 情报被驳回 → 引用它的非 dismissed 建议全部转 dismissed。

    留痕写 ``body_json`` 的 ``dismiss_reason`` (= ``intel_rejected``), 不新增列;
    已 dismissed 行不改写其理由链路。幂等: 重复调用返回 0 变更。
    不支持反向回转 (PRD §6.2: ``confirmed → draft`` 非法)。
    """
    advice_repo = repo or AdviceRepository()
    changed = advice_repo.dismiss_open_by_intel(
        intel_ref, reason=reason, note=INTEL_REJECTED_NOTE
    )
    if changed:
        logger.info(
            "情报驳回联动: intel={} → {} 条建议转 dismissed (reason={})",
            intel_ref, len(changed), reason,
        )
    return len(changed)


def adopt(
    advice_id: str,
    *,
    repo: AdviceRepository | None = None,
    case_service: Any | None = None,
) -> dict[str, Any]:
    """FR-P1-01 (D1 拍板升 P0): 采纳并立项 = 先 ``confirm`` 再 ``escalate``。

    边界 (PRD §5.4 FR-P1-01 卡):
      - 「采纳」仍是人做的, 不触碰 N1; 不改 ``escalate`` 既有幂等语义 (只复用);
      - ``escalate`` 抛错或未回填 ``case_id`` → 建议**保持 confirmed**, 返回
        ``{"ok": False, "phase": "escalate", "retry": True}`` —— 不吞错、不假成功,
        消灭 AC-09 反例「已采纳但无 Case 且无提示」;
      - 重复调用幂等: 已 confirmed 跳过 confirm, escalate 复用既有 Case 不再造第二个;
      - dismissed 不可采纳 → 409。
    """
    # F-02 服务层兜底: 先判后确认 (过期态 402, advice 状态不变、不建 Case)
    from backend.license.gate import require_paid_domain

    require_paid_domain("cases")
    advice_repo = repo or AdviceRepository()
    row = advice_repo.get(advice_id)
    if row is None:
        raise NotFoundException(f"advice {advice_id} not found")
    if row["status"] == AdviceStatus.dismissed.value:
        raise ConflictException(
            f"advice {advice_id} is dismissed, cannot be adopted"
        )
    if row["status"] == AdviceStatus.draft.value:
        confirm(advice_id, repo=advice_repo)

    draft: dict[str, Any] | None = None
    try:
        draft = escalate(advice_id, repo=advice_repo, case_service=case_service)
    except Exception as exc:  # 立项失败: 采纳结果保留, 明确可重试 (fail-soft 但不静默)
        logger.warning("adopt 立项失败 advice={}: {}", advice_id, exc)
        return _adopt_unconfirmed(advice_id, advice_repo, str(exc))
    if not draft or not draft.get("case_id"):
        logger.warning("adopt 立项未回填 case_id advice={}", advice_id)
        return _adopt_unconfirmed(advice_id, advice_repo, "escalate 未返回 case_id")
    return {"ok": True, "phase": "done", "retry": False, "error": None, "advice": draft}


def _adopt_unconfirmed(
    advice_id: str, repo: AdviceRepository, error: str
) -> dict[str, Any]:
    """adopt 的 escalate 失败返回体: 建议已 confirmed, 提示可重试 (AC-09)。"""
    return {
        "ok": False,
        "phase": "escalate",
        "retry": True,
        "error": error[:200],
        "advice": get_draft(advice_id, repo=repo),
    }


def revert_suppression(
    suppress_id: int, *, repo: AdviceSuppressRepository | None = None
) -> dict[str, Any]:
    """FR-P0-03「我不同意」回转: 阻断记录置 ``reverted=1``, **行不删** (审计链保留)。

    不在此处重跑生成: 回转只是撤销「已挡」标记, 重新出建议是显式动作 —— 由 B3
    前端「已挡条目」区点击后调既有 ``POST /api/v1/advice/generate``。若在回转内隐式
    触发 AI, 同一 intel 会因判定不变再落一条新阻断记录, 回转结果反被污染。
    记录不存在 → 404。
    """
    suppress_repo = repo or AdviceSuppressRepository()
    if suppress_repo.get(suppress_id) is None:
        raise NotFoundException(f"advice suppression {suppress_id} not found")
    suppress_repo.mark_reverted(suppress_id)
    row = suppress_repo.get(suppress_id)
    logger.info("阻断记录回转: suppression={} (行留存)", suppress_id)
    return {
        "reverted": True,
        "suppression": suppress_row_to_dict(row) if row is not None else None,
    }


def list_suppressions(
    date_str: str | None = None,
    *,
    include_reverted: bool = True,
    limit: int = 200,
    repo: AdviceSuppressRepository | None = None,
) -> dict[str, Any]:
    """FR-P0-03「已挡条目」区按日查询 (B3 前端消费); 缺省今天 (UTC)。

    ``include_reverted=False`` 只看未回转条目 —— 回转是「我不同意」状态位,
    审计链保留, 默认仍可见。非法日期格式 → 400 (不静默回退今天, 防前端
    传错日期却拿到另一天的数据)。
    """
    suppress_repo = repo or AdviceSuppressRepository()
    day = (date_str or "").strip() or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        rows = suppress_repo.list_by_date(
            day, include_reverted=include_reverted, limit=max(1, min(limit, 500))
        )
    except ValueError as exc:
        raise InvalidParamException(f"date 格式须为 YYYY-MM-DD: {date_str}") from exc
    return {"date": day, "items": [suppress_row_to_dict(r) for r in rows]}

