>

> **本文件只保留最近 14 条 DEV 记录（上限 14 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0581_DEV-0581.md`](docs/devlog/archive-DEV-0581_DEV-0581.md)。
> 条目数超过 14 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0599] 2026-12-25 · 自动化 A1 收尾 + A5 连续零产出告警守卫 + 全量后端复跑

- **时间**: 2026-12-25
- **类型**: 自动化收尾（A1 本地工具注记）+ 运行事实告警（A5）+ 全量回归验证
- **关联模块**: `scripts:inventory`, `jobs:zero-output`, `tests:full-suite`
- **关联文件**: `scripts/AGENTS.md`、`docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`、`backend/scheduler/jobs/job_outguard.py`（新）、`backend/scheduler/jobs/maintenance.py`、`backend/tests/test_job_outguard.py`（新）
- **问题描述**: 自动化计划剩两项需收口：① A1 的 16 个孤儿 `check_*` / `audit_*` 脚本虽已逐个判定用途，但缺少长期可发现的「本地工具、不入门禁」说明，容易被误删或重复盘点；② A5 仅让 3 个供给型 job 落 `meta_json`，尚无「连续 ok 但零产出 → 告警」的机械检测，供给枯竭仍会静默。
- **实现思路**:
  - **A1（按建议不删/不迁）**：在 `scripts/AGENTS.md` 增「本地运维 / 审计工具（不入门禁，A1 2026-12-25）」表，逐项写 16 个不入门禁脚本及原因；并列 6 个已接入门禁与 1 个已退役脚本作对照，保持 RUNBOOK 与脚本互引路径不变。
  - **A5（告警面）**：新增 `job_outguard.py`，读 `job_runs` 最近 24h 的行，从最新往回数连续零产出；阈 3 轮（`advice_auto_tick` 30min / 两个供给 job 1h），遇非 `ok` 行、`meta_json` 缺/损坏/`crashed` → 断链不误报；达阈写 `observability_alerts`（`level=warn`、`metric=job.zero_output.<job_type>`、cooldown 6h）+ `audit_log`。挂到既有每小时 `observability_threshold_check_job` 末尾，不新增调度 job（jobs 计数仍 58）。
  - **口径收紧**：零产出以实际计数（`created/confirmed`、`generated/published`、`generated/trial_generated`）为准；即使 `outcome` 声称 `extracted/generated`，实际计数为 0 仍判零产出，避免漏报。
- **核心变更**:
  - `scripts/AGENTS.md` / `AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md` / 计划文档：补 A1 收尾与 A5 告警守卫记录；计划「下一步」只剩 A8②（严格 hourly，待 owner）。
  - `backend/scheduler/jobs/job_outguard.py`：新增 `JOB_OUTPUT_SPECS`、`_run_is_zero_output`、`detect_consecutive_zero`、`_insert_zero_output_alert`、`scan_zero_output_alerts`。
  - `backend/scheduler/jobs/maintenance.py`：`observability_threshold_check_job` 末尾以 `asyncio.to_thread` 调用扫描（1598 行，低于 1599 守卫上限）。
  - `backend/tests/test_job_outguard.py`：14 用例覆盖三 job 口径、连续零产出、单轮有产出断链、更早产出不清零、缺 meta/失败行不误报、最新失败行断链、outcome 标签不掩盖零计数、告警形状/审计/cooldown 去重、挂点。
- **测试验证**（全部本轮实跑）:
  - `.venv/bin/python3 -m pytest backend/tests/ -q` → **5429 passed, 5 skipped / 508.90s**
  - `.venv/bin/python3 -m pytest backend/tests/test_job_outguard.py -q` → **14 passed**
  - 定向 6 文件（outguard + observability integration/api + ops_runs + feature_gates + large_file_guard）→ **106 passed**
  - `.venv/bin/ruff check`（3 个代码/测试文件）→ All checks passed
  - 门禁：`generate_meta --check` OK（58 jobs / 19 collectors / 85 routers / 158 services / 79 core_routers / 169 migrations / 21 mcp_tools）；`generate_agent_docs --check`、`check_prose_numbers --check`、`check_docstrings`（369 模块）、`check_warm_refs`、`check_ci_workflows` 全 OK；`git diff --check` 通过
- **潜在风险**: ① 告警是进程内阈值扫描写入 DB，需后端运行到每小时挂点才会触发（停机会先表现为 job_runs 缺行）；② cooldown 6h、连续阈 3 轮为固定常量，暂未提供配置项；③ 仅覆盖 3 个供给型 job，其他 job 未纳入；④ 告警直写 `observability_alerts`，前端 30s 轮询可见但未走统一 SSE/外部渠道发射；⑤ 独立只读复核 R1 成立，3 条可收紧项回改后 R2 复验成立（见 `reviews/B-automation4-2026-12-25.md`）；活库重启后的真实定时触发与前端渲染仍待部署后观察；⑥ 工作树含并行会话未提交改动，本轮验证以其为基线。

## [DEV-0597] 2026-12-25 · 自动化 A4/A8/A2/A6/A7 落实（契约形状门 + 写失败可见性 + 钩子提示 + weekly 聚合 + 守卫化回路；附 live-DB 事故回滚）

- **时间**: 2026-12-25
- **类型**: 自动化补充落实（`docs/superpowers/plans/2026-12-24-automation-remediation.md` A4 / A8 / A2 / A6 / A7）
- **关联模块**: `tests:route_smoke`, `observability:write_failures`, `hooks:post_edit_quality`, `ci:weekly`, `docs:runbook`
- **关联文件**: `backend/tests/test_route_smoke.py`、`backend/observability_records.py`、`backend/api/observability_metrics_api.py`、`scripts/hooks/post_edit_quality.py`、`.github/workflows/ci.yml`、`docs/RUNBOOK.md`、新测 `backend/tests/test_observability_write_failures.py` / `test_post_edit_hook_feedback.py` / `test_weekly_summary_ci_guard.py`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`
- **问题描述**: 自动化评审计划剩 A4/A8/A2/A6/A7 五项未做 —— ① route smoke 只发空 body（到不了处理函数，抓不到 F-01 型「模型缺字段→AttributeError→500」）且缺 schema 驱动的合法 body 覆盖；② A8 的 job_runs 漏记通道（`start_job_run` 吞错→None→`finish_job_run(None)` 不 INSERT）仍是静默；③ 改到 `backend/api/*_api.py` / `frontend/src/api/*.ts` 时没有定向冒烟/契约测试提示；④ weekly-m2-verify 的报告模式失败只发 `::warning::`（无人看即静默）；⑤ 审计 finding → 守卫的回路未入 RUNBOOK。
- **实现思路**:
  - **A4**: 按 `openapi()` requestBody schema 的 `required` 字段造「类型合法的最小 body」（`_smoke_val` 支持 default / enum / pattern 枚举取样 / string(minLength/maxLength) / integer minimum / boolean / array / object；`_smoke_url` 按 path 参数 schema 取类型值），新增 `test_valid_body_smoke_does_not_500`（含 2xx 下界 ok2xx ≥12） + `test_valid_body_smoke_coverage_guard`（≥60）。全量 operation 冒烟 381/395（缺口 14；coverage guard 断言缺口 == 14）与跨端契约 fixture（`test_approval_flow_contract.py` + `frontend/src/api/advice.flow.contract.test.ts`）已存在于工作树（DEV-0566），本轮补「真实最小 body」这一块 + 复核后的 pattern/path 补缺。
  - **A8**: `observability_records._note_write_failure` 把吞错的 `log.debug` 升为 `log.warning` + 进程级计数（`_WRITE_FAILURES`，按写点分桶）；`write_failures_snapshot()` 经 `/api/observability/summary` 的 `write_failures` 块暴露。覆盖 job_runs 四写点（start / finish / missed / reconcile）。
  - **A2**: `post_edit_quality` 加 `API_ROOTER_GLOB`（`^backend/api/.*_api\.py$`）→ 提示跑 `test_route_smoke.py`；`API_CONTRACT_GLOB`（`^frontend/src/api/.*\.ts$`）→ 提示跨端契约测试。warn-only、不在钩子里跑测试（秒级）。
  - **A6**: weekly-m2-verify 4 个报告步把失败行写 `/tmp/weekly-summary.md`；新增 `if: always()` 的「Weekly M2 summary」步 → `$GITHUB_STEP_SUMMARY`。未改「新 CVE 不硬阻断」口径（报告模式保留）。
  - **A7**: `docs/RUNBOOK.md` 新增「审计结论 → 守卫化回路」节（P0/P1 7 天内落「会失败的守卫」或登记「接受风险」）+ F-01 闭环样例（finding → DEV-0588 修 → `test_action_ops_generate_api.py` 3 用例，回退即失败）。
