"""v0.8.10 P4 场景化建议服务 — 确定性匹配 + 三类建议生成 + 确认/升格。

流程 (实施计划 P4 C2):
  1. ``generate_for_intel``: 仅 confirmed 情报 × active 画像;
  2. ``match_score`` 确定性计分 (tech_stack / industry /
     compliance_obligations 命中情报 payload 文本), ≥ MATCH_THRESHOLD 才生成;
  3. ai_hub ``task="scenario_advice"`` + ``backend/config/advice_skills/advisor.md``
     生成 protection / detection / emergency 三类, 每类独立落一行;
  4. 幂等锚点 (intel_ref, profile_ref, advice_type) — dismissed 后可重生成;
  5. AI 失败 fail-open 返回 None (不阻断确认链路), 由 API 层呈现;
  6. ``escalate`` 仅 confirmed → CaseService.create_case(source="advice") → 回填 case_id。
"""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
import string
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from backend.domain.v1_0_models import AdviceStatus, AdviceType, OrgProfile
from backend.exceptions import ConflictException, NotFoundException
from backend.logging_config import logger
from backend.repository.advice_repo import AdviceRepository
from backend.repository.intel_repo import IntelRepository
from backend.repository.org_profile_repo import OrgProfileRepository
from backend.repository.v1_knowledge_repo import V1KnowledgeRepository
from backend.services.org_profile_service import row_to_model as profile_row_to_model

# 确定性匹配阈值 (owner 裁决 Q4=A; 命中词数 / 画像词数 ≥ 0.5 视为相关)
MATCH_THRESHOLD = 0.5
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
        return ["escalate", "dismiss"]
    return []


def generate_for_intel(
    intel_ref: str,
    *,
    profile_ref: str | None = None,
    repo: AdviceRepository | None = None,
    profile_repo: OrgProfileRepository | None = None,
    intel_repo: IntelRepository | None = None,
    knowledge_repo: V1KnowledgeRepository | None = None,
    ai_caller: AI_Caller | None = None,
) -> list[dict[str, Any]] | None:
    """为一条 confirmed 情报生成建议; AI 失败返回 None (fail-open)。"""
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
        return []

    knowledge_row = knowledge_repository.get_by_source_intel(intel_ref)
    knowledge_refs = [knowledge_row["id"]] if knowledge_row else []

    caller = ai_caller or _default_ai_caller
    created: list[dict[str, Any]] = []
    for profile in profiles:
        score = match_score(profile, intel["payload"], intel.get("item_type"))
        if score < MATCH_THRESHOLD:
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
        try:
            raw = caller(prompt)
        except Exception as exc:  # fail-open, 不阻断确认链路
            logger.warning("scenario_advice 生成失败 intel={} profile={}: {}", intel_ref, profile.id, exc)
            return None
        parsed = _extract_json_object(raw or "")
        if parsed is None:
            logger.warning("scenario_advice 输出不可解析 intel={} profile={}", intel_ref, profile.id)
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
    advice_id: str, *, repo: AdviceRepository | None = None
) -> dict[str, Any]:
    """draft|confirmed → dismissed; 已 dismissed 409."""
    advice_repo = repo or AdviceRepository()
    row = advice_repo.get(advice_id)
    if row is None:
        raise NotFoundException(f"advice {advice_id} not found")
    if row["status"] == AdviceStatus.dismissed.value:
        raise ConflictException(f"advice {advice_id} is already dismissed")
    advice_repo.set_status(advice_id, AdviceStatus.dismissed.value)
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