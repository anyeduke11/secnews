"""advice_auto_tick — 推手链路「情报→建议」自动段 (B2 / spec §3, 每 30min)。

从 `maintenance.py` 拆出（v0.10.0 FR-5）：`maintenance.py` 是已登记的巨型文件
（`test_large_file_guard` 锁「只减不增」），FR-5 要求 job 返回 dict 以便
`instrument_job` 落 `job_runs.meta_json`，逻辑放在原文件会顶破基线。

`maintenance.py` 通过``from .advice_tick import ...`` 重新导出下列符号，因此
`maintenance._run_advice_tick` / `maintenance._rank_by_interest` 等既有测试契约
保持不变（patch 点仍落在 maintenance 命名空间）。
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.logging_config import logger

_logger = logger.bind(component="jobs")

# 只看近 N 小时有活动 (含确认) 的已确认情报; interest 加权后每轮最多处理条数
ADVICE_TICK_WINDOW_HOURS = 24
ADVICE_TICK_TOP = 10
ADVICE_TICK_FAIL_LIMIT = 3      # 连续失败达此数 → 本 tick 熔断
ADVICE_TICK_FAIL_KEY = "advice_auto_tick_fail_count"  # settings KV 计数键


def recent_confirmed_intel(hours: int, limit: int = 200) -> list[dict]:
    """取近 ``hours`` 小时有更新 (含确认) 的已确认情报原始列表 (未排序)。

    复用 intel_service.list_items (已按最近活动倒序); 以 ``updated_at`` 作为活跃
    时间锚 —— 刚被确认的老情报也会进入本轮候选。
    """
    from backend.services import intel_service

    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    data = intel_service.list_items(status="confirmed", limit=limit)
    picked: list[dict] = []
    for item in data.get("items", []):
        ts = item.get("updated_at") or item.get("created_at") or ""
        if str(ts) >= cutoff:
            picked.append(item)
    return picked


def rank_by_interest(
    items: list[dict], *, stats: dict[str, Any] | None = None
) -> list[dict]:
    """interest_engine 加权排序 (情报域 boost × 情报基础相关度), 取 top≤10。

    v0.9.0 V1-2: 查表键轴改为 **intel_domain** —— 经
    ``get_intel_domain_boost_map()`` (InterestDomain→PracticeDomain 唯一桥) 取乘子。
    修复前直接拿 intel_domain 查 practice 轴表, 两轴交集为空 ⇒ 命中恒 0、
    乘子恒 1.0、排序恒等原序 (PRD §3.6 #1 / K3 空转)。

    ``stats`` (调用方传入的可变字典) 回填观测字段, 供 tick 日志/退出判据消费:
      boost_applied  命中桥表且乘子 ≠ 1.0 的条数 (K3「真生效」计数 —— 修复前恒 0)
      boost_uniform  乘子按 1.0 计数的条数 (未入桥的 other / 脏值 / 乘子恰为 1.0)
      key_miss       intel_domain 不在桥表内的条数 (other 之外的值须显式暴露)
    兴趣引擎不可用 / 无 boost 时按上游「最近优先」原序截断 (不阻断本轮, R2 可见降级)。
    """
    if not items:
        return []
    try:
        from backend.services.interest_engine_service import InterestEngineService

        boost_map = InterestEngineService().get_intel_domain_boost_map() or {}
    except Exception as e:  # 兴趣引擎不可用 → 降级原序
        _logger.warning("advice_auto_tick: 兴趣加权不可用 ({}), 按默认序处理", e)
        if stats is not None:
            stats.update({"boost_applied": 0, "boost_uniform": len(items), "key_miss": 0})
        return items[:ADVICE_TICK_TOP]
    if not boost_map:
        if stats is not None:
            stats.update({"boost_applied": 0, "boost_uniform": len(items), "key_miss": 0})
        return items[:ADVICE_TICK_TOP]

    applied = miss = 0
    scored: list[tuple[float, dict]] = []
    for it in items:
        key = it.get("intel_domain") or ""
        base = max(
            float(it.get("confidence") or 0.0),
            float(it.get("match_score") or 0.0),
        )
        if key not in boost_map:  # other / 脏值 → 不施加偏好 (乘子按 1.0 计入)
            miss += 1
            scored.append((base, it))
            continue
        boost = float(boost_map[key])
        scored.append((base * boost, it))
        if boost != 1.0:
            applied += 1

    if miss:
        _logger.warning(
            "advice_auto_tick: {}/{} 条情报 intel_domain 未入 boost 桥 (乘子按 1.0), "
            "请核对 IntelDomain 取值与 INTEL_DOMAIN_BOOST_BRIDGE 是否漂移",
            miss, len(items),
        )
    if stats is not None:
        stats.update(
            {"boost_applied": applied, "boost_uniform": len(items) - applied,
             "key_miss": miss}
        )
    # sorted 稳定: 同权重保持上游「最近优先」原序 —— 消融对照的可复现前提
    return [it for _w, it in sorted(scored, key=lambda p: -p[0])][:ADVICE_TICK_TOP]


def run_advice_tick(
    *,
    recent_fn: Any = None,
    rank_fn: Any = None,
) -> dict:
    """同步执行一轮 advice 生成 (在 asyncio.to_thread 内跑)。

    候选 → 逐条 ``generate_for_intel`` (服务层 find_active_anchor 内部去重)
    → 连续失败计数 (settings KV) 达阈值即本 tick 熔断; 任一条成功清零计数。

    ``recent_fn`` / ``rank_fn`` 允许注入（`maintenance` 侧注入其命名空间里的
    ``_recent_confirmed_intel`` / ``_rank_by_interest``，保住既有 patch 契约）。

    v0.8.12 AI 原生自动推进: LLM 通道优先用 pi 适配层 (不可用则交回默认 ai_hub),
    并按 AI 语义相关性选画像 (替代对新闻型情报不可达的字面匹配)。生成结果仍保持
    **draft** 供人工事后审核 (owner 裁决: 行动层建议不自动确认)。
    """
    recent = recent_fn or recent_confirmed_intel
    rank = rank_fn or rank_by_interest
    from backend.repository.settings_repo import SettingsRepository
    from backend.services import advice_service

    # LLM 通道: pi 可用则用 pi, 否则退回 generate_for_intel 默认 ai_hub 路径
    caller = None
    try:
        from backend.services import llm_pi_service

        if llm_pi_service.available():
            caller = llm_pi_service.call
    except Exception as e:  # pi 适配层不可用不阻断 (退回 ai_hub)
        _logger.debug("advice_auto_tick: pi 通道不可用 ({}), 退回默认 ai_hub", e)

    settings = SettingsRepository()
    fail_count = int(settings.get(ADVICE_TICK_FAIL_KEY, 0) or 0)
    if fail_count >= ADVICE_TICK_FAIL_LIMIT:
        _logger.error(
            "advice_auto_tick 熔断开启 (连续 {} 次失败 ≥{}), 本轮跳过并等待成功清零",
            fail_count, ADVICE_TICK_FAIL_LIMIT,
        )
        return {"skipped": "circuit_open", "generated": 0, "fail_count": fail_count}

    boost_stats: dict[str, Any] = {}
    pool = recent(ADVICE_TICK_WINDOW_HOURS)
    ranked = rank(pool, stats=boost_stats)
    generated = attempted = suppressed = 0
    trial_generated = 0  # v0.11.0 FR-3: 其中低相关标注条数
    for item in ranked:
        intel_ref = item.get("id")
        if not intel_ref:
            continue
        # V1-3: 活跃阻断记录回读 —— 与 advice_service 同一判定函数 (单一真相源),
        # 此处仅用于「跳过 + 计数」; 回转 (reverted=1) 后自动恢复生成。
        if advice_service.active_suppression(intel_ref) is not None:
            suppressed += 1
            continue
        attempted += 1
        # AI 语义相关性选画像 (一次 LLM 覆盖全部 active 画像); 不可用则交回确定性匹配
        relevance_caller = None
        if caller is not None:
            try:
                from backend.services import workbench_pilot_service

                selected = workbench_pilot_service.ai_relevant_profile_ids(item, caller)
                relevance_caller = lambda p, _i, _s=selected: p.id in _s  # noqa: E731
            except Exception as e:  # 判定失败退回确定性匹配
                _logger.warning("advice_auto_tick: AI 相关性判定失败 intel={}: {}", intel_ref, e)
        try:
            drafts = advice_service.generate_for_intel(
                intel_ref, ai_caller=caller, relevance_caller=relevance_caller
            )
        except Exception as e:  # 异常并入失败计数 (下方 None 分支统一处理)
            _logger.warning("advice_auto_tick: generate_for_intel 异常 intel={}: {}", intel_ref, e)
            drafts = None
        # None = AI 不可用 / 生成失败; [] = 成功但无匹配或已去重 (幂等跳过)
        if drafts is None:
            fail_count += 1
            settings.set(ADVICE_TICK_FAIL_KEY, fail_count)
            _logger.warning(
                "advice_auto_tick: 生成失败 intel={} (连续第 {} 次)",
                intel_ref, fail_count,
            )
            if fail_count >= ADVICE_TICK_FAIL_LIMIT:
                _logger.error("advice_auto_tick 熔断: 连续 {} 次失败, 本轮停止", fail_count)
                break
            continue
        # 成功 → 连续失败计数清零
        fail_count = 0
        settings.set(ADVICE_TICK_FAIL_KEY, 0)
        generated += len(drafts)
        trial_generated += sum(1 for d in drafts if d.get("low_relevance"))
    return {
        "candidates": len(ranked), "attempted": attempted,
        "generated": generated, "trial_generated": trial_generated,
        "fail_count": fail_count,
        "pool": len(pool), "suppressed": suppressed,
        **boost_stats,
    }


async def run_tick_job(tick_fn: Any = None) -> dict:
    """执行一轮 tick 并返回**结构化结果**（`instrument_job` 据此落 meta / ok）。

    ``tick_fn`` 允许调用方注入（`maintenance` 侧注入其命名空间里的
    ``_run_advice_tick``，保住既有的 ``monkeypatch.setattr(maintenance, ...)`` 契约）。

    v0.10.0 FR-5: 必须返回 dict —— ``instrument_job`` 只在 job 返回 dict 时落
    ``job_runs.meta_json``; 此前返回 None 导致 108 条 advice tick meta 全空,
    K3 KPI 恒 null。熔断路径也带 ``boost_applied=0``, 使「tick 跑了但无 boost」与
    「未落账」可区分；未捕获异常返回 ``errors>0``，让 instrument_job 记 ok=False
    （不吞成假成功，也不把异常抛给调度器）。
    """
    fn = tick_fn or run_advice_tick
    try:
        result = await asyncio.to_thread(fn)
    except Exception as e:
        _logger.error("advice_auto_tick job failed: {}", e)
        return {"errors": 1, "error": f"{type(e).__name__}: {e}", "boost_applied": 0}
    # 熔断路径也必须带 boost_applied=0, K3 才能区分「tick 跑了但无 boost」
    result.setdefault("boost_applied", 0)
    if result.get("skipped") == "circuit_open":
        _logger.warning(
            "advice_auto_tick skipped: circuit_open fail_count={}",
            result.get("fail_count"),
        )
        return result
    _logger.info(
        "advice_auto_tick done: pool={} candidates={} boost_applied={} "
        "key_miss={} suppressed={} attempted={} generated={}",
        result.get("pool"), result.get("candidates"), result.get("boost_applied"),
        result.get("key_miss"), result.get("suppressed"),
        result.get("attempted"), result.get("generated"),
    )
    return result


__all__ = [
    "ADVICE_TICK_FAIL_KEY",
    "ADVICE_TICK_FAIL_LIMIT",
    "ADVICE_TICK_TOP",
    "ADVICE_TICK_WINDOW_HOURS",
    "rank_by_interest",
    "recent_confirmed_intel",
    "run_advice_tick",
    "run_tick_job",
]