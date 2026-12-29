"""maintenance 域 scheduler job (v0.6 P0-③ 自 jobs.py 按域拆分)。

v0.11.0 拆出 housekeeping.py（清理/衰减/遥测）与 observability.py（观测表
TTL/聚合/阈值/告警 SLA）；本模块保留推手链路与计划执行 job，并重新导出
被拆出入口以保住既有导入与 patch 契约。
"""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.logging_config import logger
from backend.repository.trend_repo import TrendRepository
from backend.scheduler.jobs import housekeeping as _housekeeping
from backend.scheduler.jobs import observability as _observability

_logger = logger.bind(component="jobs")


async def map_rebuild_daily_job() -> None:
    """复利驱动器③: 每天 02:00 重建知识地图 (_MAP.md + graph.json)。"""
    try:
        from backend.services.map_updater import update_map

        result = await asyncio.to_thread(update_map)
        _logger.info(
            f"map_rebuild_daily: {result.get('total_items', 0)} items, "
            f"{result.get('total_concepts', 0)} concepts"
        )
    except Exception as e:
        _logger.error(f"map_rebuild_daily crashed: {e}")


def _trend_rebuild_hours(default: int = 168) -> int:
    """读 settings.trend.rebuild_hours, 缺失或脏值回落到 default。"""
    try:
        from backend.repository.db import get_connection

        row = get_connection().execute(
            "SELECT value FROM settings WHERE key = ?", ("trend.rebuild_hours",)
        ).fetchone()
        if row and row["value"] is not None:
            return max(1, int(row["value"]))
    except Exception as e:  # settings 缺表/脏值都不该让重建停摆
        _logger.debug(f"_trend_rebuild_hours: {e}")
    return default


async def trend_rebuild_job() -> None:
    """周期性重建 trend（不跑采集）

    窗口默认 168h（原硬编码 24h）。``/api/trends?hours=N`` 对超出快照窗口的桶
    一律补 0 —— 24h 快照下实测 168 点仅 19 个非零, "没有数据"被显示成
    "零资讯"; 判断层「时段吞吐」点阵正是按 168h 取数。
    """
    try:
        trend = TrendRepository()
        hours = _trend_rebuild_hours()
        # Phase 9 修复：trend.rebuild 是同步 sqlite3 操作，放 thread pool 避免阻塞 event loop
        count = await asyncio.to_thread(trend.rebuild, hours)
        _logger.debug(f"trend_rebuild_job: {count} points ({hours}h window)")  # P0-10: 例行
    except Exception as e:
        _logger.error(f"trend_rebuild_job crashed: {e}")


async def intel_domain_backfill_job() -> None:
    """v0.8.10 P1: 四域归域兜底回填 (每 6h, 50 条/批, LLM fail-open)。

    只处理 intel_domain='other' 的行: 先 ①② 确定性规则, 未命中才走 ③
    ai_hub LLM。LLM provider 全挂时行保持 other, 不回退丢数据。
    """
    try:
        from backend.services.intel_domain_service import backfill_other_domains

        stats = await backfill_other_domains(limit=50, allow_llm=True)
        if stats["examined"]:
            _logger.info(f"intel_domain_backfill: {stats}")
    except Exception as e:
        _logger.error(f"intel_domain_backfill crashed: {e}")


_INTEL_AUTO_CONFIRM_DEFAULT = 0.9


def _intel_draft_count() -> int:
    """当前 draft 条数 (只读, 供创建侧背压判定; 取数失败返回 0 = 不拦投料)。"""
    try:
        from backend.services import intel_service

        counts = (intel_service.list_items(status="draft", limit=1) or {}).get("counts") or {}
        return sum((counts.get("draft") or {}).values())
    except Exception as exc:  # 统计口径失败不该让提取停摆 (fail-open)
        _logger.warning("intel_draft_count 取数失败, 跳过背压判定: {}", exc)
        return 0


