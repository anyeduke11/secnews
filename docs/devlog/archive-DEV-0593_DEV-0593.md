# DEV_LOG 归档：DEV-0593 ~ DEV-0593

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-28 10:47 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0593] 2026-12-24 · 自动化 A8：intel_extraction job_runs 覆盖缺口归因（诊断；非已证写入缺陷，登记待修）

- **时间**: 2026-12-24（reviewer R2 纠错后修订）
- **类型**: 诊断（reviewer 提出；只读 SQL + 源码归因，无代码变更）
- **关联模块**: `jobs:intel_extraction`, `observability:job_runs`
- **关联文件**: `docs/audit/AUTOMATION_REVIEW_2026-12-24.md`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`
- **问题描述**: A8 疑「intel_extraction 名义 hourly 但 job_runs 仅 51 行」。实测（`mode=ro`，2026-12-16~24）：12-16/17/22/23/24 有 intel_extraction 记录；**12-18 共 64 行（37 条真实运行 `ok` + 27 条 `missed` 标记；intel_extraction 当日 0 条 `ok`，仅 1 条 `missed-intel_extraction-…`）**；12-19/20/21 为 0 行（全停机）。同窗口 `advice_auto_tick`/`knowledge_intake` 覆盖更高（102/51 行）。
- **归因（分两层，证据强度不同）**:
  - **已证**：① 12-19/20/21 后端整体停机（所有 job 无行），12-18 为部分在线（仅少数 job 跑了 37 次 ok；intel_extraction 当日 0 条 ok、仅 1 条 missed）；② 12-23 当天 `intel_extraction` 与 `knowledge_intake` 触发时刻集合相同（均在 `02:37/03:37/04:37/05:37/06:37` 各一次），说明两者同锚点、且当天并非每小时各跑（重启后 misfire 合并/降频）。
  - **未证/存疑**：`start_job_run` 在 `observability_records.py` 中 `try/except` **吞错返回 `None`**（"所有写操作吞错, 永不阻塞主流程"），随后 `finish_job_run(None, …)` 直接 return 不 INSERT（只 UPDATE 不 INSERT）。因此存在「job 执行了但 start_job_run 写库失败 → job_runs 无行」的**漏记通道**。故「无行 = 未执行」**不成立**，「非写入缺陷」结论**证据不足**。
- **核心变更**: 无代码变更。A8 状态改为「已部分归因：停机 + 重启后降频可解释大部分缺口；另有 start_job_run 吞错的潜在漏记通道待查，未证非缺陷」。
- **测试验证**: 只读 SQL（`job_runs` per-day 总数 / 12-18 status 分布 37 ok + 27 missed / 12-18 intel_extraction ok=0·missed=1 / 12-19~21=0 / 12-23 两 job HH:MM 集合相同）+ 源码 `observability_records.start_job_run`（吞错 return None）与 `finish_job_run`（`if rowid is None: return`）。
- **潜在风险 / 待办（A8 余项，需 owner 决定是否修）**: ① 若 `start_job_run` 写库失败即静默丢行，则所有 job 都可能有「执行但未记录」的盲区 —— 是否改为「写库失败至少落日志/降级计数」需评估；② 若要「严格每小时必跑」，需调 APScheduler misfire/coalesce 策略；③ 供给恢复仍依赖后端稳定在线（FR-2/FR-3 同源）。
