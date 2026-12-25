"""maintenance 域 scheduler job (v0.6 P0-③ 自 jobs.py 按域拆分)。
实现为搬运原文；跨域 job 调用经包命名空间动态解析以保住
patch("backend.scheduler.jobs.<fn>") 测试契约。
"""
import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import backend.scheduler.jobs as _jobs_pkg
from backend.logging_config import logger
from backend.repository.trend_repo import TrendRepository
from backend.scheduler.jobs._runtime import instrument_job, job_done_event
from backend.scheduler.jobs.job_outguard import scan_zero_output_alerts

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
            if conf >= auto_conf:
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


_LEGITIMATE_SKIP_REASONS = frozenset({"no_retention_days"})


def _skip_is_legitimate(reason: str) -> bool:
    """单库起步 / 台账合法声明的 skip 不告警。

    DEV-0318 事故教训: skip 完全静默让 db_diet 跨 schema 误判空转六周且
    status ok。两类情形除外, 不构成漂移:
    - ``table_not_found`` 且 warm.db 文件不存在 — v0.5 分层迁移前的老库
      形态, 表物理上确实无处可寻; 判据 = warm 库文件本身
    - ``no_retention_days`` — retention.json 台账上 ``retention_days:
      null`` 的表 (favorites/alert_rules/sync_configs 等由台账声明为
      无清理策略, 不归 db_diet 管), db_diet envelope 自身也计 skipped 而非
      failed; 实弹取证 2026-10-11: 生产全台账 dry-run 有数十项此类声明, 不豁免
      即每周刷屏
    """
    if reason in _LEGITIMATE_SKIP_REASONS:
        return True
    if reason == "table_not_found":
        from backend.config import config

        warm = getattr(config, "warm_db_path", None)
        return not (warm and Path(warm).exists())
    return False


async def _fire_alert(
    *,
    metric: str,
    level: str,
    value: float,
    detail: dict,
    source: str,
    threshold: float = 0.0,
    window_minutes: int = 10080,
    cooldown: timedelta = timedelta(days=1),
) -> None:
    """清理 job 告警统一发射 (DEV-0321 自 DEV-0319 _alert_telemetry_skips 抽出)。

    实现已下沉到 ``backend/services/observability_alert_service.fire_alert``
    (v0.8.9 P5: 执行体 runner 需从 services 层发越界告警, 单一实现避免漂移);
    本函数保留薄包装以维持 scheduler 侧既有调用契约 (cooldown 用 timedelta)。
    observability_alerts (cooldown 同 (metric, level) 防刷屏) + SSE breach
    (前端横幅/StatusBar) + alert_dispatcher 外部投递。告警自身失败只 log —
    绝不拖垮被告警的清理链。
    """
    from backend.services.observability_alert_service import fire_alert

    await fire_alert(
        metric=metric,
        level=level,
        value=value,
        detail=detail,
        source=source,
        threshold=threshold,
        window_minutes=window_minutes,
        cooldown_minutes=int(cooldown.total_seconds() // 60),
    )


async def _alert_telemetry_skips(
    skipped: list[dict], result: dict, level: str
) -> None:
    """skip 可见化 (DEV-0319): observability_alerts + SSE + dispatcher。"""
    await _fire_alert(
        metric="telemetry_window.skip",
        level=level,
        value=float(len(skipped)),
        detail={
            "job": "telemetry_window",
            "tables": [r.get("table") for r in skipped],
            "reasons": {str(r.get("table")): str(r.get("skipped_reason")) for r in skipped},
            "all_skipped": level == "critical",
        },
        source="telemetry_window",
    )


@instrument_job("telemetry_window")
async def telemetry_window_job() -> None:
    """v0.5 SPEC §18: 7 天遥测窗口 — WARM 层遥测表滚动清理。

    按 retention.json 中 ``scheduled_in == "telemetry_window"`` 的声明
    执行: quality_check_logs 归档 (台账 retention, DEV-0322 三档 = 档宽
    7d × 3, 吸收原 quality_logs_cleanup_job)、crawler_runs / raw_items
    truncate。台账是唯一事实源 — 新增遥测表
    只需在 retention.json 打标签, 无需改本 job。

    每周日 05:00 Asia/Shanghai 注册 (与原 quality_logs_cleanup 同时段,
    避免与 04:00 soul / 04:30 backup / 周日链冲突)。

    DEV-0319 fail-loud: skip 不再静默 — 事故中 table_not_found 误判使
    本 job 空转六周而 status 恒 ok。非合法 skip → observability 告警
    (全表 skip=critical, 部分=warn), 但不抛 — 周日链不被打断。
    """
    from backend.services.maintenance_service import run_telemetry_window

    result = await asyncio.to_thread(run_telemetry_window, False)
    skipped = [
        r for r in result["results"]
        if r.get("skipped_reason") and not _skip_is_legitimate(r["skipped_reason"])
    ]
    if skipped:
        all_skipped = len(skipped) == len(result["results"])
        level = "critical" if all_skipped else "warn"
        _logger.error(
            f"telemetry_window_job: {level} skip detected — "
            f"{[r.get('table') for r in skipped]} "
            f"reasons={[r.get('skipped_reason') for r in skipped]}"
        )
        await _alert_telemetry_skips(skipped, result, level)
    if result.get("failed"):
        raise RuntimeError(
            f"telemetry window partial failure: "
            f"{[r.get('table') for r in result['results'] if not r.get('ok')]}"
        )
    _logger.info(
        f"telemetry_window_job: tables={result['tables']} "
        f"deleted={result['rows_deleted']} archived={result['rows_archived']}"
    )


async def _check_fts_fragmentation(repo_root: Path, env: dict) -> dict | None:
    """v0.8.8 P2.5 M2: 只读测量 hotspots_fts 碎片率 (落 job_runs.meta)。

    走 ``scripts/rebuild_fts_index.py --check --json`` (mode=ro, 物理上不可能
    写库) —— 与 defrag 共用同一份阈值与计算公式, 避免两处口径漂移。
    失败返回 None: 指标缺失不该让 db_diet 主判定失败。
    """
    script = repo_root / "scripts" / "rebuild_fts_index.py"
    try:
        proc = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, str(script), "--check", "--json"],
            capture_output=True, text=True, env=env, timeout=60,
        )
        payload = json.loads(proc.stdout)
    except Exception as e:
        _logger.warning(f"db_diet_job: fts fragmentation check failed: {e}")
        return None
    keys = ("hotspots_rows", "fts_rows", "fts_bytes", "source_bytes",
            "ratio", "needs_defrag", "row_mismatch")
    return {k: payload[k] for k in keys if k in payload}


