"""Knowledge AI 块 — create 校验 + AI 生成 + 深读/改写 (T13 SK-04 主路径).

knowledge_service 拆分 (Batch 4 B) 的实现模块之一: ai_hub.prompts /
ai_hub.service 的部分归属此处。以 mixin 形式并入 KnowledgeService
(knowledge_service.py facade), 公开 API 逐字不变。
dsh 适配段已随 2026-11-21 A5 裁决退役 (原 ai_hub 兜底分支即现实现)。
"""
from __future__ import annotations

from typing import Any

from backend.services.knowledge_common import (
    _BODY_MAX_BYTES,
    _TITLE_MAX_BYTES,
    _VALID_KIND,
    KnowledgeValidationError,
    _material_hash_lookup,
)


class KnowledgeAiMixin:
    """create 校验 + AI 生成 (ai_hub 确定性协调器, pi 主力)."""

    # ------------------------------------------------------------------
    # 校验
    # ------------------------------------------------------------------
    def _validate_create_payload(
        self, *, kind: str, title: str, body: str,
        prerequisites: list[str], counter_examples: list[str],
        evidence_refs: list[dict[str, Any]], review_at: str | None,
        expiry_at: str | None,
    ) -> None:
        if kind not in _VALID_KIND:
            raise KnowledgeValidationError(f"invalid kind: {kind}")
        if not title or not title.strip():
            raise KnowledgeValidationError("title must be non-empty")
        if len(title.encode("utf-8")) > _TITLE_MAX_BYTES:
            raise KnowledgeValidationError(f"title exceeds {_TITLE_MAX_BYTES} bytes")
        if not body or not body.strip():
            raise KnowledgeValidationError("body must be non-empty")
        if len(body.encode("utf-8")) > _BODY_MAX_BYTES:
            raise KnowledgeValidationError(f"body exceeds {_BODY_MAX_BYTES} bytes")
        if not isinstance(prerequisites, list) or len(prerequisites) == 0:
            raise KnowledgeValidationError("prerequisites must be non-empty list (SK-04 硬约束)")
        if not isinstance(counter_examples, list):
            raise KnowledgeValidationError("counter_examples must be list")
        if not isinstance(evidence_refs, list) or len(evidence_refs) == 0:
            raise KnowledgeValidationError("evidence_refs must be non-empty list")
        for ref in evidence_refs:
            if not isinstance(ref, dict) or "material_id" not in ref or "hash" not in ref:
                raise KnowledgeValidationError("evidence_refs[i] must have material_id + hash")
        if not review_at:
            raise KnowledgeValidationError("review_at required (SK-06 触发)")

    def _validate_evidence_hashes(self, evidence_refs: list[dict[str, Any]]) -> None:
        material_ids = [r["material_id"] for r in evidence_refs]
        actual = _material_hash_lookup(material_ids)
        for ref in evidence_refs:
            mid = ref["material_id"]
            if mid not in actual:
                raise KnowledgeValidationError(f"material {mid} not found in v1_materials")
            if actual[mid] != ref["hash"]:
                raise KnowledgeValidationError(
                    f"evidence_refs hash mismatch for {mid}: given={ref['hash'][:16]}... actual={actual[mid][:16]}..."
                )

    # ------------------------------------------------------------------
    # AI 生成 + 解析 (create_with_ai 的深读/改写段)
    # ------------------------------------------------------------------
    def _generate_parsed_draft(
        self,
        *,
        case_id: str,
        judgment_id: str,
        action_id: str,
        subject_name: str,
        cve_id: str,
        kind: str,
        evidence_materials: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """build_knowledge_prompt → _call_ai → parse_knowledge_publish_response."""
        from backend.services.ai_hub.prompts import (
            build_knowledge_prompt,
            parse_knowledge_publish_response,
        )
        prompt = build_knowledge_prompt(
            case_id=case_id, judgment_id=judgment_id, action_id=action_id,
            subject_name=subject_name, cve_id=cve_id, kind=kind,
            evidence_materials=evidence_materials,
        )
        raw = self._call_ai(prompt)
        try:
            parsed = parse_knowledge_publish_response(raw)
        except ValueError as e:
            raise KnowledgeValidationError(f"ai response parse failed: {e}") from e
        return parsed

    # ------------------------------------------------------------------
    # AI 适配
    # ------------------------------------------------------------------
    def _call_ai(self, prompt: str) -> str:
        """AI 生成 — ai_hub 确定性协调器 (pi 主力), sync 路径强制 event loop.

        dsh 退役 (2026-11-21 A5): 原 run_dsh_sync → ai_hub 兜底链收拢为直调;
        注入 ``self._ai_caller`` 供单测 (语义同 judgment/action).
        """
        if self._ai_caller is not None:
            return self._ai_caller(prompt)
        try:
            import asyncio

            from backend.services.ai_hub.service import ai_service
            return asyncio.run(ai_service.generate_text(
                messages=[{"role": "user", "content": prompt}],
                task="knowledge_publish", max_tokens=8000, temperature=0.2,
            ))
        except Exception as e2:
            raise KnowledgeValidationError(f"ai_hub generate failed: {e2}") from e2
