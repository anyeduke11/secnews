# DEV_LOG 归档：DEV-0545 ~ DEV-0545

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 07:25 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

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