@instrument_job("db_diet")
async def db_diet_job() -> dict | None:
    """v0.5 M2-Task4: weekly_maintenance 链末尾调 db_diet。

    调用 ``scripts/db_diet.py`` 作为子进程 (避免把 cleanup_table 逻辑
    复制进 services 层造成双份维护), dry_run 模式默认开, 失败只 log.error。

    v0.5 M2-Task5: 包了 @instrument_job 装饰器, 完成后自动推 job_done SSE。

    DEV-0321 fail-loud: --json envelope 不再只数行数 — 逐表 skip / 表级
    失败 / envelope 不可解析 (rc 异常或 JSON 坏) 三类盲区进告警链。
    envelope 不可解析按 critical: 预览失明 = 无法证明清理台账健康, 与
    DEV-0318 静默空转同族, 不静默容忍。
    """
    repo_root = Path(__file__).resolve().parents[3]
    # DEV-0321 路径修正: v0.6 拆分自 backend/scheduler/jobs.py (parents[2])
    # 进 jobs/maintenance.py 后层级 +1, 旧常量使 script 指向 backend/scripts/
    # (不存在) → 子进程 rc=2, 此前只 log info 静默至今; envelope 告警上线
    # 当轮即捕获。
    script = repo_root / "scripts" / "db_diet.py"
    env = {**os.environ, "PYTHONPATH": str(repo_root)}
    try:
        # ASYNC221 根治: 子进程最长可阻塞 60s, to_thread 丢线程池避免卡死调度器事件循环
        proc = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, str(script), "--dry-run", "--json"],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
    except Exception as e:
        _logger.error(f"db_diet_job crashed: {e}")
        await _fire_alert(
            metric="db_diet.failed", level="critical", value=1.0,
            detail={"job": "db_diet", "error": f"{type(e).__name__}: {e}"},
            source="db_diet",
        )
        raise  # 让 instrument_job 捕获并记 ok=False

    _logger.info(
        f"db_diet_job (dry-run): rc={proc.returncode} "
        f"stdout_lines={len(proc.stdout.splitlines())}"
    )

    envelope: dict | None = None
    try:
        envelope = json.loads(proc.stdout)
    except Exception:
        envelope = None
    if envelope is None or not isinstance(envelope.get("data"), dict):
        # envelope 不可解析 (EXIT_FATAL 也可能带 envelope; 解析不了就如实报失明)
        await _fire_alert(
            metric="db_diet.failed", level="critical", value=1.0,
            detail={
                "job": "db_diet", "error": "envelope_unparseable",
                "rc": proc.returncode, "stderr": proc.stderr[-300:],
            },
            source="db_diet",
        )
        return

    results = envelope["data"].get("results", [])
    skipped = [
        r for r in results
        if r.get("skipped_reason") and not _skip_is_legitimate(r["skipped_reason"])
    ]
    failed = [r for r in results if not r.get("ok") and not r.get("skipped_reason")]
    if skipped:
        level = "critical" if results and len(skipped) == len(results) else "warn"
        _logger.error(
            f"db_diet_job: {level} skip detected — "
            f"{[r.get('table') for r in skipped]} "
            f"reasons={[r.get('skipped_reason') for r in skipped]}"
        )
        await _fire_alert(
            metric="db_diet.skip", level=level, value=float(len(skipped)),
            detail={
                "job": "db_diet",
                "tables": [r.get("table") for r in skipped],
                "reasons": {str(r.get("table")): str(r.get("skipped_reason")) for r in skipped},
                "all_skipped": level == "critical",
            },
            source="db_diet",
        )
    if failed or proc.returncode >= 1:
        # rc=1 EXIT_PARTIAL: 表级硬错误或 fatal; envelope.failed 为权威清单
        level = "critical" if proc.returncode >= 2 else "warn"
        _logger.error(
            f"db_diet_job: {level} partial failure rc={proc.returncode} "
            f"failed={[r.get('table') for r in failed]}"
        )
        await _fire_alert(
            metric="db_diet.failed", level=level, value=float(len(failed) or 1),
            detail={
                "job": "db_diet", "rc": proc.returncode,
                "failed_tables": [
                    {"table": r.get("table"), "reason": r.get("skipped_reason")}
                    for r in failed
                ],
                "error": envelope["data"].get("error", ""),
            },
            source="db_diet",
        )

    # v0.8.8 P2.5 M2: FTS 碎片率可观测 (方案 v2 §4 M2)。
    # contentless FTS5 删行只打墓碑不回收页, 且 auto_vacuum=0 下页只进
    # freelist —— 碎片既不会被 TTL 清理链发现, 也不会自愈。这里只读测量,
    # 指标随 instrument_job 落 job_runs.meta_json, 超标再告警。
    frag = await _check_fts_fragmentation(repo_root, env)
    if frag and (frag.get("needs_defrag") or frag.get("row_mismatch")):
        _logger.warning(
            f"db_diet_job: fts 碎片率 {frag.get('ratio')} 超阈值 "
            f"needs_defrag={frag.get('needs_defrag')} "
            f"row_mismatch={frag.get('row_mismatch')}"
        )
        await _fire_alert(
            metric="db.fts_fragmentation", level="warn",
            value=float(frag.get("ratio") or 0),
            detail={"job": "db_diet", **frag},
            source="db_diet",
        )
    return {"fts": frag} if frag else None


