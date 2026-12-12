

> **本文件只保留最近 14 条 DEV 记录（上限 14 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0531_DEV-0531.md`](docs/devlog/archive-DEV-0531_DEV-0531.md)。
> 条目数超过 14 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0545] 2026-12-13 · v0.11.0 B2-FR-6 机制面：run tick meta 落账 + budget 列接线（C12）+ drill 演练脚本适配引擎新边界

- **时间**: 2026-12-13 00:20–00:50
- **类型**: 功能实现（v0.11.0 B2 首批，FR-6 机制侧三件）
- **关联文件**: `backend/scheduler/jobs/maintenance.py`（run_auto_execute_tick_job 返回 dict）, `backend/repository/run_repo.py`（`_budget_from_envelope` + set_execution_plan COALESCE 接线）, `backend/tests/test_run_auto_execute.py`（+3 job 层用例）, `backend/tests/test_execution_plan.py`（+2 budget 用例）, `scripts/drill_v0810_t3.py`（T3-tools 工作根迁 workspace + allowedPaths 显式声明）, `docs/v0.11.0/PROGRESS.md`（B1 收口+B2 底账）
- **问题描述**: ① `run_auto_execute_tick_job()` 返回 None → `ensure_instrumented` 只在 dict 返回时落 `job_runs.meta_json`（jobs/_runtime.py:127），run tick meta 316 条全 NULL，K2「行动有回执」不可观测（同形态教训=advice tick 108 条，DEV-0446 已修而 run tick 漏网）。② C12：`v1_runs.budget_tokens/budget_seconds` 建表（101 :54-55）后无任何写入入口（run_service 恒 None，repo/api 只透传）。③ FR-6 验收基线 `drill_v0810_t3.py` T3-tools 场景 FAIL（HTTP 400）——12-02 引擎边界收紧（64712369：`resolveSessionCwd` 要求会话 cwd 在 repoRoot 内且不在 protected 树；写路径走 `AGENT_ENGINE_ALLOWED_PATHS`）后演练脚本仍把 /var/folders 临时目录当会话工作根，越界即 400；属既有欠账（stash 到干净 HEAD 复现一致），首次被 FR-6 验收暴露。
- **实现思路**（技术决策原因）:
  - job 返回 `{attempted,done,failed,skipped,errors}`：业务性 failed（单条 run 执行未成功）不置 errors——否则 job_runs 被业务噪音刷红，与 advice_tick fail_count 先例一致；tick 本体未捕获异常返回 `errors=1` 的 dict 且不冒泡（instrument 记 ok=False，不吞成假成功也不炸调度循环）。
  - budget 接线落点选 `RunRepository.set_execution_plan` 单点（service 三处 submit/approve 调用全覆盖），SQL 用 `COALESCE(?, col)` 防后续无 plan 信封重写冲掉已接线值；派生源只取审批信封（D15=b 最小写面，禁止另造预算配置）：seconds=`plan.total_timeout_sec`（执行体实际消费的总预算，schema 默认 600），tokens=`agent_engine.agentdir.MAX_TOKENS`（引擎会话 maxTokens 同源常量，函数内惰性 import 避免 repo→agent_engine 模块级耦合；取不到返回 None 不臆造）。
  - drill 适配选「工作根迁 `workspace/drill-t3-<pid>/` + `AGENT_ENGINE_ALLOWED_PATHS` 显式声明」而非放宽引擎策略：红线语义（deny-all 负向 + 白名单阳性对照）不变，且 sandbox profile 的 `_write_paths` 本就同源 allowed_paths（sandbox.py:41），macOS 层与引擎层一次声明同时满足。
- **核心变更**: run tick 每轮 meta 可观测（FR-6「run tick meta 100%」）；budget 两列自信封接线（FR-6「budget 两列非 NULL」机制面）；T3-tools 演练恢复（「drill 25/25 回归」基线）。
- **测试验证**（均本轮实测）:
  - 新增 5 用例：job 层 3（dict 结构断言/业务 failed 时 errors=0/异常路径 errors=1 不抛）+ budget 2（信封派生 900/4242 与 MAX_TOKENS、无 plan 信封 COALESCE 保旧值、submit+approve 端到端非 NULL）→ `test_run_auto_execute.py 14 passed`、`test_execution_plan.py 24 passed`。
  - 关联集 `-k "run or execution or plan or receipt"` → **457 passed / 48.92s** 全绿。
  - 演练实测：`drill_v0810_t3.py` → T3-①②③④ **4/4 PASS**（修复前 T3-① FAIL HTTP 400）；`drill_v0811_t3.py` → B1-①~⑥ **6/6 PASS**（含 B1-⑥ legacy 四项复跑）。
  - 根因隔离证据：stash 本轮全部改动后 T3-tools 仍 400 → 既有欠账，非本轮引入。
- **潜在风险**:
  - budget 接线只影响新写入；历史 run 两列保持 NULL 不回溯（观测口径以本 commit 后新增轮次为准，与 FR-6 验收「新增轮次 100%」一致）。
  - 信封 `total_timeout_sec` 异常（≤0/非数）时整对派生返回 None（不清旧值）——信封经 pydantic schema 校验（ge=1），生产路径不会出现。
  - `workspace/drill-t3-*` 残留目录不自动清理（gitignored，与既有 drill 临时目录同策略）；FR-6「≥1 条生产 run 三件套」仍待活库执行（依赖 FR-4/5 链路与 owner 审批动作），本条只收机制面。
## [DEV-0544] 2026-12-13 · v0.11.0 B1 R2 轮复核落盘与 N1/G1 连锁修复（pilot escalate 目标联动 + case_id 伴生修正）


- **时间**: 2026-12-12 23:55–2026-12-13 00:30
- **类型**: 复核闭环（R2 轮修订复验）+ 复核回改
- **关联文件**: `reviews/v0.11.0-b1/round2-recheck.md`（新增，R2 轮原始结论存档+处置表）, `reviews/v0.11.0-b1/SUMMARY.md`（追加 R2 轮结论/N1/G1/口径处置、观察池 +2）, `backend/services/workbench_pilot_service.py`（confirmed_ids 联动 + case_id 伴生修正）, `backend/tests/test_workbench_pilot_trial.py`（新增 3 用例）, `DEV_LOG.md`（DEV-0543 口径注记）, `docs/v0.11.0/PROGRESS.md`（基线/状态刷新）
- **问题描述**: R2 轮独立复验判「修订兑现成立」但留两条连锁——**N1（中等）**：DEV-0543 的 P2 修正让 pilot 对 trial 草稿跳过 confirm，但 action 阶段仍 `escalate(advice_ids[0])`；画像按 `created_at DESC` 迭代时首条若是 trial，escalate 抛 `is draft, only confirmed can be escalated`，本可立项的 confirmed 草稿被静默吞掉，全 trial 场景也报错而非显式留人工。**G1**：P2 修正零自动化测试，仅靠 reviewer 探针实证。另 R2 轮独立复算 DEV-0543 记录口径 +1（164→165、18→19，方向为少记非虚报）。
- **实现思路**（技术决策原因）:
  - N1 修法选「confirm 循环同步维护 `confirmed_ids`」而非「escalate 前重查状态」：循环里 confirm 成功即追加，零额外 DB 读，且 escalate 目标与 skip 决策同源单点，不会再漂移；无 confirmed 但有草稿 → `skipped detail=all_trial_pending_manual`（三态语义：skipped≠error，FR-3 低相关的定位就是留人工研判，pilot 不应制造假失败）。
  - advice 阶段 `artifact_id` 改 `(confirmed_ids or advice_ids)[0]`：有可立项草稿时展示/锚定已确认者，全 trial 时仍回锚草稿（徽标语义不变）。
  - **伴生修正**：新回归测试暴露 `res.case_id = escalate(...).get("id")` 恒取到**草稿主键**而非 Case 主键（escalate 返回回填后的草稿 dict，Case id 在 `case_id` 字段，advice_service.py:234/727 佐证）——属修复前既有语义错误，非本轮引入；改为 `.get("case_id")`。消费面核对：仅 `scripts/ablation_workbench.py` 统计 case_id 覆盖率，真实 Case id 只会更正确，无钉旧语义的测试。
- **核心变更**: pilot 链 escalate 目标改为 `confirmed_ids[0]` + 全 trial 显式 skip；`res.case_id` 语义修正；R2 轮报告落盘（存档 reviewer 原文，实现侧只加处置列）；DEV-0543 口径以复算数为准注记。
- **测试验证**（均本轮实测）:
  - 新增 `test_workbench_pilot_trial.py` 3 用例：混合（trial 在前 + confirmed）→ action=escalated、case_id=真实 Case ULID、trial 保持 draft 无 case_id、confirmed 回填 case_id；全 trial → skipped=all_trial_pending_manual 不报错、case_id=None；无草稿 → no_advice 不变（回归对照：修复前混合场景 action 必为 error）。
  - 单文件 3 passed；`test_workbench_pilot_trial + retry + test_advice_trial_tier` → **16 passed / 2.99s**。
  - 关联集 `-k "pilot or advice"` → **104 passed / 15.21s**（全绿）。
  - 全量后端 `pytest backend/tests/ -q` → **5,112 passed / 5 skipped / 496.22s**（5,109+3，零倒退）。
  - 守卫：`generate_meta --check` OK（7/7 文档）；workbench_pilot_service 436 行（<800）；ruff 干净。前端零改动，基线 123 files/886 passed 不动。
- **潜在风险**:
  - 全 trial 的热点在 pilot 链中 action 恒 skipped——按设计留人工（B2 FR-4 研判队列是其出口）；若观察窗内 all_trial_pending_manual 占比高，说明 relevance judge 过严，属 FR-3 阻断率指标监控范围。
  - `res.case_id` 历史演练 run 记录里存的可能是草稿 id（修正后新数据才真）；不回改历史 v1_runs（演练产物，非生产数据）。
  - R2 轮 nit（compute_live_state 直断、fallback_note 混合成因）入观察池/B2 顺带项，见 `round2-recheck.md` 处置表。
## [DEV-0543] 2026-12-12 · v0.11.0 B1 双 reviewer 独立复核与回改（trial×AI 语义修正 + pilot 不代确认低相关）

- **时间**: 2026-12-12 23:25–23:50
- **类型**: 独立复核闭环（实现与验证分离）+ 复核回改
- **关联文件**: `reviews/v0.11.0-b1/round1-correctness.md`（新增）, `round2-compat-data.md`（新增）, `SUMMARY.md`（新增，逐条处置表）, `backend/services/advice_service.py`（judged 语义 + fallback_note）, `backend/services/workbench_pilot_service.py`（低相关不代确认）, `backend/services/llm_degraded_mode.py`（三态分列 indeterminate）, `frontend/src/shell/DegradedBanner.tsx`/`.test.tsx`、`frontend/src/api/llmHealth.ts`（无法确认文案）, `backend/tests/test_advice_trial_tier.py`（+3 组合用例）, `test_llm_degraded_mode.py`（+1）, `test_advice_provider.py`（失败不覆盖改真语义）, `frontend/.../AdviceQueuePanel.test.tsx`（provider 断言）, `scripts/register_llm_degraded.py`（新增 CLI）, `docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md`（§3.2 spec 漂移修正）, `159_advice_provider.sql`（注释修正）
- **问题描述**: 按仓规派两名无上下文只读 reviewer 复核 cc9cc959+bca1287d。R1（正确性/防作弊）判两点**不成立**：① trial 与 AI 相关性判定组合语义双向偏离设计文档且零测试——AI 明确判无关时字面分 [0.3,0.5) 仍生成 trial（推翻语义否决），且生产主路径（tick/pilot 恒注入 relevance_caller）走的正是未测路径；② pilot 无条件 confirm 全部草稿，trial 草稿绕过人工研判，低相关徽标形同虚设。另有 P3-P8 小项（留痕文案 <0.5 失真/设计文档 trial_low_relevance 值域静默漂移/过时 contextvar 注释×3/register_degraded_mode 无入口/不可判得谎报全断/失败不覆盖测试名不副实）。R2（兼容/数据盘）基本成立，指出活库 159 未落（运维时序）与 381 条历史阻断整体过期的一次性数据效应需显式声明。
- **实现思路**（技术决策原因）:
  - trial 语义收敛为「**字面兜底档**」而非「独立否决推翻档」：relevance_caller 成功返回即构成 AI 语义判定（judged=True）——判无关 → blocked（设计文档「明确无关不生成」），判相关 → allowed 无标；仅无 caller 或判定异常走字面三态（≥0.3 trial / <0.3 blocked）。pilot 路径经此修正天然不再产 trial（其 relevance 恒成功），judge_error 场景才产——再叠加 pilot 跳过 confirm 低相关草稿的双保险。
  - 不可判得（routing=None/degraded_unknown）单列 `indeterminate`：active 仍 True（降级一等状态须可见），但横幅文案分列「无可用通道」（确证）vs「健康状态无法确认」（存疑），兑现「不臆测」承诺。
  - 注册入口走 `scripts/register_llm_degraded.py` CLI 而非 router（单用户机器 owner 自助；observability_router 行数豁免余量仅 1 行，禁扩）。
- **核心变更**: 复核 8+5 项逐条处置（表见 `reviews/v0.11.0-b1/SUMMARY.md`）；观察池 2 条（预置画像删除复活→并入 FR-15 验收；digest provider 列→并入 B5-FR-14）；活库处置：init_db 应用 159（provider 列已落）。
- **测试验证**（均本轮实测）:
  - 全量后端：`pytest backend/tests/ -q` → **5,109 passed / 5 skipped / 483.51s**（5,105+4：trial 组合 3 + degraded indeterminate 1，零倒退）。
  - 关联集：`-k "pilot or advice or tick or suppress or degraded"` → **164 passed / 16.54s**；trial+provider+degraded **18 passed**；suppression+service **32 passed**。（R2 轮复核独立复算为 165/19，方向为少记 1——记录早于最后 1 个 degraded 用例落盘，口径修正见 DEV-0544）
  - 前端：`vitest run` → **123 files / 886 passed**（+1 用例：indeterminate 文案；+2 provider 渲染断言）；`tsc --noEmit` 0 错。
  - reviewer 独立复算吻合项：5,105/5、69、5/6/23、123/885、meta 153/156、活库 org_profiles=3/158 已应用/种子幂等、迁移无 INSERT——**未发现伪造通过**。
- **潜在风险**:
  - **381 条历史阻断整体过期（R2-P2，设计内一次性效应）**：预置包使 active 画像集 1→3，按既有覆盖过期规则旧记录全部失效；后端重启后 tick 将对最近 24h 窗口情报重新生成（≤10 条×3 类/tick，其中低相关档带标注、不进 pilot 自动确认）。这正是 FR-3 要解锁的对象，但用户盘中「已挡」区历史可解释性变化须在发布说明披露。
  - pilot judge_error 时仍产 trial 草稿（落人工队列），属设计内逃生门。
  - FR-2 豁免注册待 owner 执行 `scripts/register_llm_degraded.py --reason --basis`（活库未注册，横幅现走实时判定）。
## [DEV-0542] 2026-12-12 · v0.11.0 B1-FR-2 AI 降级一等状态 + provider 产出标注（D17=a）

- **时间**: 2026-12-12 22:55–23:20（收口回归 23:17）
- **类型**: 功能实现（v0.11.0 B1 第二批）
- **关联文件**: `backend/services/llm_degraded_mode.py`（新增）, `backend/services/observability_llm_health.py`（degraded_mode 透传）, `backend/repository/migrations/159_advice_provider.sql`（新增）, `backend/services/ai_hub/usage.py`（record_llm_call 线程局部 provider 快照）, `backend/services/advice_service.py` + `backend/repository/advice_repo.py`（provider 列读写）, `backend/services/deep_read_service.py`（真实快照优先于 router 推导）, `backend/tests/test_llm_degraded_mode.py`（新增 5）, `backend/tests/test_advice_provider.py`（新增 6）, `backend/tests/test_deep_read_service.py`（+1）, `frontend/src/api/llmHealth.ts`（新增）, `frontend/src/shell/DegradedBanner.tsx`/`.test.tsx`（新增 5）, `frontend/src/shell/AppShell.tsx`（横幅挂载）, `frontend/src/api/advice.ts` + `AdviceQueuePanel.tsx`/`.test.tsx`（provider 展示）, 数字文档 ×6（generate_meta --fix）
- **问题描述**: FR-2（全版本最高风险 R1）——12-08 后 LLM 供应崩塌（7 日 ok%：pi 36.8 / agnes 49.5 / sensenova 43.0，无通道达 80%），诊断根因=90s 子进程超时×上游 401/429；且无全站降级可见性（用户面对静默失败）、AI 产出无 provider 溯源（深度阅读 provider 还是 router 推导值非实际值）。D17=a：降级是一等产品状态。
- **实现思路**（技术决策原因）:
  - **降级模式注册**（新 `llm_degraded_mode.py`）：`active` = 实时全通道 routing 不可用 或 settings 键 `llm_degraded_mode` 有未撤销注册记录；判定唯一来源 = `llm_health_snapshot` 的 route_gate 结论（前端不复刻阈值，v0.10.0 R4 双口径教训）；`register_degraded_mode()` 落 owner 豁免机器可读留痕（reason/basis/registered_at/metrics 快照，可撤销）。health 响应顶层新增 `degraded_mode`（只增字段向后兼容）。
  - **全站横幅**（新 `shell/DegradedBanner.tsx`，挂 SentinelShell 主列顶部，NAV4 四菜单恒可见，不新增一级入口）：低频轮询 5min；全通道不可用与部分受限文案分列（诚实区分）；「收起」仅本会话不持久化；读取失败 fail-quiet 不臆测降级。
  - **provider 产出标注**：`record_llm_call` 成功（ok=True）时写**线程局部**快照 `(provider, model)`——不用 contextvar 的原因：`advice._default_ai_caller` 经 `asyncio.run` 起新 loop，协程内 contextvar.set 不回传外层同步上下文；loop 跑在调用线程上，线程局部可正确跨该边界。安全前提：读取方在生成返回后「立即」读、中间无 await/线程切换（advice/deep_read 均满足，同线程协程交错安全）。advice：生成前 clear、每画像轮后读，落 `advice_drafts.provider`（迁移 159，可空=如实缺标注，注入 caller 不伪造）；deep_read：真实快照优先，mock/旁路回落原 router 推导（原链路语义不破）。
  - **「100% provider 标注」精确口径**（防过度承诺）：按产出物落库列覆盖**决策链两件套 advice_drafts + deep_reads**（用户据以行动的持久化 AI 产出）；所有 AI 调用（含 digest/评分/过滤）provider 本就 100% 落 `llm_usage_log` 可逐条溯源；digest 已有 `summary_mode` 覆盖降级原因侧，其 provider 列登记为观察池候选（见收尾第三段），不在本批冒险扩表。
- **核心变更**: 后端 5 改 2 增 + 迁移 159 + 测试 12 新用例；前端 3 改 2 增 + 测试 5 用例；数字文档 services 152→153 / migrations 155→156 由 --fix 写回。无新依赖、无 gateway.py 改动（行数余量 17 行保留）。
- **测试验证**（均本轮实测）:
  - 全量后端：`pytest backend/tests/ -q` → **5,105 passed / 5 skipped / 517.51s**（FR-3 基线 5,093 + degraded 5 + provider 6 + deep_read 1，零倒退，skipped 未增）。
  - 新增用例：`test_llm_degraded_mode.py` **5 passed**（含「全通道拒→snapshot 顶层 active=true」）；`test_advice_provider.py` **6 passed**（含 asyncio.run 边界锁定测试、注入 caller 不伪造、失败不覆盖）；`test_deep_read_service.py` **23 passed**（+1 真实快照优先）。
  - 相关过滤集：`-k "deep_read or llm_health or usage or observability or provider or advice or degraded"` → **337 passed / 31.27s**。
  - 前端：`tsc --noEmit` 0 错；`vitest run` → **123 files / 885 passed**（+DegradedBanner 5 用例）；横幅组件测试 5 ≥ spec 要求 2。
  - 守卫：`test_large_file_guard/api_layer/repo_root_hygiene/service_cycle` → **22 passed**（含 degraded 测试文件）；`generate_meta --check` → OK（57/19/82/**153**/72/**156**/21 + AGENTS.md 7/7）。
- **潜在风险**:
  - 「≥1 通道 7 日成功率 ≥80%」未达成（外部供应未恢复）→ 按 D17=a 走「降级模式显式注册 + owner 豁免」路径；注册动作 `register_degraded_mode()` 机制可用已测，但**豁免记录尚未对活库执行**——待 owner 签字确认 reason/basis 后落库（本条即登记待办）。
  - provider 快照依赖「生成后立即读」约定，未来若有产出物在生成与读取之间引入 await/线程切换，需改用显式返回值传递（已在 usage.py 注释声明约束）。
  - 横幅轮询 5min：降级翻转可见延迟 ≤5min（可接受，健康页即时）。
## [DEV-0541] 2026-12-12 · v0.11.0 B1-FR-3 画像供给与门禁三态化落地（D14=d，含 B0 根卫生修复随批）

- **时间**: 2026-12-12 22:40–23:00（收口回归 23:00）
- **类型**: 功能实现（v0.11.0 B1 首批）+ 交付链止血收尾
- **关联文件**: `backend/repository/migrations/158_advice_trial_tier.sql`（新增）, `backend/services/advice_service.py`（TRIAL_THRESHOLD + 三态分支）, `backend/repository/advice_repo.py`（_COLUMNS/INSERT 补列）, `backend/scheduler/jobs/advice_tick.py`（trial_generated 观测位）, `backend/services/org_profile_service.py`（PRESET_PROFILES + ensure_preset_pack）, `backend/main.py`（启动种子接线）, `backend/tests/test_advice_trial_tier.py`（新增 4 用例）, `backend/tests/test_advice_service.py` / `test_advice_auto_tick.py`（适配三态语义）, `frontend/src/api/advice.ts`（low_relevance 类型）, `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx`/`.test.tsx`（低相关徽标）, `docs/ARCHITECTURE.md`（migrations 154→155）, `docs/v0.11.0/PROGRESS.md`（新增）, `secnews（原hotspot）功能完善沟通记录.md`→`docs/secnews-功能完善沟通记录.md`（git mv，修 B0 CI）, `reviews/v0.11.0-observation/baseline.md`
- **问题描述**: FR-3（断点1）——行链供给卡在画像饥饿：org_profiles 仅 1 条 → 381 条 advice 100% no_relevant_profile 阻断 → advice_auto_tick 恒空转。D14=d 裁决：不降阈值（MATCH_THRESHOLD=0.5 保留），加预置画像包补供给 + 门禁三态化（blocked/trial/allowed）+ onboarding 引导（联动 FR-15，本批未做）。
- **实现思路**（技术决策原因）:
  - 三态化落点唯一在 `generate_for_intel` 相关性闸门：`score<MATCH_THRESHOLD` 且无 AI 语义判定时，`score≥TRIAL_THRESHOLD(0.3)` 走 trial（照常生成三行 + `low_relevance=1`，K3 学习回路可见），`score<0.3` 才落 `no_relevant_profile` 阻断记录。trial 不落阻断 → `active_suppression` 仍为 None，可正常研判。阈值本身不降——trial 是「带标注生成」不是「确信生成」（R6 相关性风险）。
  - 预置画像包**不在迁移 INSERT**，改应用启动幂等 `ensure_preset_pack()`（先例 `mcp_tool_registry_seed`，main.py:117 段后，fail-soft 只告警不阻断）。根因：OrgProfile.id 受 pydantic `^[A-Z2-7]{26}$`（ULID，v1_0_models.py:482）约束——迁移版曾用非法小写 id 使所有 `row_to_model` 读 active 画像路径抛 ValidationError（24 failed + 38 分钟异常慢）。改启动种子 + 合法 ULID 哨兵 id（`PRESETCLOUDINTERNETPROF222`/`PRESETMANUFACTURINGPRF2222`）后域测试恢复 8.4s。迁移 158 最终仅保留 `ALTER TABLE advice_drafts ADD COLUMN low_relevance INTEGER NOT NULL DEFAULT 0`。
  - 行业范围（owner 2026-12-12 拍板）：互联网/云服务 + 离散制造 2 个预置包（叠加既有支付画像 = 3 个）。
  - 前端 API 层无字段裁剪，`_row_to_draft` 已透传 low_relevance；AdviceQueuePanel 在「匹配 x.xx」后条件渲染「低相关」徽标（trial 区间才显示）。
- **核心变更**: 后端 6 文件改 + 迁移 158 新增 + 测试 3 文件（1 新增）；前端 3 文件；docs 3 文件（含 git mv 修 B0 根卫生）；无新依赖。
- **测试验证**（均本轮实测）:
  - 全量后端：`.venv/bin/python3 -m pytest backend/tests/ -q` → **5,093 passed / 5 skipped / 479.38s**（基线 5,089 + 本批新增 4 = 5,093，无倒退，skipped 未增）。
  - B1 域五件套：`pytest test_advice_trial_tier.py test_advice_service.py test_advice_auto_tick.py test_advice_suppression.py test_advice_api.py` → **69 passed / 8.39s**（修复前 24 failed / 38 分钟）。
  - 结构守卫四类：`pytest test_large_file_guard.py test_api_layer_guard.py test_repo_root_hygiene.py test_service_cycle_guard.py` → **17 passed**（advice_service 768 行 < 800 上限）。
  - 前端：`npx tsc --noEmit` → 0 错；`npx vitest run` → **122 files / 880 passed**（基线 879 + 新增低相关用例 1）；AdviceQueuePanel.test.tsx 单文件 **12 passed**。
  - 架构数字：`generate_meta.py --check` → OK（57 jobs / 19 collectors / 82 routers / 152 services / 72 core_routers / **155 migrations** / 21 mcp_tools；AGENTS.md 7/7 + 版本一致性）。
  - 活库：`ensure_preset_pack()` 幂等（首跑 seeded=2，二跑 seeded=0）；`org_profiles`=3；迁移 158 已应用（`PRAGMA table_info(advice_drafts)` 含 low_relevance）。
- **潜在风险**:
  - FR-3「tick 连续 7 日 generated>0」属 B1 观察窗验收，需后端持续运行积累，本批不阻断（留 B6 窗满复核）。
  - onboarding 引导补画像（FR-15 联动）本批未做，留 B3。
  - 预置画像为通用模板，真实相关性提升需活库 tick 实测验证（阻断率 <50% 待观察）。
## [DEV-0540] 2026-12-11 · v0.11.0「知行合一」下一代设计交付：产品设计方案 + PRD + 可交互原型三件套（含四轮独立复核回改）

- **时间**: 2026-12-11（草案 draft.1；复核 R1-R4 同日闭环）
- **类型**: 产品设计文档交付（本轮只写文档/原型，不改代码）
- **关联文件**: `docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md`（新增，323 行）, `docs/v0.11.0/V0.11.0_PRD.md`（新增，452 行）, `docs/v0.11.0/v0.11.0-frontend-demo.html`（新增，1238 行）, `reviews/v0.11.0-design-round3.md`（新增）, `reviews/v0.11.0-design-round4.md`（新增）, `DEV_LOG.md`, `DEV_LOG_INDEX.md`
- **问题描述**: v0.10.0 之后需下一代版本设计。owner 2026-12-10 四项裁决：①商业预期=独立开发者付费产品（显式推翻「单人内部工具」假设，登记 D9，单机单用户架构不变）；②主攻=四线并进大版本（行链供给 + Pi 扩面 + 学习回路 + 商业交付，拆小批次独立验收）；③命名=v0.11.0 开发版（v1.0.0 保留发布节点）；④v0.10.0 遗留（FR-2/3/4/8/9/10，B0/B2/B4/B5 未执行）并入新版重排。产品主张：证明「知能驱动行」+ 成为可售卖产品。
- **实现思路**（技术决策原因）:
  - 三件互相对齐：设计方案 11 章 → PRD 十二章 FR-1~FR-18（每条：问题/需求/可数验收/依赖）→ demo 6 视图；PRD §11.1 四线×FR 映射 + §11.2 来源→FR 映射保证双向追溯；设计 §3.0 FR-1/FR-2 为横切前置，其余 16 条全落四线内。
  - 事实底座 = 三份只读探索 + 活库实测（`backend/hotspot.db` 176MB；`data/hotspot.db` 与根 `hotspot.db` 为 0 字节占位）：知链 K1 7.53%（102/1,354）达标、溯源 99%、kl 队列排空，但 LLM 供应 12-08 后塌陷；行链断点在供给（org_profiles 1 条 → 381 条 advice 100% no_relevant_profile 阻断）、advice→run 8 个人工 API 跳、v1_runs 9 条全演练、adoption 仅 1 条 demo；Pi 缺口 C4-C12（fetch 3 端点/registry 禁写回/TLP 799 全 AMBER/llm_pi_service 旁路 C8/budget 未接线 C12）；商业线 MCP 21 tools 已存在默认开但零可见性 = 现成付费卖点。
  - 关键口径裁定：**生产 run（D15）= `trigger_source∈{system,user}` ∧ `idempotency_key` 非 `drill-*`/`v2-live-*`**（因 v1_runs 中无 `trigger_source='drill'` 行，演练标识只在 idempotency_key，v2-live 5 条 trigger_source 均为 system）；**AI 成功率三口径分列**（gateway chat 12-10 单日 7.6%=18/236；llm_usage_log 单日 pi 9.3%=17/183；7 日 pi 55.3%=757/1,369 / sensenova 42.7%=584/1,368）；回执率如实 5/9=55.6%（样本全演练）。以上口径在 PRD §7 唯一表、设计对应句、demo 展示三处一致。
  - demo 沿用 v0.10.0 壳（单文件/三态主题 token 对齐 `tokens.css`/232px NAV4 侧栏/toast 状态机/noscript 兜底），新增行链漏斗（画像解锁三态翻转）、六步审批 stepper（8 跳→1 屏）、学习回路面板、onboarding 5 步（可跳过可重入）、许可三态卡（trial/active/expired→只读降级）、MCP 卡（21 tools 与 `backend/api/mcp_types.py` MCP_TOOLS 逐一对应）。
- **核心变更**: 三件新文档 + 两份复核报告；无代码改动、无迁移、无新依赖。
- **测试验证**:
  - Playwright 交互回归（`/tmp/v011demo/check.mjs`，Chromium）：**16 项 PASS、JS errors NONE**（修复前后各跑一次、均全绿）。覆盖：onboarding 5 步 / 漏斗解锁 / stepper 6 步→生产 run / K2 KPI 更新 / adoption 写入 / fetch 3→10 / knowledge 视图 / attention 趋势 / dead letters 处置 / settings 视图 / 许可过期锁定+激活 / 告警 ack / 主题轮换。
  - 独立复核四轮（无上下文只读 reviewer，实现与验证分离）：R1 不成立（4 阻塞+13 非阻塞）→ 修复 → R2 不成立（2 阻塞+13 非阻塞）→ 修复 → R3 不成立（2 阻塞+3 非阻塞；11 项已通过）→ 修复 → **R4 成立**（5 处修复逐项符合；附录 A 9 条命令全部 exit=0；`trigger≠drill` 口语简写 3 处已顺手清零）。报告落盘 `reviews/v0.11.0-design-round3.md` / `round4.md`。
  - 活库复算（`sqlite3 -readonly backend/hotspot.db`）：org_profiles=1；advice_suppressions `no_relevant_profile|381`；v1_runs=9（5 v2-live/system + 4 drill；生产 run=0）；receipt 5/9、artifact 8/9；adoptions=1（demo_user 2026-09-07）；attention_events=0；alerts 263/acked 0；llm_usage_log 7 日 pi 757/1369、sensenova 584/1368、agnes 1747/3954。
  - 三件行数：设计方案 323 行 / PRD 452 行 / demo 1,238 行。
- **潜在风险**:
  - 文档为草案（draft.1，待 owner 批准）；FR-1~FR-18 全部未实现，批次 B0-B6 未开工。
  - 决策台账 D9-D17 九项待 owner 拍板（D9/D15 已给建议值：独立开发者付费产品 / D15=b）。
  - PRD 附录 A 数字依赖活库时点，采集运行会造成漂移（K1 1,354→1,353 已实证），复跑须记录时点。
  - 旧任务遗留：v0.10.0 工作树 206/207 文件未 commit（用户未要求）；本轮同样未 commit。
- **追加（2026-12-12 · D9-D17 九项决策已决）**: owner 逐项拍板（决策卡含代价/风险），全部落 PRD §10.2 台账并标「已决」：
  - D10 = **b**（推翻初稿建议 a）：签名/公证维持留 v1.0.0，v0.11.0 按「未签名 DMG + 安装说明 + 豁免登记 + 流程演练文档」降级交付；FR-17/O7/B4/R3/v1.0.0 门预备清单连带修订。
  - D11 = **a**（本地 Ed25519+离线激活码，b 为售卖通道演进）；D12 = **a+b**（知免费/行付费 + 14 天试用→只读降级）；D13 = **b**（等效检查+豁免登记，c 列 v1.0.0 后）；D14 = **d**（预置画像包+引导+门禁三态化）；D15 = **b**（最小写面：情报回写/artifact 登记）；D16 = **本版只出素材**、价位观察窗后定；D17 = **a**（降级一等产品状态）。D9 已于 2026-12-10 裁决。
  - 文档回改：PRD 26 处（台账「建议」列改「决议」、FR-17/FR-11 需求与验收按已决重写、B4/B5/R3/v1.0.0 门预备/§11.2 映射、版本升 draft.2 + 附录 B draft.2 行）；设计方案 8 处（§6.4 按 D10=b 重写，D11-D17 表述改「已决」）；demo 5 处（D13/D10 状态卡改已决口径）。
  - 复验：三件 grep 无「待裁决」残留（仅 FR-12 业务含义的「建议」2 处，非决策项）；Playwright 16 项 PASS、JS errors NONE（决策回改后复跑）。
  - 决策落账独立复核两轮闭环：R1 判「不成立」（7 项：PRD §0/§2 旧签名口径、O7「双击可装」、demo 引用 draft.1、设计方案头部 draft.1 与「可签名 DMG」、§3.2「建议方案」、未决措辞残留、R6→R3 编号）→ 修复 13 处 → R2 判「成立」（7 项逐项符合、零残留、未引入新矛盾）。报告落盘 `reviews/v0.11.0-decisions-round1.md` / `round2.md`。
## [DEV-0539] 2026-12-10 · v0.10.0 R3/R4/R5/R7 回改：D3=b 七日降级路由口径落地 + 判定集收敛为单一实现 + 阈值整数口径 + breaker 标签对齐 + PRD draft.3 记录补齐

- **时间**: 2026-12-10 11:40（R4 加固至 13:45；R5 后加固 14:20–15:05；R7 补修 15:25；收口回归 15:40）
- **类型**: 验收回改（独立复核 R2 判 B4 不成立：面板承诺 7 日 ≥20% 不参与路由，实现只查 5m）+ 文档欠账补齐（R3 列出）
- **关联文件**: `backend/services/ai_hub/gateway.py`, `backend/services/ai_hub/route_gate.py`（新增）, `backend/services/llm_usage_stats.py`（新增）, `backend/scheduler/jobs/advice_tick.py`（新增）, `backend/utils/circuit_breaker.py`, `backend/api/observability_router.py`, `backend/services/observability_llm_health.py`, `frontend/src/components/settings/ProviderHealthPanel.tsx`, `frontend/src/components/settings/ProviderHealthPanel.test.tsx`, `backend/tests/test_provider_health_routing.py`（新增）, `backend/tests/test_observability_llm_health.py`（新增）, `docs/v0.10.0/V0.10.0_PRD.md`, `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-10.md`（新增）, `reviews/V0.10.0-ACCEPTANCE-R3.md`, `reviews/v0.10.0-e2e/E2E_REPORT.md`
- **问题描述**: R2 的 B4 判不成立——PRD FR-6 写「失败率 ≥20% 的 provider 标记 degraded，不参与默认路由」，`_provider_allowed` 只按 5m 窗口 + breaker 排除；活库 7 日失败率 pi 28.45% / agnes 60.37% / sensenova 57.65% / ollama·qwen·openai 100%，六者当时全部可路由。若照字面对 pi 也排除，则六 provider 全被排除、AI 全链停摆，与 §10.2 D3=b「pi 主 + 显式降级」冲突。
- **实现思路**:
  - 先改文档再改代码：把 D3=b 裁定为「外部 provider 看 7 日 + 5m；pi 作为显式主通道豁免 7 日排除，但必须 UI 标注」，同步改 §4 O4、FR-6 需求/验收、§7 指标行、§9.1 O4 条件，并落 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-10.md` 留痕；§10.2 D3 标「已决 = b」，PRD 版本升 draft.3 并加附录 B.1 修订记录。
  - `gateway._provider_allowed`：外部 provider 读 `provider_stats_7d()`，7 日失败率 ≥20% 即跳过；pi 跳过该检查但仍受 breaker 与 5m ≥20%（样本达 `min_samples`）门禁；异常时 fail-open 并 `log.warning`；三处调用点补「skipped (breaker open or failure ≥20%)」日志。
  - 面板：`isDegraded` 增 7 日失败率 ≥20% 口径；新增 `.st-raildesc` 横幅「外部 provider degraded N 个 → 默认路由收敛到本地 pi 通道」；pi 行标「本地 pi 通道」。