def _intel_anchor_gate_allowed(hotspot: dict) -> bool:
    """Item #34 gate 硬闸: 锚点准入状态是否明确为 ``allowed``。

    双查: 候选行自带 ``gate_status`` (list_hotspot_candidates 快照) + 新鲜读库
    (提取轮询最长 90s/条、整批 >10min, 期间 intel_gate_job 每 10min 可能把该条
    从 pending 改判 rejected, 或从 pending 改判 allowed)。任一来源非 ``allowed``
    (pending / error / rejected / 未知 / 缺失) 一律拒绝; 读库失败 fail-closed
    (仅告警, 不自动确认)。
    """
    if "gate_status" in hotspot and str(hotspot.get("gate_status") or "") != "allowed":
        return False
    hid = str(hotspot.get("id") or "")
    if not hid:
        return False
    try:
        from backend.repository.db import get_connection

        row = get_connection().execute(
            "SELECT gate_status FROM hotspots WHERE id = ?", (hid,)
        ).fetchone()
    except Exception as exc:
        _logger.warning(
            "intel_extraction: 读锚点 gate_status 失败 {}, fail-closed 不自动确认: {}",
            hid, exc,
        )
        return False
    return row is not None and str(row["gate_status"] or "") == "allowed"


def _intel_auto_confirm_conf() -> float:
    """AI 自动确认情报的 confidence 门槛 (env 覆盖, 默认 0.9)。

    v0.9.0 A-6 (审计 P0-3 自证循环加闸, 卡2 方案 A): 门槛由 0.6 提到 0.9 ——
    仅高置信草案自动 confirmed; 0.6~0.9 保留 draft 进人审队列 (计数见
    ``intel_service.list_items(status='draft')['counts']``), 不再让低置信提取
    自证进下游。``HOTSPOT_INTEL_AUTO_CONFIRM_CONF`` 仍可覆盖 (回滚设 0.6)。
    """
    raw = os.environ.get("HOTSPOT_INTEL_AUTO_CONFIRM_CONF")
    try:
        return max(0.0, min(1.0, float(raw))) if raw is not None else _INTEL_AUTO_CONFIRM_DEFAULT
    except (TypeError, ValueError):
        return _INTEL_AUTO_CONFIRM_DEFAULT


async def intel_extraction_job() -> dict:
    """资讯 → 情报草案提取 (每 1h, 10 条/批, 单条 ≤90s) — 推手链路第一段。

    仅消费近 2h 内属于四域且尚无情报草案的资讯。B2 / DEV-0446 起**不再因
    ``agent_engine`` gate 关闭而早退** (旧行为 gate 关即整条提取停摆): gate 关 /
    引擎不可用时, ``create_draft_from_hotspot`` 走 ai_hub 可见降级路径 (R2, 引擎
    优先语义保留于服务层)。单条失败仅记日志不中断整批, 不造伪成功 — 下一轮再试。

    v0.8.12: 草案 confidence ≥ 门槛即 **自动 confirmed** (AI 自主决策, 无人工)。
    v0.9.0 A-6: 门槛提到 0.9, 0.6~0.9 留在 draft 人审, 切断「低置信自证」。
    v0.11.0 Item #34: 仅准入闸门 ``gate_status='allowed'`` 的锚点可 auto confirm
    (上游 ``list_hotspot_candidates`` 已只放行 allowed, 此处再设 gate 硬闸兜底:
    候选快照 + 确认前新鲜读库双查, pending/error/rejected/未知/读库失败一律
    不自动确认, 草案留 draft 待人工评审)。

    返回 metrics dict 落 ``job_runs.meta_json`` (``@instrument_job`` 写入): outcome 区分
    ``no_candidates`` / ``queue_full`` / ``extracted``; 异常路径 ``errors=1`` → status=failed。
    """
    metrics: dict = {"candidates": 0, "created": 0, "confirmed": 0, "outcome": "no_candidates"}
    try:
        from backend.services import intel_service

        auto_conf = _intel_auto_confirm_conf()
        # V1-4 创建侧背压: draft 队列已达上限就先清后建, 避免「清完又涨」的空转
        cap = _intel_draft_queue_cap()
        if cap > 0:
            backlog = await asyncio.to_thread(_intel_draft_count)
            if backlog > cap:
                _logger.warning(
                    "intel_extraction: draft 队列已满 ({} > 上限 {}), 本轮跳过投料; "
                    "请先跑 intel_backlog_sweep 或人工评审",
                    backlog, cap,
                )
                metrics.update(backlog=backlog, cap=cap, outcome="queue_full")
                return metrics
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        candidates = await asyncio.to_thread(
            intel_service.list_hotspot_candidates, since_iso=cutoff, limit=10
        )
        created = confirmed = 0
        for hotspot in candidates:
            try:
                item = await asyncio.to_thread(
                    intel_service.create_draft_from_hotspot,
                    hotspot,
                    poll_interval=1.0,
                    max_polls=90,
                )
            except Exception as e:  # 单条失败不中断整批 (fail-soft)
                _logger.warning("intel_extraction: 建草案失败 {}: {}", hotspot.get("id"), e)
                continue
            if item is None:
                continue
            created += 1
            try:
                conf = float(item.get("confidence") or 0.0)
            except (TypeError, ValueError):
                conf = 0.0
            if not await asyncio.to_thread(_intel_anchor_gate_allowed, hotspot):
                # Item #34 gate 硬闸: 准入状态非 allowed (或读库失败) 的锚点,
                # 即使 conf ≥ 门槛也不自动确认 (草案留 draft, 由人审处置)。
                _logger.info(
                    "intel_extraction: 锚点 {} gate_status={!r} 非 allowed, 跳过自动确认 (conf={})",
                    hotspot.get("id"), hotspot.get("gate_status"), conf,
                )
            elif conf >= auto_conf:
                try:
                    await asyncio.to_thread(
                        intel_service.confirm, item["id"], source="auto")
                    confirmed += 1
                except Exception as e:  # 确认失败不阻断整批, 留 draft 待人工/下轮
                    _logger.warning("intel_extraction: 自动确认失败 {}: {}", item.get("id"), e)
        metrics.update(
            candidates=len(candidates),
            created=created,
            confirmed=confirmed,
            outcome="extracted" if candidates else "no_candidates",
        )
        if candidates:
            _logger.info(
                f"intel_extraction: {created}/{len(candidates)} drafts created, "
                f"{confirmed} auto-confirmed (门槛 {auto_conf})"
            )
    except Exception as e:
        _logger.error(f"intel_extraction crashed: {e}")
        metrics.update(outcome="crashed", errors=1)
    return metrics