@instrument_job("log_trim")
async def log_trim_job() -> None:
    """v0.8.8 P2.5 C2.2 (R-17 §5): 日志类表环形截断 — 回收 DB 体积。

    调 ``scripts/cleanup_log_tables.py --execute --vacuum`` (子进程, 避免把
    截断逻辑复制进 services 层造成双份维护; 与 db_diet_job 同款做法)。

    为什么需要「环形」而不只是 TTL: 实测 ``job_runs`` 11,167 行/天
    (≈465/小时), 30 天 TTL 窗内仍留 190,407 行 / 67 MB → 既有
    ``observability_ttl_job`` 的 30 天 TTL 对体积**无效**。C2.2 加行数上限
    (job_runs 20,000 / admission_log 5,000) 才真正封顶。

    截断口径 (owner 2026-11-12 裁决, 2026-11-13 修订):
    - job_runs: 行数上限 20,000 + 存续 30 天 (对齐 /api/ops/runs hours 上界)
    - admission_log: 行数上限 5,000 (裁决 2.A)
    - llm_cache: 只删 TTL 过期行 (ai_hub 活跃缓存)
    - llm_usage_log: 存续 30 天
    - wiki_events: **不截断** (owner 2026-11-13 裁决: wiki 是证据)
    - ai_scores: 随 hotspots 同窗 (30 天)

    语义取舍: 日志类数据**不承诺长期留存** —— 截断后历史执行记录消失
    (设置页 OpsRunsPanel 只看最近窗口), 已在 PRD §4.17 已知限制登记。

    DEV-0321 fail-loud: envelope 不可解析 (预览失明) → critical 告警;
    表级失败 → warn/critical 告警 + 抛 (让 instrument_job 记 ok=False)。
    """
    repo_root = Path(__file__).resolve().parents[3]
    script = repo_root / "scripts" / "cleanup_log_tables.py"
    env = {**os.environ, "PYTHONPATH": str(repo_root)}
    try:
        # ASYNC221 根治: VACUUM 对 363MB 库实测 2.3s, 但生产库更大且需独占
        # 写锁 → 子进程跑, to_thread 丢线程池避免卡死调度器事件循环
        proc = await asyncio.to_thread(
            subprocess.run,
            [sys.executable, str(script), "--execute", "--vacuum", "--json"],
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
        )
    except Exception as e:
        _logger.error(f"log_trim_job crashed: {e}")
        await _fire_alert(
            metric="log_trim.failed", level="critical", value=1.0,
            detail={"job": "log_trim", "error": f"{type(e).__name__}: {e}"},
            source="log_trim",
        )
        raise  # 让 instrument_job 捕获并记 ok=False

    envelope: dict | None = None
    try:
        envelope = json.loads(proc.stdout)
    except Exception:
        envelope = None
    if envelope is None or not isinstance(envelope.get("data"), dict):
        await _fire_alert(
            metric="log_trim.failed", level="critical", value=1.0,
            detail={
                "job": "log_trim", "error": "envelope_unparseable",
                "rc": proc.returncode, "stderr": proc.stderr[-300:],
            },
            source="log_trim",
        )
        raise RuntimeError("log_trim envelope unparseable — 截断结果不可知")

    data = envelope["data"]
    results = data.get("results", [])
    failed = [r for r in results if not r.get("ok")]
    deleted = data.get("deleted_total", 0)
    if failed:
        level = "critical" if proc.returncode >= 2 else "warn"
        _logger.error(
            f"log_trim_job: {level} partial failure rc={proc.returncode} "
            f"failed={[r.get('table') for r in failed]}"
        )
        await _fire_alert(
            metric="log_trim.failed", level=level, value=float(len(failed)),
            detail={
                "job": "log_trim", "rc": proc.returncode,
                "failed_tables": [
                    {"table": r.get("table"), "error": r.get("error")}
                    for r in failed
                ],
            },
            source="log_trim",
        )
    _logger.info(
        f"log_trim_job: deleted={deleted} rc={proc.returncode} "
        f"failed={len(failed)} duration_ms={envelope.get('duration_ms')}"
    )
    if failed:
        raise RuntimeError(f"log trim partial failure: {[r.get('table') for r in failed]}")