- **核心变更**:
  - `backend/tests/test_route_smoke.py`: +`_smoke_val` / `_pattern_sample` / `_path_param_value` / `_smoke_url` / `_minimal_valid_body` / `_valid_body_ops` + 2 tests; `test_operation_smoke_coverage_guard` 改「缺口 == 14」。
  - `backend/observability_records.py`: +`_note_write_failure` / `write_failures_snapshot`；job_runs 四写点改用它。
  - `backend/api/observability_metrics_api.py`: `/summary` 响应加 `write_failures`。
  - `scripts/hooks/post_edit_quality.py`: +2 globs + 2 notes.
  - `.github/workflows/ci.yml`: weekly 4 步喂 `/tmp/weekly-summary.md` + always summary 步。
  - `docs/RUNBOOK.md`: +A7 节（含 F-01 样例）。
  - 新增测试 3 文件（`test_observability_write_failures.py` 3 / `test_post_edit_hook_feedback.py` 3 / `test_weekly_summary_ci_guard.py` 3）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_route_smoke.py backend/tests/test_observability_write_failures.py backend/tests/test_post_edit_hook_feedback.py backend/tests/test_weekly_summary_ci_guard.py -q` → **20 passed**。
  - `-k "observability or route_smoke or hook or weekly or job_runs or job_metrics"` → **169 passed, 5251 deselected**。
  - `hook_runner.py post-edit` 冒烟 → additionalContext 含 `test_route_smoke.py` 提示 1 条。
  - `ruff check`（7 个触碰文件）→ All checks passed；`check_ci_workflows.py` → OK；
  - `generate_meta --check` → OK（85 routers / 79 core / 158 services / 58 jobs / 19 collectors / 169 migrations / 21 mcp_tools）；`generate_agent_docs --check` / `check_prose_numbers --check` / `check_docstrings`（369 模块）/ `check_warm_refs`（0）→ 全 OK；`harness_analyze --check` rc=0。
  - 冒烟计数实测：`_valid_body_ops()` = 67、`_all_smoke_ops()` = 381/395（14 排除）；valid-body 状态分布 20×2xx + 46×业务 4xx + 1×422（`match_kind` 自定义校验）→ 66/67 进业务层。
  - A8 口径读数（活库只读）：12-24 `intel_extraction` 00–23 时 **24/24 整点有行**（22 ok + 2 failed）→ 频率正确（缺行=进程停机）；12-25 仅 1 行（00:47 时桶）。
  - 独立只读复核 `reviews/B-automation3-2026-12-25.md` → 总判 **成立**（阻断 0）；5 条非阻断备注已补（见计划「🔎 独立复核」段）；补后 4 文件 pytest 复跑 20 passed；R2 复验 成立（①-1..5 闭合）。
- **潜在风险**: ① 全量后端 pytest 未复跑（定向 169；本机 sandbox-exec 18 项既有环境限制）；② `write_failures` 是进程内计数（重启归零），不含持久化；③ A4 的 schema 填充只覆盖 top-level `required`（nested object 留 {} 可能得 422——仍是非 5xx）；④ 独立只读复核已做：`reviews/B-automation3-2026-12-25.md` 总判 成立（阻断 0），5 条非阻断备注已补；⑤ weekly summary 未在远端 runner 实跑（本地 check_ci_workflows 语义过）。
- **操作事故（已回滚）**: 为跑 A4 原型，用裸 python（未走 pytest/conftest 隔离）打了 67 个 valid-body 请求 → 写入活库 `backend/hotspot.db`（15 个 2xx）与 `hotspot-warm.db`、`llm-wiki-2.0/items/{s.md,s-03c7c0ac.md}`、`knowledge/concepts/s.md`。已按时间窗（12:03）全表扫描并逐条回滚：settings 2（feature.mcp、collection.refresh_interval_seconds，audit 记 from:null）、v1_cases 1、annotations 1、sm2_reviews 1、review_log 1、wiki_events 3、v1_evidence_receipts 1、audit_log 5、api_events 7、kl_queue 1、warm knowledge_items 1；3 个 filesystem 文件已删。回滚前全量备份在 `/tmp/hotspot_incident_backup_2026-12-25.db` / `/tmp/hotspot-warm_incident_backup_2026-12-25.db`；重扫 `%2026-12-25T12:03%` 两库零命中 + `PRAGMA integrity_check` = ok。教训已入 `~/.ai-usage/PITFALLS.md`。

## [DEV-0596] 2026-12-25 · 自动化 A5 扩面：knowledge_intake job 静默 ok 盲区修复（job_runs.meta_json 可观测）

- **时间**: 2026-12-25
- **类型**: 自动化可观测性修复（承接 `docs/audit/AUTOMATION_REVIEW_2026-12-24.md` + `docs/superpowers/plans/2026-12-24-automation-remediation.md` A5；实现侧，复核待派）
- **关联模块**: `jobs:knowledge_intake`, `tests:knowledge_intake_job_metrics`
- **关联文件**: `backend/scheduler/jobs/maintenance.py`、`backend/tests/test_knowledge_intake_job_metrics.py`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`
- **问题描述**: 自动化评审 A5「job 产出守卫」要求把 intel_extraction 已落地的 `outcome` 范式扩到其它「供给/产出型」job。排查发现：`advice_auto_tick`（`advice_tick.run_tick_job`）与 `knowledge_review_due_job` 已返回 dict 无需改造；`knowledge_intake_job`（K1 主线：已确认情报→知识→wiki，唯一自动推进点）仍返回 `None` → `@instrument_job` 不写 `job_runs.meta_json`，知识供给枯竭时「ok=没东西可沉淀」与「ok=发布 N 条」完全不可区分（与 intel_extraction 同类盲区，且 K1 分子近 7 日仅 1 条）。
- **实现思路**: 与 intel_extraction 同构 —— `knowledge_intake_job` 返回类型 `None → dict`；新增 `_classify_intake_outcome(stats)` 把服务层统计归约成 `no_candidates`/`idempotent`/`generated`/`published`/`crashed` 五态；异常路径返回 `errors=1` 让 `@instrument_job` 记 `status=failed`（堵住「crashed 仍记 ok」）。关键决策：`stats["errors"]` 是服务层 `list[str]`（单条失败原因），落 job_runs 时归约成 `int` 计数（`errors=len(list)`），否则 `@instrument_job` 的 `errors>0→failed` 分支不生效。零业务逻辑变更（候选选取 / AI 调用 / 发布 / 熔断均不动）。
- **核心变更**:
  - `maintenance.knowledge_intake_job`: 返回 `dict`；新增 `_classify_intake_outcome()` 分类助手；metrics 落 `candidates/generated/published/idempotent/skipped_*/failed/errors/outcome`。
  - 新增 `test_knowledge_intake_job_metrics.py` 4 用例（no_candidates / published / idempotent / crash→errors>0）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_knowledge_intake_job_metrics.py backend/tests/test_intel_extraction_job_metrics.py -q` → **8 passed**（新增 4 + intel 4）。
  - `.venv/bin/python -m pytest backend/tests/test_knowledge_intake_service.py -q` → **8 passed**（服务层无回归）。
  - `.venv/bin/python -m pytest backend/tests/ -k "scheduler or job_registration or instrument or feature_gates or maintenance" -q` → **132 passed, 5277 deselected**。
  - `ruff check backend/scheduler/jobs/maintenance.py backend/tests/test_knowledge_intake_job_metrics.py` → All checks passed。
  - `generate_meta.py --check` → OK（jobs 58 / collectors 19 / routers 85 / services 158 / core_routers 79 / migrations 169 / mcp_tools 21）。
- **潜在风险**: ① 全量后端 pytest 未复跑（本轮定向 132 + 20 passed；本机 sandbox-exec 18 项为既有环境限制，非回归）；② 独立只读 reviewer 复核待派（结论未出前不宣称收口）；③ A5 三个供给型 job 现已全部可观测，但「连续零产出→告警」的守卫（检测面）尚未建，仅保证产出字段落库可见。

## [DEV-0595] 2026-12-24 · P0 时间炸弹扫尾：intel gate 测试残留固定日期字面量清零（零断言改动）

- **时间**: 2026-12-24
- **类型**: 测试健壮性（P0「顺手扫同类窗口/日期断言」的收尾项；前序 DEV-0570 已修三条窗口/租约/积压用例）
- **关联模块**: `tests:intel_gate`, `docs:timebomb-scan`
- **关联文件**: `backend/tests/test_intel_gate_service.py`、`reviews/dispatch/P0_TIMEBOMB_SCAN_2026-12-16.md`（扫描结论）
- **问题描述**: DEV-0570 修完三条**会随墙钟过期**的用例后，同文件仍留两处 `'2026-12-08T00:00:00+00:00'` 字面量（`test_save_gate_hides_on_reject_but_not_unhide_on_allow`、`test_reset_item_clears_semantic_flags` 的 hotspots 预置行）。这两处当前**不参与 now 比较**（断言只看 `is_hidden` 与 `quality_flags`），所以不会变红；但同文件混用「相对 now」与「固定日期」两种写法，后续若有人给这两条用例加时间断言，就会重演 DEV-0570 的时间炸弹。扫描报告 §四 已把「同文件残留」列为可选统一项。
- **实现思路**: 只换时间来源，不碰断言意图与断言值 —— 复用同文件已有的 `_now_iso(minutes_ago)`（DEV-0565「锚定今日时刻」手法）；两条用例均取 `_now_iso(60)`（1 小时前，与同文件其它用例一致），SQL 改为参数绑定而非内联字面量。
- **核心变更**:
  - `test_save_gate_hides_on_reject_but_not_unhide_on_allow`: 插入语句的 `published_at` / `fetched_at` 改 `?,?` + `(_now_iso(60), _now_iso(60))`。
  - `test_reset_item_clears_semantic_flags`: 同上两列改绑定参数，`quality_flags` 仍在第三位绑定，参数顺序 `(_now_iso(60), _now_iso(60), json.dumps([...]))`。
  - 文件内 `2026-12-` 字面量归零（`grep -c` = 0）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_intel_gate_service.py -q` → **16 passed**（修前 16 passed，修后 16 passed，断言强度不变）。
  - `.venv/bin/ruff check backend/tests/test_intel_gate_service.py` → All checks passed。
  - `grep -n "2026-12-0" backend/tests/test_intel_gate_service.py` → 无输出。