# ── knowledge_intake (v0.9.0 V3-1, 每 1h) ──────────────────────────────────
_KNOWLEDGE_INTAKE_BATCH_DEFAULT = 5   # 每轮最多处理条数 (真实 AI 调用, env 可覆盖)


def _knowledge_intake_batch() -> int:
    """每轮处理条数 (``HOTSPOT_KNOWLEDGE_INTAKE_BATCH`` 覆盖, 脏值回落默认)。"""
    raw = os.environ.get("HOTSPOT_KNOWLEDGE_INTAKE_BATCH")
    try:
        return max(1, int(raw)) if raw is not None else _KNOWLEDGE_INTAKE_BATCH_DEFAULT
    except (TypeError, ValueError):
        return _KNOWLEDGE_INTAKE_BATCH_DEFAULT


def _classify_intake_outcome(stats: dict) -> str:
    """把 ``run_publish_tick`` 统计归一为 outcome: crashed / idempotent / no_candidates /
    published / generated (与 intel_extraction 的 outcome 同构)。"""
    if stats.get("failed") or stats.get("errors"):
        return "crashed"
    if stats.get("idempotent"):
        return "idempotent"
    if not stats.get("candidates"):
        return "no_candidates"
    if stats.get("published"):
        return "published"
    return "generated"


