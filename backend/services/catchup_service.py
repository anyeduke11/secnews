"""v1.8 Phase 8 — 追抓资讯 (News Catchup) Service.

设计要点
--------
- **独立 asyncio.Lock** (``_lock``): 与 collect_all 互不阻塞, 可并行
- **状态机**: 一次只允许一个 manual catchup (返回 409), auto catchup
  可与 manual 并行 (优先级低, 让 manual 跑完再让出锁)
- **跳过 dead 源**: ``source_stats.status='dead' AND updated_at < now-24h``
  的源不进入本轮抓取
- **执行模型**: 复用 collection_service 的并发模型 (asyncio.gather per
  category), 但每分类下又分源级并发, 互不阻塞 collect_all
- **v1.9 Phase 9 — 标准化**: 每次 run 记录 per-source checkpoint
  (断点续传), 写结构化事件日志, 跑 4 类数据完整性验证

任务边界
--------
- B (Watchdog): 仅调用本模块的 ``enqueue_catchup`` 接口
- C (Service): 本文件实现主流程 ``run()`` + 选源 + 抓取 + 写库
- D (API): 通过 ``enqueue_catchup`` / ``abort_current`` 间接调用
"""
from __future__ import annotations

import asyncio
import json
import time as _time
from datetime import datetime, timedelta, timezone

from backend.logging_config import logger as _root_logger
from backend.repository.catchup_checkpoint_repo import CatchupCheckpointRepository
from backend.repository.catchup_repo import CatchupRepository
from backend.services import collection_logger as _clog
from backend.services.collect_validator import validate_and_persist

# P1: 保存后台 fire-and-forget task 引用 — 不保存引用时 asyncio.Task 可能被
# GC 回收中断 (RUF006)。done 时自动从集合移除。
_background_tasks: set = set()


def _spawn(task) -> None:
    """登记后台任务, 防止被 GC 提前回收。"""
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


# Module-level state (Phase 8 watchdog 需要)
logger = _root_logger.bind(component="catchup_service")
_repo = CatchupRepository()
_ckpt_repo = CatchupCheckpointRepository()

# 续传窗口: 24h 内同一 source 已 done → 本 run 跳过
_RESUMPTION_WINDOW_HOURS = 24

# Watchdog 写入, /api/health 读取
_last_orphan_recovery_at: str | None = None
# Watchdog 防抖: 上次 enqueue_auto 的时间, 避免重复触发
_last_auto_enqueue_at: datetime | None = None
_AUTO_ENQUEUE_DEBOUNCE_S = 300  # 5 分钟内不重复 enqueue auto

# 全局 lock (C 任务扩展为 CatchupService 类)
_lock = asyncio.Lock()
_current_manual_run: int | None = None


def get_last_orphan_recovery_at() -> str | None:
    """/api/health 读取这个值"""
    return _last_orphan_recovery_at


def set_last_orphan_recovery_at(iso_ts: str) -> None:
    """watchdog 标记最近一次孤儿恢复时间 (供 /api/health 暴露)"""
    global _last_orphan_recovery_at
    _last_orphan_recovery_at = iso_ts


def get_current_manual_run_id() -> int | None:
    """API 端点查询当前 manual run id (用于 abort)"""
    return _current_manual_run