- **核心变更**: 路由口径与面板承诺对齐（D3=b）；新增 2 个守卫测试文件（6 + 3 条）；无新 router/job/迁移/端点。顺带修 R3 记录性欠账 4 项：D3 标「已决」、PRD 升 draft.3 并加附录 B.1、本条 DEV 记录、N-R3-3/N-R3-4 两处口径文字（`provider_stats_7d` docstring 的「回落实时窗口」改为如实说明「返回空表→调用方跳过 7 日判定」；6 处路由跳过日志由 `5m failure >=20%` 改为 `breaker open, or external 7d / 5m failure >=20%`；测试文件头补 7 日与 pi 豁免）。
- **追加（N-R3-1 面板判定集对齐）**: 原 `isDegraded` 计入 60m ≥20%、不含 5m 样本/阈值，与路由排除集（breaker / 5m ≥20% 且样本达 `min_samples` / 7 日 ≥20%）不同 → 存在「面板标 degraded、路由仍选它」的反向错位。已改为逐项对齐，60m 降为纯展示；新增 2 条前端守卫（60m 66.7% 但 5m/7 日正常 → 不标 degraded；5m 100% 但样本 1 条 → 不标 degraded）。
- **加固（R4 N-R4-1..3：判定集移出前端）**: 逐项对齐仍不够——R4 实测出 3 类时序/配置错位。根因是**前端复刻了一份判定集**，且展示侧调 `allow()` 会占用 half-open 探针。改法：
  - 新增 `backend/services/ai_hub/route_gate.py::route_gate(provider, *, consume_probe)`，成为 breaker / 外部 7 日 ≥20% / 5m ≥20% 三类排除的**唯一实现**；`gateway._route_gate` / `_provider_allowed` 均为其薄包装。
  - `CircuitBreaker.would_allow()`：只读预判，与 `allow()` 同语义但**不推进状态、不占用探针**，供展示侧用。
  - `llm_health_snapshot()` 增 `routing={allowed,reasons}`，由 api 层注入 `route_gate(..., consume_probe=False)` 现算；前端 `isDegraded` 改为 `!routing.allowed`（`routing` 缺失时只认 `breaker === 'open'`），并在行内显示排除原因。
  - 为解 `ai_hub ⇄ observability_llm_health` 环形依赖（`test_service_cycle_guard` 硬门禁），7 日聚合下沉为 `backend/services/llm_usage_stats.py`，两处都只依赖它。
  - 为守住 `test_large_file_guard` 基线（只减不增），把 advice tick 实现拆到 `backend/scheduler/jobs/advice_tick.py`，`maintenance.py` 重新导出并注入本命名空间函数，既有 patch 点不变；`gateway.py` 由 1395 行降至 1358 行。