- **潜在风险**: ① 两处字面量本就不是时间炸弹，本次属**预防性统一**，收益是消除同文件双写法；② 若未来该文件引入「固定时钟」测试策略（`freezegun` 等），相对 now 的写法需与冻结时钟对齐，届时统一改 helper 即可；③ 其余 50+ 处硬编码日期经 `P0_TIMEBOMB_SCAN_2026-12-16.md` 逐条判读均不参与 now 比较，本轮不动。

## [DEV-0594] 2026-12-24 · 前端测试/构建链升级收口（Vite 5→7.3.8 + Vitest 2→4.1.12 + jsdom 25→31.3.0，dev 链 audit 12→0，覆盖率门禁按新口径重定基线）

- **时间**: 2026-12-24
- **类型**: 依赖安全收口 + 测试度量口径迁移（承接 `FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` S1；前序 DEV-0586 立项、DEV-0576 生产依赖清零）
- **关联模块**: `frontend:toolchain`, `ci:frontend`, `docs:audit`
- **关联文件**: `frontend/package.json`、`frontend/package-lock.json`、`frontend/vite.config.ts`、`frontend/src/test/setup.ts`、`frontend/src/shell/DegradedBanner.test.tsx`、`frontend/src/components/settings/AutoIntakeCard.test.tsx`、`frontend/src/components/shared/editorial/InfiniteCanvas.test.tsx`、`frontend/src/components/search/UnifiedSearchPage.test.tsx`、`.github/workflows/ci.yml`、`README.md`、`PROJECT.md`、`frontend/src/AGENTS.md`、`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md`、`docs/SECURITY_AUDIT.md`、`reviews/B-FRONTEND-DEPS-2026-12-24.md`（复核报告）、`reviews/dispatch/REVIEWER_TASK_2026-12-24_DEV0594.md`（派发书）
- **问题描述**: 2026-12-20 立项时 devDependencies 余 10 条（4 critical / 6 moderate）；2026-12-24 复查增至 **12 条（4 critical / 2 high / 6 moderate）**——新增 `jsdom`/`parse5` 两条 high（`jsdom 20.0.0–27.0.0`，修复版 31.3.0），「先顶着」期间敞口还在扩大。此前实测「vite 7 + vitest 4/5 必然把覆盖率门禁打红」，被记为唯一阻断点。
- **实现思路**（含技术决策原因）:
  - **第一性原理定位阻断点**：不是覆盖率下降，是**度量器换代**。旧 `@vitest/coverage-v8` 统计 Vite 转换后的**生成行**（30,977 行）；同源码换 istanbul 得 **8,650 行 / 9,020 分支**，与新 v8 逐项吻合 ⇒ 新旧数字不可比。故按 `FRONTEND_REWRITE_V1_PLAN.md` §7.2「基线 = 当前实测、只升不降」的**原意**换尺重测基线，而不是把覆盖率真降 20pp。
  - **最小跨版本**：`vitest 4.1.12`（4.1.11 起已修 `<=4.1.10` critical）+ `vite 7.3.8`（vitest 4 peer 接受 `^6 || ^7 || ^8`，**不需要 Vite 8**）+ `jsdom 31.3.0`（新 high 必需）+ `plugin-react 5.2.0` + `jest-dom 6.9.1`。
  - **不升 Vite 8**（Rolldown 移除 `manualChunks` 对象形式、无安全收益）与 **不升 Vitest 5**（无额外安全收益）⇒ 单独立项，见立项文档 §5/§7。
  - **新阈值**：lines 68.9 / statements 66.3 / functions 61.7 / branches 60.4 = 提交态多轮实测下界（69.09/66.50/62.02/60.61）− 约 0.2pp。复核指出原阈值 lines 余量仅 0.09pp 过薄；同机多轮复测到 functions 汇总差 6 个点（0.17pp），故按「实测下界 − 0.15～0.2pp」重定。
- **核心变更**:
  - `package.json` 6 行版本变更；`package-lock.json` 重解析（292 包；npm 12 默认拦 install scripts，实测 esbuild 二进制可用）。
  - `vite.config.ts`：阈值换新口径 + 注释说明迁移依据与余量。
  - 测试修正 5 处：`setup.ts` 改 `@testing-library/jest-dom/vitest`；`DegradedBanner.test.tsx` 把 `mockHealth()` 工厂返回类型改为 `typeof fetch`（1 处替代原 6 处赋值断言）；`AutoIntakeCard.test.tsx` 的 `stubFetch` 参数改 `(payload?: unknown) => void`；`InfiniteCanvas.test.tsx` 改**数值解析**断言（jsdom 31 省略零值/规范空格）；`UnifiedSearchPage.test.tsx` 断言内联 `var(--accent)` 声明（jsdom 31 不再解析 inline `var()`）。
  - `ci.yml` 覆盖率步骤注释同步最终阈值 68.9/66.3/61.7/60.4（复核回改后二次校准）；README / PROJECT / `frontend/src/AGENTS.md` 的 Vite 5→7 字样。
  - 文档：立项文档 §3.4–§3.7 重写（含同源码对照表）、§4.2 Electron Chromium 实测关闭未证实项、§5 执行顺序与 §7 决策卡更新；`docs/SECURITY_AUDIT.md` 新增 §3.8 并更正 §3.7「需跨 vitest 5/Vite 8」的过严表述。
