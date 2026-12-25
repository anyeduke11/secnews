# B-automation4 独立复核报告（2026-12-25）

> **复核者**：无上下文、只读独立复核（视角 = 验收断言是否成立 + 守卫能否失败）。
> **边界**：未修改产品代码/测试/文档/配置，未 commit；唯一写入本报告。活库仅以 `file:backend/hotspot.db?mode=ro` 只读查询；所有临时探针写入 `/tmp`。

## 复核范围

- **A1 文档/清单**：`scripts/AGENTS.md:55-82`、`docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md:1-48`、`docs/superpowers/plans/2026-12-24-automation-remediation.md:175-187`。
- **A5 实现**：`backend/scheduler/jobs/job_outguard.py:26-173`、`backend/scheduler/jobs/maintenance.py:115-273`、`backend/scheduler/jobs/maintenance.py:457-465`、`backend/scheduler/jobs/maintenance.py:1343-1506`、`backend/scheduler/jobs/advice_tick.py:200-242`、`backend/scheduler/job_registration.py:361-377,505-511,578-584`、`backend/scheduler/scheduler.py:200-210`。
- **守卫与告警链**：`backend/tests/test_job_outguard.py:46-179`、`backend/observability_records.py:267-312`、`backend/services/observability_query_service.py:179-217`、`frontend/src/components/secnews/observability/ActiveAlertsBanner.tsx:43-61`、`backend/services/observability_alert_service.py:1-15`。
- **记录/交接**：`DEV_LOG.md:7-29`（DEV-0599）、`HANDOFF.md:3-9`、`DEV_LOG_INDEX.md:1-10`。
- **独立命令**：全量 pytest、定向 pytest、ruff、`generate_meta --check`、`generate_agent_docs --check`、`check_devlog_coverage.py`、`check_prose_numbers --check`、`check_docstrings.py`、`check_warm_refs.py`、`check_ci_workflows.py`、`git diff --check`、`git diff --cached --check`，以及 `/tmp` 红→绿/负例探针。

## 结论

**成立**

核心验收在代码、隔离库、调度注册与门禁口径下成立；阻断项 0。活库真实重启后的定时触发与前端页面实际渲染未在只读约束下实测，见“无法判定”与“非阻断备注”。

## 断言表

