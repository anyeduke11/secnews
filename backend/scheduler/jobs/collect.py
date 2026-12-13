"""collect 域 scheduler job (v0.6 P0-③ 自 jobs.py 按域拆分)。
实现为搬运原文；跨域 job 调用经包命名空间动态解析以保住
patch("backend.scheduler.jobs.<fn>") 测试契约。
"""
import asyncio
import os
from datetime import timezone

import backend.scheduler.jobs as _jobs_pkg
from backend.logging_config import logger

_logger = logger.bind(component="jobs")


async def collect_all_job() -> None:
    """周期性执行完整采集 + post-ingest 链。

    v1.8 R3: trend_rebuild / wiki_items_fts_sync / security_enrichment /
    url_content_check / export_rebuild 从独立定时 job 收敛为采集
    尾部链式执行 — 这些都是「数据变更后才有意义」的重建/检查, 独立
    定时在无新数据时纯属空转。采集失败时跳过链 (数据未变)。

    v0.8.8 C2.6-P0d: 移除 fts_rebuild_job —— 它只对 0 行死表
    ``unified_fts`` (migration 033) 做 REBUILD, 全仓无查询消费点;
    真正在用的 ``hotspots_fts`` 碎片治理见 ``scripts/rebuild_fts_index.py``。
    """
    if _jobs_pkg._service is None:
        _logger.error("service not initialized, skipping collect_all_job")
        return
    try:
        report = await _jobs_pkg._service.run_once()
        _logger.info(
            f"collect_all_job: total={report.total}, "
            f"success={report.success_count}, failed={report.failed_count}, "
            f"duration={report.duration_ms}ms"
        )
    except Exception as e:
        _logger.error(f"collect_all_job crashed: {e}")
        return
    # ---- post-ingest 链 (各 job 内部自带异常隔离, 不会中断彼此) ----
    await _jobs_pkg.trend_rebuild_job()
    await _jobs_pkg.wiki_items_fts_sync_job()
    await _jobs_pkg.security_enrichment_job()
    await url_content_check_job()
    await _jobs_pkg.export_rebuild_job()
    # ---- 复利驱动器①: 即时分类 (不等待 30min 周期) ----
    await _classify_new_items()
    # ---- 自动入管规则引擎 (2026-09-26, 设计稿 §3.2; 内部全 try-except) ----
    await _auto_intake_tick()
    # ---- 资讯告警评估 (2026-09-27 四模式 P1; 内部全 try-except) ----
    await _news_alert_tick()
    # ---- 精选评分 (2026-09-27 四模式 P2; 内部全 try-except) ----
    await _pick_score_tick()
    # ---- 拒收日志解释 (2026-10-01 rejection-explain; 内部全 try-except) ----
    await _rejection_explain_tick()


async def _auto_intake_tick() -> None:
    """采集尾部: 自动入管评估 (enabled=false 时零开销返回)。

    run_auto_intake 全程不抛; 此处再兜一层异常隔离, 与 post-ingest 链
    各 job 模式一致, 不阻塞采集主流程。
    """
    try:
        from backend.services.auto_intake_service import run_auto_intake

        result = await asyncio.to_thread(run_auto_intake)
        _logger.info(
            f"auto_intake: evaluated={result['evaluated']} "
            f"intaken={result['intaken']} skipped={result['skipped_domain']} "
            f"limit_reached={result['limit_reached']}"
        )
    except Exception as e:
        _logger.error(f"_auto_intake_tick crashed: {e}")