- **测试验证**（本轮实跑）:
  - `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → **found 0**；`npm audit --registry=https://registry.npmjs.org` → **found 0**（升级前 12：4C/2H/6M）。
  - `npx tsc --noEmit` → **0 错**。
  - `npx vitest run --coverage` → **131 files / 945 tests 全绿**（提交态 = CI；主工作树另含并行批次未提交的 `advice.flow.contract.test.ts`，故当时显示 132/946）；Lines 69.09 / Statements 66.50 / Functions 62.02 / Branches 60.61（阈值 68.9/66.3/61.7/60.4 全过；多轮区间 lines 69.09–69.14 / statements 66.47–66.60 / functions 61.85–62.23 / branches 60.58–60.68）。
  - `npx vite build --logLevel error` → **rc=0**；`vendor-echarts` 625,333 B（升级前 625,932）、`vendor-react` 181,539 B（前 181,595），未增大。
  - Playwright `--grep @smoke`（隔离 8899/8124 + 临时库）→ **9/9 passed**（四菜单直达、移动抽屉、对比度 AA）。
  - CI 口径 **Node 22.24.0** 干净安装：`npm ci` 240 包 → 945/945 全绿 → audit 0/0 → build rc=0（CI run 51501248405 全 job 绿）。
  - **独立复核**：`reviews/B-FRONTEND-DEPS-2026-12-24.md` 共 10 行断言 —— 9 行「成立」，1 行（7a 文档数字）「基本成立，1 处口径差异」，无「不成立」（关键项 4「阈值是否放水」由复核者用 vitest 2 + istanbul 在旧源码独立复现 69.06/60.02/61.84，确认是度量口径换代）；复核提出的 2 项已采纳：① 文档测试计数校准为提交态 131/945（132/946 含并行批次未提交文件）；② 阈值余量由 lines 0.09pp 加厚到约 0.2pp。
  - `generate_meta.py --check` OK（提交态: 86 routers / 76 core / 158 services / 21 mcp_tools；工作树因并行批次未提交代码显示 85/79）；`generate_agent_docs.py --check` OK；`check_prose_numbers.py --check` OK。
  - 兼容性反证：5 处测试修正在**旧栈（vitest 2 + jsdom 25）与新栈（vitest 4 + jsdom 31）均全绿**，两步可独立回滚。
- **潜在风险**: ① 新口径对「单语句大字面量」粒度粗（`App.tsx` 13 行→1 行、`messages.*.ts` 360 行→1 行），文件级覆盖趋势需另看 statements 维度；② `npm ci` 在 npm 12 下默认拦 install scripts，本机实测 esbuild 可用，但新环境首次安装需确认 `allowScripts` 策略；③ 全量后端 pytest 已在隔离 worktree（= 提交态 HEAD，剔除并行批次未提交改动）复跑：**5,333 passed / 17 skipped（471.29s）**；主工作树因并行批次存在未提交后端改动，其结果不可用于本批判定；④ Vite 8 / React 19 仍未做（立项文档 §5 S2/S3、§7 决策卡）；⑤ 沙箱目录 `.v*sim` 已于收口前清理（当前不存在）；⑥ 本地 8898 上的 dev server 启动于升级前，需重启才走 Vite 7。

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

## [DEV-0592] 2026-12-24 · 自动化门禁卫生 A3（去死门 + 退役/修陈旧工具 + 接入前端死代码 advisory）

- **时间**: 2026-12-24
- **类型**: 自动化门禁卫生（按 `2026-12-24-automation-remediation.md` A3 / A1 落实，owner 批准「按建议」）
- **关联模块**: `ci:backend`, `ci:frontend`, `scripts:devlog_coverage`, `scripts:retired`, `docs:runbook`
- **关联文件**: `.github/workflows/ci.yml`、`scripts/check_devlog_coverage.py`、`scripts/retired/check_v1_endpoint_parity.py`（git mv）、`docs/RUNBOOK.md`、`docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`
- **问题描述**: 评审发现门禁自身卫生差 —— `check_graph_schema`/`check_retention_decay` 断言 gitignored 运行数据（CI 干净 checkout 走 missing→pass 死门、本地必红）；`check_v1_endpoint_parity` 检查已退役域恒不过；`check_devlog_coverage` 按最近 14 条误判 237 条历史提交为漏记；`check_frontend_dead_modules` 发现 11 个真实死模块却未入门禁。
- **实现思路**（决策卡建议项）：
  - 决策卡 2 → **B**：从 CI `backend` job 删除 2 个死门 step，本地运维命令移入 `docs/RUNBOOK.md`（新增「本地运维与审计工具（不入门禁）」节）。
  - 决策卡 3 → A+B：`check_v1_endpoint_parity` `git mv` 到 `scripts/retired/`（docstring 加退役横幅）；`check_devlog_coverage` 改读 `DEV_LOG_INDEX.md` 全量索引，且「unlogged」仅计**晚于最近已登记提交**的引用。
  - A1：`check_frontend_dead_modules` 接入 CI `frontend` job（advisory，`continue-on-error`），不进阻断。