| 编号 | 断言 | 结论 | 独立证据 |
|---|---|---|---|
| C-A1-1 | 当前不入门禁的 `check_*/audit_*` 与 `scripts/AGENTS.md` 清单一一对应 | **成立** | 实测顶层 22 个（6 个已接入门禁 + 16 个本地/审计）；`scripts/AGENTS.md:61-78` 恰好列出当前 16 个本地工具，缺失 0、额外 0；未删除/迁移任一本地工具 |
| C-A1-2 | `AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md` 覆盖当前 16 个不入门禁脚本并保留处置依据 | **成立**（附非阻断备注 4） | 当前 16 个名称全部可在清单中定位；A3/A1 段解释了 `check_graph_schema`/`check_retention_decay` 移出 CI、`check_devlog_coverage` 修正、`check_v1_endpoint_parity` 退役与 `check_frontend_dead_modules` 接入 |
| C-A1-3 | 文档/元数据/结构门禁通过 | **成立** | `generate_meta --check`、`generate_agent_docs --check`、`check_prose_numbers --check`、`check_docstrings`、`check_warm_refs`、`check_ci_workflows`、`git diff --check` 均 rc=0 |
| C-A5-1 | 三个供给型 job 的 `job_runs.meta_json` 有可区分产出字段，且 `job_type` 与调度注册一致 | **成立** | `intel_extraction` 返回 `candidates/created/confirmed/outcome`；`knowledge_intake` 返回 `candidates/generated/published/idempotent/skipped_*/failed/errors/outcome`；`advice_auto_tick` 返回 `candidates/attempted/generated/trial_generated/fail_count/...`；注册 ID 分别为 `intel_extraction` / `knowledge_intake` / `advice_auto_tick`（`job_registration.py:361-377,578-584`），启动时由 `ensure_instrumented` 包装落 `meta_json`（`scheduler.py:200-210`） |
| C-A5-2 | 连续 ok 零产出达阈（3 轮/24h）可检出；缺 meta、失败/崩溃行、真实有产出行不误判为零 | **成立** | `test_job_outguard.py` 13 passed；`/tmp` 运行时探针验证 `outcome=crashed` 与损坏 JSON 均使 `n_zero=0, detected=False`；突变探针中“缺 meta 当零”“纳入 failed 行”“无视产出永远判零”均被现有测试拦红 |
| C-A5-3 | 告警写入 `observability_alerts`，有冷却去重与 `audit_log` 审计，并可从活跃告警查询面看到 | **成立**（附非阻断备注 1） | `/tmp` 运行时探针实测写入 `level=warn / metric=job.zero_output.intel_extraction / value=3 / threshold=3 / window_minutes=1440`，并产生 `audit_log(actor=system, action=job.zero_output, target=intel_extraction)`；`query_active_alerts()` 返回该告警（`warn_count=1`）；现有 cooldown 测试通过，移除 cooldown 的突变探针会红 |
| C-A5-4 | 挂在既有调度链，未新增调度 job | **成立** | `observability_threshold_check_job` 末尾以 `asyncio.to_thread(scan_zero_output_alerts)` 调用（`maintenance.py:1498`）；注册点仍是既有 `observability_threshold_check`（`job_registration.py:505-511`）；`generate_meta --check` 报 `jobs: 58` 未变；挂点测试通过，将扫描替换为 no-op 的探针会红 |
| C-A5-5 | 守卫测试能真实拦住核心回归，而非空转 | **成立**（审计写入存在非阻断测试缺口，见备注 1） | 对 `/tmp` 中生产模块副本做 5 类突变：缺 meta 当零、纳入 failed、永远判零、移除 cooldown、挂点 no-op，均使对应测试/挂点探针失败；仅移除 `record_audit` 时原 13 用例仍全绿 |
| C-X-1 | 全量后端 pytest 与 DEV-0599 最终数字一致 | **成立** | 独立实跑：`5428 passed, 5 skipped in 477.51s`；DEV-0599：`5428 passed, 5 skipped / 476.11s`；通过/跳过计数完全一致，耗时差 1.40s 属重跑正常波动 |
| C-X-2 | DEV_LOG / HANDOFF / INDEX 记录一致 | **成立** | `DEV_LOG.md` 主文件 14 条、61,077 B；`DEV_LOG_INDEX.md` 464 行、37,036 B；`DEV_LOG_INDEX.md:10` 与 `DEV_LOG.md:7-29` 均登记 DEV-0599；`HANDOFF.md:5-8` 的 5428/5 skipped、13、105、jobs 58 与实测一致 |

## 独立实测数字

| 项目 | 独立实测 | 对照 |
|---|---|---|
| `.venv/bin/python3 -m pytest backend/tests/ -q` | **5428 passed, 5 skipped in 477.51s** | DEV-0599：5428 passed, 5 skipped / 476.11s（计数一致） |
| `test_job_outguard.py` | **13 passed in 3.71s** | DEV-0599：13 passed（一致） |
| 定向 6 文件（outguard + observability integration/api + ops_runs + feature_gates + large_file_guard） | **105 passed in 7.26s** | DEV-0599：105 passed（一致） |
| `ruff check`（outguard / maintenance / test） | **All checks passed!** | 一致 |
| `generate_meta.py --check` | **OK**：58 jobs / 19 collectors / 85 routers / 158 services / 79 core_routers / 169 migrations / 21 mcp_tools | DEV-0599 一致；jobs 仍 58 |
| `generate_agent_docs.py --check` | **OK**：共享规则块一致 | 一致 |
| `check_prose_numbers.py --check` | **OK** | 一致 |
| `check_docstrings.py` | **OK：369 模块** | DEV-0599：369（一致） |
| `check_warm_refs.py` | **OK：裸 SQL 引用 0** | 一致 |
| `check_ci_workflows.py` | **OK：1 file** | 一致 |
| `check_devlog_coverage.py` | **OK：提交未落台账 0**；`DEV_LOG 条目 444`、`git 提交扫描 1244 条` | 退出码 0 |
| `git diff --check` / `git diff --cached --check` | **rc=0 / rc=0** | 无空白错误 |
| A1 脚本盘点 | 顶层 22 = 已接入 6 + 本地 16；退役 1；`scripts/AGENTS` 16/16 精确匹配 | 无缺失、无额外 |
| 文件行数 | `maintenance.py` 1598 / `job_outguard.py` 183 / `test_job_outguard.py` 179 | maintenance 低于 1599 守卫上限 |