async def _classify_new_items() -> None:
    """采集 tail 后即时分类新 items（复利驱动器①）。

    P0.4: 只更新 DB, 不回写 md。分类是自动化中间状态, md 只由用户/编译器写。
    只处理最近 5 分钟入库且未分类的条目 (上限 50), 同步 SQL 放 thread pool
    避免阻塞 event loop; 异常隔离不影响采集。
    """
    try:
        from backend.repository.db import get_connection, knowledge_items_table
        from backend.repository.knowledge_repo import knowledge_repo
        from backend.services.auto_classifier import classify_items_with_ai

        def _run() -> tuple[int, int]:
            conn = get_connection()
            rows = conn.execute(
                "SELECT id, title, tags, source_url, domain, type, difficulty "
                f"FROM {knowledge_items_table()} "
                "WHERE (domain IS NULL OR type IS NULL OR difficulty IS NULL) "
                "AND ingested_at > datetime('now', '-5 minutes', 'utc') "
                "ORDER BY ingested_at ASC LIMIT 50"
            ).fetchall()
            if not rows:
                return 0, 0
            items = [dict(r) for r in rows]
            # P1-2c 主流量化: 纯规则优先, gate ai_classify 开且 domain miss
            # 时预算内 LLM 增援 (桥 kl stub tags=[] 是 miss 大户 → AI 分类
            # 补 domain); 预算用尽诚实保留 None, llm_used 留痕。
            classified, llm_used = classify_items_with_ai(items)
            updated = 0
            for d in classified:
                item_id = d.get("id")
                if not item_id:
                    continue
                db_item = knowledge_repo.get_item(item_id)
                if db_item is None:
                    continue
                changed = False
                for field, key in (("domain", "domain"), ("type", "type"),
                                   ("difficulty", "difficulty"), ("topic", "topic")):
                    if d.get(key) and not getattr(db_item, field, None):
                        setattr(db_item, field, d[key])
                        changed = True
                if not changed:
                    continue
                # P0.4: 只更新 DB, 不回写 md (分类是中间状态)
                knowledge_repo.upsert_item(db_item)
                updated += 1
            return updated, llm_used

        count, llm_used = await asyncio.to_thread(_run)
        if count or llm_used:
            _logger.info(
                f"_classify_new_items: {count} items classified "
                f"(llm_used={llm_used})"
            )
    except Exception as e:
        _logger.error(f"_classify_new_items crashed: {e}")


async def url_content_check_job() -> None:
    """Phase 3.5: 抽样跑 URLContent gate。"""
    try:
        from backend.quality.jobs import run_url_content_check

        result = await run_url_content_check()
        _logger.info(
            f"url_content_check_job: {result}"
        )
    except Exception as e:
        _logger.error(f"url_content_check_job crashed: {e}")


async def source_health_check_job() -> None:
    """v1.7 Phase 5: 数据源健康检查 (15min)."""
    try:
        from backend.services.source_health_service import check_all_health
        results = await asyncio.to_thread(check_all_health)
        red = sum(1 for r in results if r.get("status") == "red")
        yellow = sum(1 for r in results if r.get("status") == "yellow")
        if red or yellow:
            _logger.warning(
                f"source_health_check_job: red={red} yellow={yellow}"
            )
    except Exception as e:
        _logger.error(f"source_health_check_job crashed: {e}")


async def source_revival_check_job() -> None:
    """v1.8 Phase 8: 死源复活检查 (每日 03:00 Asia/Shanghai).

    流程
    ----
    1. 读 settings ``quality.revival_dead_for_days`` (默认 7)
    2. 列死源: status='dead' AND last_checked_at < now - N days
    3. 对每条源 HEAD 请求, 2xx/3xx 视为可达 → 标 active + zero_yield_runs=0
    4. 失败/异常: 保留 dead, 记 last_error + 更新 last_checked_at
    5. 写日志: revived=N, still_dead=M, error=K
    6. P1-2: 复活 ≥ 1 个 → 立即触发 1 次 auto catchup (since=now-24h),
       让复活源在下一个 collect_all 周期前就被实测

    注: 此 job 不主动跑全量 collect. 复活后, 下一个 collect_all
    (job 1, 每 5min) 会自然带这些源跑; P1-2 仅作为"立刻验证"加速.
    """
    try:
        from backend.services.source_revival_service import revive_all_dead

        results = await asyncio.to_thread(revive_all_dead)
        revived_count = 0
        if results:
            revived_count = sum(1 for r in results if r.status == "revived")
            still = sum(1 for r in results if r.status == "still_dead")
            error = sum(1 for r in results if r.status == "error")
            _logger.info(
                f"source_revival_check_job: total={len(results)} "
                f"revived={revived_count} still_dead={still} error={error}"
            )

        # P1-2: 复活了源, 立刻 enqueue 1 次 auto catchup 验证
        if revived_count >= 1:
            try:
                from datetime import datetime, timedelta, timezone

                from backend.services.catchup_service import (
                    mark_auto_enqueued,
                    should_enqueue_auto,
                )
                if should_enqueue_auto():
                    from backend.services.catchup_service import enqueue_catchup
                    since = (
                        datetime.now(timezone.utc) - timedelta(hours=24)
                    ).isoformat()
                    until = datetime.now(timezone.utc).isoformat()
                    run_id = await enqueue_catchup(
                        mode="auto",
                        since=since,
                        until=until,
                        categories=None,
                        max_per_source=20,
                    )
                    mark_auto_enqueued()
                    _logger.info(
                        f"source_revival_check_job: triggered auto catchup "
                        f"run_id={run_id} (revived={revived_count})"
                    )
                else:
                    _logger.info(
                        f"source_revival_check_job: revived={revived_count} "
                        f"but auto enqueue in debounce window, skip"
                    )
            except Exception as e:
                _logger.warning(
                    f"source_revival_check_job: post-revival catchup failed: {e}"
                )
    except Exception as e:
        _logger.error(f"source_revival_check_job crashed: {e}")