async def knowledge_intake_job() -> dict:
    """已确认情报 → 知识 draft → publish 落 wiki (每 1h) — K1 主线自动段。

    修复前 intel → knowledge 只有人工端点, 周增量恒 0 (PRD §4 V3 退出判据)。
    本 job 是「知识转化率」「周增量由 job 产生」的唯一自动推进点:
    core 无条件注册 (同 intel_extraction 先例), 不依赖 agent_engine gate —
    引擎不可用时服务层经 ai_hub 直调, 结果同源。

    返回 metrics dict 落 ``job_runs.meta_json``: outcome 区分 ``no_candidates`` /
    ``idempotent`` / ``generated`` / ``published`` / ``crashed``; 异常路径 errors=1 → failed。
    """
    metrics: dict = {
        "candidates": 0, "generated": 0, "published": 0, "idempotent": 0,
        "skipped_no_kind": 0, "skipped_invalid": 0, "skipped_non_security": 0,
        "failed": 0, "errors": 0, "outcome": "no_candidates",
    }
    try:
        from backend.services import knowledge_intake_service

        batch = _knowledge_intake_batch()
        stats = await asyncio.to_thread(
            knowledge_intake_service.run_publish_tick, limit=batch
        )
        # stats["errors"] 是 list[str] (服务层语义: 单条失败原因); 落 job_runs 时
        # 归约成 int 计数, 让 @instrument_job 的 errors>0 → status=failed 生效。
        error_list = list(stats.get("errors") or [])
        metrics.update(
            candidates=stats.get("candidates", 0),
            generated=stats.get("generated", 0),
            published=stats.get("published", 0),
            idempotent=stats.get("idempotent", 0),
            skipped_no_kind=stats.get("skipped_no_kind", 0),
            skipped_invalid=stats.get("skipped_invalid", 0),
            skipped_non_security=stats.get("skipped_non_security", 0),
            failed=stats.get("failed", 0),
            errors=len(error_list),
        )
        metrics["outcome"] = _classify_intake_outcome(stats)
        if stats["candidates"] or stats["failed"]:
            _logger.info(
                "knowledge_intake: 候选 {} | 生成 {} | 发布 {} | 幂等 {} | "
                "无 kind 跳过 {} | 无效跳过 {} | 失败 {}{}",
                stats["candidates"], stats["generated"], stats["published"],
                stats["idempotent"], stats["skipped_no_kind"],
                stats["skipped_invalid"], stats["failed"],
                f" | errors={error_list[:5]}" if error_list else "",
            )
    except Exception as e:
        # 异常必须记 errors>0 —— @instrument_job 据此把 job_runs.status 置 failed,
        # 避免「crashed 仍记 ok」重演旧全绿假象 (与 intel_extraction 同构)。
        _logger.error(f"knowledge_intake crashed: {e}")
        metrics["outcome"] = "crashed"
        metrics["errors"] = 1
    return metrics


# ── intel_backlog_sweep (v0.9.0 V1-4, 每 6h) ───────────────────────────────
_INTEL_BACKLOG_AGE_DAYS_DEFAULT = 7   # draft 过期降级阈值 (天)
_INTEL_BACKLOG_PAGE_LIMIT = 200       # list_items 单页硬上限
_INTEL_BACKLOG_MAX_PAGES = 3          # 单轮最多扫 600 条 draft (超出下轮续, 显式披露)
_INTEL_DRAFT_QUEUE_CAP_DEFAULT = 50   # 有界人工评审队列容量 (draft 上限)


def _intel_draft_queue_cap() -> int:
    """draft 队列上限 (env ``HOTSPOT_INTEL_DRAFT_QUEUE_CAP``, 默认 50; ≤0 = 关闭该步)。

    为什么需要队列上限而不是只靠「年龄过期」: draft 是 hotspots 的 AI 投影,
    单人评审带宽有限 —— 无界队列 = 没人看的堆积 (PRD §3.6 静默失败的一种)。
    超限部分按置信度从低到高出队 (archived), 源资讯仍在 ``/`` 资讯流可复查,
    不构成数据丢失。owner 可用 env 调整或置 0 关闭。
    """
    raw = os.environ.get("HOTSPOT_INTEL_DRAFT_QUEUE_CAP")
    try:
        return int(raw) if raw is not None else _INTEL_DRAFT_QUEUE_CAP_DEFAULT
    except (TypeError, ValueError):
        return _INTEL_DRAFT_QUEUE_CAP_DEFAULT


def _intel_backlog_age_days() -> int:
    """draft 过期降级天数 (env ``HOTSPOT_INTEL_BACKLOG_AGE_DAYS`` 覆盖, 默认 7)。"""
    raw = os.environ.get("HOTSPOT_INTEL_BACKLOG_AGE_DAYS")
    try:
        return max(1, int(raw)) if raw is not None else _INTEL_BACKLOG_AGE_DAYS_DEFAULT
    except (TypeError, ValueError):
        return _INTEL_BACKLOG_AGE_DAYS_DEFAULT


