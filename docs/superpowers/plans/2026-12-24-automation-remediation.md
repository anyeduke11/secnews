# 自动化任务优化方案与计划（2026-12-24）

> **来源**：`docs/audit/AUTOMATION_REVIEW_2026-12-24.md`（综合评审）整合「未落实的改进」。
> **原则**：每个修复先有「会因业务回退而失败」的守卫，再谈收口；门禁口径变更一律先给决策卡，不擅自改 CI。
> **约束**：ai_hub 红线不动；不增第 5 个一级入口；活库只读；实现与验证分离（批次收尾派无上下文只读 reviewer，结论只用 成立/不成立/无法判定）。
> **关联**：既有审计计划 `docs/superpowers/plans/2026-12-22-v0.11.0-audit-remediation.md`（本计划只承接**自动化/门禁卫生**面，业务 FR 仍归其 P0/P1/P2）。

---

## Goal

把「自动化门禁绿 ≠ 系统能用」的现状，收敛成**三类可信信号**：
1. **代码面信号**（已有，保持）——架构数字/ruff/tsc/单测。
2. **运行事实信号**（缺）——job 有产出、通道有质量、告警非噪声，且失败可见。
3. **契约形状信号**（缺）——参数化写端点可被真实请求、跨端响应形状一致。

## 成功判据（缺一不可）
- 每个 Task 带正例 + 负例/守卫测试；门禁变更走决策卡 + owner 拍板留痕。
- `generate_meta --check` / `generate_agent_docs --check` / `check_prose_numbers --check` / ruff / 定向 pytest 通过；全量注明口径。
- 每个批次收尾派无上下文只读 reviewer → `reviews/B-automation-<批次>.md`，结论无「不成立」。

---

## 架构分层（互不混合）

| 层 | 范围 | Task |
|---|---|---|
| **A. 门禁卫生** | 孤儿脚本、死门、陈旧工具、报告模式可见性 | A1、A3、A6 |
| **B. 自动化补充** | 运行事实/契约/job 产出守卫、钩子即时反馈、审计结论守卫化 | A2、A4、A5、A7 |

依赖：A3（先止血死门/陈旧工具）→ A1（孤儿治理）→ A4/A5（新增门）→ A2/A7（流程化）。

---

## 决策卡（需 owner 拍板，开工前）

### 决策卡 1：16 个孤儿 `check_*/audit_*` 脚本如何处置
- **选项 A**：逐个判定 → 接入门禁 / 标 `deprecated` 并移入 `scripts/legacy/` / 删除。收益=清单收敛、门禁可信；代价=约 0.5–1 天盘点；风险=误删仍在用的运维脚本（故逐个需 1 行用途确认）。
- **选项 B**：只把「明显对应 CI 应守项」的接入，其余保留不动。收益=低风险、快；代价=孤儿长期存在、下次审计重复盘点。
- **选项 C**：全部标 `deprecated`、不接入也不删。收益=零风险；代价=信息熵增加、无收敛。
- **建议**：A（先 A 盘点出清单，再 A2 接入 3–5 个高价值项）。

### 决策卡 2：2 个死门（`check_graph_schema` / `check_retention_decay`）如何处置
- **背景**：二者断言的是 `llm-wiki-2.0/*.json`（**gitignored**），CI 干净 checkout 无该文件→脚本 missing→pass（死门），本地有残留数据→必红（噪声）。
- **选项 A**：保留门语义但改口径——把断言对象改为「若文件存在则校验」已在做，真正要改的是「retention 健康度口径」与 decay job 自相矛盾（job 按 Ebbinghaus 把 90 天未访问条目压到 <0.7，门却要求 80% >0.7）。收益=门与 job 一致；代价=需重定义「健康」语义（活跃集 vs 全量）；风险=改了可能暴露大量「本就该衰减」的条目。
- **选项 B**：从 CI 移除这两个 step（本就不在干净 checkout 生效），降级为 owner 本地运维命令并写进 RUNBOOK。收益=CI 不再有死门、本地不再有必红噪声；代价=失去「运行数据健康」的机械检查（本就未生效）。
- **选项 C**：保留现状 + 在 CI 加 `echo "skipped: gitignored"` 让跳过显式可见。收益=最小改动；代价=死门仍在。
- **建议**：B（它们本就没在 CI 生效，移除是去掉「假的绿」；本地运维价值保留在 RUNBOOK）。retention 与 decay job 的口径矛盾（选项 A 的核心）另开议题。