async def interest_signals_purge() -> None:
    """R2 (DEV-0183): interest_signals 90 天清理 (Interest PRD §3 挂 maintenance)。

    行为信号属可弃数据 (显式勾选在 settings.kv), 清理失败不影响维护链 —
    不抛。但 DEV-0321 起失败必须可见: 本 job 无 instrument, purge 静默死
    等于信号表永不清理且无任何痕迹 (与 DEV-0318 空转同族), 补告警。
    """
    try:
        from backend.services.interest_engine_service import InterestEngineService

        n = await asyncio.to_thread(InterestEngineService().purge_expired)
        if n:
            _logger.info(f"interest_signals_purge: removed {n} expired signals")
    except Exception as e:
        _logger.error(f"interest_signals_purge crashed: {e}")
        await _fire_alert(
            metric="interest_signals_purge.failure", level="warn", value=1.0,
            detail={"job": "interest_signals_purge",
                    "error": f"{type(e).__name__}: {e}"},
            source="interest_signals_purge",
        )


async def weekly_maintenance_job() -> None:
    """v1.8 R3: 周日维护链 — SOUL 重生成 → 掌握度迁移 → 周回顾 → db_diet。

    原 soul_weekly (Sun 04:00) / migrate_weekly (Sun 05:00) /
    summary_weekly (Sun 06:00) 三个 cron job 合并为单 job 顺序执行,
    保持原链式语义 (每个子 job 自带异常隔离, 不会中断后续)。

    v0.5 M2-Task4: 末尾追加 db_diet_job — 按 retention.json 台账清表,
    DB 瘦身的统一入口 (替代人工跑 scripts/db_diet.py)。
    """
    await _jobs_pkg.scheduled_soul_job()
    await _jobs_pkg.scheduled_migrate_job()
    await _jobs_pkg.scheduled_summary_job()
    await db_diet_job()
    await interest_signals_purge()


async def wiki_items_fts_sync_job() -> None:
    """v0.6 Phase 6: wiki_items_fts 失同步自愈.

    正常路径: 073_v0.6_wiki_items_fts_sync.sql 的 3 触发器 (AI/AD/AU)
    自动维护 wiki_items_fts 与 knowledge_items 同步. 本 job 是兜底:
    触发器被误删 / 大批量历史数据迁移后, 比较两侧 COUNT, 失同步则
    ``INSERT INTO wiki_items_fts(wiki_items_fts) VALUES('rebuild')``
    (FTS5 的增量 rebuild 自愈命令).
    """
    try:
        from backend.repository.db import get_connection, knowledge_items_table

        def _sync():
            conn = get_connection()
            cur = conn.execute(
                f"SELECT (SELECT COUNT(*) FROM {knowledge_items_table()}),"
                " (SELECT COUNT(*) FROM wiki_items_fts)"
            )
            src_count, fts_count = cur.fetchone()
            if src_count != fts_count:
                _logger.warning(
                    f"wiki_items_fts_sync_job: drift detected "
                    f"(knowledge_items={src_count}, wiki_items_fts={fts_count}); "
                    "rebuilding"
                )
                # FTS5 没有 DELETE FROM 语法; 用 'delete-all' 命令清空 (SQLite
                # 3.7.4+, 对 content='/external 表都支持; content='' 表更稳)。
                # 'delete-all' 会清除全部 rowid 数据但保留表结构, 之后可重新
                # INSERT 填充。
                conn.execute(
                    "INSERT INTO wiki_items_fts(wiki_items_fts) VALUES('delete-all')"
                )
                conn.execute(
                    f"""
                    INSERT INTO wiki_items_fts(rowid, id, title, topic, tags, type)
                    SELECT rowid, id, IFNULL(title, ''), IFNULL(topic, ''),
                           IFNULL(tags, ''), IFNULL(type, '')
                    FROM {knowledge_items_table()}
                    """
                )
                conn.execute(
                    "INSERT INTO wiki_items_fts(wiki_items_fts) VALUES('optimize')"
                )

        await asyncio.to_thread(_sync)
    except Exception as e:
        # 表可能不存在 (旧 DB, 073 未跑), 不报严重错
        _logger.debug(f"wiki_items_fts_sync_job: {e}")


async def profile_decay_job() -> None:
    """v1.7 Phase 5: 每日 03:00 Shanghai 衰减所有 profile 权重."""
    try:
        from backend.services.profile_service import decay_all
        n = await asyncio.to_thread(decay_all)
        _logger.info(f"profile_decay_job: decayed {n} entries")
    except Exception as e:
        _logger.error(f"profile_decay_job crashed: {e}")