# ---------------------------------------------------------------------------
# Public enqueue 接口 (B 任务用, C/D 任务也用)
# ---------------------------------------------------------------------------
async def enqueue_catchup(
    *,
    mode: str,
    since: str,
    until: str | None,
    categories: list[str] | None = None,
    max_per_source: int = 20,
    force: bool = False,
) -> int:
    """Enqueue a new catchup run.

    立即返回 run_id (不阻塞), 后台 fire-and-forget 实际执行.

    Parameters
    ----------
    mode : "auto" | "manual"
        "manual" 检查当前是否有 manual 跑, 有则抛 HTTPException(409).
        "auto" 不阻塞, 跳过防抖检查.
    since : ISO 8601 UTC
        追抓窗口起点.
    until : ISO 8601 UTC, optional
        追抓窗口终点. None = now.
    categories : list[str], optional
        要追抓的分类. None = all.
    max_per_source : int
        单源最大抓取数 (节流).
    force : bool, default False
        P0-3: 跳过 24h 续传窗口检查, 即使该源在最近 24h 已 done
        也会重新跑. 用于源失效后强制重抓.

    Returns
    -------
    int
        新建的 catchup_runs.id.

    Raises
    ------
    ValueError
        mode 非法 / 参数非法.
    """
    if mode not in ("auto", "manual"):
        raise ValueError(f"invalid mode: {mode}")
    if max_per_source <= 0 or max_per_source > 200:
        raise ValueError(f"max_per_source out of range: {max_per_source}")

    # manual 模式: 检查并发 + 占位
    if mode == "manual":
        global _current_manual_run
        if _lock.locked() and _current_manual_run is not None:
            from fastapi import HTTPException
            raise HTTPException(
                status_code=409,
                detail={
                    "message": f"A manual catchup is already running (run_id={_current_manual_run})",
                    "active_run_id": _current_manual_run,
                },
            )
        # 占位 (执行函数会重置)
        _current_manual_run = -1  # 临时, 真实 id 会在 _execute 中填入

    # 创建 row (DEV-0304: 同步 SQL 挪 worker 线程, 勿冻 event loop)
    run = await asyncio.to_thread(
        _repo.create,
        mode=mode,
        since_window=since,
        until_window=until,
        categories=json.loads(json.dumps(categories or [])),  # deep copy
        max_per_source=max_per_source,
    )

    if mode == "manual":
        _current_manual_run = run.id

    logger.info(
        f"enqueue_catchup: run_id={run.id} mode={mode} "
        f"since={since} until={until} categories={categories} "
        f"max_per_source={max_per_source} force={force}"
    )

    # Fire-and-forget 后台执行
    _spawn(asyncio.create_task(_execute_catchup_run(run.id, mode=mode, force=force)))
    return run.id


async def abort_current() -> int | None:
    """Abort 当前 manual run. Returns 被中止的 run_id 或 None.

    Phase 8 B stub: 直接调 repo.abort() 改 DB 状态. C 任务可加入
    协作式 CancelledError 通知.
    """
    global _current_manual_run
    if _current_manual_run is None:
        return None
    run_id = _current_manual_run
    if await asyncio.to_thread(_repo.abort, run_id):
        logger.info(f"abort_current: run_id={run_id} marked aborted")
        _current_manual_run = None
        return run_id
    return None


# ---------------------------------------------------------------------------
# Internal: 实际执行 (C 任务实现)
# ---------------------------------------------------------------------------
def _get_dead_source_names(cutoff_hours: int = 24) -> dict[str, set[str]]:
    """读 source_stats, 返回 {category: {source_name, ...}} 的 dead 源集合.

    dead 判定: status='dead' AND last_checked_at < now - cutoff_hours.
    这样刚被 watchdog 标死的源 (新死) 还会被尝试一次, 减少误杀.
    """
    try:
        from datetime import timedelta

        from backend.repository.source_stats_repo import SourceStatsRepository

        repo = SourceStatsRepository()
        rows = repo.list_all()  # list of dicts
        cutoff_iso = (
            datetime.now(timezone.utc) - timedelta(hours=cutoff_hours)
        ).isoformat()
        dead: dict[str, set[str]] = {}
        for r in rows:
            if r.get("status") != "dead":
                continue
            last_checked = r.get("last_checked_at")
            if not last_checked or last_checked > cutoff_iso:
                continue
            cat = r.get("category")
            name = r.get("source_name")
            if cat and name:
                dead.setdefault(cat, set()).add(name)
        return dead
    except Exception as e:
        logger.warning(f"_get_dead_source_names failed: {e}")
        return {}