def _run_intel_backlog_sweep() -> dict:
    """draft 积压清理 (V1-4) —— 三个动作, 都走既有状态机, 不新增枚举值。

    (a) ``confidence ≥ θ`` 的**历史** draft → ``confirm``: 补齐
        ``intel_extraction_job`` 只在「建草案时」判一次自动确认的缺口 ——
        θ 之前调低过、或建草案时 LLM 降级导致低分的历史草案, 此前永不推进。
        Item #34 gate 硬闸: 锚点 ``gate_status != 'allowed'`` 的 draft 即使
        ``confidence ≥ θ`` 也不自动确认, 保留 draft 待人工 (覆盖存量 draft);
        与 ``intel_extraction_job`` 同口径, 防止提取侧留 draft 后 6h 内被本
        sweep 以 ``source='auto'`` 确认, 使 gate 硬闸形同虚设。
    (b) ``created_at`` 早于 N 天且 ``confidence < θ`` 的 draft → ``archive``:
        出队但**不**记 dislike、**不**计入人工驳回 (``intel_service.archive``
        docstring 说明三点差异)。选 archived 而非 rejected 是刻意决策:
        后者会污染 K4/K1 的人工干预与负反馈口径, owner 可在 UI 复原视角查看。

    先只读收集候选再执行变更 (避免「边翻页边改状态」导致 OFFSET 漂移漏扫)。

    (c) 存活 draft 仍超过队列上限 ``HOTSPOT_INTEL_DRAFT_QUEUE_CAP`` (默认 50)
        → 按 confidence 升序 (同分最旧先出) 归档溢出部分, reason
        ``queue_overflow``。仅靠 (b) 的年龄过期无法收敛: 实测 161 条 draft 全部
        产自 2026-12-01 单日批量 (age<7d 零命中), 而提取侧每小时仍在继续投料 ——
        无界队列 = 没人看的堆积, 正是 K3「学习回路不闭合」的形态。
    """
    from backend.services import intel_service

    auto_conf = _intel_auto_confirm_conf()
    age_days = _intel_backlog_age_days()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=age_days)).isoformat()

    drafts: list[dict] = []
    counts: dict[str, dict[str, int]] = {}
    truncated = True
    for page in range(_INTEL_BACKLOG_MAX_PAGES):
        data = intel_service.list_items(
            status="draft",
            limit=_INTEL_BACKLOG_PAGE_LIMIT,
            offset=page * _INTEL_BACKLOG_PAGE_LIMIT,
        )
        counts = data.get("counts") or counts
        batch = data["items"]
        drafts.extend(batch)
        if len(batch) < _INTEL_BACKLOG_PAGE_LIMIT:
            truncated = False
            break

    confirmed = archived = failed = 0
    survivors: list[tuple[float, str, str]] = []
    for it in drafts:
        intel_id = it.get("id")
        if not intel_id:
            continue
        # FR-4 口径 (复核 R1-P1 回归): 人工回退/人工待办件 (status_source='human')
        # 机器不再自动处置 (不确认、不归档、不计溢出) —— 「人工动作不可被机器撤销」
        if it.get("status_source") == "human":
            continue
        try:
            conf = float(it.get("confidence") or 0.0)
        except (TypeError, ValueError):
            conf = 0.0
        try:
            if conf >= auto_conf:
                anchor_id = str(it.get("anchor_hotspot_id") or "")
                if anchor_id and not _intel_anchor_gate_allowed({"id": anchor_id}):
                    # Item #34 gate 硬闸: 准入状态非 allowed (或读库失败) 的锚点 draft
                    # 即使 conf ≥ θ 也不 auto confirm, 保留 draft 待人工 (与
                    # intel_extraction_job 同口径; 同时覆盖存量非 allowed 锚点 draft)。
                    _logger.info(
                        "intel_backlog_sweep: {} 锚点 {} gate_status 非 allowed, "
                        "跳过自动确认 (conf={})",
                        intel_id, anchor_id, conf,
                    )
                    continue
                intel_service.confirm(intel_id, source="auto")
                confirmed += 1
                continue
            created = str(it.get("created_at") or "")
            if created and created < cutoff:
                intel_service.archive(
                    intel_id, f"auto_expired: age>{age_days}d & conf<{auto_conf}",
                    source="auto",
                )
                archived += 1
                continue
            survivors.append((conf, created, str(intel_id)))
        except Exception as e:  # 单条失败不中断整批 (fail-soft, 下轮再试)
            failed += 1
            _logger.warning("intel_backlog_sweep: {} 处理失败: {}", intel_id, e)

    # (c) 有界队列: 低分优先出队, 同分按「最旧先出」保证消融/续跑可复现
    queue_cap = _intel_draft_queue_cap()
    archived_overflow = 0
    if queue_cap > 0 and len(survivors) > queue_cap:
        for _conf, _created, intel_id in sorted(survivors)[: len(survivors) - queue_cap]:
            try:
                intel_service.archive(
                    intel_id, f"queue_overflow: draft>{queue_cap} & conf<{auto_conf}",
                    source="auto",
                )
                archived_overflow += 1
            except Exception as e:
                failed += 1
                _logger.warning("intel_backlog_sweep: {} 溢出归档失败: {}", intel_id, e)

    total = sum(sum(v.values()) for v in counts.values())
    draft_total = sum((counts.get("draft") or {}).values())
    remaining = max(0, draft_total - confirmed - archived - archived_overflow)
    return {
        "scanned": len(drafts), "confirmed": confirmed, "archived": archived,
        "archived_overflow": archived_overflow, "queue_cap": queue_cap,
        "failed": failed, "draft_before": draft_total, "draft_remaining": remaining,
        "total_intel": total,
        "backlog_rate": round(remaining / total, 4) if total else 0.0,
        "threshold": auto_conf, "age_days": age_days, "truncated": truncated,
    }