- **测试验证**:
  - 后端 `test_provider_health_routing.py` + `test_observability_llm_health.py`：**9 passed**（2.79s）；其中 5m 20% 拦截 / 10% 放行 / 样本不足放行 / 7 日外部拦截 / 7 日外部放行 / pi 7 日豁免但面板可见 degraded。
  - 前端 `ProviderHealthPanel.test.tsx`：**7 passed**（原 5 + 判定集对齐 2 条）；全量前端 **122 files / 871 tests passed**；`tsc --noEmit` 0。
  - 记录性回改后复跑：`test_provider_health_routing` + `test_observability_llm_health` + `test_llm_pi_accounting` **16 passed**（3.35s）。
  - `ruff check` 变更后端文件 All checks passed；`generate_meta.py --check` 57/19/82/151/72/154 + 7/7 文档 OK。
  - 活库实测（11:15，重启后）：`pi=True`（D3=b 主通道），`agnes/sensenova/ollama/qwen/openai=False`；浏览器 `/settings?cat=ai` 6 行 + 横幅「外部 provider degraded 5 个 → 默认路由收敛到本地 pi 通道」，截图 `reviews/v0.10.0-e2e/r3-provider-panel-banner.png`。
  - 判定集对齐后浏览器复验（12:55，`r4-provider-panel-aligned.png`）：6 行；pi 显示 `open | degraded`（breaker 打开，同时被路由排除——证明 pi 豁免只针对 7 日一项）；外部 5 行全部 `degraded`；徽标 `degraded 6 / provider 6`；横幅仍为「外部 provider degraded 5 个」；0 console/page error。
  - R4 加固后复跑（13:35–13:45）：相关域 8 文件 **72 passed**（provider 路由 + 7 日健康 + ai_hub 路由/故障转移 + advice tick + pusher chain e2e + 环守卫 + 大文件守卫）；新增 2 条门禁守卫（`would_allow` 只读不占探针、`llm_health_snapshot` 注入后 routing 与门禁一致且未注入时为 None）；前端面板 **8 passed**，全量 **122 files / 872 passed**，`tsc` 0；`generate_meta --check` 57/19/82/**152**/72/154 + 7/7 OK（+1 services = `llm_usage_stats`）。
  - R4 加固后活库复验（后端重启 13:41）：6 provider 全部带 `routing`；`pi={'allowed': True, 'reasons': []}`，外部 5 个均为 `{'allowed': False, 'reasons': ['7d']}`；浏览器每行显示排除原因「7 日失败 ≥20%」，徽标 `degraded 5 / provider 6`，横幅「外部 provider degraded 5 个」，0 console/page error，截图 `r5-provider-panel-gate-shared.png`。
- **潜在风险**:
  - 7 日窗口滚动衰减慢：外部 provider 即使恢复，最长 7 天才能回到默认路由（30s 缓存不影响）。快速恢复需「近 1h 达标即解除」探针规则，本轮未做，进观察池。
  - ~~面板 `isDegraded` 仍计入 60m ≥20%~~：已按 N-R3-1 对齐（见「追加」）。
  - 更正（R4 N-R4-4）：早期把差异写成「只剩 pi 一项」属**过度声称**。当时前端自算判定集，与路由仍有三类错位——① breaker `open` 且已过 `recovery_timeout` 时，面板显示 degraded 而路由会授予探针放行；② `half_open` 探针在途时路由排除、面板不标 degraded；③ 生效 `failure_threshold` <0.2 时面板采信后端 `unhealthy`、路由按写死的 ≥0.2 放行。已按 N-R4-1..3 改为**判定集单一处**（见「加固」），不再靠文档解释。
  - 7 日聚合查询走 `datetime(occurred_at)` 包裹列 → `SCAN llm_usage_log`，索引失效（R3 N-R3-3 / R4 N-R4-7）。**已修**（见下「R5 后加固」）：改裸列范围比较，`EXPLAIN` 由 `SCAN` 变 `SEARCH ... occurred_at>?`。
  - pi 豁免是策略选择，不等于 pi 健康：面板必须持续显示其 degraded（见下「R5 后加固」补齐 UI 标注）。