### 决策卡 3：2 个陈旧工具（`check_v1_endpoint_parity` / `check_devlog_coverage`）
- **背景**：前者检查 `skill-registry`/`codegarden`/`dsh`（均已整体退役），58/73 永远 FAIL；后者按「HEAD 最近 14 条」判 237 条历史提交「未落台账」，是误判（历史条目已归档）。
- **选项 A**：下线两者（它们不在任何门禁里，纯噪声）。收益=去噪；代价=失去「v1 端点对齐」的历史守卫（但对象已退役，价值≈0）。
- **选项 B**：修 `check_v1_endpoint_parity` 的 EXPECTED 表移除退役域、修 `check_devlog_coverage` 改读 `DEV_LOG_INDEX.md` 全量索引。收益=恢复可用守卫；代价=约 0.5 天；风险=`check_v1_endpoint_parity` 对应的 v1 端点若已演进需重建基线。
- **建议**：A 下线 `check_v1_endpoint_parity`（对象退役）；B 修 `check_devlog_coverage`（台账对账仍有价值，改读索引即可）。

---

## Task 表

### A1 — 孤儿脚本盘点与治理（依赖决策卡 1）
- **做什么**：对 16 个孤儿逐个产出「用途 / 对应应守项 / 处置（接入·标废弃·删除）」1 行结论，落 `docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md`。
- **验收**：清单覆盖 16/16；每个有处置结论；高价值项（如 `check_frontend_dead_modules`、`check_router_fragmentation`）给出接入方式。
- **不要**：不批量删除；删除前须在清单标注「无引用 + 已复核」。