async def intel_backlog_sweep_job() -> None:
    """每 6h: intel_items draft 积压清理 (v0.9.0 V1-4, K3 退出判据消费端)。

    退出判据「``intel_items`` status='draft' 积压率 < 30%」由本 job 的
    ``backlog_rate`` 直接可查; ``truncated`` 为真表示单轮未扫完 (draft > 600),
    必须显式披露而非静默截断 (Rule 12)。
    """
    try:
        result = await asyncio.to_thread(_run_intel_backlog_sweep)
        _logger.info(
            "intel_backlog_sweep: scanned={} confirmed={} archived={} overflow={} "
            "(队列上限 {}) failed={} draft {}→{} (积压率 {}, θ={}, 过期 {} 天){}",
            result["scanned"], result["confirmed"], result["archived"],
            result["archived_overflow"], result["queue_cap"],
            result["failed"], result["draft_before"], result["draft_remaining"],
            result["backlog_rate"], result["threshold"], result["age_days"],
            " [TRUNCATED 单轮未扫完]" if result["truncated"] else "",
        )
    except Exception as e:
        _logger.error(f"intel_backlog_sweep crashed: {e}")


# ── advice_auto_tick (B2 / spec §3, 每 30min) ──────────────────────────────
# 实现在 `jobs/advice_tick.py`（v0.10.0 FR-5 拆出, 见该模块 docstring）。
# 此处重新导出, 保持 `maintenance._run_advice_tick` / `_rank_by_interest` 等
# 既有测试 patch 点与跨域调用契约不变。
from . import advice_tick as _advice_tick

# 按既有名字重新导出（测试与调用方读 maintenance._ADVICE_TICK_* /
# maintenance._rank_by_interest 等）。用别名赋值而非 `from ... import as`
# 的原因: 单文件多别名 import 会被 isort 拆成多条同源 import, 反而更难读,
# 且每次 `--fix` 都要复核一次是否又把常量带丢掉。
_ADVICE_TICK_WINDOW_HOURS = _advice_tick.ADVICE_TICK_WINDOW_HOURS
_ADVICE_TICK_TOP = _advice_tick.ADVICE_TICK_TOP
_ADVICE_TICK_FAIL_LIMIT = _advice_tick.ADVICE_TICK_FAIL_LIMIT
_ADVICE_TICK_FAIL_KEY = _advice_tick.ADVICE_TICK_FAIL_KEY
_rank_by_interest = _advice_tick.rank_by_interest
_recent_confirmed_intel = _advice_tick.recent_confirmed_intel
_run_advice_tick_impl = _advice_tick.run_advice_tick
run_tick_job = _advice_tick.run_tick_job


def _run_advice_tick() -> dict:
    """本命名空间入口 — 注入本模块的候选/排序函数，保住既有 patch 契约。"""
    return _run_advice_tick_impl(
        recent_fn=_recent_confirmed_intel, rank_fn=_rank_by_interest
    )


async def advice_auto_tick_job() -> dict:
    """每 30min (B2 / spec §3): 近 24h 已确认情报 → advice 草案 (推手链路第二段)。

    实现见 ``jobs/advice_tick.py``；本模块保留 ``_run_advice_tick`` 与
    ``_recent_confirmed_intel`` / ``_rank_by_interest`` 三个入口，使
    ``monkeypatch.setattr(maintenance, ...)`` 既有测试/降级契约继续有效
    （结构化返回值与 meta 落账见该模块 docstring）。
    """
    return await run_tick_job(_run_advice_tick)