## `/tmp` 探针结果（未改仓库）

1. **运行时正例**（`/tmp/test_outguard_runtime_probe.py`，3 passed）：写入 3 条 ok 零产出 → 生成 warn 告警、`audit_log` 行、`query_active_alerts()` 可见；`outcome=crashed` 与损坏 `meta_json` 均断链不报。
2. **观察项**：最新一轮为 `status=failed`、其前 3 条为 ok 零产出时，探针得到 `{'n_zero': 3, 'considered': 3, 'detected': True}`（失败行被 SQL 过滤，不计数，也不打断 ok 序列；见备注 2）。
3. **红→绿/负例突变**（均基于 `/tmp/outguard_probe_work/` 副本，未改仓库）：

| 突变 | 对应现有测试 | 结果 |
|---|---|---|
| 缺 meta 当零（`if verdict is True` → `if verdict is not False`） | `test_meta_missing_is_unknown_not_zero` | **1 failed**（`assert True is False`） |
| 去掉 `status='ok'` 过滤 | `test_failed_runs_are_ignored` | **1 failed**（`assert 3 == 0`） |
| 无视产出永远判零 | `test_one_productive_run_breaks_the_zero_streak` | **1 failed**（`assert True is False`） |
| 移除 cooldown 判断 | `test_scan_writes_alert_and_cooldown_dedupes` | **1 failed**（第二次仍 `alerted`） |
| 挂点替换为 no-op | 独立挂点探针 | **1 failed**（告警数 `0 != 1`） |
| 移除 `record_audit` 调用 | 原 13 用例全跑 | **13 passed**（审计回归未被现有测试拦住；见备注 1） |

## 阻断项与非阻断备注

**阻断项：无。**

非阻断备注：

1. **审计写入缺少守卫测试**：`job_outguard.py:143-146` 已写 `audit_log`，运行时探针也验证了行内容；但 `test_job_outguard.py` 未断言 `audit_log`。移除 `record_audit` 的突变副本仍 **13 passed**。建议在 `test_scan_writes_alert_and_cooldown_dedupes` 增补对 `actor=system / action=job.zero_output / target=job_type / detail` 的断言，使“告警应有审计”也能机械防回退。
2. **失败行被跳过而非断链**：`job_outguard.py:82-101` 的 SQL 只取 `status='ok'`，因此 `failed/missed/running` 行不参与计数，也不会打断“更早的 ok 零产出”序列。本次探针确认失败行本身未被误判为零，但若产品口径要求“任意失败行必须重置连续计数”，当前实现不满足，应改为按时间取全部行并在非 ok 行断链。
3. **告警未走统一发射服务**：`job_outguard.py:112-149` 直接写 `observability_alerts` + `audit_log`，未调用 `observability_alert_service.fire_alert`，因此没有 SSE 即时广播与外部渠道投递；告警可通过 `/api/observability/alerts/active` 与前端 30s 轮询看到（`ActiveAlertsBanner.tsx:56-58`），但不属于即时推送。`observability_alert_service.py:3-15` 自称“唯一写入口”，建议后续收敛或明确该直写路径的定位。
4. **清单的历史表与当前集合口径需澄清**：`AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md:4-7` 的 23/7/16 与 `:15-32` 的 16 行表是初始孤儿盘点表（已填入 A3 处置，含现已接入的 `check_frontend_dead_modules` 与已退役的 `check_v1_endpoint_parity`）；当前本地 16 个中的 `check_graph_schema`/`check_retention_decay` 在 A3 段（`:9-11`）与 `scripts/AGENTS.md` 中说明。当前文件集合与 `scripts/AGENTS.md` 精确一一对应，但 inventory 的 16 行表本身不是当前本地 16 行表，建议补一张“当前 16 个不入门禁”表或明确标注该表为历史快照。
5. **活库端到端未实测**：按只读约束未重启后端、未写活库；只读查询显示当前活库 `intel_extraction`/`knowledge_intake` 最近 5 行仍为旧代码写入的 `meta_json=NULL`，`observability_alerts` 中尚无 `job.zero_output.*` 行；`advice_auto_tick` 已有真实 meta。代码与隔离库已验证，但“重启后真实定时触发 + 前端实际渲染”需在部署后观察 3 轮。