- **R5 后加固（2026-12-10 14:20–15:05）**: R5 独立复核判「判定集收敛为一处：成立」「收敛无新结构债：不成立（6 条非阻塞）」，并提出 3 条准入通过的候选（并入既有 FR-6 验收，非新增强条目）。逐条落地：
  1. **5m 改用整数计数**：原 `route_gate` 读 `snapshot()["windows"]["5m"]["failure_rate"]`，该字段是 `round(rate,4)`；实测 4001 次 800 失败（19.995%）被舍成 0.2 而**误排除**，与 7 日整数口径不一致。改读 `failures * 5 >= total`，两窗口同口径。守卫 `test_exactly_20pct_5m_counts_as_degraded`（19.995% 放行 / 恰好 20% 排除）。
  2. **判定顺序改为先 7d/5m 再取探针**：原顺序 `allow()`（消费探针）→ 7d → 5m，被 7 日排除的 provider 仍会把 breaker 从 `open` 推进到 `half_open`，探针悬空。改为 `would_allow()` 只读预判记账，**仅当其它排除项全空时才 `allow()`**。守卫 `test_excluded_provider_does_not_consume_breaker_probe`（注入 clock 造 open-过期态，断言 state 仍为 `open`）。
  3. **pi 7 日 degraded 的 UI 标注**：D3=b 要求「pi degraded 必须 UI 标注」，但 pi 豁免 7 日 → `routing.allowed=true` → `isDegraded` 为假 → 行上无任何降级提示，只显示「本地 pi 通道」字样，读起来像「一切正常」。新增 `isPiSevenDayDegraded()` 与徽标 `7 日降级 · 仍承接`（纯展示、不参与路由），并删除未使用的 `DEFAULT_MIN_SAMPLES`。守卫 3 条（32% 显示 / 正常不显示 / 恰好 20% 显示）。
  4. **7 日查询走索引**：`WHERE occurred_at >= ?` 取代 `datetime(occurred_at) >= datetime(?)`（活库 `occurred_at` 异常格式 0 行，字典序即时间序）。
  5. 顺手修 ruff I001（`maintenance.py` 多别名 import 被 isort 拆条会丢常量，改为别名赋值）与缺文件末换行（N-R2-7）。
  - **测试验证（R5 后）**: 后端 `test_provider_health_routing.py` **13 passed**；健康域 + 三项结构门禁（large_file / service_cycle / api_layer）**46 passed**；前端面板 **11 passed**，全量 **122 files / 875 passed**，`tsc --noEmit` 0；`ruff check backend/` All checks passed；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK。三条新守卫均做过**反向验证**（改回旧写法各自变红，恢复后转绿）。
    - 反向验证暴露一个**假守卫**：首版 `test_7d_query_uses_index_not_full_scan` 在测试里另写一条裸列 SQL 跑 `EXPLAIN`，与服务实际发出的 SQL 无关，改回旧写法仍通过。改为包装 `get_connection` 截获真实 SQL 后才可失败。
  - **活栈实测（15:00 重启后）**: `pi` 7 日成功 66.8%（失败 33.2%）→ 行显示 `7 日降级 · 仍承接`；外部 5 个显示 `degraded / 7 日失败 ≥20%`；横幅「外部 provider degraded 5 个」；0 console/page error。截图 `reviews/v0.10.0-e2e/r7-provider-panel-pi-7d.png`。
  - **未一并做的（如实登记）**: R5 非阻塞 4（`observability_llm_health` 双转调包装）、5（`image_service` 绕过门禁，仓内无生产调用方）、7（`ARCHITECTURE.md:33` 陈旧叙述）、8（并发编辑，过程事实）本轮未改，进观察池。
- **R7 补修（2026-12-10 15:25，由活栈复算发现）**: 验证「面板与门禁同源」时，活栈连续 5 次采样出现同一响应内 `breaker.state=half_open` 而 `routing.allowed=true`。排查结论：
  - **不是本轮引入**：`would_allow()` 的 `half_open` 分支语义是「探针滞留超时（调用方失联）→ 允许重新授予」，R4 起就是这样；`route_gate` 改顺序后结论与它一致。
  - **是展示口径不对齐**：面板直接呈现裸 `state=half_open`（「探针在途」），同一响应里 `routing.allowed=true`（「会放行」），读者会以为两个口径打架。
  - 修法：`observability_llm_health._breaker_verdict()` 增派生标签 `stale`（仅当 `half_open` 且 `would_allow()` 为真），写进快照 `breaker_verdict` 字段；前端 `breakerLabel()` 优先用它、旧后端缺字段时退回裸 `state`。徽标 tone 同 `half_open`（warn）。
  - 守卫：后端 2 条（stale 判定 + 正常三态不被改写，并断言 `stale ⇒ routing 放行`）；前端 2 条（`stale` 显示 / 缺字段退回 `half_open`）。
  - 说明：首轮我误以为 5m 整数判定在 `total=1 < min_samples=4` 时命中，属**误判**——`min_samples` 有 `or MIN_SAMPLES_DEFAULT` 兜底，该条不成立，已撤回。
  - **R7 二次自查（16:02，自己写的派生字段引入的新矛盾）**: 用受控注入复现「同一响应内三字段」时发现 `breaker.state=closed`、`breaker_verdict=half_open` 并存——比原问题更糟。根因是 `breaker_verdict` 在循环里**另取一次** `get_breaker()`，而 `snap["breaker"]["state"]` 来自更早的 `snapshot_all()`；真实路由若在这两步之间推进状态，两者就不是同一时点。修法：`_breaker_verdict(breaker, snapshot_state)` 以**本响应已写入的 state** 为基准，只有它确为 `half_open` 时才可能判 `stale`。守卫 `test_snapshot_fields_consistent_within_one_response` 覆盖三场景（在途 half_open / 滞留 stale / snapshot-closed 但 breaker 已推进），并做过反向验证（改回旧写法 → C 场景变红 `assert 'open' == 'closed'`）。
  - 教训：派生字段本身也会创造新的「双口径」，凡是「同一响应内两个时点各读一次」的地方都要先问「这两个值是不是同一次读出来的」。
- **收口实测（2026-12-10 15:20–15:40）**: 后端全量 **5080 passed / 5 skipped / 0 failed**（1102s，第五次跑，**含 R7 补修全部代码**；第四次为 5078 passed，差 2 条 = R7 新增的两条后端守卫）；前端全量 **122 files / 877 passed**、`tsc --noEmit` 0（含 stale 与 pi 7 日守卫）。
  - 活栈口径自洽复算（15:26 重启后，6 provider）：当时写的不变量 `breaker 排除 ⟺ verdict ∉ {closed, stale}` **是错的**（R8 用 open-过期态证伪：那时 verdict=open 却被放行）—— 该版本该态尚未单独成标签，6/6 只是活栈恰好没采到 open-过期。**现行正确不变量**: `"breaker" in routing.reasons` ⟺ `breaker_verdict ∈ {open, half_open}`（标签值域 `closed/probing/stale` 表示放行）。`pi` 显示 `closed + 7 日降级 · 仍承接`（7 日 66.1%），外部 5 个 `degraded | 7 日失败 ≥20%`，0 console/page error，截图 `reviews/v0.10.0-e2e/r7-provider-panel-final.png`。
- **R8 复核后的三项阻塞修复（2026-12-10 16:10–16:30，R8 判 FR-6 不成立）**: `reviews/V0.10.0-ACCEPTANCE-R8.md` 用三条阻塞推翻「可收口」，逐条落地：
  1. **`verdict` 与 `routing` 各读一次 `would_allow()`（时点差可相反）** → `route_gate` 现在在**同一次** `would_allow()` 里同时产出排除原因与标签，快照侧直接透传，不再另算。标签值域扩充为 `closed` / `probing`(open 已过恢复期) / `stale`(half_open 滞留超时) 三「放行语气」+ `open` / `half_open` 两「拒绝语气」。五态实测不变量 `"breaker" in reasons` ⟺ `verdict ∈ {open, half_open}` **全部成立**（含 R8 指出的 open-过期反例，现标 `probing`）。
  2. **前端复刻阈值与 PRD 283 冲突** → 删前端 `DEGRADED_FAILURE_RATE` 与 `isPiSevenDayDegraded` 的阈值表达式；门禁返回 `routing.seven_day_degraded`，前端只做 `=== true` 透传；缺字段按未降级（少标不错标）。守卫 `前端不复刻阈值：7 日 32% 失败但后端未标降级 → 不显示`。
  3. **「无排除项时确实授予探针」无守卫（假守卫面）** → 新增 `test_route_gate_grants_probe_when_nothing_else_excludes`，双向断言（授予 → state=half_open；`consume_probe=False` → state 保持 open）。
  - **反向验证**: 删 `breaker.allow()` → 新守卫变红；改回前端阈值 → 前端 2 条守卫变红。**「改回各读一次 → 一致性守卫变红」这句不成立**（R8 增量复核实测该守卫仍 passed，因其时钟在测试内不推进，构造不出时点差）—— 已在本轮用 `test_route_gate_reads_breaker_once` 补上真正有判别力的守卫，见下条。
  - **实测**: 健康域 `test_provider_health_routing` **14 条中 1 failed**（R8 增量复核发现两处精确 dict 断言未随 `seven_day_degraded` 新字段更新，`test_route_gate_result_is_single_source_for_panel` 红）、`test_observability_llm_health` **6 passed**；前端面板 **13 passed**、`tsc` 0。**该轮并未全绿**，收口回归亦报 `2 failed, 5080 passed`；修复见下条。
- **R8 增量复核后的第二轮回改（2026-12-10 16:45–17:00，R8 判 FR-6 仍不成立）**: `reviews/V0.10.0-ACCEPTANCE-R8.md` 附录（357 行）新增四条，逐条落地：
  1. **两条指定测试是红的（B1）**：`test_route_gate_result_is_single_source_for_panel` / `test_health_returns_routing_verdict_from_route_gate` 的精确 dict 断言未含 `seven_day_degraded`。改为显式含该字段（不改成子集比较——精确比较才能同时锁住「不许偷偷多加字段」）。`route_gate` 异常分支补同构字段，否则前端 `=== true` 拿到 `undefined`，会让「降级可见」在异常时静默失效。
  2. **第六态：`route_gate` 内 state 与 `would_allow()` 两次读**（`state = breaker.state` 一次、`would_allow()` 再一次），两读之间一次 `trip()`/`reset()` 即可造出 `reasons=['breaker']` + `verdict='closed'`。修法：`CircuitBreaker.would_allow_with_state()` 在同一把锁内返回 `(state, allowable)`，门禁只读这一次。性质与 R7 教训同源——**派生字段自己再读一次，就又是一处判定**。
  3. **一致性守卫对「各读一次」无判别力**（假守卫面）：新增 `test_route_gate_reads_breaker_once`，用「两次读必给出互相矛盾组合」的假 breaker，并断言 `reads == 0`（门禁不得在原子读之外再碰 state / would_allow）。**反向验证：改回各读一次 → 该守卫变红（实测），恢复后转绿。**
  4. **死代码与门面冗余清理**（R5/R8 重复点名的观察池项，本轮一并收口）：删 `observability_llm_health._breaker_verdict`（展示路径早已不经它）与重名包装 `provider_stats_7d`；保留 `_stats_7d` 作为观测侧唯一入口。两条原测试改为直接调 `_breaker_label(*cb.would_allow_with_state())`。
  5. **阈值常量分叉风险**（R8 非阻塞 2）：`route_gate.DEGRADED_FAILURE_RATE` 与 `is_degraded` 默认参数因循环依赖无法共享符号，加守卫 `test_degraded_threshold_constant_has_one_value` 用 `inspect.signature` 锁死两者相等。
  6. **展示与判定口径的视觉不一致**（R8 非阻塞 5）：`windows["5m"].failure_rate` 是舍入值，4001/800 会显示「20.0%」而实际 19.995% 放行。不新增 `degraded_5m`（与 `"5m" in reasons` 完全冗余），改为面板加一行说明「百分比为四舍五入展示值，判定用整数计数」。
  7. **`probing` 无前端 tone**（R8 非阻塞 5 附带）：原落 `neutral` 灰，改为 `warn`——`probing`/`stale` 都是「正在试探」而非「已恢复」，用 ok 会误读成健康。
- **R9 独立复核后的第三轮回改（2026-12-10 17:25–17:40，单视角「回归是否真的被锁住」）**: `reviews/V0.10.0-ACCEPTANCE-R9.md` 判「FR-6 仍不成立」，三条都属**假守卫/未锁**，逐条补真守卫：
  1. **新原语 `would_allow_with_state()` 自身无守卫**（阻塞）：R9 把它内部改回「先读 `self.state` 再读 `self.would_allow()`」，全部 38 条仍全绿，且用竞态时钟可复现 `('closed', False)` —— 第六态可被重新引入。补 `test_would_allow_with_state_is_atomic`：用假 Lock（第一次 `__exit__` 时把状态推进为 open-未到期），断言「只进一次锁」+ 得到的对不得跨时点。**反向验证：原语改两次读 → 变红。**
  2. **一致性守卫仍是假守卫**（阻塞）：`test_snapshot_fields_consistent_within_one_response` 的时钟在单次快照内不推进，改回「展示侧自己再算一次」仍全绿。补 `test_snapshot_never_recomputes_label_from_breaker`，改从**来源**判别：构造 breaker 实际 `closed`、注入门禁却返回 `stale` 的场景——只有原样透传才得 stale，自算必得 closed。**反向验证：快照改自算 → 变红。** 原守卫注释补「判别力边界」段落，指明它锁语义不锁来源。
  3. **异常分支降级可见性静默失效**（阻塞）：`route_gate` 的 `except` 硬编码 `seven_day_degraded=False`，pi 真实降级遇 7 日聚合异常时「7 日降级 · 仍承接」徽标消失。修法：异常分支**单独重试一次** 7 日判定（`_retry_seven_day_degraded`），并加 `degraded_unknown=True` 标记置信度下降；快照同步透传该字段。守卫 `test_exception_branch_still_reports_seven_day_degraded`（两种情形：重试可得分真值 / 聚合彻底挂则为 False 且仍带 unknown）。**反向验证：改回硬编码 False → 变红。**
  4. **`probing` tone 无覆盖**：补前端 `breaker_verdict=probing → warn 语气` 一条，断言 `.badge.b-none`（warn 档）存在且无 `.badge.b-disc`（neutral 档）。**反向验证：删掉 `probing: 'warn'` → 变红（1 failed / 13 passed）。**
  - **第二次踩同一个坑并改法**：加 `degraded_unknown` 字段又让两处「精确 dict 断言」变红（本轮第三次）。改为**锁字段集合 + 逐字段值**（`set(routing) == {...}`），既能挡住「悄悄塞判定字段」，又不会每加一个展示字段就整轮变红。
  - **补：`degraded_unknown` 的展示消费**：该标记初版只被测试消费（前端没人看，等于没提示）。补前端中性徽标「降级判定不可用」+ `title` 说明「上述降级判定为 fallback，不作数」——异常路径是 fail-open，若不提示，用户会从一个**正在降级**的 pi 行上读到「一切正常」，比不显示更糟。守卫第 15 条。
  - **实测（第三轮）**: 三文件 **41 passed**；前端面板 **15 passed**；`ruff` All checks passed；`tsc --noEmit` 0；`generate_meta --check` 57/19/82/152/72/154 + 7/7 OK；`generate_agent_docs --check` OK。
  - **最终全量（代码冻结后）**: 后端 **5089 passed / 5 skipped / 0 failed**（483.71s）；前端 **122 files / 879 passed**；`ruff` All checks passed；`tsc --noEmit` 0。活栈（17:58 重启后）6 provider 不变量 **6/6**；浏览器 `/settings?cat=ai` 6 行、`pi` 为 `closed | 7 日降级 · 仍承接`、外部 5 行 `degraded | 7 日失败 ≥20%`、横幅与精度说明行在位，0 console/page error。
  - **R10 复核后的第四轮回改（2026-12-10 18:00）**: `reviews/V0.10.0-ACCEPTANCE-R10.md` 判「四条新守卫均有判别力：成立」，但指出**放宽断言带来的真回退**——`routing` 改为「字段集合 + 逐字段比较」后，`degraded_unknown` 只出现在集合断言里，**从未比较其值**；三个变异（正常分支默认值改 True / 快照丢弃透传 / 门禁正常分支谎报 True）全部 41 条全绿。修法：
    1. 两处断言补齐 `degraded_unknown` 的值比较（正常路径 `is False`）。
    2. `route_gate` **正常分支也显式给出** `degraded_unknown: False`，让两个分支字段集真正同构（此前正常分支根本没有该键，测试只能靠 `.get` 猜）。
    3. 新增 `test_snapshot_passes_through_degraded_unknown`，锁异常路径的透传。
  - **反向验证**: 5f（正常分支改 True）→ 2 failed；5b（快照改常量 False）→ 1 failed；恢复后 42 passed。
  - **R10 数字更正**: 第三轮实际新增 5 条守卫（后端 3 + 前端 2：probing tone 与 degraded_unknown 展示），非 4 条；现三文件 **42 passed**、前端面板 **15 passed**。
  - **测试噪音清理**: `test_exception_branch_still_reports_seven_day_degraded` 的「模拟 DB 抖动」注释与实际触发点不符（进 `except` 的直接原因是 `snapshot` 抛错），第二段 `calls["n"]=-100` 是死写。改为两个清晰情形并删除无效赋值。
