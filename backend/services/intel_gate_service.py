"""资讯准入闸门 + 分阶段加工 (DEV-0532, 设计见
``docs/audit/MULTI_MODEL_STAGING_GATE_2026-12-08.md``)。

第一性原理: 工作台的价值不是「收录了多少资讯」, 而是「读者愿意看的比例」。
旧链路只有一条宽判据 (「与安全/AI/技术相关」) → 消费电子导购全部放行, 过滤
靠事后打标, 于是 ``hotspots`` 里 81% 落在 ``intel_domain='other'``。

本服务把「值不值得看」与「说了什么 / 对我有什么用」拆成三个独立角色:

- S1 ``gate_verdict``: 单点闸门, 只回答 allow / reject + 角色契合度。
- S2 ``enrich_struct``: 结构化提炼 (标题中文化 / 摘要 / 要点 / 实体 / 严重度 / 标签)。
- S3 ``enrich_brief``: 面向读者的导读 (说什么 + 对我有什么用 + 可做什么)。

为什么闸门串行、加工并发: 闸门是加工的前置条件 (reject 的条目不该浪费两次调用);
一旦通过, S2 与 S3 互不依赖 → 并发。

失败语义 (与采集热路径刻意不同):
- 采集侧 ``semantic_verdict`` 是 fail-open (不能阻塞采集线程);
- 本服务是批处理, 闸门失败落 ``gate_status='error'`` 让下一轮重试, **不放行**,
  避免「模型挂了 → 噪声全进」。
- S2/S3 单路失败只降级为 ``partial``, 保留另一路的可用产物。
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.repository.db import get_connection

logger = logging.getLogger(__name__)

# ── 闸门 prompt (判据写死, 不做「相关就留」) ─────────────────────────────
GATE_PROMPT = """你是资讯准入闸门。读者画像: 网络安全从业者, 同时是独立开发者(vibe coding)。

allow 条件 (必须满足其一, 且有实质信息):
A 安全: 漏洞/CVE/攻击/勒索/威胁情报/数据泄露/安全治理/合规/攻防技术/安全研究/安全产品能力变化
B AI与开发: 模型或工具的能力变化、工程实践、开源项目发布、开发者生态重大变化、AI 治理与安全

reject 条件 (命中任一):
消费电子导购与价格 / 手机或硬件外观配色 / 家电 / 汽车房产 / 娱乐影视游戏 /
招聘招生 / 促销活动 / 纯财报股价与融资 / 生活百科 / 企业公关稿 / 与安全或开发无关的行业动态

显式反例 (必须 reject):
- 含 "AI" 字样但本质是硬件导购 (如「XX 笔记本 AI 算力 60 TOPS, 5899 元」)
- 含 "安全" 字样但本质是产品营销 (如「XX 防火墙获评行业首选」)

条目:
标题: {title}
来源: {source}
摘要: {summary}

只输出 JSON, 不要解释:
{{"verdict":"allow"或"reject","role_fit":0到5的整数,"topic":"安全"或"AI开发"或"其他","reason":"20字内理由"}}"""

# ── 结构化提炼 prompt ────────────────────────────────────────────────
STRUCT_PROMPT = """你是安全情报结构化提炼器。只依据给定资讯, 不臆造, 不补充原文没有的事实。

输出 JSON:
{{"title_zh":"中文标题, 不超过40字",
"summary":"三句话以内的摘要, 说清发生了什么",
"key_points":["3到5条要点, 每条不超过40字"],
"topic":"安全"或"AI开发",
"severity":"critical"或"high"或"medium"或"low"或"info",
"entities":{{"cve":[],"product":[],"company":[],"attack_type":[]}},
"tags":["3到6个标签"],
"confidence":0到1之间的小数}}

资讯:
标题: {title}
来源: {source}
摘要: {summary}"""

# ── 导读 prompt (对读者说话, 不是复述) ────────────────────────────────
BRIEF_PROMPT = """你是资深安全编辑, 给同行写导读。

用 80 到 140 字中文, 回答三件事:
1. 这条资讯说了什么 (一句)
2. 对安全从业者或独立开发者意味着什么 (一句)
3. 可以做什么 (一句, 具体动作)

不要重复标题原句, 不要用 Markdown, 不要客套话。