def _declared_of(collector) -> list:
    """取 collector 的声明池; 测试替身 (无该方法) 回退到 ``sources``。

    B-0535: catchup 的过滤/备份/计数都应基于**声明池** (长期稳定的源清单),
    不能基于 ``collector.sources`` (上一轮抓取集, cadence 未到期时为 ``[]``),
    否则会把空的抓取集当成"全部源"写回, 造成该分类永久 0 源。
    """
    fn = getattr(collector, "_declared_sources", None)
    if callable(fn):
        try:
            pool = fn()
        except Exception:  # pragma: no cover - 防御: 取不到就用 sources
            pool = None
        # MagicMock 会为任意属性自动造可调用对象并返回 mock, 必须校验真实类型
        if isinstance(pool, list):
            return list(pool)
    return list(getattr(collector, "sources", None) or [])


def _premark_resumed_sources(
    run_id: int, svc, target_cats: list, cutoff_iso: str, force: bool
) -> int:
    """24h 续传预标 (DEV-0304: 整段同步 SQL 挪 worker 线程执行)。

    同一 (cat, source) 最近 24h 已 done → checkpoint 预写 skipped。
    返回 skipped 源数。
    """
    skipped = 0
    if force:
        return skipped
    for cat in target_cats:
        if cat not in svc.collectors:
            continue
        for c in svc.collectors[cat]:
            for src in _declared_of(c):
                name = src.get("name", "")
                if not name:
                    continue
                recent = _ckpt_repo.list_recent_done(
                    cat.value, name, since_iso=cutoff_iso, limit=1
                )
                if not recent:
                    continue
                try:
                    _ckpt_repo.mark_skipped(
                        run_id, cat.value, name,
                        reason="resumed from prior run",
                    )
                    _clog.log_collect_event(
                        "source_skipped",
                        level="debug",  # P0-10: 续传跳过属例行
                        run_id=run_id,
                        category=cat.value,
                        source=name,
                        checkpoint_status="skipped",
                        previous_finished_at=recent[0].finished_at,
                    )
                    skipped += 1
                except Exception as e:
                    logger.warning(
                        f"checkpoint mark_skipped failed: {cat.value}/{name}: {e}"
                    )
    return skipped


def _persist_category_checkpoints(
    run_id: int, cat_value: str, source_results: list, *,
    report_total: int,
    cat_duration_ms: int,
    items_ingested: int,
    sources_succeeded_base: int,
) -> tuple[int, int]:
    """单分类 per-source checkpoint 落库 (DEV-0304: 整段挪 worker 线程)。

    每源: 跳过续传 pre-mark skipped 行; 按结果 mark_failed / mark_done +
    结构化事件; 收尾 category_done 事件 + progress 增量写 (P0-1, 前端轮询
    可见)。返回 (cat_succeeded, cat_failed)。
    """
    cat_succeeded = 0
    cat_failed = 0
    for sr in source_results:
        name = sr.source_name
        if not name:
            continue
        # 续传 pre-mark 跳过的源: 不要再覆盖
        existing = _ckpt_repo.get(run_id, cat_value, name)
        if existing and existing.status == "skipped":
            continue
        count = int(sr.item_count or 0)
        err = sr.error_msg
        if err:
            cat_failed += 1
            try:
                err_str = str(err) if not isinstance(err, BaseException) else f"{type(err).__name__}: {err}"
                _ckpt_repo.mark_failed(
                    run_id, cat_value, name, err_str,
                )
            except Exception as e:
                logger.warning(
                    f"checkpoint mark_failed failed: {e}"
                )
            _clog.log_collect_event(
                "source_failed",
                run_id=run_id,
                category=cat_value,
                source=name,
                error=str(err)[:200],
                duration_ms=int(sr.duration_ms or 0),
            )
        else:
            cat_succeeded += 1
            try:
                _ckpt_repo.mark_done(
                    run_id, cat_value, name, count
                )
            except Exception as e:
                logger.warning(
                    f"checkpoint mark_done failed: {e}"
                )
            _clog.log_collect_event(
                "source_done",
                run_id=run_id,
                category=cat_value,
                source=name,
                items=count,
                duration_ms=int(sr.duration_ms or 0),
            )
    _clog.log_collect_event(
        "category_done",
        level="debug",  # P0-10: 例行心跳
        run_id=run_id,
        category=cat_value,
        items=report_total,
        duration_ms=cat_duration_ms,
        sources_succeeded=cat_succeeded,
        sources_failed=cat_failed,
    )
    # P0-1: 每 cat 完成立即推送 progress, 让前端轮询能
    # 看到 sources_succeeded / items_ingested 增量
    try:
        _repo.update_progress(
            run_id,
            items_ingested=items_ingested,
            sources_succeeded=sources_succeeded_base + cat_succeeded,
        )
    except Exception as e:
        logger.warning(
            f"update_progress (per-cat) failed: {e}"
        )
    return cat_succeeded, cat_failed