- **核心变更**:
  - `ci.yml`：删除 `graph schema check` / `retention health check` 两 step；`frontend` job 增 `Frontend dead modules (advisory)` step。
  - `check_devlog_coverage.py`：`_devlog_ids()` 合并主文件 + 索引；`_commits()` 带提交时间戳；unlogged 仅取 `ts > latest_logged_ts`，历史未登记降为 INFO。
  - `scripts/retired/check_v1_endpoint_parity.py`：退役横幅 + 移出 `scripts/` 顶层。
  - `docs/RUNBOOK.md`：登记 2 个移出 CI 的运维脚本 + 孤儿本地工具 + 退役 + advisory。
  - `docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`：16 孤儿处置表（新）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python3 scripts/check_ci_workflows.py` → `check-ci-workflows-ok (1 file(s))`（ci.yml 语义合法）
  - `.venv/bin/python3 scripts/check_devlog_coverage.py` → `[FAIL] 提交未落台账 0`、`结论: 无台账漏记`（旧版为 237）；`DEV_LOG 条目 436`（读索引后）
  - 负例：注入 `DEV-9999` 假提交（ts 晚于全部已登记）→ exit 1、FAIL 命中（守卫可失败）
  - `check_frontend_dead_modules` 从仓库根运行 OK（11 不可达）；CI step shell 计数 `N=11` 实测吻合
  - `ruff check scripts/check_devlog_coverage.py` → All checks passed
  - `check_docstrings` / `check_warm_refs` / `generate_meta --check` / `generate_agent_docs --check` 均 OK（移除 2 个死门后其余门全绿）
- **潜在风险**: ① CI 改动未在远端 runner 实跑（本地 `check_ci_workflows` 语义校验 + shell 逻辑本地复算通过）；② `check_devlog_coverage` 仍为孤儿（未入门禁），本轮只修口径未接入；③ advisory 前端死代码 11 个含两个整模块（`InboxScanner`/`WikiItemBrowser`）是否删需 owner 判；④ 全量后端 pytest 未复跑。

## [DEV-0591] 2026-12-24 · 自动化任务综合评审 + intel_extraction 静默 ok 盲区修复（job_runs.meta_json 可观测）

- **时间**: 2026-12-24
- **类型**: 自动化任务评审 + 自动化可观测性修复（实现侧；复核待派）
- **关联模块**: `automation:review`, `jobs:intel_extraction`, `tests:intel_extraction_job_metrics`
- **关联文件**: `backend/scheduler/jobs/maintenance.py`、`backend/tests/test_intel_extraction_job_metrics.py`、`docs/audit/AUTOMATION_REVIEW_2026-12-24.md`、`docs/superpowers/plans/2026-12-24-automation-remediation.md`、`reviews/B-automation-2026-12-24.md`
- **问题描述**: 对仓库全部自动化任务（CI 门 / pre-commit / ZCode 钩子 / 审计与消融脚本 / 产品调度器 job）的产出做综合评审，发现三类系统性问题：①产品自动化「ok 但零产出」盲区 —— `intel_extraction` 12-22~24 窗口 job_runs 8 ok + 1 failed，但 `intel_items` 自 12-17 起零新增、所有 ok 轮 `job_runs.meta_json` 为空，导致「ok=没东西可做」与「ok=提取了 N 条」无法机械区分（正是审计 FR-3 供给盲区的运行期证据）；②机械门对运行事实/契约类缺陷不敏感 —— 审计 2026-12-22 的 P0 缺陷（actions/generate 500、许可绕过、审批一屏契约断裂、ai_hub pi fallback 未过出站）后端/前端全量均绿，route smoke 仅覆盖 161/398 无参 GET；③门本身卫生差 —— 23 个 `check_*/audit_*` 脚本仅 7 个接入门禁、16 个孤儿；`check_graph_schema`/`check_retention_decay` 断言的是 gitignored 运行数据（CI 走 missing→pass 路径，本地必红）；`check_v1_endpoint_parity`/`check_devlog_coverage` 为陈旧工具（前者检查已退役域、后者按 HEAD 14 条误判）。
- **实现思路**: 评审结论与三部分计划写入 `docs/audit/AUTOMATION_REVIEW_2026-12-24.md` + 计划 `docs/superpowers/plans/2026-12-24-automation-remediation.md`；本轮只落实唯一零风险代码修复 —— 让 `intel_extraction_job` 返回 metrics dict（`@instrument_job` 已在 `_runtime.py:127` 支持 dict→meta_json，无行为变更），`outcome` 区分 `no_candidates`/`queue_full`/`extracted`/`crashed`。其余门禁卫生/自动化补充项列入计划待 owner 决策。
- **核心变更**:
  - `maintenance.intel_extraction_job`: 返回类型 `None → dict`；各退出路径落 `candidates/created/confirmed/outcome`（背压路径加 `backlog/cap`）；异常路径 `outcome='crashed'` + `errors=1`（使 `@instrument_job` 记 `status=failed`，避免外层吞异常后假 ok）。零业务逻辑变更（候选选取、AI 调用、自动确认门槛均不动）。
  - 新增 `test_intel_extraction_job_metrics.py` 4 用例：无候选→`no_candidates`、有候选→`created/confirmed`+`extracted`、背压→`queue_full`、crash→`errors>0`。回退成 `return None` 必失败（已用 monkeypatch 负例验证）。
- **测试验证**（本轮实跑）:
  - `.venv/bin/python3 -m pytest backend/tests/test_intel_extraction_job_metrics.py -q` → **4 passed**
  - 负例：monkeypatch 旧行为 `return None` → `AssertionError: job 必须返回 dict 才能落 job_runs.meta_json`（守卫可失败，非空断言）
  - `.venv/bin/python3 -m pytest backend/tests/test_intel_service.py -q` → 17 passed（无回归）
  - `ruff check backend/scheduler/jobs/maintenance.py backend/tests/test_intel_extraction_job_metrics.py` → All checks passed
  - 评审侧门禁实测：`generate_meta --check` / `check_prose_numbers --check` / `generate_agent_docs --check` / `harness_analyze --check` 均 OK；`check_graph_schema` / `check_retention_decay` / `check_v1_endpoint_parity` / `check_devlog_coverage` 本地 FAIL（均为卫生问题，非本改动引入）
- **潜在风险**: ① 全量后端 pytest 未在本轮复跑（本机 18 `sandbox-exec` env-fail 为既有环境限制，非回归）；② 新增的 `intel_extraction` 供给盲区守卫属「可观测性」层，不改变供给枯竭本身 —— 真正恢复 FR-3 分子需 FR-2 通道质量 + 候选供给（见审计 §6.2，非本轮范围）；③ 门禁卫生（孤儿脚本、死门、陈旧工具）只登记不修，待 owner 就计划中 A1/A3 选项拍板后再动，避免自作主张改 CI 口径。

## [DEV-0587] 2026-12-21 · 仓库健康体检复核（P0/P1/P2 收尾状态核对，零生产代码改动）

- **时间**: 2026-12-21 07:40–08:15
- **类型**: 只读体检 + 文档指针修正（零生产代码改动）
- **关联模块**: `repo:health`, `devlog:archive`
- **关联文件**: `DEV_LOG.md`（前置指针）、`docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md`（状态核对，未改）
- **问题描述**: Orca 重启后需确认 2026-12-18 P0/P1/P2 计划（47/52 步已勾选）与后续 D18 批次的真实收尾状态，并回答「依赖更新 / 失败测试 / lint 与类型检查 / 有风险的开放改动」四问。
- **实现思路**: 全部以本机实跑取数，不用记忆；对 owner 专属项（降级注册签字、活库重启）只做状态核对不代签；对并发写入造成的文档破损（DEV-0586 重复条目、前置指针指向不存在的 `archive-DEV-0573`）只做最小修复。
- **核心变更**:
  - `DEV_LOG.md` 前置「历史条目见」指针从不存在 0573 改为真实的 `archive-DEV-0572_DEV-0572.md`（同时段并发会话重复写入的 DEV-0586 双份已由并发方收敛为 1 份，复核确认 14 条无重复）
  - **操作事故留痕**：本会话早期误判 `frontend/package-lock.json` 的 69 行变动为「npm audit 副作用」并 `git checkout` 回退，随后核实其为并发会话 DEV-0586 的真实产物；已用同一条 `npm audit fix`（非 `--force`）恢复，diff 形状一致（+28/−41），`npm audit` 复现 10 条（6 moderate / 4 critical）、`--omit=dev` 0 条
- **测试验证**（全部本轮实跑）:
  - 后端全量：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,345 passed / 5 skipped**，561.88s，exit 0
  - 前端：`npx tsc --noEmit` 0 错；`npx vitest run` → **131 files / 945 passed**；`npx vite build --logLevel error` rc=0（均在恢复后的 lock 上复跑）
  - 门禁：`ruff check backend/ scripts/` All checks passed；`generate_meta --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check` OK；`harness_analyze --check` errors 0 / warnings 5（全在 baseline 豁免）
  - 依赖：`pip-audit -r backend/requirements.lock` 0 漏洞；`-r backend/requirements-optional.txt` 0 漏洞；`npm audit --omit=dev --audit-level=high` 0 漏洞；`pip check` 仍 3 条旧元数据冲突（venv 内 crawl4ai 0.9.0 / pyopenssl 26.3.0，optional 文件已加 0.9.6 / 26.5.1 下限，属计划内「不动 venv」）
  - 启动冒烟（隔离临时库 + `HOTSPOT_API_TOKEN` 探针值，端口 8126）：`/api/health` 200；`/api/observability/llm/health` 200；`/api/ops/runs` 200；`/api/knowledge/items` 200；`/api/cache/stats` 200；`/api/security/entities/NOPE-9999` **404**；`/api/knowledge/search` 200
  - LLM 通道：`scripts/probe_llm_channels.py --all` → **3/3 可用**（pi 默认 1.88s、`qwen-token-plan/qwen3.8-flash` 1.23s / 1.49s），pi 默认模型已从 12-18 的 60s 超时恢复
  - 活库只读：`schema_version` 末条 `161_collection_runs_refix`（12-15 已应用）、`collection_runs` 表存在且列结构对齐 041、`mcp_tool_registry` = 21；`llm_usage_log` 最后成功仍为 12-18（自 12-18 09:45 起无服务运行）、`attention_events` = 0
  - 降级状态：`register_llm_degraded.py --status` → `available=true`、`usable_providers=[agnes,qiniu,sensenova,pi]`、`registered=null`（**是否注册仍待 owner 签字，未代签**）
  - 体量：`DEV_LOG.md` 14 条 / 64KB；`DEV_LOG_INDEX.md` 36KB / 451 行（历史重复行 20 条为既有，未动）；`.mimosa/hook-state` 5.1M
- **潜在风险**: ① 活库仍是 12-18 的旧进程数据，8000 端口无监听，P0-6（正常模式重启 + 观察一 tick + 确认 `llm_usage_log` 近 1 日 ok>0）仍需 owner 执行；② `pip check` 3 条旧冲突只在重装 venv 后才会归零；③ 并发会话在同一工作区写 `DEV_LOG` / lockfile，多次出现重复条目与指针错位，**多会话并行时应先确认归属再回退**（本次已踩）。

## [DEV-0586] 2026-12-21 · 前端 dev 链依赖非破坏性修复（npm audit 17→10，仅 lock）

- **时间**: 2026-12-21 07:57–08:05
- **类型**: 依赖安全修复（devDependencies；零源码改动，`package.json` 逐字未变）
- **关联模块**: `frontend:deps`, `ci:npm-audit`
- **关联文件**: `frontend/package-lock.json`（唯一改动）、`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md`（§2 处置依据，本批执行其第 1 类）
- **问题描述**: DEV-0576 把生产依赖清零并转为 CI 阻断门后，devDependencies 仍有 17 条告警（5 critical / 5 high / 7 moderate），CI 只发 `::warning::` 无处置归属。其中 8 条可在补丁/次版本内修掉，剩余 10 条必须跨大版本（vite 5→8 / vitest 2→5）。
- **实现思路**: 只跑 `npm audit fix`（**非** `--force`），仅重解析 `package-lock.json`，不触碰 `package.json` 里的版本声明，避免任何破坏性升级；`--force` 会让 vite/vitest 直接跨大版本，属独立立项，不做。
- **核心变更**:
  - `frontend/package-lock.json`: 69 行变动（+28 / −41），修掉 `cross-spawn`/`glob`/`nanoid`/`postcss`/`postcss-selector-parser`/`semver`/`source-map-js`/`ws` 等 8 个包，移除无引用 `cssesc`
  - **零源码改动**：`git diff --quiet frontend/package.json` → 未改
- **测试验证**（全部本轮实跑）:
  - `npm audit --registry=https://registry.npmjs.org` → **10 vulnerabilities (6 moderate / 4 critical)**（修复前 17 = 7 moderate / 5 high / 5 critical；**high 已归零**）
  - `npm audit --omit=dev` → **found 0 vulnerabilities**（生产依赖口径维持清零）
  - `npx tsc --noEmit` → 0 错；`npx vitest run` → **131 files / 945 tests 全绿**；`npx vite build --logLevel error` → rc=0