async def collect_validations_cleanup_job() -> None:
    """P1-1: 每日 04:00 Asia/Shanghai 归档旧 validation issues.

    7d 前的 unresolved issues 标 resolved_at=now, 防止表无限累积.
    不物理删除 — 保留历史, 供未来趋势分析.
    """
    try:
        from backend.services.collect_validator import auto_resolve_old_validations

        n = await asyncio.to_thread(auto_resolve_old_validations, older_than_days=7)
        if n > 0:
            _logger.info(
                f"collect_validations_cleanup_job: archived {n} stale issues "
                f"(older than 7 days)"
            )
        else:
            _logger.debug("collect_validations_cleanup_job: no stale issues")
    except Exception as e:
        _logger.error(f"collect_validations_cleanup_job crashed: {e}")


async def source_scheduler_tick_job() -> None:
    """Phase 3: 源级调度器 tick — 每 60s 查询待调度源并执行单源采集。

    委托 SourceSchedulerService.tick() 执行。
    失败只 log.error，不抛异常（与既有 job 模式一致）。
    """
    try:
        from backend.services.source_scheduler_service import (
            SourceSchedulerService,
            get_scheduler_service,
            set_scheduler_service,
        )

        svc = get_scheduler_service()
        if svc is None:
            # 首次调用时创建实例并注入 collection_service
            _svc = SourceSchedulerService()
            _svc.attach_collection_service(_jobs_pkg._service)
            set_scheduler_service(_svc)
            svc = _svc

        result = await svc.tick()
        if result["scheduled"] > 0:
            # P0-10: 全成功 tick 例行 → DEBUG; 有失败保持 info (需人看见)
            _log = _logger.info if result["failed"] > 0 else _logger.debug
            _log(
                f"source_scheduler_tick_job: scheduled={result['scheduled']} "
                f"succeeded={result['succeeded']} failed={result['failed']} "
                f"skipped={result['skipped']}"
            )
    except Exception as e:
        _logger.error(f"source_scheduler_tick_job crashed: {e}")


async def source_probe_job() -> None:
    """Phase 3: 每日 03:30 Asia/Shanghai 对 dead 源执行 HEAD/GET 探测。

    委托 source_prober.probe_all_dead() 执行。
    失败只 log.error，不抛异常（与既有 job 模式一致）。
    """
    try:
        from backend.services.source_prober import probe_all_dead

        results = await asyncio.to_thread(probe_all_dead)
        alive = sum(1 for r in results if r["status"] == "alive")
        _logger.info(
            f"source_probe_job: probed {len(results)} dead sources, "
            f"alive={alive}"
        )
    except Exception as e:
        _logger.error(f"source_probe_job crashed: {e}")