## [DEV-0538] 2026-12-10 · v0.10.0 R1 验收阻塞回改：时区 / 对象链接 / K3 三态 / 7 日健康 / drill 打标

- **时间**: 2026-12-10 11:05
- **类型**: 验收回改（独立复核 R1 判 FR-1/5/6/7 不成立）
- **关联文件**: `backend/services/workbench_kpi_service.py`, `backend/repository/v1_knowledge_repo.py`, `backend/services/observability_llm_health.py`, `backend/services/ai_hub/gateway.py`, `backend/services/llm_pi_service.py`, `frontend/src/components/sentinel/work/DailyCockpit.tsx`, `frontend/src/components/v1/V1PrototypeKnowledgeView.tsx`, `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx`, `frontend/src/components/settings/ProviderHealthPanel.tsx`, `frontend/src/api/workbenchKpi.ts`, `frontend/src/components/sentinel/sentinel.css`, `scripts/drill_v089_c5.py`, `scripts/drill_v089_c6.py`, `scripts/drill_v090_v2.py`, 测试 10 个文件
- **问题描述**: R1 复核 5 条阻塞——① review_at 字符串比较在 +08:00 偏移下晚 8 小时；② 待复用计数与入口页不是同一集合且无对象链接；③ K3 面板未落账仍显示 `—`、缺端到端守卫与消融 `ordering_changed`；④ 健康面板 20% 路由承诺失实、pi 不进 ProviderHealth、无 7 日/P95；⑤ 产出边界告警的 c5 演练未设 `HOTSPOT_DRILL`。
- **实现思路**:
  - B1: 服务与 repo 两处改 `datetime(review_at) <= datetime(?)`，补 Z/+00:00/+08:00 混合偏移用例。
  - B2: daily 三列返回 `items`（id/title/url，最多 10）；`/knowledge/v1?due=1` 按 published + 语义时间过滤并显示过滤条；cockpit 渲染对象链接。
  - B3: 面板三态（未落账 / 无 boost / 正常）；新增真实 `instrument_job` 端到端守卫；固定池翻转对输出 `ordering_changed=True`。
  - B4: 健康端点增 `stats_7d`（`llm_usage_log` 聚合成功率/P95/最近错误，DB-only provider 也返回）；pi 记账补 `cost_usd=0` 与 ProviderHealth.record；gateway 路由按 5m 失败率 ≥20%（样本达 min_samples）排除；面板文案与实现对齐并展示 7 日/pi 本地通道。
  - B5: c5/c6/v090_v2 统一 `HOTSPOT_DRILL=1`，补 env 开/关时 `detail.drill` 断言。
- **核心变更**: 修复 5 条阻塞 + 顺带 N1/N2/N3/N5/N7/N8；新增 2 个后端测试文件、1 个前端纯函数测试；无新 router/job/迁移。
- **测试验证**:
  - 后端定向 6 文件：**76 passed**（workbench/advice/pi 记账/provider 路由/7 日健康/execution runner）。
  - 相关域回归：**361 passed / 4711 deselected**。
  - 前端全量：**122 files / 869 tests passed**；定向新增用例 20 passed；`tsc --noEmit` 0；`npm run build` 0。
  - `ruff check` 变更文件 All checks passed；`generate_meta --check` 57/19/82/151/72/154 + 7/7 文档 OK。
  - 活库复验（后端重启后）：10:59:59 `advice_auto_tick` 落 `meta_json.boost_applied=1`；`k3_boost(1)` = `latest 1 / sum 1 / runs_with_meta 1`；`/work` 面板由「未落账」转「1 / 近 7 天累计 1」。真实 pi 调用超时也落 `pi_bypass` 行（ok=0, error=timeout 60s, cost=0）。
  - 浏览器复验：cockpit 42/0/12、对象链接 6 条、`/knowledge/v1?due=1` 12 条与 cockpit 一致、健康面板 6 provider（含 pi 本地通道、7 日成功率/P95）、告警 55 行、0 console error。
- **潜在风险**:
  - gateway 路由新增 5m ≥20% 排除属行为变更：已有 3 条守卫，但可能让 pi 在抖动期更早 fallback；观察窗内需看 fallback 率。
  - pi 旁路与网关共享 `provider='pi'` 健康口径；7 日失败率 27.4% 会如实标 degraded（pi 仍可作 bypass 使用，不被路由门禁拦截）。
  - FR-7 的告警对象链接、critical 24h 升级、warn 7 日汇总、存量 critical 清理（R1 N6）本轮未做；后端全量 pytest 未跑。
  - R2 独立复验结论待回填。
## [DEV-0537] 2026-12-09 · v0.10.0 FR-1/5/6/7 纵切：今日三件事 / K3 落账 / pi 记账 / 告警闭环

- **时间**: 2026-12-09 23:55
- **类型**: 功能开发（v0.10.0 B1/B3 纵切）
- **关联模块**: `scheduler:advice-tick` · `services:workbench-kpi` · `services:llm-pi` · `services:execution-runner` · `frontend:work/settings`
- **关联文件**: `backend/scheduler/jobs/maintenance.py`, `backend/services/workbench_kpi_service.py`, `backend/api/workbench_kpi_api.py`, `backend/services/llm_pi_service.py`, `backend/services/execution_runner/runner.py`, `scripts/drill_v0810_t3.py`, `scripts/drill_v0811_t3.py`, `frontend/src/api/workbenchKpi.ts`, `frontend/src/api/alerts.ts`, `frontend/src/components/sentinel/work/DailyCockpit.tsx`, `frontend/src/components/settings/AlertsPanel.tsx`, `frontend/src/components/settings/ProviderHealthPanel.tsx`, `frontend/src/components/sentinel/WorkbenchPage.tsx`, `frontend/src/components/settings/SettingsPage.tsx`, `frontend/src/components/sentinel/sentinel.css`, 测试 6 个文件
- **问题描述**: PRD v0.10.0 的四个 P0/P1 缺口——① K3 落账断在 job 返回值（108 条 advice tick meta 全空、KPI 恒 null）；② /work 无「今日三件事」入口；③ pi 旁路调用不写 `llm_usage_log`，成本/健康不可见；④ 告警无前端闭环入口，演练与真实越界混排。
- **实现思路**:
  - FR-5 最小根因修复：`advice_auto_tick_job` 返回 `_run_advice_tick()` 的 dict；熔断路径补 `boost_applied=0`；异常返回 `errors=1` 让 `instrument_job` 落 `ok=False`（不再伪装成功）。
  - FR-1 不新增端点：在既有 `GET /api/v1/workbench/kpi` 响应追加 `daily` 字段（一列一 SQL：draft 情报 / approved 且无 run 的 action / review_at 到期的 published 知识）；前端 `/work` 顶部新增三列卡片，复用既有 `sn-*` 卡片语言。
  - FR-6：`llm_pi_service.call` 成功/失败均调 `ai_hub.usage.record_llm_call(provider="pi", task="pi_bypass")`；设置页 AI 区新增 ProviderHealthPanel（复用 `/api/observability/llm/health`）。
  - FR-7：越界告警 `detail.drill` 由 `HOTSPOT_DRILL` 环境变量标记（两个 drill 脚本已设置）；设置→定时任务区新增 AlertsPanel（复用 active/ack API），支持真实/演练过滤。
- **核心变更**: 新增 5 个前端组件/客户端与 4 个后端落点；无新 router / 新 job / 新迁移（架构数字不变）。
- **测试验证**:
  - 后端定向：`pytest {test_advice_auto_tick, test_workbench_kpi_api, test_llm_pi_accounting}` → **37 passed**（新增 3 条 K3 守卫 + 1 条 cockpit 计数 + 3 条 pi 记账）。
  - 前端：`vitest run` → **860 passed / 121 files**（基线 850/118，+10/+3）；`tsc --noEmit` 0；`npm run build` 0。
  - `ruff check` 变更文件 → All checks passed。
- **潜在风险**:
  - 未跑后端全量 pytest（上一基线 5045 passed / 5 skipped）；本批仅定向 37 passed。
  - 14 天观察窗、真实写 run、FR-2 队列 UI、FR-3 日节律取证、FR-4 adoption 端到端、FR-8/9/10 未在本批完成；E2E/验收结果见 `reviews/v0.10.0-e2e/` 与 `reviews/V0.10.0-ACCEPTANCE.md`。
  - `daily` 三列中「待执行」以「approved 且无任何 run」为口径，失败/取消 run 也算已执行；若需重试语义，后续单列。
## [DEV-0536] 2026-12-09 · HN 归属稳定性：写库层归属单调守卫

- **时间**: 2026-12-09 22:10
- **类型**: Bug修复（跨批归属降级 + 存量数据回填）
- **关联模块**: `repository:hotspot-upsert` · `domain:enums` · `collectors:attribution`
- **关联文件**: `backend/repository/hotspot_upsert.py`(新), `backend/repository/hotspot_repo.py`, `backend/domain/enums.py`, `backend/collectors/attribution.py`, `backend/tests/test_hotspot_repo.py`
- **问题描述**: DEV-0534 的归属裁决只在**批次内**生效。但同一 `hn:item:{sid}` 会被三条链路（TECH 的 `HNCollector` / `TechCollector`，AI 的 `AICollector`）重复采集，而单源调度（`source_scheduler.tick` → `run_one_source`）与部分采集失败会把同一 id 拆成多次 upsert；SQL `ON CONFLICT ... DO UPDATE` 是 latest-wins，后写的低优先级归属就把高优先级降级覆盖（复现实测：批次选 TECH → 单源 AI 重采后变回 AI）。DEV-0534 定的规则（TECH > AI，有测试锁死）在跨批路径上没有执行点，属规则落地不完整。
- **实现思路**: 把"归属优先级"变成**写库层不变量**而不是调用方约定。
  - 优先级表单一定义在 `backend.domain.enums.CATEGORY_PRIORITY`（枚举键），`collectors.attribution` 改为再导出，杜绝两处各写一份的静默漂移；
  - UPSERT 的 `category` 列改成 `CASE WHEN ? >= ? THEN excluded.category ELSE hotspots.category END`，只升不降；其余列仍是 latest-wins（标题/摘要/分数照常刷新）；
  - 守卫的"当前行优先级"分母同时包含**库内既有**与**本批已写入**，因此同一批里"先 TECH 后 AI"也不会降级（正常路径已由 `resolve_attribution` 归并，这里是兜底）；
- **核心变更**:
  - `hotspot_upsert.py`(新, 132 行): `UPSERT_SQL` + `build_url_to_id()` + `load_existing_priority()` + `priority_params()`。写入 SQL 与守卫计划整体从 `hotspot_repo.py` 迁出 —— 后者已登记在行数基线（只减不增），新增带注释的 UPSERT 语句若不外移会让 1578 上限爆掉（实测 1618 行）。
  - `hotspot_repo.upsert_many`: 改为调用上述四个函数；参数从 17 列扩到 17 + 2 个守卫占位。
  - `domain/enums.py`: 新增 `CATEGORY_PRIORITY`（枚举键，8 个分类全覆盖）+ `category_priority(str)` 查表函数（未知值 → 0）。
  - `collectors/attribution.py`: `CATEGORY_PRIORITY` 改为从 domain 层再导出，规则与写库守卫共用同一张表。
  - **不做存量回填（设计决定）**: 曾起草迁移 158（把 `hn:item:% + category='ai' + HN 来源名` 的行统一改回 tech），复核时判定**不成立**：AI 分类的 HN 源（`hnrss.org/newest` + `ai` 关键词白名单）产出的 `ai` 行是**真实的 AI 资讯**，而 TECH 的两条链路覆盖的是 topstories / frontpage 榜单——同一篇只在 AI 流里出现的条目，库里没有任何「TECH 也采到它」的证据，回填等于凭空改归属。故只保留写库守卫：新采集按规则收敛，历史行保持原样（无证据不动）。
- **测试验证**:
  - `pytest backend/tests/test_hotspot_repo.py` → 新增 4 条：降级被拦 / 升级放行 / 同分类照常更新 / 同批"先高后低"不降级
  - 区分力验证: 把 `hotspot_repo.py` 切回 HEAD 版跑新守卫 → `test_recollect_cannot_downgrade_category` **FAILED**（旧实现确实降级），恢复后 passed
  - `pytest {test_hotspot_repo, test_hotspot_url_dedup, test_large_file_guard, test_dev0534, test_collection_service}` → **67 passed**
  - `ruff check backend/` → All checks passed
  - `python scripts/generate_meta.py --check` → 7/7 OK（迁移数保持 157，无新增迁移）
  - 行数: `hotspot_repo.py` 1618 → **1548**（登记上限 1578，已回落）; `hotspot_upsert.py` 132
  - 全量 `pytest backend/tests/ -q --ignore='*_smoke.py' -p no:randomly` → **5045 passed / 5 skipped / 0 failed @924.7s**（基线 5033 → +12：新增加固守卫；B-0538/0539 两轮回改期间出现过的 `test_generate_meta` 154 vs 155、`test_migration_158_*`、`test_favorites` 偶发 error 均为**中间态/并发干扰**，终态全绿）
