# DEV_LOG 归档：DEV-0467 ~ DEV-0467

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-04 15:50 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0467] v0.9.0 运行态核验：V1 真库 sweep + V2/V3 演练复跑（无代码改动）

- **时间**: 2026-12-02
- **类型**: 运行态验证与数据维护（**无代码改动、无版本 bump**；`backend/version.py` 仍 0.8.12）
- **触发**: goal 完成审计 — 复核 V1/V2/V3 退出条件在**真库**的当前值，而非沿用批次收口时的历史快照。
- **执行与证据**:
  1. **V1 draft 积压**：`.venv/bin/python3 -c "from backend.scheduler.jobs.maintenance import _run_intel_backlog_sweep; print(_run_intel_backlog_sweep())"` → `{'scanned':260,'confirmed':0,'archived':0,'archived_overflow':210,'queue_cap':50,'failed':0,'draft_before':260,'draft_remaining':50,'total_intel':439,'backlog_rate':0.1139,...}`；复查 `intel_items` = draft 50 / confirmed 92 / archived 292 / rejected 5 → **50/439 = 11.39% < 30%** ✅
  2. **V1 boost 真生效**：真库 24h confirmed `pool=76`；`_rank_by_interest` stats = `{'boost_applied': 76, 'boost_uniform': 0, 'key_miss': 0}`，`ordering_changed=True` ✅；`advice_service.active_suppression(intel_ref)` 对 `advice_suppressions` 首行返回非 None（回读生效）✅
  3. **V3**：`.venv/bin/python3 scripts/drill_v3.py --json` → `ok: true`（转化率 `79/1139 = 6.9359%` / 周增量 79 且 `source_intel_id` 79 / 溯源 `79/79` / 台账 0 不一致 / adoption 1 条 0 悬空）✅
  4. **V2**：`.venv/bin/python3 scripts/drill_v090_v2.py` → **25/25 PASS**（5 run succeeded / artifact 5/5 / receipt 5/5 / `auto_run_7d>=5` / `receipt_rate=100%` / 无 queued>24h / 幂等）；真库只读基线 `runs_7d=0, auto_run_7d=0, receipts=0`。
- **Rule 12 fail loud**:
  1. **V2 线上退出条件未达成**：真库 0 auto run / 0 receipt；需 owner 重启后端装载 `run_auto_execute_tick` + 提供 `AGENT_ENGINE_TOKEN` + 真实 approved run 自然累积，**不以隔离库演练数字冒充线上达成**。
  2. 本次 sweep 在真库归档 210 条低分 draft（`queue_overflow`，非删除；源 `hotspots` 可复查），draft 队列上限 50 为设计值。
  3. **后端启动事实**：2026-12-02 23:31 已用新代码启动后端（`/api/health` = ok，56 jobs，含 `run_auto_execute_tick` / `intel_backlog_sweep` / `knowledge_intake` / `advice_auto_tick`）；本次 sweep 为直接调用函数，非 job 触发。V2 线上 `auto_run_7d` 仍为 0（无真实 approved run，且缺 `AGENT_ENGINE_TOKEN`）。
- **收口判定**: V1/V3 退出条件真库复核通过；V2 仅剩线上累积（owner 前置）；V4/V5 已收口。