async def source_alert_eval_job() -> None:
    """Phase 3: 每 300s 对所有活跃源检查告警规则。

    委托 SourceAlerter.evaluate_all() 执行。
    失败只 log.error，不抛异常（与既有 job 模式一致）。
    """
    try:
        from backend.services.source_alerter import SourceAlerter

        alerter = SourceAlerter()
        result = await asyncio.to_thread(alerter.evaluate_all)
        if result["alerts_triggered"] > 0:
            _logger.info(
                f"source_alert_eval_job: checked {result['sources_checked']} sources, "
                f"triggered {result['alerts_triggered']} alerts "
                f"(P1={result['alerts_by_level']['P1']}, P2={result['alerts_by_level']['P2']})"
            )
    except Exception as e:
        _logger.error(f"source_alert_eval_job crashed: {e}")


async def catchup_watchdog_job() -> None:
    """Phase 8: 每 60s 扫 collection_runs, 检测 started_at > 10min 未 finished 的孤儿.

    流程
    ----
    1. 查 ``finished_at IS NULL AND started_at < now-600s`` 的行
    2. 标 ``status='failed', error_msg='watchdog: timeout after 600s'``
    3. 若有孤儿, 防抖 (5min 内不重复) → enqueue 一次 auto catchup
       since=最早孤儿时刻, until=now, categories=all, max_per_source=30
    4. 更新 ``last_orphan_recovery_at`` 时间戳 (供 /api/health 暴露)

    失败只 log.error, 不抛异常 (与既有 job 模式一致).

    v0.6.3 P2-1: 60s 高频 job — DB 扫描/标记 (同步 IO) 移入 worker 线程,
    enqueue_catchup (async) 保留在事件循环。
    """
    import asyncio
    from datetime import datetime, timedelta

    def _scan_and_mark_orphans():
        """同步段: 查孤儿 + 标 failed。返回 (earliest, now_iso, n) 或 None。"""
        from backend.repository.collection_repo import CollectionRepository
        from backend.repository.db import get_connection

        repo = CollectionRepository()
        conn = get_connection()
        cutoff_iso = (
            datetime.now(timezone.utc) - timedelta(seconds=600)
        ).isoformat()
        stuck_rows = conn.execute(
            """
            SELECT id, started_at FROM collection_runs
            WHERE finished_at IS NULL AND started_at < ?
            ORDER BY started_at ASC
            """,
            (cutoff_iso,),
        ).fetchall()
        if not stuck_rows:
            return None
        now_iso = datetime.now(timezone.utc).isoformat()
        stuck_ids = [int(r["id"]) for r in stuck_rows]
        for sid in stuck_ids:
            repo.mark_run_failed_watchdog(sid, now_iso)
        earliest = min(r["started_at"] for r in stuck_rows)
        logger.info(
            f"catchup_watchdog_job: marked {len(stuck_ids)} orphan runs as failed"
        )
        return earliest, now_iso, len(stuck_ids)

    from backend.services.catchup_service import (
        enqueue_catchup,
        mark_auto_enqueued,
        set_last_orphan_recovery_at,
        should_enqueue_auto,
    )

    try:
        result = await asyncio.to_thread(_scan_and_mark_orphans)
        if result is None:
            return
        earliest, now_iso, orphan_count = result

        if should_enqueue_auto():
            try:
                run_id = await enqueue_catchup(
                    mode="auto",
                    since=earliest,
                    until=now_iso,
                    categories=None,  # all
                    max_per_source=30,
                )
                mark_auto_enqueued()
                set_last_orphan_recovery_at(now_iso)
                logger.info(
                    f"catchup_watchdog_job: enqueued auto catchup run_id={run_id} "
                    f"since={earliest} until={now_iso}"
                )
            except Exception as e:
                # enqueue 失败不阻塞 watchdog 主流程, 仅 log
                logger.error(
                    f"catchup_watchdog_job: enqueue auto catchup failed: {e}"
                )
                # 仍然记录恢复时间 (孤儿已标 failed)
                set_last_orphan_recovery_at(now_iso)
        else:
            # 在防抖窗口内, 仅标孤儿失败 + 更新 recovery timestamp
            set_last_orphan_recovery_at(now_iso)
            logger.info(
                f"catchup_watchdog_job: orphans={orphan_count} marked, "
                f"skip enqueue (within {300}s debounce window)"
            )
    except Exception as e:
        logger.error(f"catchup_watchdog_job crashed: {e}")