- **B-0538 复核回改（同日 22:30）**: reviewer 指出的唯一 P2 —— `catchup sources_attempted` 仍按声明池计，包含 `renderer=disabled`(16) / arXiv 轮转窗口外(11) / info_filter deny / 同端点去重 / cadence 未到期等**本轮未出网**的源；终态公式 `succeeded < attempted - skipped` 恒成立 → 生产历史 442 partial / 0 success。改为按 collector 实际产出的 `SourceResult` 去重计数（`dispatched_total`），终态前用 `attempted = dispatched + skipped` 覆盖预计值。新增守卫 `test_attempted_denominator_uses_dispatched_sources`（声明池 20 / 实抓 1 → attempted=1 且 status=success），旧实现实测 FAILED。复验：`test_catchup_phase9.py` 13 passed；受影响 5 文件 73 passed。
- **B-0539 复核回改（同日 22:55）**: 两条 P2 + 两条 P3 收口。
  - **P2-a 落败候选能隐藏赢家行**: `is_hidden` 原先无条件采纳 `excluded.is_hidden`，TECH 行 + AI 候选（带 `semantic_reject`）时分类被守住、行却仍被隐藏。改为落败候选（新值优先级低于当前行）不注入自己的 `is_hidden`；`gate_status='rejected'` 与既有 `semantic_reject` 的保护语义原样保留。守卫参数 2 → 4（`(新,当前)` ×2，依次给 `is_hidden`/`category`）。新增两条反向守卫，旧实现实测 FAILED。
  - **P2-b / 迁移 158 撤除（设计决定）**: 复核指出白名单漏 2 行（Schneier / WSJ，source 被作者门禁改写）；更根本的是**回填前提不成立** —— AI 分类的 HN 源是 `hnrss.org/newest` + `ai` 关键词白名单，产出的 `ai` 行是真实 AI 资讯，TECH 两条链路覆盖 topstories/frontpage 榜单，库里没有「TECH 也采到它」的证据。故删除迁移 158（迁移数回落 154）+ 对应测试，存量不一致作为 N9 遗留写入风险段。
  - **P3**: `category_priority` 支持枚举入参（旧实现 `str(Category.AI)` → 静默返回 0）；`upsert_many` docstring 改为说明两道守卫。
  - 复验: `test_hotspot_repo.py` **27 passed**；`{generate_meta, large_file_guard, hotspot_url_dedup, dev0534}` **60 passed**；`ruff` All checks passed；`hotspot_repo.py` 1555 ≤ 1578。
- **潜在风险**:
  - 守卫只锁 `category`，不锁 `source`。`source` 仍 latest-wins，因此同一篇 HN 的来源名可能随最后写入方变化（`HackerNews` ↔ `HN Front Page`）；这是有意的——来源反映"最近一次采到它的通道"，而分类是归属结论。
  - 若将来某个 collector 需要**刻意**把分类降级（例如人工重归类），`upsert_many` 这条路径会拦住；需要走单独的 `SET category` 治理动作（当前仓内无此路径）。
  - 存量不一致仍存在：生产库当前同一 `source='HackerNews'` 有 `tech` 与 `ai` 两种分类并存。它们多数是「只在 AI 流出现、未进 TECH 榜单」的条目，按规则本可保留 ai；但用户若按分类筛选会看到同一来源跨两类。彻底统一需要「同 URL 跨批去重时保留最高优先级」的 dedup/upsert 语义改造（即 N9），属独立批。
  - 已知未修: 跨批同 URL 但不同 id 的归属冻结（N9），属 dedup/upsert 语义，仍按独立批处理。
## [DEV-0535] 2026-12-09 · B-0534 复核回改：声明池自噬 / 手工源唯一归属 / PATCH 复活


- **时间**: 2026-12-09 13:35
- **类型**: Bug修复（P1 回归回改 + 既存缺陷收口）
- **关联模块**: `collectors:declared-pool` · `collectors:source-index` · `services:collection-pipeline` · `api:source-system`
- **关联文件**: `backend/collectors/{declared_pool,source_index,base,paper_sources,arxiv_paper_collector}.py`, `backend/services/{collection_pipeline,source_activation_service}.py`(后者新), `backend/api/source_system_api.py`, `backend/tests/{test_dev0535_declared_pool_and_primary_owner,test_source_system_api}.py`
- **问题描述**（四条，均来自 `reviews/B-0534.md`）:
  1. **P1-N3 声明池自噬**：`self.sources` 同时是「声明池」与「本轮抓取集」。`collect()` 每轮用表装载结果覆盖它，而归属白名单 / 常量回填 / renderer 查找又拿它当"我拥有哪些源"。某轮装载返回 `[]`（paper 行全 cadence 未到期）就清空白名单 → 下一轮起永久 0 源。实测 `OpenAlex` tick2 起 `sources=0`，PAPER 5 provider 整类停摆。
  2. **P2-N4 手工源重复抓取**：`inject_custom_sources` 对同分类每个 collector 都 append，且直接改类常量 list。SECURITY(2)/FINANCE(2)/TECH(5) 把同一手工 URL 各抓一遍，`crawler_runs` 写双份、健康度互相污染。
  3. **P2-N5 paper 窗口吞手工源**：arXiv 轮转窗口用"名字在窗口内"过滤全部装载行，表驱动的手工 paper 源被静默丢弃。
  4. **P2-N6 PATCH 假开**：迁移 157 把 wechat 行置 `disabled`+`enabled=0`；`PATCH /api/sources/system` 只改 enabled，采集器终态闸仍永久跳过 → 开关是开的、永远不抓。
- **实现思路**: 先把「声明池」与「抓取集」拆成两份状态（`DeclaredPoolMixin`：外部赋值刷新 `_declared_pool`，`collect()` 内部改写走 `_set_fetch_sources` 只动抓取集）。白名单/回填/renderer 一律改锚声明池，自噬从根上消失。手工源归属改成确定性规则「该分类主 collector 独家认领」（`source_index.build_primary_by_category` 按 `COLLECTOR_CLASSES` 声明序，与 CollectionService 注册序一致），且注入写实例副本不污染类常量。paper 窗口改为只过滤自身领域源。PATCH 复活语义抽到 `source_activation_service`：`disabled`/`retired` → `grace`（清失败计数/cooldown），`dead` 仍只走每日探活漏斗。
- **核心变更**:
  - `declared_pool.py`(新): `DeclaredPoolMixin` — `sources` 赋值同步声明池快照；`_set_fetch_sources` 只改抓取集。
  - `base.py`: 继承 mixin；`collect()` 三处 `self.sources =` 改 `_set_fetch_sources`；`by_name`/renderer/回填/出口白名单改读 `_declared_sources()`；主归属与兄弟认领判定委托 `source_index`（780 行，回到阈值内）。
  - `source_index.py`: 新增 `build_primary_by_category` / `claimed_by_sibling` / `is_primary_for_category`；主归属只对 `COLLECTOR_CLASSES` 内登记的类生效（测试替身不参与）。
  - `paper_sources.py`: 删除二次白名单过滤（基类统一做，且原实现就是自噬点）。
  - `arxiv_paper_collector.py`: 窗口只过滤 `PAPER_SOURCES` 自身领域名，其余行透传。
  - `collection_pipeline.inject_custom_sources`: 只注入主 collector；`c.sources = list(常量) + extra` 写实例副本。
  - `source_activation_service.py`(新) + `source_system_api.py`: PATCH 开启时同步 status → grace，响应新增 `revived`；API 文件 154 → 118 行（回到 150 行治理内）。
  - **B-0535 复核回改（同日）**: `declared_pool.py` 新增 `_sync_custom_sources()` —— 以「上次注入前的声明池」为基准幂等同步（先剔除上轮注入 URL 再追加本次 `extra`，`extra==[]` 即撤销），替换 `inject_custom_sources` 里以 `c.sources`（上轮抓取集）为基准的重建；`catchup_service.py` 的 save / restore / 过滤 / 计数全部改走 `_declared_of()`（声明池优先，MagicMock 测试替身回退 `sources`）；`run_single_source` 的 collector 归属查找改用声明池（否则未到期轮会错配到首个 collector）；`BaseCollector.__init__` 调 `_init_declared_pool()` 落实例副本，杜绝就地 `append` 污染类常量。
  - `test_source_system_api.py`: 原精确相等断言随 `revived` 字段更新；新增 2 条复活/死源守卫。
  - `test_dev0535_...py`(新, 12 条): paper 三 tick 恢复 / 声明池独立 / 手工源主归属 / 类常量不被污染 / paper 窗口透传 / grace 态进轮转 / 禁用后立刻停抓 / 多轮不堆积 / catchup 备份走声明池 / 同 URL 不误删既有源 / 同 URL 不双抓 / dead 排除集生效。
  - **B-0536 复核回改**: `_sync_custom_sources` 改为「基线池 + (name,url) 身份键去重追加」（旧实现按裸 URL 差集，会误删同 URL 既有源并造成同 URL 双抓）；新增 `_set_exclusions()` 显式排除集供 catchup dead 过滤（旧做法从声明池删名字会被出口规则重新纳入，过滤无效），catchup `finally` 清空。3 条新守卫已验证在旧实现上 FAILED。
  - **B-0537 复核回改**（同日 20:40）: 三条 P1 收敛到**同一个函数** `declared_pool._finalize_fetch_sources()` —— 排除集与同端点去重都必须作用在「最终抓取集」上，因为 registry 出口无法覆盖常量回退路径（生产 `ai_security` 0 表行 + 2 个 dead 源，死源仍每轮被采）。去重从声明池彻底移除（放声明池会误删合法共用入口），`BaseCollector.collect()` 只在两条装载路径之后调一次收尾函数；`catchup_service._attempted()` 按声明池扣除排除名计数。
  - **去重键口径（全量测试抓出的新回归）**: 初版按展示用 `url` 去重，把 arXiv 14 个领域源共用的 `https://arxiv.org/` 当成重复，一轮只剩 1 个领域 → `test_rotation_two_rounds_pick_different_domains` 变红。改为 `rss_url > api_url > url` 的**真实端点**键，与 `fetch_source` 的 rss → json → html 分支顺序一致。新增守卫 `test_fetch_dedup_uses_real_endpoint_not_display_url`，旧口径实测 `kept=['AI']`（有区分力）。
  - 顺手把收尾逻辑从 `base.py` 迁出（809 → 786 行，回到 800 阈值内），`large_file_guard` 随之变绿。
- **测试验证**:
  - `pytest backend/tests/test_dev0535_declared_pool_and_primary_owner.py` → **16 passed**
  - `pytest backend/tests/test_catchup_phase9.py` → **12 passed**（新增 1 条真实 catchup 声明池守卫）
  - `pytest backend/tests/test_source_system_api.py` → **8 passed**
  - 受影响范围定向回归（crawler_sources / collectors / collection_service / pipeline_p1 / arxiv / catchup / dev0534 / source_system_api / dev0535）→ **124 passed**；`arxiv + dev0535 + large_file_guard` → **31 passed**
  - `ruff check backend/` → All checks passed
  - `python scripts/generate_meta.py --check` → 7/7 OK（jobs 57 / collectors 19 / routers 82 / services 151 / core_routers 72 / migrations 154）
  - 行数：`base.py` 786（≤800）· `declared_pool.py` 174 · `source_system_api.py` 118（≤150）
  - 全量 `pytest backend/tests/ -q --ignore='*_smoke.py' -p no:randomly` → **5037 passed / 5 skipped / 0 failed @1148.2s**（B-0536 轮 5030 → +7；B-0537 轮曾出现 5034 passed / 2 failed 的 arXiv 与 line-guard 回归，本轮回改后归零）
- **潜在风险**:
  - 主归属规则改变手工源落点：SECURITY 手工源从此只由 SecurityCollector 抓（原先 GDELT 也抓）。若将来希望手工源绑定次 collector，需在 `custom_sources` 增加目标 collector 字段（当前 schema 无此列）。
  - `PATCH` 复活固定落 `grace` 而非 `active`：源需 3 轮真实产出才升 active，UI 上会显示"恢复中"；这是刻意设计（不把未验证源标成健康）。
  - `dead` 源仍无法经 PATCH 复活（只走 03:00/03:30 探活）；若 owner 需要手工强制复活，需另开"强制复活"审计动作。
  - 声明池快照在 `__setattr__` 中生成：若某子类在 `__init__` 之前依赖 `_declared_pool` 会读不到，当前无此用法。
  - `_baseline_pool` 取自实例初始化时的类常量。若某个 collector 在运行期**刻意**改类常量（当前全仓无此用法），基线不会跟着变；这比「按 URL 差集」安全，但需要新增长期源时改常量并重建实例。
  - 手工源与既有源**完全同端点**（rss_url/api_url/url 逐级取到的值相等）时，本轮只抓一次（先出现的源胜出）；声明池两条都保留，归属不受影响。若两者需要分别抓取，必须在端点上区分（arXiv 14 领域即共用展示页、靠 `rss_url` 区分，属正确形态）。
  - N9（跨批同 URL 归属冻结）未修，属 dedup/upsert 语义变更，独立批处理。
## [DEV-0534] 2026-12-09 · 微信通道放弃 + 潜伏缺陷/旧问题修复 + HN 归属确定性

- **时间**: 2026-12-09 08:30
- **类型**: 重构（通道退役）+ Bug修复（has_cat 矛盾态 / GDELT 重复抓取 / HN 归属漂移）
- **关联模块**: `collectors:wechat` · `collectors:registry` · `collectors:attribution` · `crawler_sources:migration`
- **关联文件**: `backend/collectors/{base,fetchers,sogou_search,item_builder,source_index,attribution}.py`, `backend/collectors/{security,ai,finance,tech,startup}_collector.py`, `backend/services/{collection_service,collection_pipeline}.py`, `backend/scripts/seed_crawler_sources.py`, `backend/repository/migrations/157_retire_wechat_channel_residuals.sql`(新), `backend/tests/{test_crawler_sources,test_pipeline_p1_fix,test_collectors,test_collection_service}.py`(改), `backend/tests/test_dev0534_wechat_retire_attribution.py`(新 19 用例)
- **问题描述**（四项，均有实测复现）:
  1. **微信通道已死但仍在轮转**：`renderer="wechat"` 共 **30** 源（security 11 含同名 wechat 版「安全内参」/ ai 6 / finance 5 / tech 5 / startup 3），全部走搜狗微信镜像；`fetch_weixin_html` 对微步在线/绿盟/360 实测一律返回 0 字节。通道不可用，但常量仍保留；迁移 155 只标停了 security+ai 的 17 条，finance/tech/startup 的 13 条仍在轮转，每轮产生空跑失败记录，页数统计失真。
  2. **has_cat 潜伏缺陷**：`_load_sources_from_registry` 用 `(status IS NULL OR status != 'disabled')` 判「分类已注册」。`disabled + enabled=1` 矛盾态会被判否 → 回退类常量 → 常量同名源被复活重抓。生产库当前 0 行，但「只改 status 不改 enabled」的治理动作会被静默绕过。
  3. **GDELT 重复抓取 + 解析器错配（旧问题）**：`GDELTCollector.category=SECURITY` 继承基类按 category 装载，拿到 `SecurityCollector` 全部 9 条表行，与 SecurityCollector 各抓一遍；GDELT 的 `_parse_json` 只认 `{"articles":[...]}`，接到 secrss dict / WP list 必失败，源健康度记到错误 collector。同类问题存在于 TECH 5 / FINANCE 2 / PAPER 6 个 collector（仓内 `PaperProviderMixin` 早已有 name 白名单解法，只覆盖 paper）。
  4. **HN 三链路归属漂移**：HNCollector(topstories) / TechCollector(hnrss frontpage) / AICollector(hnrss newest) 同一篇产出同一 `hn:item:{sid}`，`upsert_many` 是 latest-wins，`asyncio.gather` 完成顺序不定 → 同一文的 category/source 每轮在 TECH 与 AI 间随机漂移。
