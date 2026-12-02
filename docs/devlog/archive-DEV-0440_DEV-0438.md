# DEV_LOG 归档：DEV-0440 ~ DEV-0438

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 11:16 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0440] fix(v0.8.10 易用性): workflow_sla_tick 移出 agent_engine gate — SLA 临期/逾期提醒默认可用

- **时间**: 2026-11-30
- **类型**: 易用性缺陷修复（owner 指令「开始修复易用性问题」→ 修产品缺口；依据 `docs/V0810_USABILITY_ANALYSIS_REPORT.md` §5.3 P0 + `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md`）
- **关联模块**: backend:scheduler/jobs · backend:extensions · backend:tests · docs:PRD
- **关联文件**: `backend/scheduler/jobs/workflow_sla.py` / `backend/scheduler/scheduler.py` / `backend/extensions/__init__.py` / `backend/tests/test_feature_gates.py` / `backend/tests/test_sla_tracker_service.py` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`
- **修复①（真实缺陷）**: `workflow_sla_tick` 双重 gate（`EXTENSION_JOBS["agent_engine"]` 归属 + job 体内 `is_extension_enabled` 自查）→ 默认配置下 SLA 临期提醒/逾期升级全静默。job 体仅调 `sla_tracker_service.sync/evaluate`（确定性 DB 计算、零 agent_engine 依赖），两处守卫全部移除，归 core 无条件调度；`add_job` 数不变（jobs 52）。
- **修复②③（过时警报，代码未动）**: 报告 §5.3 P0-2「SLA 手动重算 UI 按钮」已存在（`WorkflowOverviewPanel` 重算/评估按钮）；P0-3「/action 队列不可达」已于 2026-11-18 R1 补挂修复（`CaseQueuePanel` 挂 `/action` 含 blocked limit 50；`ActionCommandConsole` ACTIVE_CASES 含 blocked）——报告引用的是权威 PRD §2.1 的 2026-09-14 旧快照，属台账滞后。
- **测试（Rule 9 意图锚）**: `test_workflow_sla_tick_job_runs_with_gate_off`（gate 全关时 job 必须仍执行 sync+evaluate，挂回 gate 即红）+ `test_core_jobs_never_gated` 增列 `workflow_sla_tick`。定向回归 `test_sla_tracker_service + test_feature_gates` **62 passed**；`-k "workflow or sla or scheduler or extension or gate"` **536 passed**；`generate_meta --check` OK（52/19/92/146/71）；触达文件 ruff clean。
- **PRD 联动**: 权威 PRD 实施状态段 `workflow_sla_tick（受 agent_engine gate）` 已回写为 core 无条件（同批，防 spec 漂移）。
- **数字口径**: 零架构数字变更（jobs 52 / routers 92 / gates 10 不变；gate 语义仅减一 job 归属）。
## [DEV-0439] docs(audit): V0810 易用性分析方案批判性审查 — F1 八发现 + F5 断言复核 5/5 成立

- **时间**: 2026-11-30
- **类型**: 审计留痕（对 `docs/V0810_USABILITY_ANALYSIS_REPORT.md` 审查方案本身的 deep-audit F1 批判性审查，owner 指令「写成审计文档入库」）
- **关联模块**: docs:audit · docs:v0.8.10 · reviews
- **关联文件**: `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md`（新） / `reviews/A-2026-11-30-USABILITY-AUDIT.md`（新）
- **三条主结论**: ①场景基准错归——「六大场景」被标为权威 PRD §6.1-6.3，实为「日常流/周期流/配置流」三流（PRD L599-L609），「晨检」出自 V0.8.10_PRD L65 ②168 功能点分母无枚举台账，§1.1 完成度百分比不可验证 ③§2.4 学习成本整表「待查」仍署名（IntelQueuePanel 三态源码可查：loading/error/空态齐备）+ 报告自评 PASS 无 F5 复核留痕，违反其自设口径。
- **公允项（抽查成立）**: scheduler.py L612-619 gate 引用行号精确 / 93.6% other 有 STATUS_REPORT B-3 实数（8918/9529）/ pi_executor_enabled 在 backend/api 零引用属实 / 五前端区块挂载属实。
- **F5 独立复核**: 无上下文只读 reviewer 复验 A1-A5 全部成立（`reviews/A-2026-11-30-USABILITY-AUDIT.md`，含 A4 概括不精确附注）；结论已回写审计报告。
- **行动清单**: P0 修场景引用 / 出 168 台账或删百分比 / 补 §2.4 三态核查或更名；P1 定影响分级判据重评 11 项偏差；P2 §2.5 标注证据强度。被审报告修订待 owner 指示，本批未动。
- **数字口径**: 零架构数字变更（纯文档审计）。
## [DEV-0438] feat(v0.8.9 观测窗): 观测加固四项 — M-10 A/B 实测 + 满窗报告器 + G1 归因 + Watchdog 观测心跳

- **时间**: 2026-11-30
- **类型**: 观测加固（v0.8.9 观测窗遗留问题修复；owner 批准「F1+F2 立即实施 / F3 归因核查 / F4 心跳加固」）
- **关联模块**: scripts:v0.8.9 观测 · backend:services/workflow_brief_service · backend:tests
- **关联文件**: `scripts/drill_v089_m10.py`（新） / `scripts/report_v089_window.py`（新） / `backend/services/workflow_brief_service.py` / `backend/tests/test_workflow_brief_service.py`
- **背景（发布门门 10 关联复算发现）**: M-10（埋点开销 ≤2%，口径=开关对照）**从未实现测量机制**，不随数据积累自动出数；M-9 五段样本薄（case=5/claim=8/run=16/artifact=3/knowledge=2）；G1 活体 runs=4/artifacts=3 距目标 ≥10/≥5 缺口大；11-30「疑似无数据」经复核为 UTC/UTC+8 时差误读（实际 gap 0.8 天，无中断）。
- **F1 M-10 开关对照脚本 `scripts/drill_v089_m10.py`（隔离临时库 + 只读探测生产库 item p50，5 轮 on/off 交错 A/B）**: 实测 **口径A 墙钟比 1.53%**（逐轮 1.42~1.65%）· **口径B 净增 0.031ms/span ÷ item p50 3ms = 1.03%** → **双口径 ≤2%，M-10 预跑 PASS**（满窗判定可直接引用；复现 `.venv/bin/python3 scripts/drill_v089_m10.py`）。
- **F2 满窗判定报告器 `scripts/report_v089_window.py`（只读，零写入）**: 一条命令出判定四件套 —— M-9 七段 n/p50/p95/max（nearest-rank，**n<100 自动标低置信、不判 PASS/FAIL**；覆盖口径=七段全可测）+ status 分布 + G1 活体计数 + 观测连续性（最近 span gap，>2 天标红）。今日基线：M-9 7/7 可测（item/signal 置信 ok）、G1 runs=4 ❌ / artifacts=3 ❌ / yield 1.00 ✅、gap 0.8 天 ok。
- **F3 G1 缺口归因（只读核查）**: run 唯一入口 = `action_service.start`（需 approved action → `run_orchestrator.create_run_for_action_start`），**无 scheduled/自动路径**；4 个 run 全部产自 11-14/15 演练期，其后 15 天链上无人驱动（上游 v1_actions 仅 5 条：3 succeeded/1 planned/1 failed）。结论：**G1 属人工演练驱动依赖，非缺陷**；12-14 满窗前需主动安排 3~4 次执行链演练补量（每次 ≥2 run），未达标则如实标「观测中」不假达标。
- **F4 Watchdog 观测心跳（`workflow_brief_service.py`）**: `_stats_for` 新增 `trunk_span_24h`（audit_log 纯 SELECT COUNT，零新表零新机制；cutoff 定宽 strftime 保证与 `_now_iso` 字典序可比）；`_sections` 新增「## 观测心跳」节，**0 增量显式标「⚠️ 主干链路无活动 (观测中断或空转)」**——单机停机/空转次日即知。
- **测试（Rule 9 意图编码）**: `test_brief_counts_only_recent_24h_trunk_spans`（48h 前旧 span 不得计入，防「历史存量伪装活跃」使告警永不触发）+ `test_brief_flags_observation_interruption_when_no_spans`（无增量必须显式 ⚠️，不得静默出 0）——**workflow_brief 6 passed** · `-k "workflow or brief or trunk"` 回归 **47 passed** · 触达文件 ruff clean。
- **数字口径**: 零架构数字变更（services 146 不变——`workflow_brief_service` 为既有服务内修改；scripts/ 不入 AST 计数）。
- **未纳入本批（如实）**: M-10 读数回填 `V089_RELEASE_GATE_2026-11-17.md` 与 G1 补量演练排期待 owner 后续指示；v0.8.9 tag（C7-2）仍挂起待满窗判定。