async def url_full_check_job() -> None:
    """Phase 2.2: 每 5 分钟对未校验条目做 URL 全量校验。

    查询最近 24h 内 url_check_status IS NULL 的条目，
    执行 HEAD 请求验证，结果写入 crawl_url_checks。
    失败只 log.warning，不抛异常。
    """
    try:
        from backend.services.url_batch_check_service import UrlBatchCheckService

        service = UrlBatchCheckService()
        result = await service.run_check(since_minutes=1440, limit=200)
        if result["checked"] > 0:
            _logger.info(
                f"url_full_check_job: checked={result['checked']} "
                f"succeeded={result['succeeded']} failed={result['failed']}"
            )
    except Exception as e:
        _logger.warning(f"url_full_check_job: {e}")


async def alert_evaluator_job() -> None:
    """v1.7 Phase 5: 对新 hotspot 跑告警评估.

    60s 间隔: 复用 evaluate_hotspot 对近期未评估 hotspot 跑规则匹配.
    """
    try:
        from backend.repository.db import get_connection
        from backend.services.alert_service import evaluate_hotspot

        def _scan():
            conn = get_connection()
            rows = conn.execute(
                "SELECT id FROM hotspots "
                "WHERE ingested_at >= datetime('now', '-1 day') "
                "ORDER BY ingested_at DESC LIMIT 50"
            ).fetchall()
            return [r["id"] for r in rows]

        ids = await asyncio.to_thread(_scan)
        evaluated = 0
        for hid in ids:
            try:
                await asyncio.to_thread(evaluate_hotspot, hid)
                evaluated += 1
            except Exception as e:
                _logger.warning(f"alert_evaluator: hotspot {hid} failed: {e}")

        if evaluated:
            _logger.debug(f"alert_evaluator_job: evaluated {evaluated} hotspots")  # P0-10: 60s 例行
    except Exception as e:
        _logger.error(f"alert_evaluator_job crashed: {e}")


async def auto_extract_alert_job() -> None:
    """v1.8 R3: auto_extract + alert_evaluator 合并为单个 60s job。

    两者节奏相同 (60s)、都扫近期 hotspots, 合并后顺序执行减少
    调度器唤醒次数 (各自内部自带异常隔离)。
    """
    await _jobs_pkg.auto_extract_job()
    await alert_evaluator_job()


async def post_ingest_semantic_filter_job() -> None:
    """post-ingest 语义补偿判别 (v0.8.7 P3-F 能力, v0.9.0 V3-2 独立成 job)。

    v0.9.0 V3-2 四轴收敛: ``v1_signals`` / ``v1_subjects`` 停写, 原
    ``v1_signal_intake_tick`` 的 v1 采集桥 (``run_intake_tick``) 与
    hotspots→v1 桥 (``run_hotspot_signal_bridge``) 已删除; 语义门补偿判别
    属于 info_filter / semantic_filter 能力 (读 hotspots 判 hidden), **不是**
    v1 旁路写路径, 故拆成独立 job 并保留原节奏 (跟随 collect interval)。

    deny → is_hidden=1 + flag 打标, 不阻塞采集、不删除 (可回溯);
    失败只 log 不抛 (与既有 job 模式一致)。
    """
    try:
        from backend.services.info_filter_gate import post_ingest_semantic_filter

        # 判别量与拒绝量由服务层 INFO 记账 (候选/判别/拒绝/fail_open)。
        # FR-14⑥: 返回 summary dict → _runtime P2.5 M2 落 job_runs.meta_json,
        # 使「tick 成功率」验收口径 (failed/(ok+failed)<10%) 可查询复算。
        return await asyncio.to_thread(post_ingest_semantic_filter)
    except Exception as e:
        _logger.error(f"post_ingest_semantic_filter crashed: {e}")
        # R1 复核 F1: 整函数级崩溃不得归 None (job_runs 记 ok = 真失败被吞) —
        # 返回 errors>0 的 summary, 走 _runtime「errors>0 → failed」契约。
        return {"candidates": 0, "judged": 0, "rejected": 0, "errors": 1,
                "fail_open": 0, "skipped_reason": "crashed"}