- **实现思路**: (1) 通道放弃 = 删入口而非留桩——`fetch_source` 删 wechat/sogou 路由、删 `_fetch_wechat_source` / `_fetch_sogou_source`（净减 214 行），`sogou_search` 只留「恒返 None/[] 且不发请求」的退役桩 + 解析器（复活可复���、现有单测仍锚定）；(2) has_cat 改 `enabled=1 OR status NOT IN (disabled,retired,dead)`，同时兼顾「121 整类采集死」「用户全禁用→[]」「矛盾态不复活」三条契约；(3) 源归属隔离放进 `_load_sources_from_registry` 末尾，判据是「被**同 category 的兄弟** collector 常量认领」而不是「不在我的常量里」——后者会误删用户手工加的源；(4) 新增 `attribution.resolve_attribution`，在 upsert 前对整批同 id 候选按 `CATEGORY_PRIORITY → score → source 字典序` 选唯一赢家，输入顺序无关。
- **核心变更**:
  - `fetchers.py`: 删 wechat/sogou 两条抓取路径（HEAD 1043 → 817 行，同时把 `test_large_file_guard` 登记从 1043 **下调到 818**）；`no_fetchable_url` 守卫不再豁免 wechat。
  - `base.py`: has_cat 口径修正（**复核 P1-N1 回改**：解耦「分类有无行」与「有无可轮转行」—— 只看 `all_rows` 是否为空判注册，末态行全 `disabled+enabled=0` 才按 121 语义回退，全 retired/dead 返回 `[]` 不复活）；`_load_sources_from_registry` 末尾加归属隔离；renderer/owner 索引拆到新模块 `source_index.py`（base 752 行，回到 800 阈值内），类属性 cache 与 patch 点不变。
  - `attribution.py`(新) + `source_index.py`(新): 归属裁决 + 源索引。`_descending_name` **复核 P1-N2 回改**：旧 `chr(0xFFFF-ord)` 对非 BMP（emoji / CJK 扩展）抛 ValueError 炸掉整个 `run_once`；改为 `tuple(-ord)` + 尾部 0 哨兵，任意码点安全且严格符合「字典序较小者胜」。
  - `sogou_search.py`: 删 HTTP 抓取与 `_fetch_html`，保留解析器；fetch/search 改为退役桩（HEAD 667 → 532 行）。
  - 5 个 collector 常量摘除 **30** 个 wechat 源（HEAD 实测：security 11 / ai 6 / finance 5 / tech 5 / startup 3）。
  - `item_builder.py`: 删 wechat 专用时效分支。
  - `seed_crawler_sources.py`: 空 URL 守卫不再豁免 wechat/sogou。
  - `collection_service.py` / `collection_pipeline.py`: 两条 upsert 路径（run_once / run_category）都接 `resolve_attribution`；**同时把 `report.total` 从「各 collector 产出之和」改为「归属合并后的真实条数」**——否则合并会把 total 虚高，`/api/refresh` 的 total 与 catchup 的 `items_ingested` 和真实入库数不符（复核视角自检发现并修复）。
  - 迁移 157: 按精确 name 名单停用残留 wechat 行 + 补 `media_kind='wechat'` + 归档 `(搜狗)` 旧行；全部 UPDATE 带状态守卫、notes 带 LIKE 守卫（幂等）。
- **测试验证**:
  - `pytest backend/tests/test_dev0534_wechat_retire_attribution.py` → **24 passed**（微信常量清零 / 入口已删 / 退役桩不联网 / 迁移 157 停 finance + 幂等 + 不误伤 / has_cat 矛盾态不复活 + 121 语义 + 全禁用→[] + **全 retired/dead→[]（P1-N1 守卫）** / GDELT 与 TECH 五 collector 归属隔离 + 手工源不被误删 / 归属裁决顺序无关 + 6 排列同一赢家 + TECH>AI + SECURITY>TECH + **emoji 源名不崩溃（P1-N2 守卫）** + **前缀 tie-break 取短者**）
  - `pytest backend/tests/{test_crawler_sources,test_pipeline_p1_fix,test_collectors,test_collection_service,test_large_file_guard}.py` → 全绿（含新增 `test_run_once_resolves_cross_collector_attribution`）
  - `ruff check backend/` → All checks passed
  - `python scripts/generate_meta.py --check` → 7/7 OK（--fix 顺带回写 migrations 154 / routers 82 / jobs 57 / services 150 / core_routers 72）
  - 全量 `pytest backend/tests/ -q --ignore=*_smoke.py`（排除 5 个联网 smoke）→ **5013 passed / 5 skipped / 0 failed @906.8s**（基线 4993 → +20，本批新增 19 守卫用例 + 1 归属裁决用例，无回归）
- **潜在风险**:
  - 归属裁决会**减少** `report.total`（同 id 多候选合并为 1），`/api/refresh` 的 total 口径随之变化——属预期（反映真实入库条数），但历史对比数字会跳变。已把 total 计算点改到合并之后，保证「报告 total == upsert 条数」。
  - 归属裁决只在 upsert 前生效；若某篇文章此前已以 AI 分类入库，后续 TRAFFIC 才含 TECH 候选且同 id，则整行按赢家覆盖（latest-wins 语义保留，仅「同批内」确定性）。
  - `sogou_search` 解析器保留但无运行时消费者；若日后误把 wechat 源加回常量，`fetch_source` 会直接走 `no_fetchable_url` 干净失败（不会静默抓 0 字节），属有意的 fail-loud。
  - 迁移 157 按 name 名单停源，与 155 同类风险：若将来有同名可用源（非微信），会被误停——名单已在 SQL 注释逐条列出，新增同名前须先改迁移口径。
## [DEV-0533] 2026-12-08 · 信源覆盖按附件补齐 + 两条静默丢源链路修复

- **时间**: 2026-12-08 20:05
- **类型**: 功能开发（补源）+ Bug修复（seed 漏写 api_url / 同名源劫持 / 上游时间格式漂移）
- **关联模块**: `crawler_sources:seed` · `security_collector:json` · `tech_collector:rss` · `publisher_registry:nsfocus`
- **关联文件**: `backend/collectors/security_collector.py`, `backend/collectors/tech_collector.py`, `backend/collectors/base.py`, `backend/scripts/seed_crawler_sources.py`, `backend/quality/publisher_registry.py`, `backend/repository/migrations/155_source_coverage_wechat_retire.sql`(前批新), `backend/repository/migrations/156_restore_secrss_json_source.sql`(新), `backend/tests/test_crawler_sources.py`
- **问题描述**: 以附件《安全资讯日报 2026-12-08》（13 条正文 + 11 条监管情报）为覆盖率基准逐条比对，发现三类问题：
  1. **信源缺失**：附件第 5/6 条来自 Check Point Blog / Research，第 7~13 条来自 Hacker News Front Page，第 1 条来自绿盟科技 CERT —— 三者在本仓均无可用源（Check Point 完全无条目；HN 只有 topstories/newest 两个口径；绿盟仅官网空壳）。
  2. **seed 漏写 `api_url`**：055 建表就有该列，但 `seed_crawler_sources.py` 的 INSERT 一直没有它。凡是 `renderer="json"` 的源（安全内参 / AIhot）一旦切表驱动，`_fetch_json_source` 拿不到端点，只能 fallback 到 url 首页解析，必然失败。这是「配置看着对、运行必失败」的静默缺陷。
  3. **同名源 + 按名字批量停源误杀**：「安全内参」在 `SECURITY_SOURCES` 里定义两次 —— JSON API 版（`secrss.com/api/articles`，score 80）与 wechat 版（score 83）同名。复核更正（此前记录了错误因果）：seed 去重是「先出现者胜出」（`if prev is None or (enabled and not prev['enabled'])`），两条都 enabled 时**落库的是 JSON 条目**（priority=80 可印证，若 wechat 胜出应为 83），但该条目当时没有 `api_url` 列写入、`kind` 被错标 html。前批迁移 155 按 **name 名单** 批量停用「微信通道」，把这条**可用的 JSON 源**一并停掉（且误标 `media_kind='wechat'`）。真正的问题是「按名字批量治理 + 同名多形态」，不是「wechat 劫持」。
  4. **上游时间格式漂移**：secrss 的 `published_at` 已从 Shanghai naive（`2026-07-31 18:32:00`）改成 ISO-8601 UTC（`2026-12-08T09:41:21.000000Z`）。旧解析只认前者，20 条全部 `published_at=None`，被 `item_builder` 的「无发布时间即拒收」整批丢弃。
- **实现思路**: 以「附件信源清单 = 验收清单」为准做定向补齐，只补有实测可抓通道的源，不为凑数量硬接不可抓站点。
  - 绿盟：官网 `nsfocus.com` 是 JS 空壳（466B），但官方技术博客 `blog.nsfocus.net` 暴露 WordPress REST（200 / 10 条，含 GeoServer、vCenter 漏洞通告），与附件 CERT 口径同源 → 走 `renderer=json`，不复用脆弱 HTML 列表解析。
  - HN Front Page：既有两条 HN 线分别是 Firebase topstories（TECH）与 hnrss newest（AI），都不产出「首页榜」口径 → 单列一个新源，不动既有语义。
  - 安全内参：删除重复的 wechat 别名，保留唯一 JSON 定义；解析器改为「带时区后缀走通用 ISO 解析，naive 才按 +08:00 解释」，同时兼容新旧两种上游格式。
  - seed：补 `api_url` 列与 `kind=json` 判定（同时带 `rss_url` 的 AIhot 仍标 rss，因为 RSS 分支优先，标 json 反而失真）。
- **核心变更**:
  - `security_collector.py`: 新增 `Check Point Blog`(82) / `Check Point Research`(84) / `绿盟科技博客`(80)；删除重复的「安全内参」wechat 条目；`_parse_json` 改为按响应类型分发（list → WordPress，dict → secrss），`_parse_secrss` 兼容 ISO-Z 与 legacy naive，新增 `_parse_wordpress_posts`。
  - `tech_collector.py`: 新增 `Hacker News: Front Page`（`hnrss.org/frontpage`, 72）。
  - `seed_crawler_sources.py`: INSERT 补 `api_url` 列；`kind` 增加 json 分支。
  - `publisher_registry.py`: 新增 `checkpoint.com` / `blog.checkpoint.com` / `research.checkpoint.com` / `blog.nsfocus.net` 映射，使企业博客、研究博客、官网企业站三者可区分。
  - `tech_collector.py` + `fetchers.py`: 新增 `Hacker News: Front Page` 时发现同批入库重复 —— 该源与 `HNCollector` 会抓同一篇 HN 文章（实测重叠 2~14 条），前者 id=URL 指纹、后者 id=`hn:item:{sid}`，而 `upsert_many` 的 URL 复用只查批次**开始前**的库内快照，批内两条都按自身 id 插入 → 同 URL 两行。修法：RSS 抓取把 `<guid>` 透传为 `raw["guid"]`，新增 `_rss_native_id` 钩子（默认 None），TechCollector 对 HN 系源从 guid 提取 story id 复用 `hn:item:{sid}`。临时库实测：修前 2 组重复（29 行 / 27 唯一 URL），修后 0 组（26 行 / 26 唯一）。
  - `base.py`: 注册表合并语义修正 —— 表内启用行优先，但「常量启用且无法入表」的源（wechat/sogou 无 url，被 seed 守卫按设计排除）必须回填；`retired`/`disabled`/`dead` 三类终态都不复活。此前 `self.sources = registry` 整体覆盖，导致安全类 21 个启用源里只有 5 个在跑。
  - `base.py` 复核修正（本批引入的 2 个 P1，独立 reviewer 发现）: ①回填分支漏 `status='dead'` → 死源被复活（生产库命中 `finance:金十数据`），已并入 governed_off；②回填完全跳过 `_cadence_due` → 表行即使 cadence 未到期也被常量补回重抓（实测 55/55 enabled 行全部重抓），改为「有 URL 但被节奏/终态跳过的名字记入 blocked_names 不回填，只有 url/feed/api 全空才回填」。`has_cat` 排除 disabled 的既有语义**保留不动** —— 那是 migration 121 （YouTube×2 disabled 落库导致 security 整类采集死）的修复，改动它会恢复更严重的 bug；其「全 disabled 分类回退常量」副作用已作为已知项记入代码注释（代价是 wechat 空跑，非误入库）。
  - `ai_collector.py` 复核修正: AI 分类 `HackerNews`（hnrss newest）与 TECH `Front Page` 会抓同一篇文章，前者走 URL 指纹 id、后者 `hn:item:{sid}` → 跨分类同 URL 双行（实测稳定 2 行）。补同款 `_rss_native_id`，两边统一原生 id。
  - `migrations/156`: 把被 155 误杀的「安全内参」行纠正为 JSON 源并重新启用。只改 `name='安全内参'` 一行；`notes` 追加加了「未追加过」守卫，手动重跑 3 次长度不变（复核指出原版每次追加，生产仅靠 `schema_version` 单次执行兜底）。
  - `security_collector._parse_json` 复核修正: 原「list→WP / 其余→secrss」两分支在结构漂移时静默返回 []（secrss 改返回 list 会被当 WP 全丢；WP 返回错误 dict 会被当 secrss 全丢），健康机只看到「无产出」。改为严格校验 list 必须有 `link`、dict 必须有 `data`，否则抛 ValueError → `_fetch_json_source` 记 `parse_error`（可见错误）。
- **测试验证**:
  - `test_crawler_sources.py` 用例 10 → **24**（本批新增 16：Check Point×2、seed api_url、安全内参唯一定义、ISO-Z、legacy naive、WordPress、绿盟发布者、HN TECH 原生 ID、RSS guid 钩子、AI 原生 ID、回填 respect cadence+dead、回填覆盖 url-less wechat、JSON 结构漂移抛错 等）
  - `pytest backend/tests/test_crawler_sources.py backend/tests/test_collectors.py backend/tests/test_hn_collector.py -q` → **46 passed**
  - 全量 `pytest backend/tests/ -q`（`--ignore` 5 个联网 smoke：`test_e2e_real_pipeline` / `test_real_sources_smoke` / `test_live_ai_smoke` / `test_collector_network_smoke` / `test_network_integration`）→ **4984 passed / 5 skipped / 0 failed** @827s（首轮，HN 去重与复核修正**之前**）
  - 受影响面回归 `pytest -k "collector or crawl or rss or source or hotspot_repo or collection"` → **631 passed / 4360 deselected**（首轮修法后）
  - `ruff check backend/collectors/ backend/tests/test_crawler_sources.py` → All checks passed；`scripts/generate_meta.py --check` → 7/7 OK（migrations 计数 153 = 真实 .sql 文件数，066–069 为历史缺口）
  - 真实抓取：`SecurityCollector().collect()` → 22 条（安全内参 20、Check Point Research 1、Check Point Blog 1）；逐源：FreeBuf 12、Check Point 各 1/raw 15 与 1/raw 10、绿盟博客 raw 20 但 0 入库（时效窗口，见风险）
  - **F5 两轮复核后终态全量**: `4993 passed / 5 skipped / 0 failed` @817s。第二轮复核新发现 1 条 P1（`retired + enabled=1` 被表行主循环纳入），已修：批量闸覆盖 `dead/retired/disabled` 三类终态，同时保留 `only_source` 强刷豁免（否则死源无法探活救回），并补 3 个 parametrize 用例。`test_large_file_guard` 曾因 `fetchers.py` 1043→1059 变红，已把 `_rss_native_id` 默认实现移到 `BaseCollector`、`fetchers.py` 净减到 **1042 行**。
  - **复核口径更正（第二轮）**: ①155 头注「11 个 wechat」实际是 10 个 wechat + 1 个同名 JSON（安全内参），已改；②156 头注「wechat 胜出落库」与 155 矛盾，已统一为「先出现者胜出，落库的是 JSON 条目（priority=80）」；③`has_cat` 副作用描述有误：常见治理形态 `disabled+enabled=0` 走 `return []` 不回退，只有 `disabled+enabled=1` 矛盾态才回退，注释已按实测改正（代码不改，理由：排除 disabled 是 migration 121「整类采集死」的修复）。
  - **复核口径更正**（独立 reviewer 指出，均已在文档中改正）: ①早前「wechat 劫持落库」因果链错误 —— seed 去重是「先出现者胜出」，落库的是 JSON 条目（priority=80 可印证），真问题是 155 按 name 批量停源误杀同名 JSON 源；②早前「91 passed / 修法后 70」实为「5 文件 93 / 4 文件 70」，91 不可复现；③「新增 9 条」在复核时点为 10 条，上好最终为 16 条；④155 头注「10 个 wechat」实为 11 个，已改。