## 无法判定

- **活库真实重启后的首轮定时告警与前端页面渲染**：受“活库只读、不写活库”边界限制，未重启后端、未触发真实调度。已验证的是代码挂点、隔离库写库/审计/活跃查询、前端轮询代码与单元测试。

## 总判

**成立**（阻断项 0；非阻断备注 5 条。核心 A1/A5 验收、全量后端计数与文档门禁均通过；活库部署后 E2E 观察项留待 owner 重启后确认。）

---

## R2 复核（2026-12-25）

### R2 范围

- 定向复核 R1 非阻断备注 1、2、4 的回改：`backend/scheduler/jobs/job_outguard.py:9-10,75-103`、`backend/tests/test_job_outguard.py:133-169`、`docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md:4-5`。
- 复核 `DEV_LOG.md:7-29`（DEV-0599）、`HANDOFF.md:3-9`、`docs/superpowers/plans/2026-12-24-automation-remediation.md:175-187` 与独立门禁/全量测试结果是否一致。
- R1 原文保留；本节只记录 R2 增量结论与残留项。

### R2 结论

**成立**

R1 可收紧项 1、2、4 已闭合；R2 新增的失败行断链与审计断言均能被现有测试机械拦住；全量后端计数与 DEV-0599 一致。阻断项 0；R1 备注 3、5 仍保留为非阻断/无法判定项。

### R2 断言表

| 编号 | 断言 | 结论 | 独立证据 |
|---|---|---|---|
| C-R2-1 | 最新非 `ok` 行必须打断连续零产出，不能跳过失败行继续统计更早的 `ok` 行 | **成立** | `job_outguard.py:82-103` 查询全部状态行，遇 `status != "ok"` 立即 `break`；`test_newer_failed_run_breaks_zero_streak`（`:133-140`）覆盖最新 `failed`；`/tmp` 探针额外覆盖 `missed`、`running`，两者均返回 `n_zero=0, considered=0, detected=False` |
| C-R2-2 | 实现注释与判定语义同步 | **成立** | `job_outguard.py:9-10,75` 明确“遇非 ok 行 / meta_json 缺或不可判 → 断链”；代码行为与注释一致 |
| C-R2-3 | 告警审计写入有守卫测试，移除审计会失败 | **成立** | `test_scan_writes_alert_and_cooldown_dedupes`（`:156-165`）断言 `audit_log` 的 `actor=system / action=job.zero_output / target=intel_extraction / detail={n_zero:3,threshold:3}`；将 `record_audit` 替换为 no-op 后，14 用例结果 **1 failed, 13 passed** |
| C-R2-4 | 自动化脚本清单明确区分历史快照与当前权威清单 | **成立** | `AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md:5` 标注 16 行表为 2026-12-24 初始盘点，并指向 `scripts/AGENTS.md` 的当前本地 16 项清单；实测顶层 22 = 门禁 6 + 本地 16，`scripts/AGENTS.md` 与当前 16 项精确匹配 |
| C-R2-5 | R2 后定向测试、ruff、文档/元数据门禁通过 | **成立** | outguard **14 passed**；定向 6 文件 **106 passed**；ruff **All checks passed**；`generate_meta --check`、`generate_agent_docs --check`、`check_prose_numbers --check`、`check_docstrings`（369 模块）、`check_warm_refs`、`check_ci_workflows`、`git diff --check` / `git diff --cached --check` 全部 rc=0 |
| C-R2-6 | 全量后端 pytest 计数与 DEV-0599 一致 | **成立** | 独立实跑 **5429 passed, 5 skipped in 506.65s**；DEV-0599：**5429 passed, 5 skipped / 508.90s**；通过/跳过计数完全一致，耗时差 2.25s 属重跑正常波动 |

### R2 独立实测数字