async def intel_gate_job() -> None:
    """DEV-0532: 资讯准入闸门 + 分阶段加工 (每 10 分钟错峰两段)。

    为什么不合并成一个 job: 两段节奏不同 —— 闸门是每条都要过的轻调用
    (实测 1.4s), 加工要跑两次长调用 (结构化 ~4s + 导读 ~3s)。分开后
    闸门积压不会拖住加工, 加工慢也不会挡住新资讯判别。

    批量上限由 env 控制 (``HOTSPOT_GATE_BATCH`` 默认 20 /
    ``HOTSPOT_ENRICH_BATCH`` 默认 8), 单轮失败只 log 不抛 — 下一轮重试。
    失败语义是 fail-visible: 模型全挂时条目留在 pending/error, 不会被
    静默放行, 也不会被标成 ready。
    """
    try:
        from backend.services.intel_gate_service import (
            run_enrich_batch,
            run_gate_batch,
        )

        gate_limit = _env_int("HOTSPOT_GATE_BATCH", 20, 1, 200)
        enrich_limit = _env_int("HOTSPOT_ENRICH_BATCH", 8, 1, 100)
        gate_stats = await run_gate_batch(gate_limit)
        enrich_stats = await run_enrich_batch(enrich_limit)
        if gate_stats["claimed"] or enrich_stats["claimed"]:
            _logger.info(
                f"intel_gate_job: gate={gate_stats} enrich={enrich_stats}"
            )
    except Exception as e:
        _logger.error(f"intel_gate_job crashed: {e}")


def _env_int(name: str, default: int, low: int, high: int) -> int:
    """读整型 env 并夹到区间; 脏值回落默认 (与 _knowledge_intake_batch 同风格)。"""
    raw = os.environ.get(name)
    try:
        return max(low, min(high, int(raw))) if raw is not None else default
    except (TypeError, ValueError):
        return default


async def _news_alert_tick() -> None:
    """采集尾部: 资讯告警评估 (spec 2026-09-27 four-modes §2.1)。

    词表筛+pi 复核"需执行动作"资讯 → alert_events。run_news_alert_review
    全程不抛; 此处再兜一层异常隔离, 与 post-ingest 链各 job 模式一致。
    alerted>0 时在 async 侧直接 await publish_event 发 SSE news_alert
    (发布端是 async 上下文, 无线程问题; 失败仅 log 不影响告警落库)。
    """
    try:
        from backend.services.news_alert_service import run_news_alert_review

        result = await asyncio.to_thread(run_news_alert_review)
        if result.get("alerted"):
            _logger.info(
                f"news_alert: candidates={result['candidates']} "
                f"alerted={result['alerted']}"
            )
            try:
                from backend.core.events import publish_event
                await publish_event("news_alert", {"count": result["alerted"]})
            except Exception as e:
                _logger.warning(f"news_alert sse publish failed: {e}")
    except Exception as e:
        _logger.error(f"_news_alert_tick crashed: {e}")


async def _pick_score_tick() -> None:
    """采集尾部: 精选评分 (spec 2026-09-27 four-modes §3)。"""
    try:
        from backend.services.pick_service import refresh_pick_scores

        result = await asyncio.to_thread(refresh_pick_scores)
        if result.get("evaluated"):
            _logger.debug(  # P0-10: 采集尾部例行评分 → DEBUG
                f"pick_score: evaluated={result['evaluated']} "
                f"picked={result['picked']}"
            )
    except Exception as e:
        _logger.error(f"_pick_score_tick crashed: {e}")


async def _rejection_explain_tick() -> None:
    """采集尾部: 拒收日志 LLM 解释回填 (spec 2026-10-01-rejection-explain §4.1)。"""
    try:
        from backend.services.rejection_explain_service import (
            run_rejection_explain,
        )

        result = await asyncio.to_thread(run_rejection_explain)
        if result.get("explained"):
            _logger.info(f"rejection_explain: explained={result['explained']}")
    except Exception as e:
        _logger.error(f"_rejection_explain_tick crashed: {e}")
