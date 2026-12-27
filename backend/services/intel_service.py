"""v0.8.10 P2 情报服务 — 资讯 → 分型情报草案 → 人工确认。

职责边界:
  - 本模块**只编排**情报链 (取模板 / 组 prompt / 调引擎 / 轮询 / 校验 /
    落库 / 状态迁移), 不自维护引擎连接池 (由 ``client_from_config`` 提供,
    单测可注入 fake client)。
  - **引擎优先 → ai_hub 回退 (B2 / R2)**: ``extract_payload`` 先走 Pi 引擎;
    gate 关闭 / 客户端不可建 / EngineClientError 视为「引擎不可用」, 降级到
    ai_hub 直调 (可见降级, 每次都 ``logger.warning`` 一次, 不静默)。引擎**跑通**
    但判定非情报 (非 JSON / 模板回显 / 超时) 时返回 ``None``, 不再降级——引擎
    已给出确定判定。任何路径失败均不抛错、不写半截数据 (fail-open)。
  - **幂等**: ``anchor_hotspot_id`` UNIQUE, 已存在则跳过。
  - **状态机**: draft → confirmed / rejected; payload 仅 draft 可修正。
  - ``match_score`` 在 P4 画像前固定 0.0, ``match_reasons`` 记录原因。

引擎契约 (B1, 见 ``backend/agent_engine/client.py``):
  ``POST /v1/sessions/<id>/prompt`` 返回 202, 整轮结束才 resolve, 因此必须
  轮询 ``GET /v1/sessions/<id>`` 至 ``status != running`` 再取 events。
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from backend.domain.enums import IntelDomain, IntelItemCreatedBy, IntelItemStatus, IntelItemType
from backend.exceptions import ConflictException, InvalidParamException, NotFoundException
from backend.repository.intel_repo import IntelRepository

logger = logging.getLogger(__name__)

_SKILL_DIR = Path(__file__).resolve().parent.parent / "config" / "intel_skills"

# 四类情报域 → item_type 同值; other 域不产情报
_INTEL_DOMAINS = {
    IntelDomain.VULNERABILITY.value,
    IntelDomain.THREAT_INTEL.value,
    IntelDomain.COMPLIANCE_REGULATORY.value,
    IntelDomain.SECURITY_TECH.value,
}

_CVE_RE = re.compile(r"^CVE-\d{4}-\d{4,}$", re.IGNORECASE)
_ATTACK_RE = re.compile(r"^T\d{4}(\.\d{3})?$")
_IOC_TYPES = {"ip", "domain", "url", "hash", "email", "filename"}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_FALLBACK_TEMPLATE = (
    "你是安全情报员。只依据给定资讯内容提炼结构化情报, 不臆造。"
    "只输出一个 JSON 对象, 不要解释文字或 Markdown 围栏; "
    "无法确认的字段用空数组或 unknown; 必须包含 summary 与 confidence (0~1)。"
)


# ---------------------------------------------------------------------------
# Skill 模板
# ---------------------------------------------------------------------------
def load_skill_template(domain: str) -> str:
    """读取分型 Skill 模板; 文件缺失或为空时回退内置最小模板 (fail-soft)。"""
    try:
        path = _SKILL_DIR / f"{domain}.md"
        text = path.read_text(encoding="utf-8").strip()
        if text:
            return text
    except OSError as e:
        logger.warning("intel skill 模板缺失 %s: %s", domain, e)
    return _FALLBACK_TEMPLATE


# ---------------------------------------------------------------------------
# 引擎调用 + 结果解析
# ---------------------------------------------------------------------------
def _build_data_block(hotspot: Mapping[str, Any]) -> str:
    """用户消息里的「待提炼资讯」段 (不含 skill 模板正文)。

    命名会话路径专用: skill 模板已由 ``compose_system_prompt`` 作为 systemPrompt
    注入, 用户消息只放数据 —— 同一段文本注入两遍会白烧 token 并稀释指令权重。
    """
    summary = str(hotspot.get("summary") or "").strip()
    return (
        "## 待提炼资讯\n"
        f"标题: {hotspot.get('title') or ''}\n"
        f"来源: {hotspot.get('source') or ''}\n"
        f"链接: {hotspot.get('url') or ''}\n"
        f"摘要: {summary[:2000]}\n"
    )


def _build_prompt(template: str, hotspot: Mapping[str, Any]) -> str:
    return f"{template}\n\n" + _build_data_block(hotspot)


def _collect_texts(obj: Any, out: list[str]) -> None:
    """从引擎事件 payload 递归收集 assistant 文本候选 (词形容错)。"""
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in ("text", "content") and isinstance(value, str) and value.strip():
                out.append(value)
            else:
                _collect_texts(value, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_texts(item, out)


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """剥离 ```json 围栏后取首个平衡 ``{...}`` 并解析; 失败返回 None。"""
    cleaned = re.sub(r"```(?:json)?", "", text)
    start = cleaned.find("{")
    if start < 0:
        return None
    depth = 0
    in_str = False
    escaped = False
    for idx in range(start, len(cleaned)):
        ch = cleaned[idx]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    parsed = json.loads(cleaned[start : idx + 1])
                except ValueError:
                    return None
                return parsed if isinstance(parsed, dict) else None
    return None


