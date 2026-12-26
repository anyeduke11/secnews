"""维护清理类 scheduler job (v0.11.0 DEV-0600 自 maintenance.py 拆出)。

搬运原文；maintenance.py 重新导出旧名字，保持 ``from ...maintenance import X``
与 ``patch("backend.scheduler.jobs.X")`` 测试契约不变。
"""
import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import backend.scheduler.jobs as _jobs_pkg
from backend.logging_config import logger
from backend.scheduler.jobs._runtime import instrument_job, job_done_event

_logger = logger.bind(component="jobs")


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
