"""观测性 scheduler job (v0.11.0 DEV-0600 自 maintenance.py 拆出)。

搬运原文；maintenance.py 重新导出旧名字，保持既有导入与测试契约不变。
"""
import asyncio
import json
from datetime import datetime, timedelta, timezone

from backend.logging_config import logger
from backend.scheduler.jobs._runtime import instrument_job
from backend.scheduler.jobs.housekeeping import _fire_alert
from backend.scheduler.jobs.job_outguard import scan_zero_output_alerts

_logger = logger.bind(component="jobs")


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
            # v0.11.0 P2 ack 规则①: 同 (metric, level) 旧未 ack 顶替 (不删行)
            from backend.services.observability_alert_service import supsede_stale_unacked

            supsede_stale_unacked(
                conn, metric=breach.metric, level=breach.level, now_iso=now.isoformat()
            )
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
    """告警 ack 周期任务: ack 规则扫存量 + critical 24h 未 ack 升级提醒。

    - v0.11.0 P2 ack 规则扫: 同 (metric, level) 只留最新指标型未 ack +
      warn 未 ack 超 7 天自动 ack (见 ``observability_alert_service``)。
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
            from backend.services.observability_alert_service import CHAIN_STARTED_KEY

            conn = get_connection()
            # v0.11.0 P2 ack 规则: 存量顶替 + warn 超龄 (幂等, 周期扫防累积)
            try:
                from backend.services.observability_alert_service import (
                    WARN_ACK_AGE_DAYS,
                    apply_ack_rules_sweep,
                )

                swee_p = apply_ack_rules_sweep(
                    conn,
                    now_iso=now.isoformat(),
                    warn_cutoff_iso=(now - timedelta(days=WARN_ACK_AGE_DAYS)).isoformat(),
                )
                if swee_p.get("superseded") or swee_p.get("warn_ageout"):
                    _logger.info(f"alert_ack_sla_job: ack rules sweep={swee_p}")
            except Exception as e:
                _logger.warning(f"alert_ack_sla_job ack rules sweep failed: {e}")
            rows = conn.execute(
                "SELECT id, metric, value, threshold, window_minutes, detail, fired_at "
                "FROM observability_alerts "
                "WHERE level = 'critical' AND acked = 0 "
                "ORDER BY fired_at",
            ).fetchall()
            marked: list[dict] = []
            for r in rows:
                try:
                    detail = json.loads(r["detail"] or "{}") if r["detail"] else {}
                except ValueError:
                    detail = {}
                if not isinstance(detail, dict):
                    detail = {}
                # Item 27: 按「critical 连续未 ack 多久」判定, 起点优先取顶替
                # 链最早时刻 (高频重发每次都刷新 fired_at, 但链起点不变)。
                started = str(detail.get(CHAIN_STARTED_KEY) or r["fired_at"] or "")
                if not started or started > cutoff:
                    continue  # 该 critical 链未满 24h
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
                        target=r["metric"],
                        detail={
                            "status": "critical",
                            "alert_id": int(r["id"]),
                            "message": f"alert #{r['id']} unacked > {ALERT_ACK_SLA_HOURS}h",
                        },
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