async def retention_decay_job() -> None:
    """周 job: 扫 ``llm-wiki-2.0/retention.json``, 按 Ebbinghaus 公式更新 current_score。

    关闭策略: ``config.llm_wiki_v2=False`` 时直接跳过。
    """
    from backend.config import config

    if not config.llm_wiki_v2:
        _logger.info("retention_decay_job skipped (llm_wiki_v2 disabled)")
        return

    from backend.services.retention_engine import run_decay

    _t0 = datetime.now(tz=timezone.utc)
    retention_path = config.llm_wiki_v2_path / "retention.json"
    try:
        stats = run_decay(retention_path)
        _logger.info(
            f"retention_decay_job: {stats} (path={retention_path})"
        )
    except Exception as e:
        _logger.error(f"retention_decay_job crashed: {e}")
        try:
            job_done_event("retention_decay", "retention_decay", 0, ok=False)
        except Exception:  # noqa: S110  # 崩溃兜底里的心跳失败不掩盖原始错误(已 logger.error)
            pass
        return
    duration_ms = int((datetime.now(tz=timezone.utc) - _t0).total_seconds() * 1000)
    ok = stats.get("errors", 0) == 0
    try:
        job_done_event("retention_decay", "retention_decay", duration_ms, ok=ok)
    except Exception:  # noqa: S110  # job 心跳写入失败不阻塞任务收尾
        pass


async def attention_aggregate_job() -> None:
    """Phase 17: 每 30 分钟聚合 attention 事件并更新 attention_score。

    调用 attention_scorer.batch_score() 批量计算。
    清理 30 天前的过期 attention_events。
    """
    try:
        from backend.services.attention_scorer import batch_score

        result = await asyncio.to_thread(batch_score)
        _logger.info(f"attention_aggregate_job: updated={result.get('updated')}, errors={result.get('errors')}")

        # 清理 30 天前的过期事件
        from datetime import datetime, timedelta, timezone

        from backend.repository.db import get_connection

        cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()

        # D-3: async 内同步 sqlite → to_thread
        def _purge_expired_events(cutoff_iso: str) -> int:
            conn = get_connection()
            conn.execute(
                "DELETE FROM attention_events WHERE created_at < ?", (cutoff_iso,)
            )
            return conn.total_changes

        deleted = await asyncio.to_thread(_purge_expired_events, cutoff)
        _logger.info(f"attention_aggregate_job: cleaned {deleted} expired events")
    except Exception as e:
        _logger.error(f"attention_aggregate_job crashed: {e}")


async def planning_action_check_job() -> None:
    """Phase 13: 每 600s 生成规划动作."""
    from backend.services.planning_service import PlanningService
    try:
        service = PlanningService()
        report = await asyncio.to_thread(service.generate_actions)
        # P0-10: 全零报告 (例行空转) → DEBUG; 有动作生成保持 info
        _total = sum(v for v in report.values() if isinstance(v, int))
        _log = logger.info if _total else logger.debug
        _log(
            "planning_action_check_job: "
            + " ".join(f"{k}={v}" for k, v in report.items())
        )
    except Exception as e:
        logger.error(f"planning_action_check_job crashed: {e}")


async def scheduled_stats_job() -> None:
    """Phase 1f Task 6.9: 定时回收已发布文章统计数据。

    每日 06:00 (Asia/Shanghai) 触发。
    失败只 log.error，不抛异常。
    """
    try:
        from backend.services.stats_recycle_service import recycle_stats

        result = await asyncio.to_thread(recycle_stats)
        _logger.info(
            f"scheduled_stats_job: recycled={result.get('recycled')}, "
            f"skipped={result.get('skipped')}"
        )
    except Exception as e:
        _logger.error(f"scheduled_stats_job crashed: {e}")


def _reap_expired_v1_intents() -> int:
    """P0-E (FIRST_PRINCIPLES_ANALYSIS 2026-09-11): 回收超时未 commit 的 v1 evidence intent。

    INTENT_TIMEOUT_SEC=3600 → 频率匹配小时级 observability_ttl_job (不新增 job
    注册, 避免架构数字 churn)。失败由调用方 try/except 降级为 warning, 不影响
    TTL 清理主链。
    """
    from backend.services.v1_evidence_service import V1EvidenceService

    reaped = V1EvidenceService().reap_expired_intents()
    return len(reaped)


