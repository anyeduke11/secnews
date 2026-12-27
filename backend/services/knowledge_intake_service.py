"""v0.8.10 P3 知识沉淀链 — 已确认情报 → v1_knowledge draft.

owner 裁决 (2026-11-29): Q1=A (ai_hub 同步直调 + knowledge-editor 模板),
Q2=A (情报落 v1_materials 作溯源素材), Q3=新增 3 个 kind 并按域映射.

契约:
  - 幂等: ``v1_knowledge.source_intel_id`` UNIQUE — 一条情报只沉淀一条知识;
  - 溯源强制: ``evidence_refs`` 固定指向本条情报的 material
    (``source_kind='intel_item'``, hash = sha256(规范化情报 JSON)), 不采信模型自报;
  - fail-open: 模型/解析/校验任一失败 → None, 绝不产半截知识;
  - FR-P1-03 (v0.8.12): 模型/解析失败最多重试 2 次 (单条总调用 ≤3, pi 串行无 sleep),
    解析先走 ai_hub 容错、再按首个平衡 ``{...}`` 鲁棒提取; 重试耗尽仍失败 →
    原始输出留档 ``ai_failure_archive`` 供复盘;
  - publish 仍走既有 ``KnowledgeService.publish`` (CAS + wiki 落盘), 本模块不写 wiki.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from backend.domain.enums import Category
from backend.exceptions import InvalidParamException, NotFoundException
from backend.logging_config import logger
from backend.repository import db
from backend.repository.hotspot_repo import HotspotRepository
from backend.repository.intel_repo import IntelRepository
from backend.repository.v1_knowledge_repo import V1KnowledgeRepository
from backend.services.ai_failure_archive import archive_failure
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
    lines.extend(
        [
            "只输出一个 JSON 对象 — 输出契约 (FR-P1-03 更严约束):",
            "- 第一个非空白字符必须是 `{`, 最后一个必须是 `}`;",
            "- 禁止 ``` 代码围栏, 禁止 JSON 前后的任何说明、思考或解释文字;",
            "- 顶层键固定: title / body / prerequisites / counter_examples /"
            " evidence_refs / review_at (expiry_at 可选);",
            "- prerequisites 为非空字符串数组, counter_examples 为字符串数组 (可为空),",
            "  review_at 为 ISO8601 字符串 (如 2026-03-01).",
        ]
    )
    return "\n".join(lines)


# FR-P1-03: 单条知识抽取总调用 ≤3 (1 + 最多 2 次重试; pi 串行, 重试间无 sleep)
_MAX_ATTEMPTS = 3


_CTRL_ESCAPES = {"\n": "\\n", "\r": "\\r", "\t": "\\t", "\b": "\\b", "\f": "\\f"}


# 2026-12-27 实测失败样本 (intel e057f407): 模型把对象键的开引号漏掉, 输出
# `],evidence_refs":[` 而不是 `],"evidence_refs":[` → json 报
# `Expecting property name enclosed in double quotes ... (char 1751)`。
# 判定: 字符串外出现标识符, 其后紧跟 `"` 且再往后首个非空白字符是 `:` → 视为
# 缺开引号的对象键, 补成 `"<ident>"` 再续。仅在字符串外触发, 不改字符串内容。
_BARE_KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _repair_loose_json(raw: str) -> dict[str, Any] | None:
    """修复模型输出里的未转义直引号 / 裸控制字符 / 缺开引号的对象键后重试解析。

    失败样本 (`workspace/ai-failures/`) 实测两类:
    ① body 写了 ``"企业破产 → 资产剥离 → 数据批量转让"`` 这类中英混排直引号,
    未做 JSON 转义 → ``Expecting ',' delimiter``;
    ② 对象键缺开引号 ``],evidence_refs":[`` → ``Expecting property name``。
    判定规则: 字符串内遇到 ``"`` 时, 若其后首个非空白字符是 ``, : } ]`` 则视为
    闭合引号, 否则视为内容引号转义; 字符串外 ``ident"`` 后接 ``:`` 则补开引号。
    """
    s = (raw or "").strip()
    if "{" not in s:
        return None
    s = s[s.find("{"): s.rfind("}") + 1]
    out: list[str] = []
    in_str = False
    escaped = False
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if not in_str:
            m = _BARE_KEY_RE.match(s, i)
            if m is not None:
                j = m.end()
                if j < n and s[j] == '"':
                    k = j + 1
                    while k < n and s[k] in " \t\r\n":
                        k += 1
                    if k < n and s[k] == ":":
                        out.append('"' + m.group(0) + '"')
                        i = j + 1  # 跳过已补的开引号+标识符+原有闭引号, 从 ':' 续走
                        continue
            out.append(ch)
            if ch == '"':
                in_str = True
            i += 1
            continue
        if escaped:
            out.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\":
            out.append(ch)
            escaped = True
            i += 1
            continue
        if ch == '"':
            nxt = next((c for c in s[i + 1:] if not c.isspace()), "")
            if nxt in (",", ":", "}", "]"):
                out.append(ch)
                in_str = False
            else:
                out.append('\\"')
            i += 1
            continue
        if ch in _CTRL_ESCAPES:
            out.append(_CTRL_ESCAPES[ch])
            i += 1
            continue
        if ord(ch) < 0x20:
            i += 1
            continue
        out.append(ch)
        i += 1
    try:
        obj = json.loads("".join(out))
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def _parse_output(raw: str) -> dict[str, Any]:
    """鲁棒解析: 容错解析 → 平衡 ``{...}`` 截取 → 直引号/控制字符修复重试."""
    try:
        return parse_knowledge_publish_response(raw)
    except ValueError:
        from backend.services import intel_service  # lazy: 避免模块级环依赖

        obj = intel_service._extract_json_object(raw or "")
        if obj is None:
            obj = _repair_loose_json(raw or "")
        if obj is None:
            raise
        return parse_knowledge_publish_response(json.dumps(obj, ensure_ascii=False))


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
    """候选 = 已确认 + 尚未沉淀成知识的情报 (按更新时间倒序).

    分页扫描: 单页取 ``limit*3`` 条最新 confirmed, 若其中已被沉淀的条目占满,
    继续向后翻页, 直到集满 ``limit`` 条或 confirmed 耗尽。修复前的单窗口
    实现会在最新窗口全部沉淀后返回空列表, 导致更早的 confirmed 情报永远
    进不了知识主线 (V3-1 漏斗饿死)。
    """
    repo = intel_repo or IntelRepository()
    out: list[dict[str, Any]] = []
    k_repo = V1KnowledgeRepository()
    page = max(limit * 3, 15)
    offset = 0
    while len(out) < limit:
        rows = repo.list_items(status="confirmed", limit=page, offset=offset)
        if not rows:
            break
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
        if len(rows) < page:
            break
        offset += len(rows)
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
    caller = ai_caller or _default_ai_caller
    parsed: dict[str, Any] | None = None
    raw = ""
    last_exc: BaseException | None = None
    for attempt in range(_MAX_ATTEMPTS):  # FR-P1-03: 调用异常/解析失败重试 ≤2 次
        try:
            raw = caller(prompt)
            parsed = _parse_output(raw)
            break
        except Exception as exc:  # 仍失败 → 重试; 耗尽 → 不产半截知识
            last_exc = exc
            logger.warning(
                "knowledge intake 生成失败 (尝试 {}/{}) intel={} err={}",
                attempt + 1, _MAX_ATTEMPTS, intel_id, exc,
            )
    if parsed is None:
        archive_failure("knowledge", intel_id, prompt, raw, last_exc)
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
        archive_failure("knowledge_validate", intel_id, prompt, raw, exc)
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


# ── K1 主线自动推进 (v0.9.0 V3-1) ─────────────────────────────────────────
_KNOWLEDGE_TICK_DEFAULT_LIMIT = 5   # 每轮最多处理的已确认情报数 (真实 AI 调用)
_KNOWLEDGE_TICK_FAIL_LIMIT = 3      # 连续失败达此数 → 本轮熔断 (provider 全挂时不空转)

# v0.9.0 A-6 (审计 P0-3 自证循环加闸 / K-2 发布闸): 自动发布只放行「来源属安全域」
# 的知识; 其余来源只留 draft 进人审队列 (不删不丢, 待人工 publish)。
_SECURITY_CATEGORIES = (Category.SECURITY, Category.AI_SECURITY)


def _source_is_security(anchor_hotspot_id: str | None) -> bool:
    """来源热点是否属安全域 (security / ai_security)。

    判据取锚点 hotspot 的 ``category`` (知识本身无类目列, 由来源推导)。
    无锚点 / 查不到 / 取值异常一律返回 False (保守: 进人审队列, 不自动发布)。
    """
    if not anchor_hotspot_id:
        return False
    try:
        hotspot = HotspotRepository().get_by_id(str(anchor_hotspot_id))
    except Exception:
        return False
    return getattr(hotspot, "category", None) in _SECURITY_CATEGORIES


def run_publish_tick(
    *,
    limit: int = _KNOWLEDGE_TICK_DEFAULT_LIMIT,
    publish: bool = True,
    ai_caller: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """已确认情报 → 知识 draft → publish 落 wiki 的自动推进器 (K1 主线).

    修复前 intel → knowledge 只有人工端点 (``/api/v1/knowledge/intake/generate``),
    scheduler 零 job ⇒ 周增量恒 0、转化率停在 0.06% (PRD §4 V3)。

    语义:
      - 候选 = ``list_intake_candidates`` (已确认 + 尚未沉淀, 更新时间倒序);
      - 单条成功 → ``generate_from_intel`` 建 draft, 随后 ``KnowledgeService.publish``
        走 CAS + wiki 落盘 (wiki 写失败 raise, 该条计 failed 但 DB 保持 draft);
      - 连续失败 ``_KNOWLEDGE_TICK_FAIL_LIMIT`` 条 → 熔断本轮 (不空转烧 AI 调用);
      - 域无 kind 映射 (``intel_domain='other'``) 的候选跳过并计数, 不混进失败数;
      - v0.9.0 A-6 发布闸: 来源热点非安全域 (category 非 security/ai_security) 的
        知识**不自动 publish**, 仅留 draft 进人审队列并计 ``skipped_non_security``;
      - 全程 fail-open: 任何单条异常都不中断整批。

    Returns 统计字典 (供 job 日志 / drill 断言消费):
      candidates / generated / published / idempotent / skipped_no_kind /
      skipped_invalid / skipped_non_security / failed / errors
    """
    stats: dict[str, Any] = {
        "candidates": 0, "generated": 0, "published": 0, "idempotent": 0,
        "skipped_no_kind": 0, "skipped_invalid": 0, "skipped_non_security": 0,
        "failed": 0, "errors": [],
    }
    try:
        candidates = list_intake_candidates(limit=limit)
    except Exception as exc:  # 取候选失败 → 本轮空转, 不抛给 scheduler
        stats["errors"].append(f"list_candidates: {exc}")
        return stats
    stats["candidates"] = len(candidates)

    svc = KnowledgeService()
    consecutive = 0
    for cand in candidates:
        intel_id = str(cand.get("id") or "")
        if not cand.get("suggested_kind"):
            stats["skipped_no_kind"] += 1
            continue
        try:
            result = generate_from_intel(intel_id, ai_caller=ai_caller)
        except InvalidParamException as exc:  # 状态竞态 (列出后被归档/驳回) → 跳过
            stats["skipped_invalid"] += 1
            stats["errors"].append(f"{intel_id}: {exc}")
            continue
        except Exception as exc:
            consecutive += 1
            stats["failed"] += 1
            stats["errors"].append(f"{intel_id}: {exc}")
            if consecutive >= _KNOWLEDGE_TICK_FAIL_LIMIT:
                stats["errors"].append("连续失败达阈值, 本轮熔断")
                break
            continue
        if result is None:  # AI/解析/校验失败 (已留档 ai_failure_archive)
            consecutive += 1
            stats["failed"] += 1
            stats["errors"].append(f"{intel_id}: generate returned None")
            if consecutive >= _KNOWLEDGE_TICK_FAIL_LIMIT:
                stats["errors"].append("连续失败达阈值, 本轮熔断")
                break
            continue
        consecutive = 0
        if result.get("idempotent"):
            stats["idempotent"] += 1
            continue
        stats["generated"] += 1
        if not publish:
            continue
        # v0.9.0 A-6 发布闸: 非安全来源只留 draft 进人审队列 (K-2)
        if not _source_is_security(cand.get("anchor_hotspot_id")):
            stats["skipped_non_security"] += 1
            continue
        knowledge = result["knowledge"]
        try:
            svc.publish(str(knowledge["id"]), expected_revision=int(knowledge.get("revision") or 1))
            stats["published"] += 1
        except Exception as exc:  # wiki 写失败 / CAS 竞态 → 保持 draft, 下轮重试
            stats["failed"] += 1
            stats["errors"].append(f"{knowledge.get('id')}: publish {exc}")
    return stats