# ---------------------------------------------------------------------------
# v0.9.0 V2 (K2 有回执的行动): 已审批 plan 的自动执行 tick
# ---------------------------------------------------------------------------
# 单轮最多派发条数 —— 执行体会真起 pi 引擎子进程, 上限既是节流, 也把「一条卡住」
# 的爆炸半径限制在本轮内。
_RUN_AUTO_TICK_BATCH = 3


def _settle_abandoned_run(svc: Any, run_id: str, err: BaseException) -> None:
    """派发途中异常 (如执行体中途被回关) 时把停在 running 的 run 显式判失败。

    为什么必须补这一刀: ``runs.finish`` 只接受 running, 若让 run 留在 running,
    人工与自动都没有出路 —— 直接违反 K2「无悬挂」口径。失败只 log, 不改统计口径。
    """
    try:
        if svc.get(run_id).get("status") == "running":
            svc.finish(run_id, outcome="failed",
                      error=f"E_EXECUTOR_ABORT: {err}")
    except Exception as e2:
        _logger.error("run_auto_execute_tick: 收口 run={} 失败: {}", run_id, e2)


def _run_auto_execute_tick() -> dict[str, int]:
    """同步执行一轮自动派发 (经 asyncio.to_thread 跑, 与 advice tick 同形态)。

    取数口径 (L1 不放宽): 只碰 ``status='queued'`` 且执行计划信封
    ``$.status='approved'`` 的 run —— 未审批 / 被拒的 plan 一律不动。
    每条顺序: claim(executor='pi') → start → ``execute_and_settle``
    (产物登记 + 终态 + 回执收口在 runner 内完成)。
    workspace 沿用既有锁定根约定 ``workspace/<project>/``
    (agent_bridge.resolve_workspace, 越界即 ENO_WORKSPACE); 自动派发的 project 名
    按 run 隔离 = ``workspace/runs/<run_id>``, 可写目录由 sandbox 预建。
    任何单条异常只记该条失败并继续下一条; 返回 ``attempted=done+failed``、
    ``skipped=`` 未派发数 (含整轮禁用早退)。
    """
    from backend.config import config
    from backend.extensions import is_extension_enabled
    from backend.repository.run_repo import RunRepository
    from backend.services import execution_runner
    from backend.services.run_service import RunService

    stats = {"attempted": 0, "done": 0, "failed": 0, "skipped": 0}
    # 双闸前置判定 (与 execute_plan 同源): 任一关 → 整轮跳过, 不动任何数据。
    if not is_extension_enabled("agent_engine") or not config.pi_executor_enabled:
        stats["skipped"] = 1
        _logger.info(
            "run_auto_execute_tick: 执行体未启用 (gate agent_engine / "
            "pi_executor_enabled), 本轮跳过")
        return stats

    rows = RunRepository().list_queued_with_approved_plan(_RUN_AUTO_TICK_BATCH)
    if not rows:
        return stats
    svc = RunService()
    for row in rows:
        run_id = str(row.get("id") or "")
        envelope = row.get("execution_plan") or {}
        try:
            svc.claim(run_id, executor="pi")
            svc.start(run_id)
        except Exception as e:
            # CAS 竞争 (已被别的执行者认领) / 已终态 → 跳过, 不算失败
            stats["skipped"] += 1
            _logger.warning("run_auto_execute_tick: 认领跳过 run={}: {}", run_id, e)
            continue
        stats["attempted"] += 1
        try:
            result = execution_runner.execute_and_settle(
                run_id, envelope, workspace=f"workspace/runs/{run_id}")
        except Exception as e:
            stats["failed"] += 1
            _logger.error("run_auto_execute_tick: 执行异常 run={}: {}", run_id, e)
            _settle_abandoned_run(svc, run_id, e)
            continue
        if getattr(result, "ok", False):
            stats["done"] += 1
        else:
            stats["failed"] += 1
            _logger.warning(
                "run_auto_execute_tick: 执行未成功 run={} reason={}",
                run_id, getattr(result, "reason_code", "?"))
    return stats