@instrument_job("observability_ttl")
async def observability_ttl_job() -> None:
    """v0.7 Batch 1+③+④: 观测表 TTL 清理 — 按迁移 080/081/082 的 retention 注释执行。

    job_runs 30d / agent_runs 30d / process_events 14d / audit_log 90d /
    api_events 7d (Batch ③) / observability_alerts 30d (Batch ④)。
    llm_usage_log 由 retention.json `scheduled_in == "telemetry_window"` 路径
    维护 (沿用现有周日凌晨清理链); 本 job 不重复清理。

    每小时一次: 6 张表均为追加写入, 缓慢累积, 高频清理能把单次 DELETE
    控制在毫秒级; 同时错峰 telemetry_window (周日凌晨) 的批量清理。
    """
    try:
        from datetime import datetime, timedelta, timezone

        from backend.repository.db import get_connection

        now = datetime.now(timezone.utc)
        ttl_table = {
            "job_runs": now - timedelta(days=30),
            "agent_runs": now - timedelta(days=30),
            "process_events": now - timedelta(days=14),
            "audit_log": now - timedelta(days=90),
            "api_events": now - timedelta(days=7),
            "observability_alerts": now - timedelta(days=30),
        }
        ts_column = {
            "job_runs": "started_at",
            "agent_runs": "started_at",
            "process_events": "occurred_at",
            "audit_log": "occurred_at",
            "api_events": "occurred_at",
            "observability_alerts": "fired_at",
        }
        # D-3: async 内同步 sqlite → to_thread
        def _delete_ttl_rows() -> tuple[int, dict]:
            total = 0
            per = {}
            for table, cutoff in ttl_table.items():
                col = ts_column[table]
                cur = get_connection().execute(
                    f"DELETE FROM {table} WHERE {col} < ?", (cutoff.isoformat(),)
                )
                per[table] = cur.rowcount
                total += cur.rowcount
            return total, per

        deleted_total, per_table = await asyncio.to_thread(_delete_ttl_rows)
        # P0-E: 顺路回收超时 evidence intent (小时级周期与 INTENT_TIMEOUT_SEC
        # 匹配)。失败只 warning — intent 回收是尽力而为, 不拖垮 TTL 清理主链。
        try:
            reaped = await asyncio.to_thread(_reap_expired_v1_intents)
            if reaped:
                _logger.info(
                    f"observability_ttl_job: reaped {reaped} expired v1 evidence intents"
                )
        except Exception as reap_err:
            _logger.warning(
                f"observability_ttl_job: reap_expired_v1_intents failed (ignored): {reap_err}"
            )
        _logger.info(
            f"observability_ttl_job: deleted={deleted_total} per_table={per_table}"
        )
    except Exception as e:
        _logger.error(f"observability_ttl_job crashed: {e}")
        # DEV-0321: TTL 停摆 = 观测表无限累积。instrument 会记 job_runs
        # failed, 但 job.failure_rate_pct 阈值规则尚未被 evaluate 实现 —
        # 直接进告警链补这个缺口, 再照旧 raise。
        await _fire_alert(
            metric="observability_ttl.failure", level="warn", value=1.0,
            detail={"job": "observability_ttl",
                    "error": f"{type(e).__name__}: {e}"},
            source="observability_ttl",
        )
        raise  # 让 instrument_job 落 ok=False


@instrument_job("observability_aggregator")
async def observability_aggregator_job() -> None:
    """v0.7 Batch ③: api_events → api_metrics_hourly roll-up.

    每小时跑一次, 重算最近 2h 防小时边界跨越 (与 ttl 错峰运行避免同窗口).
    p50/p95 走 Python 二次扫描: GROUP BY 拉出 (hour, path_template) 各分组的
    duration_ms 列表, 取 COUNT*0.50 / COUNT*0.95 位置 (sorted 索引).

    SQL correlated subquery 在 SQLite 不能引用外层 SELECT 别名或外层 FROM 表,
    复杂度受限; 用两步走比单条 SQL 更清晰且基数 < 10k/h/path 时差异可忽略。
    主键 (hour, path_template) INSERT OR REPLACE 幂等.
    """
    try:
        from datetime import datetime, timedelta, timezone

        from backend.repository.db import get_connection

        now = datetime.now(timezone.utc)
        cutoff = (now - timedelta(hours=2)).isoformat()

        # D-3: async 内同步 sqlite → to_thread (整段拉取 + 聚合 + 幂等写回)
        def _aggregate_buckets(since: str) -> int:
            # 1) 拉取每个 (hour, path_template) 的 duration_ms 列表
            rows = get_connection().execute(
                "SELECT strftime('%Y-%m-%dT%H', occurred_at) AS hr, "
                "path_template, duration_ms, status "
                "FROM api_events WHERE occurred_at > ? ORDER BY hr, path_template, duration_ms",
                (since,),
            ).fetchall()

            # 2) Python 聚合: p50/p95 + total/errors/max
            agg_buckets: dict[tuple[str, str], list[int]] = {}
            errors_map: dict[tuple[str, str], int] = {}
            max_map: dict[tuple[str, str], int] = {}
            for r in rows:
                key = (r["hr"], r["path_template"])
                agg_buckets.setdefault(key, []).append(int(r["duration_ms"]))
                if int(r["status"]) >= 500:
                    errors_map[key] = errors_map.get(key, 0) + 1
                v = int(r["duration_ms"])
                if key not in max_map or v > max_map[key]:
                    max_map[key] = v

            # 3) 写回 (幂等)
            n = 0
            conn = get_connection()
            for (hr, path), durs in agg_buckets.items():
                durs_sorted = sorted(durs)
                n_count = len(durs_sorted)
                p50 = durs_sorted[max(0, int(n_count * 0.50))] if n_count else 0
                p95 = durs_sorted[max(0, min(n_count - 1, int(n_count * 0.95)))] if n_count else 0
                total = n_count
                errors = errors_map.get((hr, path), 0)
                max_ms = max_map.get((hr, path), 0)
                conn.execute(
                    "INSERT OR REPLACE INTO api_metrics_hourly "
                    "(hour, path_template, total, errors, p50_ms, p95_ms, max_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (hr, path, total, errors, p50, p95, max_ms),
                )
                n += 1
            return n

        n = await asyncio.to_thread(_aggregate_buckets, cutoff)
        _logger.info(f"observability_aggregator_job: upserted={n} buckets (since {cutoff})")
        # D3 (Batch ⑧): SSE 推送到前端, 替代 polling
        try:
            from backend.core.events import publish_event

            await publish_event(
                "observability.update",
                {"source": "aggregator", "buckets": n, "since": cutoff},
            )
        except Exception as e:
            _logger.debug(f"publish_event aggregator failed: {e}")
    except Exception as e:
        _logger.error(f"observability_aggregator_job crashed: {e}")
        raise


