"""v0.8.10 P3 知识沉淀链 — 已确认情报 → v1_knowledge draft.

owner 裁决 (2026-11-29): Q1=A (ai_hub 同步直调 + knowledge-editor 模板),
Q2=A (情报落 v1_materials 作溯源素材), Q3=新增 3 个 kind 并按域映射.

契约:
  - 幂等: ``v1_knowledge.source_intel_id`` UNIQUE — 一条情报只沉淀一条知识;
  - 溯源强制: ``evidence_refs`` 固定指向本条情报的 material
    (``source_kind='intel_item'``, hash = sha256(规范化情报 JSON)), 不采信模型自报;
  - fail-open: 模型/解析/校验任一失败 → None, 绝不产半截知识;
  - publish 仍走既有 ``KnowledgeService.publish`` (CAS + wiki 落盘), 本模块不写 wiki.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.exceptions import InvalidParamException, NotFoundException
from backend.logging_config import logger
from backend.repository import db
from backend.repository.hotspot_repo import HotspotRepository
from backend.repository.intel_repo import IntelRepository
from backend.repository.v1_knowledge_repo import V1KnowledgeRepository
from backend.services.ai_hub.prompts import parse_knowledge_publish_response
from backend.services.knowledge_common import _utcnow_iso
from backend.services.knowledge_evidence_bridge import insert_knowledge_draft
from backend.services.knowledge_service import KnowledgeService

# 四域 → 知识 kind (owner 裁决 Q3; 允许调用方在 API 层覆盖 kind)
INTEL_DOMAIN_TO_KIND: dict[str, str] = {
    "vulnerability": "detection_pattern",
    "threat_intel": "intel_brief",
    "compliance_regulatory": "compliance_obligation",
    "security_tech": "playbook",
}

_SKILL_PATH = (
    Path(__file__).resolve().parents[1] / "config" / "knowledge_skills" / "knowledge-editor.md"
)
_JSON_COLUMNS = ("hotspot_ids", "payload", "match_reasons")


def _to_intel_dict(row: Any) -> dict[str, Any]:
    """sqlite3.Row → dict, JSON 列反序列化 (与 intel_service 同口径)."""
    data = dict(row)
    for key in _JSON_COLUMNS:
        raw = data.get(key)
        if isinstance(raw, str):
            try:
                data[key] = json.loads(raw)
            except json.JSONDecodeError:
                data[key] = {} if key == "payload" else []
    return data


def _material_id(intel_id: str) -> str:
    return f"intel_{intel_id}"


def _material_content(intel: dict[str, Any]) -> str:
    """规范化情报内容 — hash 的稳定输入 (字段顺序固定)."""
    return json.dumps(
        {
            "intel_id": intel.get("id"),
            "intel_domain": intel.get("intel_domain"),
            "anchor_hotspot_id": intel.get("anchor_hotspot_id"),
            "payload": intel.get("payload") or {},
        },
        ensure_ascii=False,
        sort_keys=True,
    )


def ensure_intel_material(intel: dict[str, Any], hotspot: Any | None = None) -> dict[str, str]:
    """把情报登记为 v1_materials 溯源素材 (幂等), 返回 evidence_refs 条目."""
    content = _material_content(intel)
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    material_id = _material_id(str(intel["id"]))
    payload = intel.get("payload") or {}
    title = (
        getattr(hotspot, "title", None)
        or payload.get("summary")
        or f"情报 {intel['id']}"
    )[:500]
    raw_url = getattr(hotspot, "url", None)
    url = str(raw_url) if raw_url else None
    conn = db.get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO v1_materials "
        "(id, source_kind, url, title, content_hash, content_length, content_ref, "
        " summary, published_at, fetched_at, fetched_by, metadata_json) "
        "VALUES (?, 'intel_item', ?, ?, ?, ?, ?, ?, NULL, ?, 'knowledge_intake', ?)",
        (
            material_id,
            url,
            title,
            content_hash,
            len(content),
            f"intel:{intel['id']}",
            payload.get("summary"),
            _utcnow_iso(),
            json.dumps(
                {
                    "intel_domain": intel.get("intel_domain"),
                    "anchor_hotspot_id": intel.get("anchor_hotspot_id"),
                },
                ensure_ascii=False,
            ),
        ),
    )
    conn.commit()
    return {"material_id": material_id, "hash": content_hash}


def _load_template() -> str:
    return _SKILL_PATH.read_text(encoding="utf-8")


def _build_prompt(
    intel: dict[str, Any], kind: str, material: dict[str, str], hotspot: Any | None
) -> str:
    payload = intel.get("payload") or {}
    lines = [
        _load_template().replace("{{kind}}", kind),
        "",
        "## 情报上下文",
        f"- 目标 kind: {kind}",
        f"- 领域: {intel.get('intel_domain')}",
        f"- 情报 ID: {intel['id']}",
        f"- 模型置信度: {intel.get('confidence')}",
        f"- 情报 JSON: {json.dumps(payload, ensure_ascii=False)}",
    ]
    if hotspot is not None:
        lines.extend(
            [
                f"- 来源标题: {hotspot.title}",
                f"- 来源 URL: {getattr(hotspot, 'url', '')}",
                f"- 来源摘要: {getattr(hotspot, 'summary', '') or ''}",
            ]
        )
    lines.append(f"- 溯源 material_id: {material['material_id']} (hash 由系统填写)")
    lines.append("")
    lines.append("只输出 JSON 对象。")
    return "\n".join(lines)


def _default_ai_caller(prompt: str) -> str:
    from backend.services.ai_hub.service import ai_service

    return asyncio.run(
        ai_service.generate_text(
            messages=[{"role": "user", "content": prompt}],
            task="knowledge_intake",
            max_tokens=8000,
            temperature=0.2,
        )
    )


def list_intake_candidates(*, limit: int = 20, intel_repo: IntelRepository | None = None) -> list[dict[str, Any]]:
    """候选 = 已确认 + 尚未沉淀成知识的情报 (按更新时间倒序)."""
    repo = intel_repo or IntelRepository()
    rows = repo.list_items(status="confirmed", limit=limit * 3)
    out: list[dict[str, Any]] = []
    k_repo = V1KnowledgeRepository()
    for row in rows:
        intel = _to_intel_dict(row)
        if k_repo.get_by_source_intel(str(intel["id"])) is not None:
            continue
        payload = intel.get("payload") or {}
        out.append(
            {
                "id": intel["id"],
                "intel_domain": intel.get("intel_domain"),
                "item_type": intel.get("item_type"),
                "anchor_hotspot_id": intel.get("anchor_hotspot_id"),
                "summary": payload.get("summary"),
                "confidence": intel.get("confidence"),
                "suggested_kind": INTEL_DOMAIN_TO_KIND.get(intel.get("intel_domain") or ""),
                "updated_at": intel.get("updated_at"),
            }
        )
        if len(out) >= limit:
            break
    return out


def generate_from_intel(
    intel_id: str,
    *,
    kind: str | None = None,
    ai_caller: Callable[[str], str] | None = None,
    intel_repo: IntelRepository | None = None,
    hotspot_repo: HotspotRepository | None = None,
    knowledge_repo: V1KnowledgeRepository | None = None,
) -> dict[str, Any] | None:
    """已确认情报 → 知识 draft.

    Returns ``{"knowledge": <row>, "idempotent": bool}`` 或 ``None`` (fail-open).
    Raises: NotFoundException (情报不存在) / InvalidParamException (未确认/域无映射).
    """
    repo = intel_repo or IntelRepository()
    row = repo.get(intel_id)
    if row is None:
        raise NotFoundException(f"情报 {intel_id} 不存在")
    intel = _to_intel_dict(row)
    if intel.get("status") != "confirmed":
        raise InvalidParamException("仅已确认情报可沉淀为知识")

    k_repo = knowledge_repo or V1KnowledgeRepository()
    existing = k_repo.get_by_source_intel(intel_id)
    if existing is not None:
        return {"knowledge": existing, "idempotent": True}

    resolved_kind = kind or INTEL_DOMAIN_TO_KIND.get(intel.get("intel_domain") or "")
    if not resolved_kind:
        raise InvalidParamException(f"域 {intel.get('intel_domain')} 无对应知识 kind")

    hotspot = None
    anchor = intel.get("anchor_hotspot_id")
    if anchor:
        hotspot = (hotspot_repo or HotspotRepository()).get_by_id(anchor)
    material = ensure_intel_material(intel, hotspot)

    prompt = _build_prompt(intel, resolved_kind, material, hotspot)
    try:
        raw = (ai_caller or _default_ai_caller)(prompt)
        parsed = parse_knowledge_publish_response(raw)
    except Exception as exc:  # 模型/解析失败 → 不产半截知识
        logger.warning("knowledge intake 生成失败 intel={} err={}", intel_id, exc)
        return None

    # 溯源不采信模型: 强制指向本条情报素材
    parsed["evidence_refs"] = [material]
    parsed.setdefault("expiry_at", None)
    if not parsed.get("review_at"):
        parsed["review_at"] = (datetime.now(timezone.utc) + timedelta(days=90)).isoformat()

    svc = KnowledgeService()
    try:
        svc._validate_create_payload(
            kind=resolved_kind,
            title=parsed.get("title", ""),
            body=parsed.get("body", ""),
            prerequisites=parsed.get("prerequisites") or [],
            counter_examples=parsed.get("counter_examples") or [],
            evidence_refs=parsed["evidence_refs"],
            review_at=parsed.get("review_at"),
            expiry_at=parsed.get("expiry_at"),
        )
        svc._validate_evidence_hashes(parsed["evidence_refs"])
    except Exception as exc:
        logger.warning("knowledge intake 校验失败 intel={} err={}", intel_id, exc)
        return None

    draft = insert_knowledge_draft(
        case_id="",
        kind=resolved_kind,
        parsed=parsed,
        submitted_by="agent",
        source_judgment_id="",
        source_action_id="",
        source_intel_id=intel_id,
        repo=k_repo,
    )
    return {"knowledge": draft["knowledge"], "idempotent": False}


def list_intake_queue(*, limit: int = 50) -> list[dict[str, Any]]:
    """待发布队列 = 由情报沉淀而来且仍为 draft 的知识."""
    return V1KnowledgeRepository().list_intake_drafts(limit=limit)