def _parse_events(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    texts: list[str] = []
    for event in events:
        if isinstance(event, dict):
            _collect_texts(event.get("payload"), texts)
    for candidate in reversed(texts):
        parsed = _extract_json_object(candidate)
        if parsed is not None:
            return parsed
    return None


# 引擎是否「跑通并给出确定判定」与「引擎不可用需降级」是两回事:
# 引擎运行但判定非情报 (非 JSON / 超时 / 回显) → 直接返回 None, 不再降级;
# 引擎 gate 关闭 / 客户端建不起来 / EngineClientError → 返回该哨兵, 触发 ai_hub 回退。
_ENGINE_UNAVAILABLE = object()


def _agent_engine_enabled() -> bool:
    """Pi 引擎 gate 是否开启 (默认开; 关闭时提取链走 ai_hub 降级)。"""
    try:
        from backend.extensions import is_extension_enabled

        return bool(is_extension_enabled("agent_engine"))
    except Exception as e:  # gate 读取异常按未启用处理, 交给 ai_hub 兜底
        logger.warning("读取 agent_engine gate 失败, 按引擎不可用处理: %s", e)
        return False


def _engine_extract(
    hotspot: Mapping[str, Any],
    domain: str,
    *,
    client: Any | None = None,
    poll_interval: float = 1.0,
    max_polls: int = 60,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """引擎优先提取。返回 payload dict / None (引擎判定非情报) / _ENGINE_UNAVAILABLE。"""
    if not _agent_engine_enabled():
        return _ENGINE_UNAVAILABLE
    from backend.agent_engine.client import EngineClientError, client_from_config

    owns_client = client is None
    if client is None:
        try:
            client = client_from_config()
        except Exception as e:  # 配置缺失 → 引擎不可用, 触发 ai_hub 降级
            logger.warning("intel 引擎客户端创建失败 (%s), 转 ai_hub 降级", e)
            return _ENGINE_UNAVAILABLE
    try:
        # v0.9.0 V2 (v26): 接 sessions/skills 生产 —— 按 hotspot 建**命名会话**,
        # key 落 session-keys 索引 (可取证「这条情报是哪次会话出的」), skill 走
        # systemPrompt 注入 (会话级装配), 不再每次匿名新建丢上下文。
        # anchor = create_draft_from_hotspot 同款 hotspot.id (字典里真实存在且必填的字段)。
        anchor = str(hotspot.get("id") or "").strip()
        template = load_skill_template(domain)
        if anchor:
            # v0.11.0 卡 A: 纯文本提取不需要工具 → 会话声明 tools=[] (零工具, 走无工具通道)
            created = client.use_session(f"intel:{anchor}", "intel", skill=domain, tools=[])
            session_id = str(created.get("session_id") or "")
            # 注入去重取舍: skill 正文命中 → 它已在 systemPrompt 里, 用户消息只放数据;
            # skill 未命中 (load_skill → None, 例如 md 缺失) → systemPrompt 里没有口径,
            # 维持旧行为把模板随 prompt 下发, 否则引擎拿不到提取规则。
            from backend.agent_engine.skills import load_skill

            skill_injected = load_skill(domain) is not None
            prompt = (_build_data_block(hotspot) if skill_injected
                      else _build_prompt(template, hotspot))
        else:
            # 退化路径 (调用方没给 id): 不记 key 的匿名会话, 语义与 v0.8.11 一致 ——
            # 宁可丢会话连续性, 也不用一个编造的 key 污染索引。
            logger.warning("hotspot 无 id, 退化匿名会话 (不落 session key 索引)")
            created = client.create_session("intel", tools=[])
            session_id = created["id"]
            prompt = _build_prompt(template, hotspot)
        client.send_prompt(session_id, prompt)
        for _ in range(max_polls):
            sleep(poll_interval)
            session = client.get_session(session_id)
            if session.get("status") != "running":
                if session.get("status") == "error":
                    logger.warning("intel 会话 %s 引擎报错, 本次不产情报", session_id)
                    return None
                return _parse_events(session.get("events") or [])
        logger.warning("intel 会话 %s 轮询超时 (>%ss), 本次不产情报", session_id, poll_interval * max_polls)
        return None
    except EngineClientError as e:  # 引擎不可达 → 降级 (B2 / R2 可见降级路径)
        logger.warning("intel 引擎调用失败 (%s), 转 ai_hub 降级", e)
        return _ENGINE_UNAVAILABLE
    except Exception as e:  # 防御: 契约漂移 / 形状异常按引擎不可用降级
        logger.warning("intel 引擎提取异常 (%s), 转 ai_hub 降级", e)
        return _ENGINE_UNAVAILABLE
    finally:
        if owns_client and client is not None:
            try:
                client.close()
            except Exception:  # noqa: S110  # finally 中 close 失败不影响降级结果返回
                pass


def _ai_hub_extract(hotspot: Mapping[str, Any], domain: str) -> dict[str, Any] | None:
    """ai_hub 直调降级路径: 复用同模板 / prompt / JSON 解析, 与引擎结果同构。

    仅由 ``extract_payload`` 在「引擎不可用」时调用 (R2: 可见降级)。ai_hub
    不可用 / 输出非 JSON 一律返回 None (fail-open, 不写半截数据)。
    """
    logger.warning(
        "intel 提取降级 ai_hub (agent_engine 关闭或不可用): domain=%s", domain
    )
    try:
        from backend.services.ai_hub.service import ai_service

        prompt = _build_prompt(load_skill_template(domain), hotspot)
        raw = asyncio.run(
            ai_service.generate_text(
                messages=[{"role": "user", "content": prompt}],
                task="intel_extraction",
                max_tokens=2000,
                temperature=0.2,
            )
        )
    except Exception as e:
        logger.warning("intel ai_hub 降级调用失败 (%s), 本次不产情报", e)
        return None
    return _extract_json_object(raw or "") if raw else None


def extract_payload(
    hotspot: Mapping[str, Any],
    domain: str,
    *,
    client: Any | None = None,
    poll_interval: float = 1.0,
    max_polls: int = 60,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any] | None:
    """提取分型 payload: 引擎优先, 引擎不可用时降级 ai_hub (B2 / R2)。

    引擎**跑通**但未产出有效情报 (非 JSON / 超时 / 回显) → 返回 None (不再降级);
    引擎 gate 关闭 / 不可达 → 走 ai_hub 直调并记一次 warn。两路皆失败返回 None。
    """
    outcome = _engine_extract(
        hotspot, domain, client=client, poll_interval=poll_interval,
        max_polls=max_polls, sleep=sleep,
    )
    if outcome is _ENGINE_UNAVAILABLE:
        return _ai_hub_extract(hotspot, domain)
    return outcome


# ---------------------------------------------------------------------------
# 实体校验
# ---------------------------------------------------------------------------
def _clean_list(value: Any, check: Callable[[Any], bool], label: str, reasons: list[str]) -> list[str]:
    if not isinstance(value, list):
        return []
    kept: list[str] = []
    dropped = 0
    for entry in value:
        if isinstance(entry, str) and check(entry.strip()):
            kept.append(entry.strip())
        else:
            dropped += 1
    if dropped:
        reasons.append(f"剔除非法规格 {label} {dropped} 项")
    return kept


def validate_entities(domain: str, payload: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """按分型剔除不合规实体; 返回 (清洗后 payload, 剔除理由列表)。"""
    cleaned = dict(payload)
    reasons: list[str] = []
    if domain == IntelDomain.VULNERABILITY.value:
        cleaned["cve_ids"] = _clean_list(
            payload.get("cve_ids"), lambda s: bool(_CVE_RE.match(s)), "CVE", reasons
        )
    elif domain == IntelDomain.THREAT_INTEL.value:
        cleaned["ttps"] = _clean_list(
            payload.get("ttps"), lambda s: bool(_ATTACK_RE.match(s)), "ATT&CK", reasons
        )
        iocs = []
        dropped = 0
        for ioc in payload.get("iocs") or []:
            if (
                isinstance(ioc, dict)
                and str(ioc.get("type", "")).lower() in _IOC_TYPES
                and isinstance(ioc.get("value"), str)
                and ioc["value"].strip()
            ):
                iocs.append({"type": str(ioc["type"]).lower(), "value": ioc["value"].strip()})
            else:
                dropped += 1
        if dropped:
            reasons.append(f"剔除非法规格 IOC {dropped} 项")
        cleaned["iocs"] = iocs
    elif domain == IntelDomain.COMPLIANCE_REGULATORY.value:
        cleaned["effective_dates"] = _clean_list(
            payload.get("effective_dates"), lambda s: bool(_DATE_RE.match(s)), "生效日期", reasons
        )
    return cleaned, reasons


# ---------------------------------------------------------------------------
# 行 ↔ dict
# ---------------------------------------------------------------------------
def _to_dict(row: Any) -> dict[str, Any]:
    item = dict(row)
    for key in ("hotspot_ids", "payload", "match_reasons"):
        raw = item.get(key)
        try:
            item[key] = json.loads(raw) if raw else ({} if key == "payload" else [])
        except ValueError:
            item[key] = {} if key == "payload" else []
    return item


def _clamp_confidence(value: Any) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, num))


# ---------------------------------------------------------------------------
# 写路径
# ---------------------------------------------------------------------------
_TEMPLATE_ECHO_HINTS = (
    "一句话", "（≤80", "(≤80", "只输出", "请输出", "请只输出", "输出格式",
    "按以下格式", "字段说明", "占位", "请填写", "示例：", "placeholder",
    "TODO", "{{", "<%",
)


def _looks_like_template_echo(payload: dict[str, Any]) -> bool:
    """模型原样回显技能模板提示词 (而非真实情报) 时判提取失败。

    最小判定: 任一字符串字段极短 (<48 字) 且含指令性提示词。刻意不收裸
    "json"/"schema" 等词 — 它们会误杀 "Fastjson 反序列化致 RCE" 这类真实
    短摘要 (复核实证)。模板整段回显若无法解析为 JSON, 已由 extract_payload
    的解析失败 → None 兜底; 若被包成合法 JSON 且落入短字段, 则由本函数拦截。
    """
    for value in payload.values():
        if not isinstance(value, str):
            continue
        text = value.strip()
        if text and len(text) < 48 and any(hint in text for hint in _TEMPLATE_ECHO_HINTS):
            return True
    return False


def create_draft_from_hotspot(
    hotspot: Mapping[str, Any],
    *,
    repo: IntelRepository | None = None,
    client: Any | None = None,
    poll_interval: float = 1.0,
    max_polls: int = 60,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any] | None:
    """从一条资讯提取情报草案; 非四域 / 已存在 / 提取失败均返回 None。"""
    repo = repo or IntelRepository()
    domain = str(hotspot.get("intel_domain") or "other")
    if domain not in _INTEL_DOMAINS:
        return None
    anchor = str(hotspot.get("id") or "")
    if not anchor or repo.exists_for_anchor(anchor):
        return None

    payload = extract_payload(
        hotspot, domain, client=client, poll_interval=poll_interval, max_polls=max_polls, sleep=sleep
    )
    if not payload:
        return None
    if _looks_like_template_echo(payload):
        logger.warning("intel 提取回显模板提示词, 判失败 anchor=%s domain=%s", anchor, domain)
        return None
    cleaned, reasons = validate_entities(domain, payload)
    reasons.append("画像未配置（P4 前无 match 依据）")
    item_id = uuid.uuid4().hex
    repo.insert(
        {
            "id": item_id,
            "intel_domain": domain,
            "item_type": domain,
            "anchor_hotspot_id": anchor,
            "hotspot_ids": [anchor],
            "payload": cleaned,
            "confidence": _clamp_confidence(cleaned.get("confidence")),
            "match_score": 0.0,
            "match_reasons": reasons,
            "status": IntelItemStatus.DRAFT.value,
            "created_by": IntelItemCreatedBy.AGENT.value,
        }
    )
    row = repo.get(item_id)
    return _to_dict(row) if row else None


def create_manual(
    *,
    intel_domain: str,
    anchor_hotspot_id: str,
    payload: dict[str, Any],
    item_type: str | None = None,
    confidence: float | None = None,
    repo: IntelRepository | None = None,
) -> dict[str, Any]:
    """人工创建情报草案 (created_by=human); 不依赖引擎。"""
    repo = repo or IntelRepository()
    domain = IntelDomain.from_str(intel_domain)
    if domain.value not in _INTEL_DOMAINS:
        raise InvalidParamException("other 域不能创建情报")
    if not anchor_hotspot_id or not anchor_hotspot_id.strip():
        raise InvalidParamException("anchor_hotspot_id 不能为空")
    if not isinstance(payload, dict) or not payload:
        raise InvalidParamException("payload 必须是非空 JSON 对象")
    itype = IntelItemType.from_str(item_type) if item_type else IntelItemType(domain.value)
    if repo.exists_for_anchor(anchor_hotspot_id.strip()):
        raise ConflictException(f"锚点资讯 {anchor_hotspot_id} 已有情报")
    cleaned, reasons = validate_entities(domain.value, payload)
    reasons.append("人工创建（无匹配画像）")
    item_id = uuid.uuid4().hex
    repo.insert(
        {
            "id": item_id,
            "intel_domain": domain.value,
            "item_type": itype.value,
            "anchor_hotspot_id": anchor_hotspot_id.strip(),
            "hotspot_ids": [anchor_hotspot_id.strip()],
            "payload": cleaned,
            "confidence": _clamp_confidence(
                confidence if confidence is not None else cleaned.get("confidence")
            ),
            "match_score": 0.0,
            "match_reasons": reasons,
            "status": IntelItemStatus.DRAFT.value,
            "created_by": IntelItemCreatedBy.HUMAN.value,
        }
    )
    row = repo.get(item_id)
    if row is None:  # 理论不可达, fail loud
        raise NotFoundException(f"创建后读取失败: {item_id}")
    return _to_dict(row)


def _require_draft(repo: IntelRepository, item_id: str) -> Any:
    row = repo.get(item_id)
    if row is None:
        raise NotFoundException(f"情报 {item_id} 不存在")
    if row["status"] != IntelItemStatus.DRAFT.value:
        raise ConflictException(f"情报 {item_id} 当前状态 {row['status']} 不可变更")
    return row


def confirm(
    item_id: str, *, repo: IntelRepository | None = None,
    source: str = "human",
) -> dict[str, Any]:
    """草案确认 (draft → confirmed)。

    v0.11.0 FR-4: ``source`` 落 status_source 留痕 —— 提取 tick 传 "auto",
    API 人工路径默认 "human"; 「循环日只认人工」(PRD §7 口径) 与
    revert 守卫都以此列为准。
    """
    repo = repo or IntelRepository()
    _require_draft(repo, item_id)
    repo.update_status(
        item_id, IntelItemStatus.CONFIRMED.value, status_source=source)
    row = repo.get(item_id)
    if row is None:
        raise NotFoundException(f"情报 {item_id} 不存在")
    return _to_dict(row)


def revert_auto(
    item_id: str, *, repo: IntelRepository | None = None,
) -> dict[str, Any]:
    """v0.11.0 FR-4「回退人工」: auto 确认的 confirmed 行退回 draft。

    仅 ``status='confirmed' AND status_source='auto'`` 可回退 (demo :347-352
    状态机); 人工确认 / 存量 NULL 行 409 —— 人工动作不可被机器撤销。
    回退后 status_source 落 'human': 该次回退本身就是人工研判动作。
    """
    repo = repo or IntelRepository()
    row = repo.get(item_id)
    if row is None:
        raise NotFoundException(f"情报 {item_id} 不存在")
    if row["status"] != IntelItemStatus.CONFIRMED.value or row["status_source"] != "auto":
        raise ConflictException(
            f"情报 {item_id} 非自动确认行 "
            f"(status={row['status']}, source={row['status_source']}), 仅 auto 可回退"
        )
    repo.update_status(item_id, IntelItemStatus.DRAFT.value, status_source="human")
    updated = repo.get(item_id)
    if updated is None:
        raise NotFoundException(f"情报 {item_id} 不存在")
    return _to_dict(updated)


def reject(
    item_id: str,
    reason: str | None = None,
    *,
    repo: IntelRepository | None = None,
    interest: Any | None = None,
    source: str = "human",
) -> dict[str, Any]:
    """驳回草案; 对锚点资讯记 interest dislike (负反馈, 失败仅 warning)。

    v0.8.12 FR-P0-08: 联动引用该情报的非 dismissed 建议转 dismissed (留痕
    ``intel_rejected``, 闭合 E-10); 联动失败 fail-soft, 不回滚情报驳回本身。
    """
    repo = repo or IntelRepository()
    row = _require_draft(repo, item_id)
    repo.update_status(
        item_id, IntelItemStatus.REJECTED.value,
        (reason or "").strip() or None, status_source=source)
    try:
        from backend.services.interest_engine_service import InterestEngineService

        engine = interest or InterestEngineService()
        for hotspot_id in json.loads(row["hotspot_ids"] or "[]"):
            engine.record_signal(hotspot_id, "dislike")
    except Exception as e:
        logger.warning("intel 驳回负反馈记录失败 (%s): %s", item_id, e)
    # FR-P0-08 (E-10): 驳回后不得再展示「依据已驳回情报的建议」—— 已发生缺陷,
    # 无联动时 draft/confirmed 建议会一直挂在待审队列里误导决策。
    try:
        from backend.services import advice_service

        advice_service.dismiss_for_intel(item_id)
    except Exception as e:
        logger.warning("intel 驳回联动建议失败 (%s): %s", item_id, e)
    updated = repo.get(item_id)
    if updated is None:
        raise NotFoundException(f"情报 {item_id} 不存在")
    return _to_dict(updated)


def archive(
    item_id: str,
    reason: str | None = None,
    *,
    repo: IntelRepository | None = None,
    source: str = "human",
) -> dict[str, Any]:
    """过期草案降级为 archived (v0.9.0 V1-4 draft 积压清理)。

    与 ``reject`` 的三点差异是**刻意**的, 不是漏写:
      1. 不记 dislike 负反馈 —— 自动过期 ≠ 用户否定, 写入会污染兴趣回路 (K3);
      2. 不联动 dismiss 建议 —— 建议只消费 confirmed 情报, draft 本就无下游;
      3. 不计入人工驳回 —— K4/K1 的人工干预口径必须只反映真实人工动作,
         不能被自动 sweep 稀释 (PRD §3.3 指标口径)。
    ``reject_reason`` 列复用为「降级原因」留痕 (列名历史包袱, 语义按状态区分)。
    """
    repo = repo or IntelRepository()
    _require_draft(repo, item_id)
    repo.update_status(
        item_id, IntelItemStatus.ARCHIVED.value, (reason or "").strip() or None,
        status_source=source,
    )
    updated = repo.get(item_id)
    if updated is None:
        raise NotFoundException(f"情报 {item_id} 不存在")
    return _to_dict(updated)


def update_payload(
    item_id: str, payload: dict[str, Any], *, repo: IntelRepository | None = None
) -> dict[str, Any]:
    """修正草案 payload (仅 draft); 重新做实体校验。"""
    repo = repo or IntelRepository()
    row = _require_draft(repo, item_id)
    if not isinstance(payload, dict) or not payload:
        raise InvalidParamException("payload 必须是非空 JSON 对象")
    cleaned, reasons = validate_entities(row["intel_domain"], payload)
    reasons.append("人工修正（无匹配画像）")
    repo.update_payload(
        item_id,
        cleaned,
        confidence=_clamp_confidence(cleaned.get("confidence")),
        match_reasons=reasons,
    )
    updated = repo.get(item_id)
    if updated is None:
        raise NotFoundException(f"情报 {item_id} 不存在")
    return _to_dict(updated)


def list_items(
    *,
    status: str | None = None,
    intel_domain: str | None = None,
    limit: int = 50,
    offset: int = 0,
    repo: IntelRepository | None = None,
) -> dict[str, Any]:
    """列表 + 计数; status/domain 幂等校验, 非法值抛 InvalidParamException。"""
    repo = repo or IntelRepository()
    if status is not None:
        status = IntelItemStatus.from_str(status).value
    if intel_domain is not None:
        intel_domain = IntelDomain.from_str(intel_domain).value
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))
    rows = repo.list_items(status=status, intel_domain=intel_domain, limit=limit, offset=offset)
    counts: dict[str, dict[str, int]] = {}
    for row in repo.count_by_status_domain():
        counts.setdefault(row["status"], {})[row["intel_domain"]] = row["cnt"]
    return {"items": [_to_dict(r) for r in rows], "counts": counts}


def get_item(item_id: str, *, repo: IntelRepository | None = None) -> dict[str, Any]:
    """单条读取 (v0.11.0 FR-8 builtin_fetch 只读面); 不存在抛 NotFoundException。"""
    repo = repo or IntelRepository()
    row = repo.get(item_id)
    if row is None:
        raise NotFoundException(f"情报 {item_id} 不存在")
    return _to_dict(row)


def list_hotspot_candidates(
    *, since_iso: str, limit: int = 10, repo: IntelRepository | None = None
) -> list[dict[str, Any]]:
    """近窗口内属于四域且尚无情报的资讯 (供提取 job 消费)。"""
    repo = repo or IntelRepository()
    return [dict(r) for r in repo.list_hotspot_candidates(since_iso, limit)]


__all__ = [
    "confirm",
    "create_draft_from_hotspot",
    "create_manual",
    "extract_payload",
    "list_hotspot_candidates",
    "list_items",
    "load_skill_template",
    "reject",
    "update_payload",
    "validate_entities",
]