# v0.7 Batch ④: 阈值检查 — 拉 settings.kv 规则 → 扫 api_events 1h 摘要 →
# 评估 breach → 写 observability_alerts (cooldown 防止同阈值风暴).
@instrument_job("observability_threshold_check")
async def observability_threshold_check_job() -> None:
    """每小时跑一次, 与 aggregator 错峰 (aggregator 起点 +5min).

    cooldown 策略: 同 (metric, level) 已存在 cooldown_until > now 的活跃告警,
    跳过本轮 — 不重复刷屏.
    """
    try:
        from datetime import datetime, timezone

        from backend.observability_records import record_audit
        from backend.repository.db import get_connection
        from backend.services.observability_thresholds import (
            DEFAULT_THRESHOLDS,
            evaluate,
            load_thresholds,
        )

        now = datetime.now(timezone.utc)
        cooldown_min = int(DEFAULT_THRESHOLDS["alerts"]["cooldown_minutes"])
        dispatch_tasks: list = []  # D2 (Batch ⑧): 收集本轮 dispatch 任务

        # 1) 拉阈值规则
        try:
            thresholds = load_thresholds()
        except Exception as e:
            _logger.warning(f"observability_threshold_check_job: load_thresholds failed, using defaults: {e}")
            thresholds = DEFAULT_THRESHOLDS

        # 2) 计算最近 60min api 摘要 (复用 Batch ③ summary 逻辑的轻量版)
        cutoff = (now - timedelta(minutes=60)).isoformat()

        # D-3: async 内同步 sqlite → to_thread
        def _api_summary(since: str) -> tuple[int, int, int]:
            conn = get_connection()
            row = conn.execute(
                "SELECT COUNT(*) AS total, "
                "SUM(CASE WHEN status >= 500 THEN 1 ELSE 0 END) AS errors "
                "FROM api_events WHERE occurred_at > ?",
                (since,),
            ).fetchone()
            agg_total = int(row["total"] or 0)
            agg_errors = int(row["errors"] or 0)
            # p95: 拉所有 duration_ms 排序取位 (与 aggregator 同算法, 单次扫描)
            durations = [
                int(r["duration_ms"])
                for r in conn.execute(
                    "SELECT duration_ms FROM api_events WHERE occurred_at > ? "
                    "ORDER BY duration_ms",
                    (since,),
                ).fetchall()
            ]
            if not durations:
                return agg_total, agg_errors, 0
            idx = max(0, min(len(durations) - 1, int(len(durations) * 0.95)))
            return agg_total, agg_errors, durations[idx]

        total, errors, p95_latency_ms = await asyncio.to_thread(_api_summary, cutoff)
        error_rate_pct = (errors / total * 100) if total > 0 else 0.0

        # 3) 评估
        breaches = evaluate(
            api_summary={"error_rate_pct": error_rate_pct, "p95_latency_ms": p95_latency_ms},
            thresholds=thresholds,
        )

        # 4) cooldown 去重 + 写入
        new_alerts = 0

        # D-3: async 内同步 sqlite → to_thread
        def _insert_breach_alert(breach) -> int | None:
            """cooldown 窗口内不写 → None; 否则返回新告警行 id。"""
            conn = get_connection()
            existing = conn.execute(
                "SELECT id, cooldown_until FROM observability_alerts "
                "WHERE metric = ? AND level = ? AND acked = 0 "
                "ORDER BY fired_at DESC LIMIT 1",
                (breach.metric, breach.level),
            ).fetchone()
            if existing and existing["cooldown_until"] > now.isoformat():
                return None  # cooldown 期间跳过
            conn.execute(
                "INSERT INTO observability_alerts "
                "(level, metric, value, threshold, window_minutes, detail, "
                "fired_at, cooldown_until, acked) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
                (
                    breach.level, breach.metric, breach.value, breach.threshold,
                    breach.window_minutes, json.dumps(breach.detail or {}),
                    now.isoformat(),
                    (now + timedelta(minutes=cooldown_min)).isoformat(),
                ),
            )
            return conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]

        for breach in breaches:
            alert_rowid = await asyncio.to_thread(_insert_breach_alert, breach)
            if alert_rowid is None:
                continue
            new_alerts += 1
            # 同步入 audit_log (沿用 Batch ② audit pattern, action=threshold.breach)
            try:
                record_audit(
                    action="threshold.breach",
                    target=breach.metric,
                    status="warn",
                    detail=f"{breach.level} {breach.value} >= {breach.threshold}",
                )
            except Exception as e:
                _logger.debug(f"record_audit threshold.breach failed: {e}")

            # D2 (Batch ⑧): 投递到已配置 channels (webhook / slack / feishu / dingtalk / email)
            # 不阻塞主路径: 收集本轮所有 dispatch task, 退出循环后统一 await
            try:
                from backend.services.alert_channels import AlertPayload
                from backend.services.alert_dispatcher import dispatch

                payload = AlertPayload(
                    metric=breach.metric,
                    level=breach.level,
                    value=breach.value,
                    threshold=breach.threshold,
                    window_minutes=breach.window_minutes,
                    detail=breach.detail or {},
                    fired_at=now.isoformat(),
                    source="observability_thresholds",
                )
                dispatch_tasks.append(dispatch(payload, alert_id=alert_rowid))
            except Exception as e:
                _logger.debug(f"alert dispatch schedule failed: {e}")

            # D3 (Batch ⑧): SSE 推送 breach, 前端可立即高亮 (替代 polling 5s 延迟)
            try:
                from backend.core.events import publish_event

                await publish_event(
                    "observability.breach",
                    {
                        "alert_id": alert_rowid,
                        "level": breach.level,
                        "metric": breach.metric,
                        "value": breach.value,
                        "threshold": breach.threshold,
                    },
                )
            except Exception as e:
                _logger.debug(f"publish_event breach failed: {e}")

        # D2: 集中 await 所有本轮创建的 dispatch tasks (并发执行, 失败 swallow)
        for t in dispatch_tasks:
            try:
                await t
            except Exception as e:
                _logger.debug(f"await dispatch failed: {e}")

        await asyncio.to_thread(scan_zero_output_alerts)  # A5: 供给型 job 连续零产出守卫
        _logger.info(
            f"observability_threshold_check_job: "
            f"errors={errors}/{total}={error_rate_pct:.2f}% p95={p95_latency_ms}ms "
            f"breaches={len(breaches)} new={new_alerts}"
        )
    except Exception as e:
        _logger.error(f"observability_threshold_check_job crashed: {e}")
        raise