async def run_auto_execute_tick_job() -> dict[str, int]:
    """自动执行已审批 plan (间隔 600s, 与 security_entity_concept_sync 同量级)。

    为什么 600s: K2 要求「无 queued 超 24h」, 24h 内给 144 次派发机会, 排队饥饿
    风险可忽略; 而每条 run 都要起引擎子进程 + 跑命令, 比 advice tick 的纯 LLM
    调用更重, 不宜像 workflow_sla_tick 那样再拉长到 1h, 也不必像 heartbeat 那样
    分钟级。

    v0.11.0 B2-FR-6: 必须返回 dict —— ``ensure_instrumented`` 只在 job 返回
    dict 时落 ``job_runs.meta_json`` (jobs/_runtime.py:127), 此前返回 None 导致
    run tick meta 316 条全 NULL (K2 可观测缺口); 同形态先例见 advice_tick
    ``run_tick_job`` (DEV-0446 教训)。异常路径返回 ``errors=1`` 让 instrument
    记 ok=False —— 不吞成假成功, 也不把异常抛给调度器。
    """
    try:
        result = await asyncio.to_thread(_run_auto_execute_tick)
    except Exception as e:
        _logger.error("run_auto_execute_tick job failed: {}", e)
        return {"attempted": 0, "done": 0, "failed": 0, "skipped": 0,
                "errors": 1, "error": f"{type(e).__name__}: {e}"}
    _logger.info(
        "run_auto_execute_tick done: attempted={} done={} failed={} skipped={}",
        result["attempted"], result["done"], result["failed"], result["skipped"])
    # 业务性 failed (单条 run 执行未成功) 不置 errors —— 与 advice_tick 先例一致,
    # job 本身正常完成; errors 仅留给未捕获异常路径。
    return {**result, "errors": 0}


async def source_reputation_rebuild_job() -> None:
    """Phase 3.5: 重算 source 信誉。"""
    try:
        from backend.quality.jobs import run_source_reputation_rebuild

        # Phase 9 修复：同步 DB 操作放 thread pool
        n = await asyncio.to_thread(run_source_reputation_rebuild)
        _logger.info(f"source_reputation_rebuild_job: {n} sources updated")
    except Exception as e:
        _logger.error(f"source_reputation_rebuild_job crashed: {e}")


async def export_rebuild_job() -> None:
    """Phase 4: 重建 export 缓存 HTML（每 30min 跑一次）。"""
    try:
        from backend.services.export_service import rebuild_export_cache

        # Phase 9 修复：同步 IO 放 thread pool
        etag = await asyncio.to_thread(rebuild_export_cache)
        _logger.info(f"export_rebuild_job: rebuilt etag={etag[:8]}...")
    except Exception as e:
        _logger.error(f"export_rebuild_job crashed: {e}")

# ── 自 housekeeping.py / observability.py 重新导出的既有入口 ─────────────
# 保持 `from backend.scheduler.jobs.maintenance import X` 调用面不变。
_LEGITIMATE_SKIP_REASONS = _housekeeping._LEGITIMATE_SKIP_REASONS
_skip_is_legitimate = _housekeeping._skip_is_legitimate
_fire_alert = _housekeeping._fire_alert
_alert_telemetry_skips = _housekeeping._alert_telemetry_skips
telemetry_window_job = _housekeeping.telemetry_window_job
_check_fts_fragmentation = _housekeeping._check_fts_fragmentation
db_diet_job = _housekeeping.db_diet_job
log_trim_job = _housekeeping.log_trim_job
interest_signals_purge = _housekeeping.interest_signals_purge
weekly_maintenance_job = _housekeeping.weekly_maintenance_job
wiki_items_fts_sync_job = _housekeeping.wiki_items_fts_sync_job
profile_decay_job = _housekeeping.profile_decay_job
retention_decay_job = _housekeeping.retention_decay_job
attention_aggregate_job = _housekeeping.attention_aggregate_job
planning_action_check_job = _housekeeping.planning_action_check_job
scheduled_stats_job = _housekeeping.scheduled_stats_job
_reap_expired_v1_intents = _observability._reap_expired_v1_intents
observability_ttl_job = _observability.observability_ttl_job
observability_aggregator_job = _observability.observability_aggregator_job
observability_threshold_check_job = _observability.observability_threshold_check_job
ALERT_ACK_SLA_HOURS = _observability.ALERT_ACK_SLA_HOURS
alert_ack_sla_job = _observability.alert_ack_sla_job