资讯:
标题: {title}
来源: {source}
摘要: {summary}"""

_ALLOW = "allow"
_REJECT = "reject"
_TOPICS = ("安全", "AI开发", "其他")
_SEVERITIES = ("critical", "high", "medium", "low", "info")

# 单进程并发上限: agnes 3.0 系列实测高并发可用 (2026-12-08 agnes-3.0-pro 10 并发
# 10/10; 2026-12-19 切 agnes-3.0-flash), 但保守取 3, 避免与调度器其它任务
# (采集/摘要) 叠加后把额度打满。
_SEM = asyncio.Semaphore(3)

# 批次互斥: 手动 ``POST /run`` 与每 10 分钟的 ``intel_gate`` job 会同时存在。
# claim_* 只做 SELECT, 领取与落库之间没有原子性 —— 两条批次并发会领到同一批
# 条目, 各调一次模型 (重复计费) 且后写覆盖先写。用非阻塞锁让后来者直接空跑:
# 返回 0 条, 下一轮再来, 不会排队堆积。
_BATCH_LOCK = asyncio.Lock()

# 租约: 超过该时长仍 processing → 视为进程中断, 可被下一轮重新领取
LEASE_TIMEOUT = timedelta(minutes=10)

# 默认领取窗口: 自动调度只处理近 7 天的资讯, 超窗存量单列为 backlog,
# 需手动传 window_hours 或显式清仓才会产生调用费用。
DEFAULT_WINDOW_HOURS = 168


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _clip(text: Any, limit: int) -> str:
    return str(text or "").strip()[:limit]


def _extract_json(raw: str) -> dict[str, Any] | None:
    """从模型输出里取第一个平衡的 JSON 对象 (容忍 ```json 围栏与前后废话)。"""
    cleaned = re.sub(r"```(?:json)?", "", raw or "")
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
                    data = json.loads(cleaned[start:idx + 1])
                except ValueError:
                    return None
                return data if isinstance(data, dict) else None
    return None


def _task_knob(task: str, field: str, default: Any) -> Any:
    """读 ``config/llm.yaml`` 的 ``task_overrides[task][field]``。

    复核 B-0532 §6: ai_hub 的 ``generate`` 只透传调用点给的 max_tokens /
    temperature, 不读 task_overrides —— 于是 yaml 里写的值全是死配置
    (如 ``enrich_brief.temperature: 0.3`` 实际恒为 0.0)。这里让本服务
    成为 override 的消费点, yaml 写什么就发什么。
    """
    try:
        from backend.services.ai_hub import llm_service

        cfg = llm_service._config
        overrides = getattr(cfg, "task_overrides", None) or {}
        ov = overrides.get(task)
        if ov is None:
            return default
        value = getattr(ov, field, None)
        return default if value is None else value
    except Exception:
        return default


async def _call(prompt: str, task: str, max_tokens: int | None = None) -> tuple[str, str]:
    """走 ai_hub 单出口; 返回 (raw_text, error)。error 非空表示本路失败。"""
    from backend.services.ai_hub import llm_service

    try:
        async with _SEM:
            raw = await llm_service.generate(
                prompt, task=task,
                max_tokens=max_tokens if max_tokens is not None
                else _task_knob(task, "max_tokens", None),
                temperature=_task_knob(task, "temperature", None),
            )
    except Exception as exc:  # provider 全挂 / 超时 / 熔断
        return "", f"{type(exc).__name__}: {exc}"[:200]
    if not (raw or "").strip():
        return "", "empty_response"
    return raw, ""


# ── S1 闸门 ──────────────────────────────────────────────────────────
async def judge_one(row: dict[str, Any]) -> dict[str, Any]:
    """对单条资讯跑闸门; 返回可直接写库的字段 (不含 DB 操作)。"""
    prompt = GATE_PROMPT.format(
        title=_clip(row.get("title"), 200),
        source=_clip(row.get("source"), 60),
        summary=_clip(row.get("summary"), 1500) or "(无摘要)",
    )
    raw, err = await _call(prompt, "gate_verdict", max_tokens=200)
    if err:
        return {"gate_status": "error", "gate_reason": err}
    data = _extract_json(raw)
    if data is None:
        return {"gate_status": "error", "gate_reason": "parse_failed"}
    verdict = str(data.get("verdict", "")).strip().lower()
    if verdict not in (_ALLOW, _REJECT):
        return {"gate_status": "error", "gate_reason": f"bad_verdict:{verdict[:20]}"}
    topic = str(data.get("topic", "")).strip()
    try:
        role_fit = max(0.0, min(5.0, float(data.get("role_fit"))))
    except (TypeError, ValueError):
        role_fit = None
    return {
        "gate_status": "allowed" if verdict == _ALLOW else "rejected",
        "gate_verdict": verdict,
        "gate_model": _resolve_model_name("gate_verdict"),
        "gate_reason": _clip(data.get("reason"), 120),
        "gate_role_fit": role_fit,
        "gate_topic": topic if topic in _TOPICS else "其他",
    }


def _resolve_model_name(task: str) -> str:
    """记录实际模型名 (审计/复盘用); 解析失败返回空串, 不影响主流程。"""
    try:
        from backend.services.ai_hub import llm_service
        routed = llm_service.resolve_provider_for_task(task)
        return f"{routed[0]}/{routed[1]}" if routed else ""
    except Exception:
        return ""


# ── S2 结构化 ────────────────────────────────────────────────────────
def _normalise_struct(data: dict[str, Any]) -> dict[str, Any]:
    """收窄模型输出到稳定字段, 避免脏 JSON 直接进库。"""
    def _list(key: str, limit: int, item_limit: int) -> list[str]:
        raw = data.get(key)
        if not isinstance(raw, list):
            return []
        out = []
        for entry in raw:
            if isinstance(entry, str) and entry.strip():
                out.append(entry.strip()[:item_limit])
            if len(out) >= limit:
                break
        return out

    entities_raw = data.get("entities")
    entities: dict[str, list[str]] = {}
    if isinstance(entities_raw, dict):
        for key in ("cve", "product", "company", "attack_type"):
            values = entities_raw.get(key)
            if isinstance(values, list):
                entities[key] = [
                    str(v).strip()[:80] for v in values
                    if isinstance(v, str) and str(v).strip()
                ][:10]
            else:
                entities[key] = []

    severity = str(data.get("severity", "")).strip().lower()
    topic = str(data.get("topic", "")).strip()
    try:
        confidence = max(0.0, min(1.0, float(data.get("confidence"))))
    except (TypeError, ValueError):
        confidence = 0.0

    return {
        "title_zh": _clip(data.get("title_zh"), 80),
        "summary": _clip(data.get("summary"), 400),
        "key_points": _list("key_points", 5, 80),
        "topic": topic if topic in _TOPICS else "其他",
        "severity": severity if severity in _SEVERITIES else "info",
        "entities": entities,
        "tags": _list("tags", 6, 24),
        "confidence": confidence,
    }


async def structure_one(row: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
    prompt = STRUCT_PROMPT.format(
        title=_clip(row.get("title"), 200),
        source=_clip(row.get("source"), 60),
        summary=_clip(row.get("summary"), 2000) or "(无摘要)",
    )
    raw, err = await _call(prompt, "enrich_struct", max_tokens=900)
    if err:
        return None, err
    data = _extract_json(raw)
    if data is None:
        return None, "parse_failed"
    # 复核 B-0532 §2: 模型吐出 {} 时 _normalise_struct 会补成全空字段, 若直接
    # 返回会被 enrich_one 判成 ready —— 变成「没内容也算加工成功」。这里要求
    # 至少有一条实质内容 (中文标题/摘要/要点) 才认为结构化成功。
    if not (
        str(data.get("title_zh") or "").strip()
        or str(data.get("summary") or "").strip()
        or (isinstance(data.get("key_points"), list) and any(
            isinstance(p, str) and p.strip() for p in data["key_points"]
        ))
    ):
        return None, "empty_struct"
    return _normalise_struct(data), ""


# ── S3 导读 ──────────────────────────────────────────────────────────
async def brief_one(row: dict[str, Any]) -> tuple[str | None, str]:
    prompt = BRIEF_PROMPT.format(
        title=_clip(row.get("title"), 200),
        source=_clip(row.get("source"), 60),
        summary=_clip(row.get("summary"), 1500) or "(无摘要)",
    )
    raw, err = await _call(prompt, "enrich_brief", max_tokens=400)
    if err:
        return None, err
    text = re.sub(r"^#+\s*", "", raw.strip())
    text = _clip(text, 600)
    return (text or None), ("" if text else "empty_brief")


# ── 合流: S2 + S3 并发, 单路失败降级 ──────────────────────────────────
async def enrich_one(row: dict[str, Any]) -> dict[str, Any]:
    """对单条已通过闸门的资讯并发跑 S2/S3; 返回写库字段 (不碰 DB)。"""
    (struct, struct_err), (brief, brief_err) = await asyncio.gather(
        structure_one(row), brief_one(row),
    )
    errors = {}
    if struct_err:
        errors["struct"] = struct_err
    if brief_err:
        errors["brief"] = brief_err
    if struct and brief:
        status = "ready"
    elif struct or brief:
        status = "partial"
    else:
        status = "failed"
    return {
        "enrich_status": status,
        "enrich_payload": json.dumps(struct, ensure_ascii=False) if struct else None,
        "enrich_brief": brief,
        "enrich_errors": json.dumps(errors, ensure_ascii=False) if errors else None,
    }


# ── DB 读写 ──────────────────────────────────────────────────────────
_SELECT_COLS = "id, title, summary, source"


def claim_batch(limit: int, *, window_hours: int | None = 168) -> list[dict[str, Any]]:
    """领取一批待判别资讯 (gate_status='pending' 或 'error')。

    只取有标题的近期行; ``error`` 也重试 (模型抖动/限流恢复后自动补判)。

    ``window_hours=None`` = 不限时间 (存量清仓用, 会真实产生模型调用费用)。
    ``pipeline_counts`` 会把超窗存量单列为 ``backlog``, 避免「待判别数字永不
    下降」的错觉 (复核 B-0532 §1a: 实测 9186/10877 超窗)。
    """
    conn = get_connection()
    sql = (
        f"SELECT {_SELECT_COLS} FROM hotspots "
        "WHERE gate_status IN ('pending', 'error') "
        "  AND title != '' "
    )
    params: list[Any] = []
    if window_hours is not None:
        sql += "  AND COALESCE(ingested_at, published_at, fetched_at) >= ? "
        params.append(_iso(_utcnow() - timedelta(hours=window_hours)))
    sql += "ORDER BY COALESCE(ingested_at, published_at, fetched_at) DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def claim_enrich_batch(
    limit: int, *, window_hours: int | None = 168,
) -> list[dict[str, Any]]:
    """领取一批闸门已通过、待加工的资讯 (含租约过期的 processing)。

    窗口语义同 ``claim_batch``: ``None`` = 不限时间。
    """
    conn = get_connection()
    expired = _iso(_utcnow() - LEASE_TIMEOUT)
    sql = (
        f"SELECT {_SELECT_COLS} FROM hotspots "
        "WHERE gate_status = 'allowed' "
        "  AND title != '' "
        "  AND ("
        "    enrich_status IN ('pending', 'failed') "
        "    OR (enrich_status = 'processing' AND COALESCE(enrich_leased_at, '') < ?)"
        "  ) "
    )
    params: list[Any] = [expired]
    if window_hours is not None:
        sql += "  AND COALESCE(ingested_at, published_at, fetched_at) >= ? "
        params.append(_iso(_utcnow() - timedelta(hours=window_hours)))
    sql += "ORDER BY COALESCE(ingested_at, published_at, fetched_at) DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


_GATE_WRITE_COLS = (
    "gate_status", "gate_verdict", "gate_model",
    "gate_reason", "gate_role_fit", "gate_topic",
)
_ENRICH_WRITE_COLS = (
    "enrich_status", "enrich_payload", "enrich_brief", "enrich_errors",
)


def save_gate(hotspot_id: str, fields: dict[str, Any]) -> None:
    """落闸门结果; rejected 同步 is_hidden=1 (打标隐藏, 不删行, 可回溯)。"""
    conn = get_connection()
    sets = [f"{col} = ?" for col in _GATE_WRITE_COLS]
    params: list[Any] = [fields.get(col) for col in _GATE_WRITE_COLS]
    sets.append("gate_at = ?")
    params.append(_iso(_utcnow()))
    if fields.get("gate_status") == "rejected":
        sets.append("is_hidden = 1")
    # 刻意**不**在 allowed 时把 is_hidden 置 0: 该列还被质量检查/semantic_reject
    # 等其它路径写, 闸门放行不等于「其它检查也通过」, 复位会掩盖真实隐藏原因。
    params.append(hotspot_id)
    conn.execute(
        f"UPDATE hotspots SET {', '.join(sets)} WHERE id = ?", params,
    )
    conn.commit()


def mark_enrich_processing(hotspot_id: str) -> None:
    """抢占加工权 (租约): 写 processing + 租约时间 + attempt+1。"""
    conn = get_connection()
    conn.execute(
        "UPDATE hotspots SET enrich_status = 'processing', "
        "enrich_leased_at = ?, enrich_attempt = enrich_attempt + 1 WHERE id = ?",
        (_iso(_utcnow()), hotspot_id),
    )
    conn.commit()


def save_enrich(hotspot_id: str, fields: dict[str, Any]) -> None:
    conn = get_connection()
    sets = [f"{col} = ?" for col in _ENRICH_WRITE_COLS]
    params: list[Any] = [fields.get(col) for col in _ENRICH_WRITE_COLS]
    sets.append("enrich_at = ?")
    params.append(_iso(_utcnow()))
    sets.append("enrich_leased_at = NULL")
    params.append(hotspot_id)
    conn.execute(
        f"UPDATE hotspots SET {', '.join(sets)} WHERE id = ?", params,
    )
    conn.commit()


# ── 批量入口 (供 scheduler job / 脚本调用) ─────────────────────────────
async def run_gate_batch(
    limit: int = 20, *, window_hours: int | None = DEFAULT_WINDOW_HOURS,
) -> dict[str, int]:
    """跑一批闸门。返回 {claimed, allowed, rejected, error, skipped}。

    ``skipped``: 1 = 有另一批次在跑, 本批让行 (不是"没有新资讯"); 0 = 正常跑。
    调用方据此区分「队列真空」与「被让行」, 否则前端会把让行显示成「0 条」。
    """
    if _BATCH_LOCK.locked():
        logger.info("gate batch skipped: another batch is running")
        return {"claimed": 0, "allowed": 0, "rejected": 0, "error": 0, "skipped": 1}
    async with _BATCH_LOCK:
        return await _run_gate_batch_locked(limit, window_hours=window_hours)


async def _run_gate_batch_locked(
    limit: int, *, window_hours: int | None,
) -> dict[str, int]:
    rows = await asyncio.to_thread(claim_batch, limit, window_hours=window_hours)
    stats = {"claimed": len(rows), "allowed": 0, "rejected": 0, "error": 0, "skipped": 0}
    if not rows:
        return stats
    results = await asyncio.gather(*[judge_one(row) for row in rows])
    for row, fields in zip(rows, results, strict=True):
        await asyncio.to_thread(save_gate, row["id"], fields)
        status = fields.get("gate_status")
        if status in stats:
            stats[status] += 1
    logger.info(
        "gate batch: claimed=%d allowed=%d rejected=%d error=%d",
        stats["claimed"], stats["allowed"], stats["rejected"], stats["error"],
    )
    return stats


async def run_enrich_batch(
    limit: int = 8, *, window_hours: int | None = DEFAULT_WINDOW_HOURS,
) -> dict[str, int]:
    """跑一批加工 (闸门已通过的条目)。返回 {claimed, ready, partial, failed, skipped}。"""
    if _BATCH_LOCK.locked():
        logger.info("enrich batch skipped: another batch is running")
        return {"claimed": 0, "ready": 0, "partial": 0, "failed": 0, "skipped": 1}
    async with _BATCH_LOCK:
        return await _run_enrich_batch_locked(limit, window_hours=window_hours)


async def _run_enrich_batch_locked(
    limit: int, *, window_hours: int | None,
) -> dict[str, int]:
    rows = await asyncio.to_thread(
        claim_enrich_batch, limit, window_hours=window_hours,
    )
    stats = {"claimed": len(rows), "ready": 0, "partial": 0, "failed": 0, "skipped": 0}
    if not rows:
        return stats

    async def _one(row: dict[str, Any]) -> None:
        await asyncio.to_thread(mark_enrich_processing, row["id"])
        fields = await enrich_one(row)
        await asyncio.to_thread(save_enrich, row["id"], fields)
        stats[fields["enrich_status"]] += 1

    await asyncio.gather(*[_one(row) for row in rows])
    logger.info(
        "enrich batch: claimed=%d ready=%d partial=%d failed=%d",
        stats["claimed"], stats["ready"], stats["partial"], stats["failed"],
    )
    return stats


def pipeline_counts() -> dict[str, Any]:
    """对外计数 (工作台卡片 / KPI 用): 各状态条数 + 超窗存量单列。

    ``gate.backlog`` = 超出默认窗口 (168h)、自动调度**不会**领取的待判条目数。
    复核 B-0532 §1a: 此前 ``pending`` 把这类存量也算进去, 工作台显示
    「待判别 10877」而自动调度只处理窗口内 1691 条, 数字永远不会下降。
    单列后前端可以分别说「近期待判」与「历史存量 (需手动清仓)」。
    """
    conn = get_connection()
    gate = dict(conn.execute(
        "SELECT gate_status, COUNT(*) FROM hotspots GROUP BY gate_status"
    ).fetchall())
    enrich = dict(conn.execute(
        "SELECT enrich_status, COUNT(*) FROM hotspots "
        "WHERE gate_status = 'allowed' GROUP BY enrich_status"
    ).fetchall())
    backlog_cutoff = _iso(_utcnow() - timedelta(hours=DEFAULT_WINDOW_HOURS))
    backlog = conn.execute(
        "SELECT COUNT(*) FROM hotspots "
        "WHERE gate_status IN ('pending', 'error') AND title != '' "
        "  AND COALESCE(ingested_at, published_at, fetched_at) < ?",
        (backlog_cutoff,),
    ).fetchone()[0]
    return {
        "gate": {
            "pending": gate.get("pending", 0),
            "allowed": gate.get("allowed", 0),
            "rejected": gate.get("rejected", 0),
            "error": gate.get("error", 0),
            "backlog": backlog,
        },
        "enrich": {
            "pending": enrich.get("pending", 0),
            "processing": enrich.get("processing", 0),
            "ready": enrich.get("ready", 0),
            "partial": enrich.get("partial", 0),
            "failed": enrich.get("failed", 0),
        },
    }


_ITEM_COLS = (
    "id, title, source, url, published_at, gate_status, gate_verdict, "
    "gate_reason, gate_role_fit, gate_topic, enrich_status, enrich_payload, "
    "enrich_brief, enrich_errors"
)


def list_items(
    *, gate_status: str | None = None, enrich_status: str | None = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """按状态列条目 (JSON 列在此解析, API 层只做转发)。

    SQL 留在 service 层是硬约束: ``backend/api/AGENTS.md`` 禁止 router 直接
    取连接/执行 SQL (``test_api_layer_has_no_direct_sql``), 且解析逻辑与
    写路径应同处一地, 避免两处各自解释一次 JSON 结构。
    """
    sql = f"SELECT {_ITEM_COLS} FROM hotspots WHERE 1 = 1"
    params: list[Any] = []
    if gate_status:
        sql += " AND gate_status = ?"
        params.append(gate_status)
    if enrich_status:
        sql += " AND enrich_status = ?"
        params.append(enrich_status)
    sql += " ORDER BY COALESCE(ingested_at, published_at) DESC LIMIT ?"
    params.append(limit)

    rows = get_connection().execute(sql, params).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        for key in ("enrich_payload", "enrich_errors"):
            raw = item.get(key)
            try:
                item[key] = json.loads(raw) if raw else None
            except ValueError:
                item[key] = None
        out.append(item)
    return out


def reset_item(hotspot_id: str) -> int:
    """把单条重置回 pending 并清空旧产物; 返回命中行数 (0 = 不存在)。

    为何要同时摘 ``semantic_checked`` / ``semantic_reject`` 标记 (复核 B-0532 §3):
    本函数会把 ``is_hidden`` 复位为 0。若不清标记, 语义门的
    ``quality_flags NOT LIKE '%semantic_checked%'`` 会把该条当成"已判过"而
    永不重扫 —— 结果是「本应隐藏的条目被永久放回可见」。摘掉标记后下一轮
    语义门会重新判定, 隐藏语义因此可重建。
    其它隐藏标记 (historical_bid / no_published_at 等) 是事实性标记, 保留不动。
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT quality_flags FROM hotspots WHERE id = ?", (hotspot_id,),
    ).fetchone()
    if row is None:
        return 0
    try:
        flags = [f for f in json.loads(row["quality_flags"] or "[]")
                 if f not in ("semantic_checked", "semantic_reject")]
    except (TypeError, ValueError):
        flags = []
    cur = conn.execute(
        "UPDATE hotspots SET gate_status = 'pending', gate_verdict = NULL, "
        "gate_reason = NULL, gate_at = NULL, enrich_status = 'pending', "
        "enrich_payload = NULL, enrich_brief = NULL, enrich_errors = NULL, "
        "enrich_leased_at = NULL, enrich_at = NULL, is_hidden = 0, "
        "quality_flags = ? WHERE id = ?",
        (json.dumps(flags, ensure_ascii=False), hotspot_id),
    )
    conn.commit()
    return cur.rowcount


__all__ = [
    "BRIEF_PROMPT",
    "GATE_PROMPT",
    "STRUCT_PROMPT",
    "brief_one",
    "claim_batch",
    "claim_enrich_batch",
    "enrich_one",
    "judge_one",
    "list_items",
    "pipeline_counts",
    "reset_item",
    "run_enrich_batch",
    "run_gate_batch",
    "save_enrich",
    "save_gate",
    "structure_one",
]