| 项目 | 独立实测 | 对照 |
|---|---|---|
| `.venv/bin/python3 -m pytest backend/tests/ -q` | **5429 passed, 5 skipped in 506.65s** | DEV-0599：5429 passed, 5 skipped / 508.90s |
| `test_job_outguard.py` | **14 passed in 2.59s** | DEV-0599：14 passed |
| 定向 6 文件（outguard + observability integration/api + ops_runs + feature_gates + large_file_guard） | **106 passed in 10.84s** | DEV-0599：106 passed |
| `ruff check`（outguard / maintenance / test） | **All checks passed!** | 一致 |
| `generate_meta.py --check` | **OK**：58 jobs / 19 collectors / 85 routers / 158 services / 79 core_routers / 169 migrations / 21 mcp_tools | jobs 仍 58 |
| `generate_agent_docs.py --check` / `check_prose_numbers.py --check` | **OK / OK** | 一致 |
| `check_docstrings.py` / `check_warm_refs.py` / `check_ci_workflows.py` | **369 模块 / 裸 SQL 引用 0 / 1 file** | 均 OK |
| `check_devlog_coverage.py` | **提交未落台账 0**；DEV_LOG 444 条 | 结论“无台账漏记” |
| `git diff --check` / `git diff --cached --check` | **rc=0 / rc=0** | 无空白错误 |

### R2 `/tmp` 突变探针

均基于 `/tmp/outguard_probe_r2/` 的生产模块副本，未改仓库：

| 突变 | 结果 |
|---|---|
| `status != "ok"` 的 `break` 改为 `continue` | 现有 14 用例 **1 failed, 13 passed**；`test_newer_failed_run_breaks_zero_streak` 报 `assert 3 == 0` |
| SQL 重新只取 `status = 'ok'` 行 | 现有 14 用例 **1 failed, 13 passed**；同一测试报 `assert 3 == 0` |
| `record_audit` 替换为 no-op | 现有 14 用例 **1 failed, 13 passed**；审计测试报 `TypeError: 'NoneType' object is not subscriptable` |
| 额外状态探针（最新行为 `missed` / `running`） | **1 passed**；两种状态均返回 `{'n_zero': 0, 'considered': 0, 'detected': False}` |

### R1 备注闭合情况

| R1 备注 | R2 状态 | 证据 |
|---|---|---|
| 1. 审计写入缺少守卫测试 | **已闭合** | `test_job_outguard.py:156-165` 已断言审计行；no-op 突变会红 |
| 2. 失败行被跳过而非断链 | **已闭合** | `job_outguard.py:82-103` 已改为全状态查询并在非 `ok` 行断链；突变会红 |
| 3. 告警未走统一发射服务 | **仍保留（非阻断）** | 仍直接写 `observability_alerts` + `audit_log`，无 SSE 即时广播/外部渠道投递；需后续决定是否收敛到统一发射服务 |
| 4. 清单历史表与当前集合口径 | **已闭合** | `AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md:5` 已标注历史快照并指向当前权威清单 |
| 5. 活库端到端未实测 | **仍保留（无法判定）** | 只读边界下未重启后端、未触发真实调度；仍需部署后观察 3 轮及前端实际渲染 |

### R2 非阻断残留

1. **`HANDOFF.md` 门禁数字未随 R2 更新**：`HANDOFF.md:8` 仍写 `5428 passed / 5 skipped（476.11s）`、outguard `13 passed`、定向 `105 passed`；当前实测与 DEV-0599 均为 `5429 / 5 skipped`、outguard `14`、定向 `106`。不影响代码成立，建议下一次交接更新。
2. **计划文档一处措辞仍偏旧**：`docs/superpowers/plans/2026-12-24-automation-remediation.md:180` 写“读 job_runs 最近 24h 的 ok 行”，严格说当前实现是“读最近 24h 全部状态行，遇非 ok 行断链”（`:187` 已正确描述最新失败行断链）。属轻微文档措辞残留，不影响行为。

### R2 无法判定

- **活库真实重启后的首轮定时告警与前端页面实际渲染**：仍受“活库只读、不写活库”边界限制，未重启后端或触发真实调度；代码挂点、隔离库写库/审计/活跃查询及前端轮询代码已验证。

### R2 总判

**成立**（阻断项 0；R1 可收紧项 1、2、4 已闭合；全量后端计数与 DEV-0599 一致；剩余均为非阻断文档残留或受只读边界限制的部署后观察项。）
