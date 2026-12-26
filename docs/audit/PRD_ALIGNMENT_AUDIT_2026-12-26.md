# PRD / 调度策略对齐审计 — 2026-12-26（A8② 严格 hourly）

> 依据项目规则 7（重大设计/计划变更写对齐审计）。本文件登记
> `docs/superpowers/plans/2026-12-24-automation-remediation.md` A8② 的调度策略落地，
> 取代 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-24.md` §4「未改调度频率」的边界。
> 关联：`DEV_LOG.md` DEV-0602、`reviews/B-a8hourly-2026-12-26.md`。

## 1. 决策

owner 已授权落实 A8②「严格 hourly」。本批只调整两个供给型任务：
`intel_extraction`、`knowledge_intake`，不改业务逻辑、不新增调度 job。

## 2. 策略对齐

| 项 | 改前 | 改后 | 原因 |
|---|---|---|---|
| 全局默认 | `coalesce=True`、`misfire_grace_time=900`、`max_instances=1` | **不变** | 其余 56 个 job 继续防补跑风暴 |
| 两个严格 hourly job | 继承全局 15min 合并策略 | `coalesce=False`、`misfire_grace_time=3600`、`max_instances=1` | 1h 内错过槽不合并，超 1h 才落 missed |
| 重启锚点 | `MemoryJobStore` + 每次 `start_date=now`，重启即丢失旧槽 | `settings` KV 持久化 `next_run_time`，启动按原锚点恢复 | 否则 `misfire/coalesce` 只在进程内暂停生效，真实停机重启不补跑 |
| 长停机 | 无界风险 | 最多回放最近 24 槽 | 防止数天停机在启动时产生无界补跑/记 missed |
| `max_instances` 跳槽 | 仅日志，不落 `job_runs` | 两个严格 hourly job 写 `status=missed` + 原因 | 防止整点槽在观测表消失 |
| 执行语义 | 未定义 | **at-least-once** | 运行中崩溃会保留旧锚点并重跑同槽；不承诺 exactly-once，业务侧须幂等 |

## 3. 边界与守卫

- 只允许 `intel_extraction` / `knowledge_intake` 在 `add_job` 中覆盖策略；AST 守卫扫描
  `backend/scheduler/**/*.py`，并禁止 `modify_job` 改 `coalesce` / `misfire_grace_time` /
  `max_instances`。
- `effective_next_run_time` 首次启动为 `now+1h`；未来锚点保留；时钟回拨 >1h 重置；
  超过 24 槽按整小时推进，保留原锚点相位。
- 持久化/写 `job_runs` 失败只告警，不阻断 scheduler 启停；`EVENT_MISSED` 仍落
  `job_runs(status=missed)`。
- 本批不改为整点 `CronTrigger`：沿用启动锚点（重启后保持），仅落实 A8② 的
  misfire/coalesce 与跨重启恢复语义。

## 4. 验证

- 定向：`backend/tests/test_strict_hourly.py`（8 passed）、
  `test_scheduler_concurrency.py` + `test_ops_runs.py` + `test_scheduler.py` +
  `test_observability_write_failures.py` 等，共 48 passed。
- 独立复核：`reviews/B-a8hourly-2026-12-26.md`（R1/R2 问题已回改，最终结论见复核文件）。
- 全量后端结果见 DEV-0602；活库连续三轮与目标前端横幅尚未实测，作为已知边界
  登记，不宣称完成。