async def _execute_catchup_run(run_id: int, *, mode: str, force: bool = False) -> None:
    """C 任务: 实际追抓主流程.

    流程
    ----
    1. 读 run 配置 (categories / max_per_source)
    2. 选源: 跳过 ``source_stats.status='dead' AND last_checked_at < now-24h``
    3. 临时修改每个 collector.sources (过滤 dead) + max_items (cap)
    4. v1.9 续传: 同一 (cat, source) 在最近 24h 已 done → pre-mark skipped
       (P0-3: force=True 时跳过此检查)
    5. 复用 CollectionService.run_once() 跑并发抓取
    6. v1.9 per-source checkpoint: 写 catchup_checkpoints (done/failed)
    7. v1.9 结构化日志: source_done / source_failed / collect_done
    8. write progress (持续更新 ingested / succeeded)
    9. 触发 trend_rebuild_job (后台)
    10. v1.9 跑 4 类数据完整性验证 (source_regression / time_gap /
        category_anomaly / cross_source) — 写 collect_validations
    11. finish: success (有 item) / partial (部分源失败) / failed (整轮炸)

    异常隔离: 单 collector crash 不影响其他;整体 catchup 崩了会标 failed.
    """
    global _current_manual_run
    from backend.domain.enums import Category

    run = await asyncio.to_thread(_repo.get, run_id)
    if run is None:
        logger.error(f"_execute_catchup_run: run_id={run_id} not found")
        if mode == "manual":
            _current_manual_run = None
        return

    items_ingested = 0
    sources_attempted = 0
    sources_succeeded = 0
    sources_skipped = 0
    sources_failed = 0
    # B-0538 复核 P2: 真实派发数 (按 collector 实际产出的 SourceResult 计)。
    # 声明池里有相当一部分源**本轮不会出网**: renderer=disabled (16 个)、
    # arXiv 轮转窗口外的 11 个领域、info_filter deny、同端点去重、cadence
    # 未到期等。用声明池当分母会虚高 7 倍以上, 且终态公式
    # ``succeeded < attempted - skipped`` 恒成立 → 每个 run 都被判 partial
    # (生产 442 partial / 0 success)。
    dispatched_total = 0
    original_sources: dict = {}
    original_max_items: dict = {}
    target_cats: list = []
    svc = None

    # v1.9: 时间窗口 (run.since_window 一定存在; until 可能为 None)
    since_iso = str(run.since_window) if run.since_window else ""
    until_iso = (
        str(run.until_window)
        if run.until_window
        else datetime.now(timezone.utc).isoformat()
    )

    try:
        # 1. 选源: 跳过 dead >= 24h (DEV-0304: 同步读挪 worker 线程;
        #     调用点保留在本模块, 测试对 _get_dead_source_names 的 patch 有效)
        dead_map = await asyncio.to_thread(_get_dead_source_names, cutoff_hours=24)
        total_dead_skipped = sum(len(v) for v in dead_map.values())

        # 2. 决定跑哪些 category
        from backend.domain.enums import Category
        if run.categories:
            try:
                target_cats = [Category(c) for c in run.categories]
            except ValueError as e:
                logger.error(f"invalid categories in run {run_id}: {e}")
                await asyncio.to_thread(
                    _repo.finish,
                    run_id, status="failed", items_ingested=0, items_skipped=0,
                    sources_attempted=0, sources_succeeded=0,
                    error_msg=f"invalid categories: {e}",
                )
                if mode == "manual":
                    _current_manual_run = None
                return
        else:
            target_cats = list(Category)

        # 3. 实例化 + 过滤 + cap (P2-6: 每分类多个 collector)
        from backend.services.collection_service import CollectionService
        svc = CollectionService()
        # 保存原值, 跑完恢复 (避免影响后续 collect_all)
        for cat in target_cats:
            if cat not in svc.collectors:
                continue
            c_list = svc.collectors[cat]
            # B-0535 复核 P1: 备份**声明池**而不是抓取集。``c.sources`` 此刻可能
            # 是上一次 collect() 留下的抓取集 (全源 cadence 未到期时为 []),
            # 保存它再恢复会把声明池写成空 → 该分类之后永久 0 源。
            original_sources[cat] = [
                (c, _declared_of(c)) for c in c_list
            ]
            original_max_items[cat] = {
                id(c): int(c.max_items) for c in c_list
            }
            # 过滤 dead 源 + cap max_items
            dead_names = dead_map.get(cat.value, set())
            for collector in c_list:
                # B-0536 复核 P2-1: 必须用**显式排除集**, 不能从声明池删名字。
                # 出口规则「未被常量认领的源归主 collector」会把删掉的表行重新
                # 纳入, dead 过滤等于没做 (实测 dead 源仍被采集)。
                setter = getattr(collector, "_set_exclusions", None)
                if callable(setter):
                    setter(dead_names)
                collector.max_items = min(
                    original_max_items[cat].get(id(collector), collector.max_items),
                    int(run.max_per_source),
                )

        # B-0537 复核: attempted 必须与实际抓取口径一致 —— 声明池里被排除的
        # dead 源不算「尝试过」, 否则 run 报告会虚高 (实测 20 vs 真实 12)。
        def _attempted(col) -> int:
            excluded = getattr(col, "_excluded_names", None)
            names = excluded() if callable(excluded) else set()
            return sum(
                1 for s in _declared_of(col) if s.get("name") not in names
            )

        sources_attempted = sum(
            _attempted(col)
            for cat in target_cats if cat in svc.collectors
            for col in svc.collectors[cat]
        )

        # 4. v1.9 续传: 同一 (cat, source) 最近 24h 已 done → 跳过
        # P0-3: force=True 时跳过续传检查, 强制重抓
        if force:
            logger.info(
                f"_execute_catchup_run: run_id={run_id} force=True, "
                f"skipping 24h resumption check"
            )
        try:
            cutoff_iso = (
                datetime.now(timezone.utc)
                - timedelta(hours=_RESUMPTION_WINDOW_HOURS)
            ).isoformat()
            # DEV-0304: 每源 SELECT+INSERT 整段挪 worker 线程 — 此前 70 源
            # 连发裸 SQL 在 loop 上, 撞 WAL 写锁时 busy_timeout=5s 冻结 loop
            sources_skipped += await asyncio.to_thread(
                _premark_resumed_sources,
                run_id, svc, target_cats, cutoff_iso, force,
            )
        except Exception as e:
            logger.warning(f"resumption check failed: {e}")

        # 真正需要执行的 source 数 (= attempted - skipped)
        effective_attempted = max(0, sources_attempted - sources_skipped)
        await asyncio.to_thread(
            _repo.update_progress,
            run_id,
            sources_attempted=sources_attempted,
            items_skipped=sources_skipped,
        )
        logger.info(
            f"_execute_catchup_run: run_id={run_id} mode={mode} "
            f"categories={[c.value for c in target_cats]} "
            f"sources={sources_attempted} (skipped {sources_skipped} resumed, "
            f"{total_dead_skipped} dead) effective={effective_attempted} "
            f"max_per_source={run.max_per_source}"
        )

        # v1.9: collect_start 事件
        _clog.log_collect_event(
            "collect_start",
            run_id=run_id,
            mode=mode,
            since=since_iso,
            until=until_iso,
            max_per_source=int(run.max_per_source),
            sources_attempted=sources_attempted,
            sources_skipped=sources_skipped,
        )

        # 5. 跑 (用 single-category run_one 路径)
        for cat in target_cats:
            if cat not in svc.collectors:
                continue
            cat_start = _time.time()
            n_sources = sum(
                len(_declared_of(c)) for c in svc.collectors[cat]
            )
            _clog.log_collect_event(
                "category_start",
                level="debug",  # P0-10: 例行心跳
                run_id=run_id,
                category=cat.value,
                n_sources=n_sources,
            )
            try:
                # P2-3: since 窗口透传 — 抓取后按 published_at >= since 过滤,
                # 追抓窗口真正生效 (此前仅用于日志/校验)
                report = await svc.run_one(cat, since=since_iso or None)
                cat_duration_ms = int((_time.time() - cat_start) * 1000)
                if report.results:
                    items_ingested += int(report.total)

                # v1.9: per-source checkpoint + 结构化日志 (P2-6: 合并多 collector)
                try:
                    source_results = [
                        sr
                        for c in svc.collectors[cat]
                        for sr in (getattr(c, "last_source_results", []) or [])
                    ]
                    # 实际派发的 (cat, source) 去重计数 —— 这才是 attempted
                    dispatched_total += len({
                        sr.source_name for sr in source_results if sr.source_name
                    })
                    # DEV-0304: 整段同步 SQL (每源 get+mark + progress 写) 挪
                    # worker 线程, 不再在 loop 上连发
                    cat_succeeded, cat_failed = await asyncio.to_thread(
                        _persist_category_checkpoints,
                        run_id, cat.value, source_results,
                        report_total=int(report.total),
                        cat_duration_ms=cat_duration_ms,
                        items_ingested=items_ingested,
                        sources_succeeded_base=sources_succeeded,
                    )
                    sources_succeeded += cat_succeeded
                    sources_failed += cat_failed
                except Exception as e:
                    logger.warning(
                        f"checkpoint write failed for cat={cat.value}: {e}"
                    )
            except Exception as e:
                cat_duration_ms = int((_time.time() - cat_start) * 1000)
                logger.error(
                    f"_execute_catchup_run: cat={cat.value} crashed: {e}"
                )
                _clog.log_collect_event(
                    "category_failed",
                    run_id=run_id,
                    category=cat.value,
                    error=str(e)[:200],
                    duration_ms=cat_duration_ms,
                )

        # 6. 增量写 progress
        # B-0538 复核 P2: 终态口径按实际派发计 (跳过续传的源另计, 状态公式
        # 会把它从分母里减掉)。早前的 progress 写是"预计"值, 这里用真实值
        # 覆盖, 保证 run 报告与 crawler_runs / checkpoints 一致。
        if dispatched_total or sources_skipped:
            sources_attempted = dispatched_total + sources_skipped
        await asyncio.to_thread(
            _repo.update_progress,
            run_id,
            items_ingested=items_ingested,
            sources_succeeded=sources_succeeded,
            sources_attempted=sources_attempted,
        )

        # 7. 触发 trend_rebuild (后台, 不阻塞)
        try:
            from backend.scheduler.jobs import trend_rebuild_job
            _spawn(asyncio.create_task(trend_rebuild_job()))
        except Exception as e:
            logger.warning(f"schedule trend_rebuild_job failed: {e}")

        # 8. v1.9: 跑 4 类数据完整性验证 (不阻塞终态)
        validation_errors = 0
        validation_warnings = 0
        try:
            # DEV-0304: 大量 SELECT + INSERT collect_validations, 挪 worker 线程
            vreport = await asyncio.to_thread(
                validate_and_persist, run_id, since_iso, until_iso
            )
            validation_errors = sum(
                1 for i in vreport.issues if i.severity == "error"
            )
            validation_warnings = sum(
                1 for i in vreport.issues if i.severity == "warn"
            )
            logger.info(
                f"_execute_catchup_run: validation run_id={run_id} "
                f"total={len(vreport.issues)} errors={validation_errors} "
                f"warnings={validation_warnings}"
            )
        except Exception as e:
            logger.warning(f"validation crashed (ignored): {e}")

        # 9. 终态
        if sources_attempted > 0 and sources_succeeded == 0 and sources_skipped == 0:
            status = "failed"
            err = "all sources failed"
        elif sources_attempted > 0 and sources_succeeded < sources_attempted - sources_skipped:
            status = "partial"
            err = None
        else:
            status = "success"
            err = None
        await asyncio.to_thread(
            _repo.finish,
            run_id,
            status=status,
            items_ingested=items_ingested,
            items_skipped=sources_skipped,
            sources_attempted=sources_attempted,
            sources_succeeded=sources_succeeded,
            error_msg=err,
        )
        # v1.9: collect_done 事件
        _clog.log_collect_event(
            "collect_done",
            run_id=run_id,
            mode=mode,
            status=status,
            items_ingested=items_ingested,
            sources_attempted=sources_attempted,
            sources_succeeded=sources_succeeded,
            sources_failed=sources_failed,
            sources_skipped=sources_skipped,
            validation_errors=validation_errors,
            validation_warnings=validation_warnings,
        )
        logger.info(
            f"_execute_catchup_run: run_id={run_id} finished status={status} "
            f"items_ingested={items_ingested} sources_succeeded={sources_succeeded} "
            f"sources_skipped={sources_skipped} val_errors={validation_errors}"
        )
    except Exception as e:
        logger.error(f"_execute_catchup_run: run_id={run_id} crashed: {e}")
        try:
            await asyncio.to_thread(
                _repo.finish,
                run_id,
                status="failed",
                items_ingested=items_ingested,
                items_skipped=sources_skipped,
                sources_attempted=sources_attempted,
                sources_succeeded=sources_succeeded,
                error_msg=f"{type(e).__name__}: {str(e)[:200]}",
            )
        except Exception:  # noqa: S110  # catchup 记账写失败不阻塞异常处置路径(原始异常继续抛)
            pass
        # v1.9: 失败也写事件
        try:
            _clog.log_collect_event(
                "collect_done",
                run_id=run_id,
                mode=mode,
                status="failed",
                error=f"{type(e).__name__}: {str(e)[:200]}",
                items_ingested=items_ingested,
            )
        except Exception:  # noqa: S110  # 失败事件补写再失败也不阻塞, 原始异常继续抛
            pass
    finally:
        # 恢复原 sources + max_items (P2-6: 多 collector)
        if svc is not None:
            for cat, originals in original_sources.items():
                if cat in svc.collectors:
                    for collector, srcs in originals:
                        collector.sources = srcs
                        # 排除集只对本次 catchup 有效, 收尾必须清空, 否则后续
                        # 常规采集会永久漏掉这批 dead 源 (B-0536 复核)
                        setter = getattr(collector, "_set_exclusions", None)
                        if callable(setter):
                            setter(())
            for cat, orig_max_map in original_max_items.items():
                if cat in svc.collectors:
                    for collector in svc.collectors[cat]:
                        if id(collector) in orig_max_map:
                            collector.max_items = orig_max_map[id(collector)]
        if mode == "manual":
            _current_manual_run = None


# ---------------------------------------------------------------------------
# Watchdog 防抖 helper
# ---------------------------------------------------------------------------
def should_enqueue_auto() -> bool:
    """watchdog 调用: 距上次 auto enqueue ≥ 5min 才允许再次触发.

    Returns True 如果可以触发, False 如果在防抖窗口内.
    """
    global _last_auto_enqueue_at
    if _last_auto_enqueue_at is None:
        return True
    return (datetime.now(timezone.utc) - _last_auto_enqueue_at).total_seconds() >= _AUTO_ENQUEUE_DEBOUNCE_S


def mark_auto_enqueued() -> None:
    """watchdog 调用: 标记本次 enqueue 时间"""
    global _last_auto_enqueue_at
    _last_auto_enqueue_at = datetime.now(timezone.utc)


__all__ = [
    "abort_current",
    "enqueue_catchup",
    "get_current_manual_run_id",
    "get_last_orphan_recovery_at",
    "mark_auto_enqueued",
    "set_last_orphan_recovery_at",
    "should_enqueue_auto",
]