# 注: Batch ⑤ 可在此处加 metrics aggregate helpers.


# v0.11.0 FR-9: critical 告警 24h 未 ack → 升级提醒 (断点 6「告警零闭环」的推动侧)
ALERT_ACK_SLA_HOURS = 24


async def alert_ack_sla_job() -> None:
    """critical 且未 ack 超过 24h 的告警: 逐条走 dispatch 升级提醒 + 审计留痕。

    - 防刷屏: 升级时间戳写进行 detail JSON (`escalated_at`), 同一条每 24h 最多
      升级一次; ack 后自然出局 (acked=0 才扫)。
    - 时间比较同格式纪律 (DEV-0550 R1 P3-1 教训): 两侧都用 Python isoformat,
      不与 sqlite datetime('now') 空格格式混比。
    - D-3 (async sqlite 守卫, 先例 observability_threshold_check_job): 同步扫表/
      打标收进内嵌 def, 经 asyncio.to_thread 调用; async 体只做 dispatch。
    - 不抛主路径: dispatch/审计失败仅 log, 单条异常不影响其余行。
    """
    try:
        from backend.observability_records import record_audit

        now = datetime.now(timezone.utc)
        cutoff = (now - timedelta(hours=ALERT_ACK_SLA_HOURS)).isoformat()

        def _escalate_marked() -> list[dict]:
            """同步段: 扫描 + 逐条打标 (escalated_at 防刷屏), 返回待投递行。"""
            from backend.repository.db import get_connection

            conn = get_connection()
            rows = conn.execute(
                "SELECT id, metric, value, threshold, window_minutes, detail, fired_at "
                "FROM observability_alerts "
                "WHERE level = 'critical' AND acked = 0 AND fired_at <= ? "
                "ORDER BY fired_at",
                (cutoff,),
            ).fetchall()
            marked: list[dict] = []
            for r in rows:
                try:
                    detail = json.loads(r["detail"] or "{}") if r["detail"] else {}
                except ValueError:
                    detail = {}
                if not isinstance(detail, dict):
                    detail = {}
                last = str(detail.get("escalated_at") or "")
                if last and last > cutoff:
                    continue  # 24h 内已升级过, 不刷屏 (同 isoformat 格式比较)
                detail["escalated_at"] = now.isoformat()
                detail["escalation"] = (
                    f"critical unacked > {ALERT_ACK_SLA_HOURS}h (v0.11.0 FR-9 ack SLA)"
                )
                conn.execute(
                    "UPDATE observability_alerts SET detail = ? WHERE id = ?",
                    (json.dumps(detail, ensure_ascii=False), r["id"]),
                )
                try:
                    record_audit(
                        actor="system", action="alert.escalation",
                        target=r["metric"], status="critical",
                        detail=f"alert #{r['id']} unacked > {ALERT_ACK_SLA_HOURS}h",
                    )
                except Exception as e:
                    _logger.debug(f"alert_ack_sla_job record_audit failed: {e}")
                marked.append({**dict(r), "detail_marked": detail})
            return marked

        marked = await asyncio.to_thread(_escalate_marked)
        for r in marked:
            try:
                from backend.services.alert_channels import AlertPayload
                from backend.services.alert_dispatcher import dispatch

                await dispatch(
                    AlertPayload(
                        metric=r["metric"], level="critical",
                        value=float(r["value"]), threshold=float(r["threshold"]),
                        window_minutes=int(r["window_minutes"]),
                        detail={**r["detail_marked"], "alert_id": r["id"], "fired_at": r["fired_at"]},
                        fired_at=now.isoformat(),
                        source="alert_ack_sla",
                    ),
                    alert_id=int(r["id"]),
                )
            except Exception as e:
                _logger.debug(f"alert_ack_sla_job dispatch failed: {e}")
        if marked:
            _logger.info(f"alert_ack_sla_job: escalated={len(marked)}")
    except Exception as e:
        _logger.error(f"alert_ack_sla_job crashed: {e}")
        raise