- **潜在风险**:
  - ① 剩 10 条只能跨大版本修（vite 8 / vitest 5 / coverage 5），`fixAvailable` 全为 `isSemVerMajor`，已由 `docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` §3 立项，**不在本批**；
  - ② 部分包的 `resolved` 从 npmmirror 改指官方源（mirror 缺该版本），属预期副作用；
  - ③ 本批未联网跑 `npm ci` 干净安装验证，回滚方式为 revert 该 lock 改动 + `npm ci`。

## [DEV-0585] 2026-12-21 · P0-1 批次收尾：A6/A7 复核项闭合（全量实测 + CI 双证据，零生产代码改动）

- **时间**: 2026-12-21 07:45–08:05
- **类型**: 复核闭环登记（零代码改动；补 DEV-0575 批次遗留的两项「无法判定」）
- **关联模块**: `process:release-gate`, `tests:full-suite`
- **关联文件**: `reviews/B-P0P1P2-2026-12-18.md`（A6/A7 原判不成立/无法判定）、`reviews/B-P0P1P2-2026-12-19-r2.md`（A6 转成立）、`backend/tests/test_route_smoke.py`、`backend/services/security_entity_service.py`、`backend/tests/test_api_fullssweep_regressions.py`
- **问题描述**: DEV-0575（3 个线上 5xx + 路由冒烟门禁）收口时，独立复核 A6 判「不成立」（计划要求拆 service 未拆）、A7 判「无法判定」（全量后端测试未由复核方独立跑）。两项若悬空，v0.11.0 发布门无法凭证据关闭。恢复会话后需以本机实测 + CI 记录把两项落地。
- **实现思路**: 不重复已完成的修复，只做**证据补齐与状态核对**：① 核对 A6 的后续回改是否真的落地（`security_entity_service.py` 拆出 + `security.py` 行数收缩 + 豁免同步收紧 + 专用回归文件）；② 在本机以当前 HEAD 跑一次全量后端 pytest 取得独立数字；③ 取 CI 在 HEAD 上的 job 结论作为第二证据源；④ 顺带核实依赖三口径（lock / 全环境 / npm 生产）当前状态。
- **核心变更**（无代码变更，仅实测与登记）:
  - A6：`backend/services/security_entity_service.py`（23 行，`get_entity_or_404()` 把 404 抛在取数 `try` 之外）、`backend/api/security.py` 降为 **192 行**（原 198）、`test_api_layer_guard.py:45` 豁免 **198 → 192**（只降不升）、`backend/tests/test_api_fullssweep_regressions.py`（3 条 D1/D2/D3 回归）均已落地 → **A6 成立**
  - A7：本机全量 `pytest backend/tests/ -q` → **5,345 passed / 5 skipped / 0 failed（546.13s）**；CI run `50696010522`（HEAD `a2bda736`）backend job `success` → **A7 成立**
- **测试验证**（全部本轮实测）:
  - 全量后端：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,345 passed / 5 skipped / 0 failed**，546.13s
  - 定向：`test_route_smoke.py` 7 passed、`test_api_fullssweep_regressions.py` 3 passed、`test_feature_gates.py` + `test_api_layer_guard.py` 合并 60 passed
  - 端点直测（TestClient）：`/api/cache/stats` → **200**；`/api/security/entities/NOPE-9999` → **404**；`/api/knowledge/search?q=安全` → **200**
  - 门禁：`ruff check backend/ scripts/` All checks passed；`generate_meta --check` OK（services 158）；`generate_agent_docs --check` OK
  - 前端：`tsc --noEmit` 0 错；`vitest run` **131 files / 945 tests passed**
  - 依赖：`pip-audit -r requirements.lock` 0、`pip-audit`（全环境）0、`npm audit --omit=dev` 0
  - CI：run `50696010522` 全 job success（backend / frontend / backend-core-only / e2e-smoke / agent-engine）
- **潜在风险**:
  - ① devDependencies 修复前 17 条，本批（DEV-0586）降到 **10 条（4 critical / 6 moderate，high 归零）**；剩余全部经 `vitest@2.1.9` / `vite@5.4.21` / `@vitest/coverage-v8` 传入，**仅影响本地构建与测试工具链，不进生产包**；修复需 `vite 5→8` + `vitest 2→5` 大版本迁移（`npm audit fix` 无法在不破版的前提下清除），属独立立项范围，未在本轮动；
  - ② `/api/security/entities/{缺失}/related` 返回 **200 + 空图**而非 404（语义可议，非 5xx；本轮未改，避免扩大范围）；
  - ③ `knowledge_sync.parse_frontmatter` 仍是「先剥引号再数字强转」，所以 `title: "123"` 仍被解析成 int —— DEV-0575 的兜底在调用侧（`_title_str`），解析器本体未改（16 个模块共用，改动面大）；
  - ④ 本机 `llm-wiki-2.0/items/957e6ab21e3e.md` 已改 `title: "123"`，但该目录 gitignored，不入库。

## [DEV-0584] 2026-12-20 · pi 通道崩塌根因留痕（FR-2 证据闭合，零代码改动）

- **时间**: 2026-12-20
- **类型**: 审计留痕 + PRD 证据补注（零生产代码改动）
- **关联文件**: `docs/audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md`（新）、`docs/v0.11.0/V0.11.0_PRD.md`（FR-2 补注）、`DEV_LOG.md`
- **问题描述**: v0.11.0 FR-2 需求句要求「诊断 pi 崩塌根因（凭据/配额/上游）」，仓内此前无结论落档。
- **结论**: ① 直接触发 = pi 默认模型（`~/.pi/agent/settings.json` → `magpie` / `agnes/agnes-3.0-flash`）指向的旧 Agnes 端点 `https://apihub.agnes-ai.com/v1` 自 12-07 起不可用（会话原文 `lookup apihub.agnes-ai.com: no such host`；12-20 复测 DNS 可解析但 HTTPS 6s 无响应 `http=000`）；② 放大因素 = `config/llm.yaml` `providers.pi.models.*` 12-18 前全空串 → `gateway` 调 `run_pi_print(prompt, "")` 不传 `--model` → 所有 pi 调用固定撞同一死上游，pi 内部重试至 `timeout_seconds: 90` 被杀；③ 非凭据缺失（`auth.json` 空对象为 pi 设计，认证由 magpie 本地网关自管）、非配额、非代码回归。
- **数字（活库只读复算）**: `pi` 全量 9226 / ok 7222；`timeout after 90s` 1808 次；`pi exit rc=143` 7 次；12-07 `ok=311/timeout90=183`；12-08 起 `ok=17/1630`（1.0%，仅 12-10 偶发 17 条）；最后一条 `pi timeout after 90s` = 12-18。
- **修复状态（均前批已落地）**: `729b8869`（12-18 P0-4，`--model` 接线 + `pi.models.score = qwen-token-plan/qwen3.8-flash`）→ 12-18 后超时归零；`7120abbc`（12-19 D18）三云主链后 pi 降为兜底；12-19 09:03 magpie.app 重启（PID 18066）。12-20 复测：pi 默认模型 5.5s 返回 OK、`--model qwen-token-plan/qwen3.8-flash` 3.0s 返回 OK、magpie 直连 `agnes/agnes-3.0-flash` HTTP 200 / 1.1s。
- **验证**: `docs/audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md` §4 四组复算命令（按天错误分布 / 会话原文 / 配置 / 通道复测）；本批未改代码故未重跑全量测试。