### A3 — 死门与陈旧工具止血（依赖决策卡 2/3）✅ 已完成（DEV-0592）
- **做什么**：按决策卡处置 2 死门 + 2 陈旧工具；CI/pre-commit 口径变更留痕于 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-24.md`。
- **验收**：`check_ci_workflows.py` 通过；CI step 列表无「gitignored 断言」死门；本地跑 4 个脚本无「与现状矛盾」的 FAIL。
- **不要**：不静默删除仍在用的运维命令（移 RUNBOOK 而非删）。
- **落实结果**（决策卡建议：卡2=B、卡3=A+B）：
  - 2 死门（`check_graph_schema`/`check_retention_decay`）从 CI 移除，运维命令进 `docs/RUNBOOK.md`。
  - `check_v1_endpoint_parity` `git mv` → `scripts/retired/`（加退役横幅）。
  - `check_devlog_coverage` 改读 `DEV_LOG_INDEX.md` + 仅计「晚于最近已登记提交」→ 实测 237→0；负例可失败。
  - `check_frontend_dead_modules` 接入 CI frontend job（advisory，11 不可达）。
  - 证据：`check_ci_workflows` ok、`check_devlog_coverage` 0 漏记、ruff clean、其余门全绿。

### A5 — job 产出守卫（运行事实信号，最高价值）
- **做什么**：为关键「供给/产出型」job 建立「ok 但零产出 N 轮 → 告警或 job_runs 标 `no_output`」的守卫。以本轮 `intel_extraction` 的 `outcome` 为范式，扩展到 `knowledge_intake` / `advice_auto_tick` / `kl_trigger_*` 等（逐个确认是否已返回 dict）。
- **验收**：至少 3 个供给型 job 在 `job_runs.meta_json` 有可区分产出字段；新增负例测试证明「连续零产出」可被检测。
- **附带教训（本轮实证）**：异常路径必须返回 `errors>0` 让 `@instrument_job` 记 `status=failed`，不能「吞异常 + 返回 dict」——否则 crashed 仍记 ok（旧全绿假象重演）。已在 `intel_extraction` 落地，扩面时沿用。
- **不要**：不改 job 业务逻辑，只加可观测返回值 + 守卫。

### A8 — job_runs 覆盖/漏记面核查（reviewer 提出）✅ 已落实
- **做什么**：`intel_extraction` 名义每小时一跑，但 `job_runs` 全表仅 51 行、12-22~24 窗口仅 10 行（8 ok + 1 failed + 1 未完成窗口）。核查是否「调度实际未按频率触发」或「job_runs 写入漏记」。
- **验收**：给出 hourly job 实际触发频次 vs job_runs 行数差；若为漏记则定位并修，若为低频则确认调度配置意图。
- **不要**：不在未定位根因前改调度频率。
- **归因结果（已证部分）**：①12-19/20/21 后端整体停机（所有 job 0 行），12-18 仅部分在线（37 条真实 ok + 27 条 missed；intel_extraction 当日 0 条 ok、仅 1 条 missed）；②12-23 两 hourly job（intel_extraction/knowledge_intake）触发时刻集合相同（`02:37~06:37` 各 1 次），同锚点且当天非每小时各跑（重启后 misfire 合并/降频）。
- **未证/存疑（reviewer R2 纠正）**：`start_job_run` 在 `observability_records.py` 吞错返回 `None`，`finish_job_run(None)` 不 INSERT → 存在「执行了但未记录」的漏记通道。故「无行=未执行」「非写入缺陷」**不成立**，需进一步排查，不能据此收口。
- **A8① 写失败可见性（2026-12-25，DEV-0597）**：`start_job_run` 等 4 个写入点的吞错不再静默 ——
  `_note_write_failure` 升 `log.warning` + 进程级分桶计数，经 `/api/observability/summary`
  的 `write_failures` 暴露；对应 3 个守卫测试通过。
- **A8② 严格 hourly（2026-12-26，DEV-0602）**：仅 `intel_extraction` / `knowledge_intake`
  覆盖为 `coalesce=False`、`misfire_grace_time=3600`、`max_instances=1`；其他 56 个 job
  继续继承全局 `900s + coalesce=True`。新增 `strict_hourly.py` 持久化 `next_run_time`：
  重启后 1h 内错过槽可补跑、超窗槽由 `EVENT_MISSED` 落 `missed`，长停机最多回放 24 槽；
  执行完成/失败/错过/max_instances 后更新下一槽。AST 守卫扫描全部 `backend/scheduler/**/*.py`，
  只允许两个白名单 job 覆盖策略，并禁止 `modify_job` 绕过。独立复核 R1 指出的“重启后
  `IntervalTrigger` 仍跳未来”与“守卫未覆盖新模块/`modify_job`”均已回改；R2 指出的
  `max_instances` 跳槽漏记已补为 `job_runs(status=missed)`。语义为 **at-least-once**：
  运行中进程崩溃可能重跑同槽，业务侧须保持幂等；不承诺 exactly-once。

### A4 — 契约形状门扩面（契约形状信号）
- **做什么**：① route smoke 扩至参数化写端点（用真实最小 body + 临时库，排除出网/受管进程类）；② 跨端响应形状守卫：对「后端返回嵌套 / 前端解包」的契约点（审批流等）建「真实响应 fixture」测试（沿用 F-06 修法）。
- **验收**：写端点 5xx 检出率提升（对照 161/398 基线给出新覆盖数）；契约 fixture 测试真实嵌套响应、回退即失败。
- **不要**：不为凑绿放宽断言；不把 SSE/主动出网纳入。

### A2 — 钩子即时反馈（pre-commit/hook）
- **做什么**：post-edit 钩子对「改到写端点 / 跨端契约文件」时提示跑定向 route-smoke / 契约测试（仍 warn-only，不阻断）。
- **验收**：改 `backend/api/*_api.py` 触发提示；改 `frontend/src/api/advice.ts` 触发契约提示。
- **不要**：不在钩子里跑全量（保持秒级）。

### A6 — weekly 报告模式失败聚合
- **做什么**：`weekly-m2-verify` 的 pip-audit/DB/加密失败除 `::warning::` 外汇总为 job summary + 关键项 `::error::`（如 COLD 加密 quick_check 失败已 error，pip 新高危可选升级为 error）。
- **验收**：失败在 Actions job summary 顶部可读；不改变「新 CVE 不硬阻断」口径（除非决策卡另定）。
- **不要**：不把报告模式一刀切改阻断。

### A7 — 审计结论「守卫化」回路
- **做什么**：写 RUNBOOK 步骤：每次审计产出 finding 后，P0/P1 每条必须在 N 天内落一条「会失败的守卫测试或门禁 step」，否则登记为「接受风险」。
- **验收**：RUNBOOK 含该步骤；对一个历史 finding（如 F-01）演示「finding→守卫」闭环样例。
- **不要**：不强制所有 P2 立即守卫化（成本过高）。

---

## 排期建议（按价值/风险）

| 序 | Task | 价值 | 风险 | 依赖 |
|---|---|---|---|---|
| 1 | A5 job 产出守卫 | 高（运行事实信号） | 低 | 无 |
| 2 | A3 死门/陈旧工具止血 | 中（去假绿） | 低 | 决策卡 2/3 |
| 3 | A1 孤儿盘点 | 中（收敛清单） | 低 | 决策卡 1 |
| 4 | A4 契约门扩面 | 高（防漏网） | 中 | A3 |
| 5 | A6 weekly 聚合 | 中 | 低 | 无 |
| 6 | A2 钩子反馈 | 中 | 低 | A4 |
| 7 | A7 守卫化回路 | 中（流程） | 低 | 无 |
| 8 | A8 job_runs 覆盖核查 | 中（可信度） | 低 | 无 |

---

## 已完成

- ✅ **DEV-0591** A5 首样本：intel_extraction 静默 ok 盲区 → `job_runs.meta_json` 可观测 + 守卫测试。
- ✅ **DEV-0592** A3 + A1 部分：去 2 死门、退役 1 陈旧工具、修 `check_devlog_coverage`、接入 `check_frontend_dead_modules`（advisory）、16 孤儿处置表。
- ◐ **DEV-0593** A8：job_runs 覆盖缺口**部分**归因（停机 + 12-23 降频可解释大部分；`start_job_run` 吞错→未 INSERT 的漏记通道**未证**，不能断言非写入缺陷）——待进一步排查。

## 追加记录（2026-12-25 续）

- ✅ **A5 扩面（knowledge_intake）**：`maintenance.knowledge_intake_job` 返回类型 `None → dict`，新增
  `_classify_intake_outcome()` 归一 `outcome`（`no_candidates`/`idempotent`/`generated`/`published`/`crashed`）；
  异常路径 `errors=1` 使 `@instrument_job` 记 `status=failed`（与 intel_extraction 同构，堵住「crashed 仍 ok」）。
  零业务逻辑变更。证据：`test_knowledge_intake_job_metrics.py` **4 passed** + intel 4 passed + intake_service 8 passed +
  scheduler/job_registration/feature_gates 定向 132 passed + ruff clean + `generate_meta --check` OK（jobs 58 不变）。
  **说明**：`advice_auto_tick`（`advice_tick.run_tick_job`）与 `knowledge_review_due_job` 已返回 dict，无需改造；
  A5 三个「供给/产出型」job（intel_extraction / knowledge_intake / advice_auto_tick）现已全部可观测。

### A4 / A8 / A2 / A6 / A7 落实（2026-12-25）

- ✅ **A4 契约形状门扩面**：`backend/tests/test_route_smoke.py` 加 schema-driven 最小合法 body 冒烟
  （`_smoke_val` / `_minimal_valid_body` / `_valid_body_ops` + `test_valid_body_smoke_does_not_500`
  + `test_valid_body_smoke_coverage_guard`）。67 个带 required-body 的写端点；`_smoke_val` 按类型造值
  （含 `pattern` 枚举取样）+ `_smoke_url` 按 openapi 参数 schema 取路径参数类型值 → 复核后实测
  **66/67 进入业务处理层**（20×2xx + 46×业务 4xx），余 1 条被业务层自定义校验拒（`match_kind`，非 5xx）。
  全量 operation 冒烟 381/395（缺口 14 显式排除；`test_operation_smoke_coverage_guard` 断言缺口 == 14，
  防静默加排除 —— 复核修正）；跨端契约 fixture 已在 `test_approval_flow_contract.py` +
  `frontend/src/api/advice.flow.contract.test.ts`。实测 0 个 5xx · 11 passed。
- ✅ **A8 job_runs 漏记面**：`observability_records` 写失败不再静默 —— `_note_write_failure`
  （`log.warning` + 进程级计数，按写点分桶）+ `write_failures_snapshot()` 经
  `/api/observability/summary` 的 `write_failures` 块暴露；覆盖 job_runs 四写点
  （start/finish/missed/reconcile）。口径实测：12-24 全天 intel_extraction 00–23 时 24/24 整点有行
  （22 ok + 2 failed）→ 调度频率正确（缺行 = 进程停机，非调度）；12-25 仅 1 行（00:47 时桶，其后无行）。
  新增 `test_observability_write_failures.py` 3 passed。
- ✅ **A2 钩子即时反馈**：`scripts/hooks/post_edit_quality.py` 加 `backend/api/*_api.py` → 提示定向
  `test_route_smoke.py`，`frontend/src/api/*.ts` → 跨端契约测试提示（warn-only，不在钩子里跑全量）。
  `test_post_edit_hook_feedback.py` 3 passed + `hook_runner.py post-edit` 冒烟 actual additionalContext。
- ✅ **A6 weekly 报告聚合**：`ci.yml` weekly-m2-verify 4 个报告步把失败行写 `/tmp/weekly-summary.md`，
  新增 `if: always()` 的「Weekly M2 summary」步 → `$GITHUB_STEP_SUMMARY`；未改「新 CVE 不硬阻断」口径。
  `test_weekly_summary_ci_guard.py` 3 passed + `check_ci_workflows.py` OK。
- ✅ **A7 审计→守卫化回路**：`docs/RUNBOOK.md` 新增「审计结论 → 守卫化回路」节 + F-01 闭环样例
  （finding → DEV-0588 修 → `test_action_ops_generate_api.py` 3 用例，回退即失败）。

- 🔎 **独立复核（`reviews/B-automation3-2026-12-25.md`）**：总判 **成立**（阻断 0）。复核 5 条非阻断备注已补：
  ①「67 个进入处理层」overstated → 已改 66/67；② 12-25 措辞 → 已改「仅 1 行 00:47 时桶」；
  ③ module docstring「三个 advisor」陈旧 → 已改「两个」；④ coverage guard 自指式 → 已改「缺口 == 14」；
  ⑤ `_smoke_val` 不看 `pattern` → 已补 `_pattern_sample` + `_smoke_url`（66/67 进业务层）。
  复核实测回退拦截面：A8 1/3 用例、A2 2/3 用例、A6 3/3 用例会红（其余为成功路径与负向守卫，设计如此）。
  **R2 复验（同日）：成立** —— ①-1..5 全部闭合，无阻断项（同文件 R2 节）。

### A1 收尾 + A5 告警守卫（2026-12-25）

- ✅ **A1 收尾（按建议）**：`scripts/AGENTS.md` 新增「本地运维 / 审计工具（不入门禁，A1 2026-12-25）」节 — 16 个不入门禁
  脚本逐个登记 + 理由；已接入门禁 6 个 + 已退役 1 个 作对照；未迁目录、未删脚本
  （`docs/audit/AUTOMATION_SCRIPT_INVENTORY_2026-12-24.md` 追加 A1 收尾段）。
- ✅ **A5 告警面**：新增 `backend/scheduler/jobs/job_outguard.py` — 读 job_runs 最近 24h 的全部状态行，遇非 ok 行断链；从最新往回数
  连续零产出（阈 3 轮；meta_json 缺 → 断链不当零）；达阈写 `observability_alerts`
  （`level=warn`、`metric=job.zero_output.<job_type>`、cooldown 6h）+ `audit_log`；
  挂到既有每小时的 `observability_threshold_check_job` 末尾（不新增调度 job → jobs 58 不变）。
  三个供给型 job 的零产出口径：intel_extraction `no_candidates|queue_full`、knowledge_intake
  `no_candidates|idempotent`、advice_auto_tick `generated==0`；并以实际产出计数优先，避免
  `outcome=extracted/generated` 但 `created/generated=0` 时漏报。
  `backend/tests/test_job_outguard.py` 14 passed（含负例：一轮有产出/缺 meta/最新失败行 → 断链；并断言 audit_log 写入）。

## 后续观察（非阻塞）

- **A8② 活库 E2E（待观察）**：隔离测试已覆盖跨重启锚点、1h 内补跑、超窗 `missed`、
  24 槽上限与 `max_instances`；活库重启后已持久化锚点（`2026-12-26T01:37:30Z`），
  但进程在首个 01:37Z 槽前被 Orca 重启终止。连续三轮真实 `job_runs`、A5 告警与
  目标前端横幅仍待后端连续运行至少 4 小时观察，不宣称已实测（详见 DEV-0602）。