- **潜在风险**:
  - 绿盟博客更新频率低（最新 12-02 早于本周一），被 `item_builder` 的本周窗口过滤为 0 产出 —— 属设计内行为（宁缺毋滥），非抓取失败。若需要「厂商通告」类周更源，需单独讨论窗口策略。
  - 附件里的 360数字安全、奇安信威胁情报中心均为微信公众号内容；微信通道实测 0 字节已由前批如实标记 disabled。`cert.360.cn` 虽有 JSON 接口但数据停在 2024-04，不可用；奇安信博客是 SPA，无 Playwright 环境下不可解析。三者均未硬接。
  - 附件 11 条监管情报来自「网信办 / 工信部 / 公安部」政府公开数据库，与本仓 `crawler_sources` 不是一套体系，本批未纳入。
  - 微信通道如何恢复（RSSHub / 自建代理 / 放弃）仍待 owner 拍板。
  - **已知潜伏缺陷（非本批引入，未修）**: `has_cat` 排除 `status='disabled'`，若某分类被治理成「全部 disabled」，
    会回退类常量并把同名 wechat 源带回轮转（实测 10/10 重抓）。当前生产库无此形态分类；代价是空跑（通道 0 字节），
    不产生误入库。改动它会恢复 migration 121 的「整类采集死」bug，故本批只记录不修，待 owner 决定治理口径。
  - **已知重复抓取（非本批引入，影响面被本批扩大）**: `GDELTCollector`(category=SECURITY) 与 `SecurityCollector`
    共用同分类表行，各自都会抓一遍同样的源（本批新增 3 源后从 6 条扩到 9 条），且 GDELT 用 `{"articles":...}`
    解析器解 secrss/WP 结构必然失败。属既有架构问题，建议单开批次处理。
## [DEV-0532] 2026-12-08 · 多模型闸门 + 分阶段录入（agnes-3.0-pro 单点判准入，通过后并发加工）

- **类型**: 功能开发（新链路）+ 配置变更（模型路由 / 代理默认）+ 重构（scheduler 拆分）。
- **关联模块**: `intel_gate:verdict` · `intel_gate:enrich` · `proxy:ai_egress` · `scheduler:intel_gate`。
- **关联设计**: `docs/audit/MULTI_MODEL_STAGING_GATE_2026-12-08.md`（新增，先设计后实现）。
- **PRD**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §2.4 追加本批权威说明。
- **问题描述**: 旧链路只有一条宽判据（「与安全/AI/技术相关」），消费电子、硬件导购全部放行，过滤靠事后打标；`hotspots` 里 81% 落在 `intel_domain='other'`。同时缺「判准入」与「加工成型」两个阶段位，无法回答「读者愿意看的比例」。
- **实现思路（第一性原理）**: 把「值不值得看」和「说了什么 / 对我有什么用」拆成三个独立角色 —— S1 闸门单选 allow/reject（agnes-3.0-pro），通过后 S2 结构化与 S3 导读**互不依赖 → 并发**。闸门是加工前置，故串行；不新建表，复用 `hotspots` 行上的两个状态位承载阶段，避免再造一套「双本体」。
- **核心变更**:
  - `backend/repository/migrations/154_hotspot_gate_enrich.sql`（新）: `hotspots` 加 14 列（gate_* / enrich_*）+ 2 索引；列名刻意避开 `quality_flags`（后者是质量检查标记，语义不同）。
  - `backend/services/llm/model_router.py`: 新增 `ModelTier.GATE`；`_route_from_config` 改为**精确任务键优先于档位键**（否则 `gate_verdict` 会被 `t1_score` 的档位 override 劫持）。
  - `config/llm.yaml`: 新增 `gate_verdict` / `enrich_struct` / `enrich_brief` 三条 override（均 agnes-3.0-pro）；agnes 各任务模型由 3.0-flash 切 3.0-pro，并加 `extra_request_body.reasoning_effort: "none"`。
  - `backend/services/intel_gate_service.py`（新）: `judge_one` / `structure_one` / `brief_one` / `enrich_one` / `run_gate_batch` / `run_enrich_batch` / `claim_*` / `save_*` / `list_items` / `reset_item` / `pipeline_counts`。失败语义刻意与采集热路径相反：**闸门失败落 `error` 不放行**（避免「模型挂了 → 噪声全进」），S2/S3 单路失败降 `partial` 保留另一路产物；10 分钟租约可重领。
  - `backend/api/intel_gate_api.py`（新）: 4 路由 `/status` `/items` `/run` `/items/{id}/retry`，零 SQL（SQL 留 service 层，守 `test_api_layer_has_no_direct_sql`）。`_registry_extensions.py` + `core/routers.py` 无条件注册（闸门属资讯链路勤劳件，不该被扩展 gate 关掉）。
  - `backend/scheduler/job_registration.py`（新，586 行）: 原 `_register_*` 七个方法逐字搬出为 `JobRegistrationMixin`；`scheduler.py` 803 → 262 行。新 job `intel_gate` 每 10 分钟（`HOTSPOT_GATE_BATCH`=20 / `HOTSPOT_ENRICH_BATCH`=8）。
  - `scripts/generate_meta.py`: jobs 计数改为 `schedule.py` + `job_registration.py` **两文件合计**（拆分后否则反查成 0，假绿）。
  - `backend/services/ai_hub/proxy_bridge.py`（新）: `proxy_for(url)` 单点，`gateway.py` / `service.py` 11 处 httpx 接入；本批**补齐** `image_service.py` 2 处 + `pool.py` 1 处（此前仍直连，与 `/api/proxy` 声明的 `proxy_covers_ai_egress: true` 不一致）。
  - `backend/api/proxy.py`: 新增 `default_mode` + `proxy_covers_ai_egress` 字段；`backend/proxy_config.py` 的 `DEFAULT_MODE = "builtin"` 即「默认开启」的代码真源（不依赖本机 gitignored 的 `proxy_config.json`）。
  - 前端: `api/intelGate.ts`（新，含 `STAGE_LABEL` 人话映射）、`components/sentinel/work/IntelPipelineCard.tsx`（新，四段计数 + 成型率 + 样例 + 手动推进）、`WorkBriefTab.tsx` 顶部挂载、`sentinel.css` 样式、`ProxySettings.tsx` + `api/settings/security.ts` 明示「AI 出口也走此代理」。
- **测试验证**:
  - 全量 pytest（排除 5 个依赖容器网络/socket 的环境文件）: **4976 passed / 5 skipped / 0 failed**（895.38s，最终基线；较初版 4970 净 +6 = 复核修复新增 4 条 + 并发/backlog 各 1 条）。
  - 前端: `tsc --noEmit` 0 错；**118 文件 / 850 passed**（新增 `IntelPipelineCard.test.tsx` 5 条）。
  - 行数门禁: AI 出口判定挪进 `proxy_config.ai_egress_all_via_proxy()` 并压缩注释，`hotspot_repo.py` / `api/proxy.py` 现 **1578 / 148 行**（均在限内），两条守卫转绿。
  - 定向: `test_intel_gate_service.py` **12 passed**；`pytest -k "image or pool or proxy or intel_gate"` **95 passed**；`test_proxy_builtin_fallback.py` **47 passed**（含本批新增 2 条守卫）。
  - 新增守卫: `test_ai_hub_egress_all_go_through_proxy_bridge` 扫源码断言 ai_hub 每个出站 httpx 都带 `proxy=_proxy_for(...)`，防声明漂移。
  - 静态门: `ruff check backend/` 全绿；`generate_meta --check` OK（57/82/150/72/19/151/21）；前端 `tsc --noEmit` 0 错。
  - **真实 HTTP 端到端**（服务 `HOTSPOT_DISABLE_SCHEDULER=1 python run.py`，真实 agnes 云端）:
    - `POST /api/intel-gate/run {"gate_limit":24,"enrich_limit":6,"window_hours":48}` → `{"gate":{"claimed":24,"allowed":20,"rejected":4,"error":0},"enrich":{"claimed":6,"ready":6,"partial":0,"failed":0}}`，**47.8s**。
    - 封闭性抽验: IT之家 20 条 → allowed 2 / rejected 18（小米手机、家电、游戏、汽车全部筛除）；arXiv 批次 allowed 28 / rejected 2。
    - 加工产物抽验: `enrich_payload` 含 title_zh / summary / key_points / entities / severity / tags / confidence；`enrich_brief` 为「说了什么 + 对我意味着什么 + 可做什么」三段式导读。
    - 计量口径: `allowed` **不复位** `is_hidden`（该列还被质量检查 / semantic_reject 共用）；`rejected` 才置 1（打标隐藏、不删行、可回溯）。
    - **复核修复后复跑**（同一服务、真实云端）: `{"gate_limit":10,"enrich_limit":4,"window_hours":48}` → `{"gate":{"claimed":10,"allowed":8,"rejected":2,"error":0,"skipped":0},"enrich":{"claimed":4,"ready":4,"partial":0,"failed":0,"skipped":0}}`，**32.5s**；并发对照: 第二个请求 `{"claimed":0,...,"skipped":1}`（让行生效，未重复消费）。
    - `GET /api/intel-gate/status` 现返回 `gate.backlog`: **9368**（超 7 天、自动调度不领取的历史存量），与 `pending=10877` 分列。
    - `GET /api/proxy/settings` → `default_mode: "builtin"`（默认开启）/ `proxy_covers_ai_egress: false`（默认 provider 为 pi 子进程，如实否认全覆盖）。
  - 模型选型实测（48 条标注，17 allow / 31 reject）: agnes-3.0-pro 精确率 0.89 / 召回率 0.94 / 0 错误 / 均 2.4s；`2.5-pro-theta|beta` 10 条后 429、10 并发仅 4/10 → 不作默认。`reasoning_effort=none` 后 1.3s / 17 tokens；不传则 reasoning 吃光 max_tokens → content 空串（生产 `semantic_filter` 33% 失败率根因）。
- **潜在风险**:
  1. 闸门结果**尚未回写 `intel_items`**；`intel_extraction` 仍按既有条件跑，未按 `gate_status='allowed'` 前置 → 两条链路并行，尚未串成「先判后提」。
  2. 工作台「今日简报」正文**仍未消费** `enrich_brief`，本批只落地流水线状态卡与样例展示。
  3. `t3_summary` 指向的 `deepseek-v4.1-flash` 在当前套餐**权限拒绝**（旧配置缺陷，未修，继续影响深度阅读链）。
  4. `semantic_filter` 仍走 `t1_score` → pi 子进程超时路径，本批只新建旁路闸门，未替换旧路径。
  5. 闸门只覆盖 `hotspots` 不覆盖 `intel_items`；存量 pending **10877 条**（其中超窗 backlog 9368），按 20 条/10 分钟 ≈ 91 小时，未做额度预算评估。
  6. 导读存在**过度演绎**：如「HN 仅 1 分的工具贴」被写成「建议立即压测」，需下批在 BRIEF_PROMPT 增加置信度门槛。
  7. 调度为 `max_instances=1` + `coalesce=True`，单轮超 10 分钟会跳过下一轮（当前 24 条 47.8s，余量充足，存量清仓期需观察）。
- **独立复核（`reviews/B-0532.md`，无上下文 reviewer）发现并已修复的 6 项**:
  1. **重采复活已筛除条目（最高风险）**: `hotspot_repo.upsert_many` 的 `ON CONFLICT` 里 `is_hidden = excluded.is_hidden` 只按 `quality_flags` 单向推导，不看 `gate_status` —— 同 URL 重采会把 `rejected` 条目恢复可见，而它又不在 `claim_batch` 集合里 → 「隐藏失效 + 永不重判」。修法: `_HIDDEN_FLAGS` 纳入 `semantic_reject`; `ON CONFLICT` 改为 `CASE WHEN excluded.is_hidden=1 OR gate_status='rejected' OR quality_flags LIKE '%semantic_reject%' THEN 1 ELSE 0 END`。回归: `test_recollect_does_not_resurrect_gate_rejected` / `..._semantic_reject` **通过**。
  2. **`reset_item` 放回可见却不重扫**: 复位 `is_hidden=0` 但不清 `semantic_checked` 标记 → 语义门永不重扫。修法: 重置时摘掉 `semantic_checked` / `semantic_reject`（保留 `no_published_at` 等事实性标记）。回归: `test_reset_item_clears_semantic_flags` **通过**。
  3. **空 JSON 记成 ready**: 模型返回 `{}` 时 `_normalise_struct` 补出全空字段，被 `enrich_one` 判为成功。修法: 结构化结果必须含 `title_zh`/`summary`/`key_points` 之一，否则记 `empty_struct` 走 `partial`。回归: `test_empty_struct_json_is_not_ready` **通过**。
  4. **超窗存量永久卡死**: `claim_*` 带 168h 硬窗口 → 实测 **9186/10877** 条待判条目永不处理，而 `pipeline_counts` 仍算「待判别」，工作台数字永不下降。修法: `window_hours` 改为「仅限制自动调度」的显式参数（`None`=不限，供人工清仓）；新增 `gate.backlog` 单列超窗存量；前端显示「待判别 N · 历史存量 M」。回归: `test_backlog_counts_out_of_window_pending` **通过**。
  5. **`proxy_covers_ai_egress` 假声明**: 该字段原写死 `true`，但默认 provider 是 `pi` 子进程（`subprocess.run` 自行出网，不经代理）。修法: 改为按实际 default_provider 计算（`pi`/`ollama` → `false`）；前端对应显示限定文案。实测接口返回 **`ai_egress: false`**。
  6. **YAML `temperature`/`max_tokens` 是死配置**: ai_hub `generate` 只透传调用点参数，不读 `task_overrides`，故 `enrich_brief.temperature: 0.3` 实际恒为 0.0。修法: 闸门服务新增 `_task_knob()` 真实消费 override。回归: 全套 83 passed。
- **复核期间并行发现并修复（主 agent 自查）**: `run_gate_batch` / `run_enrich_batch` 领取仅 `SELECT`、无原子性 —— 手动 `/run` 与每 10 分钟 job 并发会重复领同一条、重复计费。修法: 非阻塞 `_BATCH_LOCK`（后来者直接让行，不排队堆积）+ 返回值新增 `skipped` 区分「让行」与「队列真空」。**真实 HTTP 并发验证**: 第一请求 `claimed:6`，3 秒后第二请求返回 `skipped:1`（未重复消费）。