## [DEV-0583] 2026-12-19 · LLM 三通道 D18 运行期加固 A/B/C（图像 URL/extras、u1.6-lite、429 限流退避与并发观测）

- **时间**: 2026-12-19 10:55–13:05
- **类型**: 修复 + 功能增强 + 复核回改（owner 指令「ABC全部考虑进去，进行优化」；R1 两视角均判不成立 → 逐项回改 → R2 复验 19/22 成立、3 项非阻断尾账 → 尾账回改 → R3 复验总体**成立**）
- **关联文件**: `backend/services/ai_hub/{rate_limit(新),runtime_support(新),gateway,image_service,route_gate,scenarios,service}.py`、`backend/config/llm_schema.py`、`config/llm.yaml`、`backend/services/llm/model_router.py`、`backend/services/observability_llm_health.py`、`backend/utils/concurrency.py`、`backend/tests/{conftest,test_llm_rate_limit(新),test_image_service,test_concurrency,test_llm_yaml_image,test_model_router_image,test_scenario_routing,test_pi_primary_config,test_scenario_model_api}.py`、`frontend/src/components/settings/{ProviderHealthPanel,ProviderHealthPanel.test}.tsx`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`docs/v0.11.0/{V0.11.0_PRD,PROGRESS}.md`、`docs/audit/{LLM_CHANNEL_SNAPSHOT_2026-12-19,PRD_ALIGNMENT_AUDIT_2026-12-19}.md`、`reviews/llm-optimize-2026-12-19/{R1-测试与文档一致性,R1-路由与出站安全,R2-复验,R3-复验,SUMMARY}.md`、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`HANDOFF.md`
- **问题描述**: DEV-0582 收尾后仍有运行期缺口：① 图像链 `base_url` 已含 `/v1` 时再拼 `/v1/images/...` 形成 `/v1/v1`；`understand()` 未合并 `extra_request_body`；图像 429/并发槽位置不当。② 图像默认模型仍为 `sensenova-u1.5-lite`，而 12-19 实测 `u1.6-lite` 文生图可用（200）。③ 三云在共享池/免费模型下会返回 429，但此前只当普通失败处理：无 Retry-After 解析、无冷却、无按 provider 退避，健康面看不到限流与并发占用。
- **实现思路**: ① **A 图像链**：`_join_url(base_url, endpoint)` 用 `urlsplit/urlunsplit` 规范化，去重重叠 `/v1`，保留 query/fragment，拒绝空/相对 base，绝对 path 原样；`understand()` 先合并 `extra_request_body` 再回填核心字段并显式 `stream: False`（extras 不得覆盖 model/messages 等核心字段）；generate 不合并 chat 向 extras；429 冷却检查放在 `breaker.allow()` 之前（不占半开探针、不写失败调用行）。② **B 默认模型**：`config/llm.yaml`（models.image + task_overrides.image_generation）、`scenarios.SCENARIO_DEFAULT_MODEL[IMAGE]`、`model_router._fallback(IMAGE)` 与关联测试统一 `sensenova-u1.5-lite` → `sensenova-u1.6-lite`。③ **C 限流/退避/并发观测**：`ProviderRetry` schema（`max_retries<=10`、`max_backoff<=max_cooldown`、非负）；新 `ai_hub/rate_limit.py`（`RetryPolicy`/`policy_for` 截断上界、`parse_retry_after` 支持秒数与 HTTP-date 且负值/过去为 None、`retry_delay` 指数退避封顶、`RateLimitTracker` 带冷却代际 `gen` 与 `begin_request/record_success(token=...)`、`response_retry_delay` 仅 2xx 成功清冷却、`wait_for_retry_async/sync` 支持 token/cancel_event/deadline、`request_with_429_retry/request_sync_with_429_retry`、基线复位钩子）；`gateway.py` 的 `_call_openai`/`_call_provider_chat` 在 HTTP 调用函数体内联重试循环（保持 AST 凭据出站门禁可见），每次 attempt 取 `llm:<provider>` 信号量、递减剩余超时、退避不占槽；provider key 经 `runtime_support._provider_key` 配置反查；流式成功清冷却；`AIService` 直调（sensenova evaluate/detect）接入同步重试且冷却拒绝不写失败行；`image_service` 接入重试/冷却/代际 token；`route_gate` 冷却 reason `429`，仅 429 为首要且 breaker 放行时记 skipped，异常路径仍先查冷却；`concurrency.py` `_TrackedSemaphore` 加锁计数 + `counts()`，`concurrency_snapshot()` 聚合存活 loop（无存活 loop 回退 `_latest`，关闭 loop 不计）；健康快照与 `ProviderHealthPanel` 展示 429/冷却/跳过/Retry-After 与 in-flight/waiting。④ **R1 回改**：非 429 失败不清冷却、代际 token 防旧请求清冷却、重试响应 cancel_event/总超时、max_cooldown 约束、extras 保护、信号量位置统一、provider key 反查、route_gate skipped 精度、`_join_url` 边界、重试/退避上界、测试补齐。
- **核心变更**: 见关联文件。新增 `rate_limit.py`、`runtime_support.py`、`test_llm_rate_limit.py`；R2 后补 `_async_sleep`/`_sleep` 注入点、非零退避与退避期间释放信号量断言、取消/deadline/异常释放用例、AIService 真实 `llm_usage_log` 统计断言、健康面板零值/null 用例；`gateway.py` 1370 行（≤ 守卫基数 1375）；三云 `retry` 配置；图像默认 `sensenova-u1.6-lite`；429 冷却/退避、并发观测与健康面板展示；PRD/快照/审计/复核/DEV_LOG 文档同步。
- **测试验证**（全部本机实跑）:
  - 全量后端：`.venv/bin/python3 -m pytest backend/tests/ -q` → **5,345 passed / 5 skipped / 535.20s（EXIT 0）**（R2 尾账回改后）
  - 定向 10 文件（rate_limit/image/concurrency/yaml_image/model_router_image/scenario_routing/pi_primary_config/scenario_model_api/credential_egress_guard/large_file_guard）→ **111 passed in 2.99s**；三文件（限流/图像/并发）67 passed in 2.06s；R3 独立复测另 5 文件 66 passed、10+3 健康文件 171 passed
  - 前端全量：`npx vitest run` → **131 files / 945 passed**（ProviderHealthPanel 23 passed）；`npx tsc --noEmit` → 0 错；`npx vite build --logLevel error` → rc=0
  - 门禁：ruff All checks passed；`generate_meta --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check` OK；`test_service_cycle_guard.py` 8 passed；`git diff --check` 无问题
  - 真实探针（只记状态/结构）：`sensenova-u1.6-lite` 文生图 HTTP 200 / 15.93s / `data` 1 图 / b64_json 630,376 字符；同模型多模态 chat 两次 HTTP 503 `NO_AVAILABLE_POOL`（无法判定）；同 payload 用 `sensenova-6.8-flash` 返回 HTTP 429
- **复核链终态**: R3 复验总体**成立**（`reviews/llm-optimize-2026-12-19/R3-复验.md`；T3/T9/S12 三项尾账均闭环，无阻断性缺陷）；R2 §5 已登记边界（deadline 夹逼、取消跳过记录、绝对 path、策略绝对值上限等）保留非阻断观察。
- **潜在风险**: `u1.6-lite` 多模态 chat 仍 503 `NO_AVAILABLE_POOL`（仅文生图证实用）；活库 8000 服务需 owner 重启才加载新配置；429 冷却为单进程内存态（单 worker 架构下有效，重启即清）；真实生产 tick 的 429/退避表现仍需观察窗验证；三云 429 属于上游共享池/免费额度问题，退避只能缓解不能根治。

## [DEV-0582] 2026-12-19 · LLM 三通道主链（D18）+ 可审计评估基线 + 三轮回改

- **时间**: 2026-12-19 08:30–10:50
- **类型**: 功能接入 + 复核回改（owner 指令「LLM 不降级」；三视角复核链 R1 两视角 → 回改 → R2 两视角 → 回改 → R3 复验总体**成立**，报告入册 `reviews/llm-channels-2026-12-19/`）
- **关联文件**: `config/llm.yaml`、`backend/services/ai_hub/{egress,pool,route_gate,scenarios,service,gateway,tasks,provider_health,image_service}.py`、`backend/services/llm/model_router.py`、`backend/services/llm_usage_stats.py`、`backend/services/intel_gate_service.py`、`backend/services/judgment_drafter.py`、`backend/api/llm_status.py`、`backend/quality/scenario_router.py`、`backend/proxy_config.py`、`backend/utils/circuit_breaker.py`、`scripts/llm_provider_baseline.py`（新）、`backend/tests/{test_ai_hub_provider_routing,test_llm_egress_guard,test_llm_evaluate_scenario,test_llm_pool,test_llm_settings_override,test_llm_yaml_image,test_pi_primary_config,test_scenario_routing,test_scenario_model_api,test_ai_quality_gate,test_llm_provider_baseline(新),test_image_service,test_proxy_builtin_fallback,test_provider_health_routing,test_llm_degraded_mode}.py`、`frontend/src/components/settings/{ProviderHealthPanel,ProxySettings}.tsx` 及 `ProviderHealthPanel.test.tsx`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`docs/v0.11.0/{V0.11.0_PRD,PROGRESS}.md`、`docs/audit/{LLM_CHANNEL_SNAPSHOT_2026-12-19,PRD_ALIGNMENT_AUDIT_2026-12-19}.md`、`reviews/llm-channels-2026-12-19/{R1-*,R2-*,R3-复验,SUMMARY}.md`、`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`HANDOFF.md`、`docs/v0.11.0/PROGRESS.md`
- **问题描述**: owner 提供三路云端 LLM（Agnes `agnes-3.0-flash` @ `api.agnes-ai.cn`、SenseNova 多模型 @ `token.sensenova.cn`、七牛 `qiniu/conatus-free` @ `api.qnaigc.com`）并要求「LLM 不降级」。旧状态：`default_provider=pi`（D3=b 主通道）、旧 Agnes 域名 `apihub.agnes-ai.com` 失效、SenseNova 旧 `deepseek-v4.1-flash` 已不在 `/v1/models` 且 thinking 默认吃光 max_tokens、qiniu 未注册；活跃 `llm_usage_log` 全量旧失败（agnes 7285/5292、sensenova 5031/4082）会让新凭据被 7 日失败率门禁继续排除；`/api/llm/evaluate?scenario=` 硬编码 sensenova 且 model 未真正透传出站；配置缺失时存在跨厂商回落风险；基线复位/统计失败/代理覆盖/健康面板等故障语义有缺口。
- **实现思路**: ① **三云主链**：`default_provider=agnes`；`fallback_order=[agnes, sensenova, qiniu, pi, ollama, qwen, openai]`；sensenova 分档模型（score/tag/ner/chunk_summary=flash-lite、summary=6.8-flash、image 保持 u1.5-lite）+ `thinking.type=disabled` + `max_concurrent=1`；agnes 全文本档 `agnes-3.0-flash` + `chat_template_kwargs.enable_thinking=false`；qiniu 五档 `qiniu/conatus-free`；`task_overrides` 锚 t1_score/gate/enrich→agnes、t3_summary/chunk→sensenova、image→sensenova；egress 白名单换 `api.agnes-ai.cn`/`api.qnaigc.com` 去旧域；pool 加 agnes/qiniu 预设；deep 权重 `[sensenova, agnes, qiniu, pi, anthropic, openai, qwen, ollama]`。② **路由/出站安全**：`resolve_scenario_model` 返回 `provider` 且显式 provider 与 scenario 同传时 model 取该 provider 场景档位（防 qiniu 端点 + agnes 模型错配）；env/kv 自定义模型按 yaml 声明反查 provider；`evaluate_article`/`AIService.evaluate` 增加 `model` 透传、缓存键含 `provider|effective_model`；AIService 直调合并 `extra_request_body`、支持 qiniu，缺配置/未声明 provider 拒绝回落 sensenova/openai（`_api_key_env_name` 不借用他家 key）；gateway `openai_compatible` 缺 base_url 抛 `ValueError`（仅 `type=openai` 可用官方端点）；`image_service` 跟随 `route.provider`。③ **可审计评估基线**：settings 键 `llm_provider_baseline`（since/reason/basis/key_fingerprint/config_fingerprint/base_url/models）+ audit `llm_provider.baseline.set`；聚合只统计 `occurred_at >= since`、历史行保留、窗口内排除计数可见、有基线无样本保留 `total=0`；CLI `scripts/llm_provider_baseline.py`（写入/查看）；同进程写基线只复位目标 provider 的 5m/breaker（由 `provider_health` 注册钩子，保持无环）；统计读取失败缓存在案 → 路由 `degraded_unknown=True` 但仍 fail-open。④ **故障语义与口径**：D18 在 v0.11.0 PRD draft.3 + 权威 PRD 登记（pi 降兜底、保留 7 日豁免并改文案）；`ai_egress_all_via_proxy` 纳入 fallback_order；健康面板横幅仅「外部全断且 pi 放行」才写由 pi 承接；清理 `_config` setter 跨测试污染与旧口径注释/测试名。⑤ **活库**（只读核对/合规写入）：2026-12-19T01:31:16Z 对 agnes/sensenova/qiniu 写入基线（audit 3 条 `+00:00`），未注册 `llm_degraded_mode`（不代签）。
- **核心变更**: 见关联文件。三通道配置与白名单/预设；路由 provider/model 配对与透传；基线机制（`llm_usage_stats.py` + 脚本 + 面板基线行 + 测试）；`provider_health.reset_provider_state` 钩子；`stats_unavailable()` 与 `degraded_unknown`；代理覆盖判定、健康横幅三态、图片 provider 跟随；PRD/审计/快照文档与复核报告入册；R1/R2/R3 复核发现全部回改或登记「已知边界」（快照 §6 第 10 条）。
- **测试验证**（全部本机实跑）:
  - 全量后端：`.venv/bin/python3 -m pytest backend/tests/ --tb=short -q` → **5296 passed / 5 skipped / 547.33s**（EXIT 0）
  - 前端：`npx tsc --noEmit` → 0 错；`npx vitest run` → **131 files / 942 passed**；`npx vite build --logLevel error` → rc=0
  - 定向：15 个后端文件 **205 passed**（R2 回改后；含 R3 复验复核）；R3 残留修复 4 文件 **51 passed**；前端两文件 24 passed（ProviderHealthPanel 20 + ProxySettings 4）
  - 门禁：`.venv/bin/ruff check backend/ scripts/` → All checks passed；`python3 scripts/generate_meta.py --check` → OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs.py --check` → OK
  - 活库只读 URI 核对：baseline keys `[agnes,sensenova,qiniu]`；audit 3 行；7 日窗口基线前排除 871/871、4/4、0/0；基线后 0/0；pi 7d 1185/1185、24h 2/2；`llm_usage_log` 总数 23672；无 `llm_degraded_mode` 键；8000 无监听
  - 真实上游隔离临时 DB E2E（配置实测同轮）：score→agnes 750ms 8.5；gate_verdict→agnes 659ms；deep_read→sensenova-6.8-flash 577ms；evaluate_article→agnes 1454ms ok=true；gate_detect→agnes 595ms 0.0；`llm_degraded_mode` active=false / available=true / usable=[agnes,sensenova]
- **潜在风险**: 活库 8000 服务需 owner 重启才加载新 `llm.yaml`（P0-6）；未执行 `register_llm_degraded.py`（owner 指令不降级、不代签）；SenseNova 共享池 429、qiniu 免费模型 429 未根治；图像通道 `sensenova-u1.5-lite` 不在 `/models`、`/v1/v1` 拼接与 `understand()` extras 未修；AIService 直调无 max_concurrent；`routing_writer` 最小 block 缺 extra/max_concurrent/timeout；env/kv 未声明模型回落 sensenova 与 pi/anthropic `provider_unsupported` 为已登记边界；`_auth_open_until` 冷却 600s 不随基线复位；跨进程基线 30s TTL/5m 窗口；`key_fingerprint` 为 sha256 截 16 hex。
