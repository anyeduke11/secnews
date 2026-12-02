# B-V2 独立复核报告（v0.9.0 V2 / Pi 引擎边界 B1~B4 + 已审批 run 自动执行）

- 复核性质：F5 无上下文、只读独立复核（不参考设计结论，只凭仓库原文与自行复跑）
- 复核时间：2026-12-02
- 仓库：`/Users/duke/Documents/hotspot`（工作树未提交改动即为被复核对象）
- 允许写入：仅本文件；其余全部只读命令，未 `git add/commit`，未安装依赖

## ① 复核范围与方法

1. 先读：`docs/v0.9.0/V0.9.0_PI_SCOPE.md` §1 B1~B4、§2/§3/§4；`DEV_LOG.md` 顶部 `DEV-0463`；`docs/CHANGELOG.md` 顶部 V2 段；`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4 V2 行与 V2 任务表。
2. 再读代码原文：`agent-engine/src/toolguard.ts`、`agent-engine/src/runtime.ts`、`agent-engine/src/main.ts`、`agent-engine/src/config.ts`；`backend/agent_engine/agentdir.py`、`config.py`、`supervisor.py`、`client.py`、`skills.py`；`backend/services/command_guard.py`、`execution_runner/runner.py`、`kpi_service.py`、`intel_service.py`；`backend/scheduler/jobs/maintenance.py`、`jobs/__init__.py`、`scheduler.py`、`extensions/__init__.py`；`backend/repository/migrations/146_v2_run_receipts.sql`、`run_receipt_repo.py`、`run_repo.py`；`scripts/drill_v090_v2.py` 及测试。
3. 复跑（全部只读/隔离）：隔离库演练、pytest 定向、vitest、`generate_meta.py --check`、迁移计数、`sqlite3 -readonly` 线上基线；另做 node 反事实探针（不落盘）。
4. 反事实视角：缺键策略文件的加载行为、receipt 只在成功+有产物时写、protectedPaths 是否引擎侧生效、judgePath 是否 realpath、job 双闸是否各自独立。

## ② 逐项结论表

| 编号 | 声明 | 结论 | 复跑命令与输出摘要 |
|---|---|---|---|
| 1 | 新增 `agent-engine/src/toolguard.ts`（judgePath realpath allowlist + createToolGuard 审计/快照），单测 29 例 | 成立 | `ls agent-engine/src/toolguard.ts` 存在；`cd agent-engine && npx vitest run tests/toolguard.test.ts` → `Tests 29 passed (29)`。代码：`judgePath` 第 30-77 行 `realpathNearestAncestor` 解析最内层存在祖先；`guardExtension` 第 305-345 行拦截路径型工具；`writeSnapshot` 第 420-427 行 |
| 2 | `agentdir.write_tool_policy` 物化 `tool-policy.json`（commandDeny 12 键，与 `exec_deny_policy_payload()` 逐键相等），与 `tools-registry.json` 职责分离 | 成立 | `python3 -c "from backend.services.command_guard import exec_deny_policy_payload as f; p=f(); print(len(p), sorted(p))"` → `12`，键 = `deniedBasenames, deniedDatabaseBasenames, deniedNetworkBasenames, dynamicExecTokens, dynamicSyntaxMarkers, gitDeniedFlags, gitDeniedSubcommands, gitHardDeniedSubcommands, interpreterInlineFlags, packageDeniedSubcommands, shellSeparators, version`（12 含 `version`，即 11 类规则 + 版本）。`agentdir.py:23` 仍 `from .tools_registry import write_registry`，`ensure_agent_dir` 分别调用 `write_registry` 与 `write_tool_policy` |
| 3 | `command_guard.py` 新增 `deny_reason_argv` / `deny_reason_command` / `validate_command_exec` / `validate_command_exec_string` / `exec_deny_policy_payload`，且未改 `validate_command_argv` 语义 | 成立 | `git diff --stat backend/services/command_guard.py` → `1 file changed, 282 insertions(+)`；`git diff ... | grep "^-"` 无删除行。`grep -rn "validate_command_argv\|validate_command_exec" backend --include=*.py` 消费点：`enforcer.py`、`supervisor.py`、测试，旧入口调用形态未变。抽样：`deny_reason_argv(["git","push","--force"])`、`rm -rf x`、`git checkout dev`、`python3 -c`、`npm install` 均命中 |
| 4 | `AGENT_ENGINE_ALLOWED_PATHS` 默认空 = fail-closed；`AGENT_ENGINE_TOOLS` 默认 "none" = 零工具 | 成立 | `backend/agent_engine/supervisor.py:46` `env.setdefault("AGENT_ENGINE_TOOLS", "none")`；`config.ts` 无 env 时 tools 为空。演练 PASS：`B3 默认 AGENT_ENGINE_TOOLS=none (零工具) [none]`、`B3 显式配置才放开`。allowlist 空默认由 `test_allowed_paths_empty_by_default_is_fail_closed` 覆盖（184 通过集内） |
| 5 | migration `146_v2_run_receipts.sql` + `run_receipt_repo.py`；`ExecutionResult.missing`；`kpi_service.run_receipt_stats` 口径 `auto_run_7d = trigger_source != 'user'`、`receipt_rate = with_receipt / runs_7d` | 成立 | 文件均存在且列对齐（`v1_run_receipts` 含 `run_id/artifact_id/executor/outcome/receipt_hash/created_at/updated_at`）；`runner.py:99/435-446` `missing` 三件套；`kpi_service.py:133-188` SQL `trigger_source IS NOT NULL AND trigger_source != 'user'`（与 `!= 'user'` 在 SQLite 三值逻辑下等价）与 `with_receipt / runs_7d`；`test_v2_run_receipts.py` → `8 passed` |
| 6 | job `run_auto_execute_tick` 在 `jobs/maintenance.py`（L550 同步体 / L612 async 包装），`jobs/__init__.py` 重导出、`scheduler.py` 注册（600s、`_is_job_enabled`）、`EXTENSION_JOBS["agent_engine"]` 登记；jobs=55 / migrations=143 | 成立 | `maintenance.py:550 def _run_auto_execute_tick`、`:612 async def run_auto_execute_tick_job`；`jobs/__init__.py:101/200`；`scheduler.py:650-657` `IntervalTrigger(seconds=600)`；`extensions/__init__.py:105`；`generate_meta.py --check` exit 0；`ls .../migrations/*.sql | wc -l` → `143` |
| 7 | `config.pi_executor_enabled` 默认 True；`intel_service.py` 接 `sessions.py` 命名会话 + `skills.py::load_skill` | 成立 | `backend/config/__init__.py:142 pi_executor_enabled: bool = True`；`intel_service.py:203 client.use_session(f"intel:{anchor}", "intel", skill=domain)`、`:208 from backend.agent_engine.skills import load_skill`、`:210 skill_injected = load_skill(domain) is not None`；`client.py:124 def use_session`、`skills.py:52 def load_skill` |
| 8 | 演练隔离库 25/25 PASS，5 run 全 succeeded、artifact 5/5、receipt 5/5、auto_run_7d=5、receipt_rate=1.0、queued>24h=0、第 3 轮 tick 幂等 attempted=0 | 成立 | `.venv/bin/python3 scripts/drill_v090_v2.py` → `=== 25/25 PASS ===`；原样输出含 `5 条 run 全部 succeeded`、`artifact 5/5`、`receipt 5/5`、`auto_run_7d >= 5 [5]`、`run_receipt_rate = 100% [1.0]`、`无 queued > 24h [0]`、`job 幂等 ... [{'attempted': 0, ...}]`。注：任务书写的 `attacked=0` 实为输出键 `attempted`（文档本身写作 attempted） |
| 9 | `test_v2_run_receipts.py` 8 passed；7 文件联跑 184 passed | 成立 | `.venv/bin/python3 -m pytest backend/tests/test_v2_run_receipts.py -q -p no:randomly` → `8 passed, 1 warning`；7 文件联跑（run_auto_execute / agent_engine_v2_boundary / agent_engine / agent_engine_b1 / execution_runner / intel_service / pusher_chain_e2e）→ `184 passed` |
| 10 | 引擎侧 `npx vitest run` 78 passed | 成立 | `cd agent-engine && npx vitest run` → `Test Files 6 passed (6) / Tests 78 passed (78)`（含 toolguard 29） |
| 11-num | 文档数字/口径与代码一致（25/25、8、184、78/6、29、jobs 55、migrations 143） | 成立 | 上述复跑逐一对上；PRD §4 V2 行/任务表、CHANGELOG V2 段、DEV-0463 数字一致 |
| 11-rule7 | 三处 Rule 7 偏差已显式记录且代码可验证：tool-policy 与 tools-registry 分离、deny 规则集为新增（原无黑名单）、migration 146 改落回执表而非给 v1_runs 补列 | 成立 | DEV_LOG DEV-0463「与文档的 3 处 Rule 7 偏差」逐条可验证；PRD V2 任务表「与 spec 的 3 处偏差」；代码与 146 建表注释一致。**但 PI_SCOPE §1 B1 原文未同步修正，见 ③-1** |
| 11-snap | B4「write/edit 前后摘要快照入 tool-snapshots/」「超 snapshotMaxBytes 截断」口径与代码一致 | 不成立 | 代码只在 `snapshotsDir` 落 `.before` 完整原文（`toolguard.ts:420-427`），after 摘要仅进审计 JSONL（`:401-419`）；超限时 `summarize` 返回 `content=null`、**不落快照**并在审计标 `snapshotSkipped`（`:284`），并非「截断」。详见 ③-2/③-3 |
| 12 | 已知缺口如实披露：无 TOKEN 未在线取证真实 LLM 工具链；线上库 146 未应用；allowlist 首发清单待 owner | 成立 | `.env` 无 `AGENT_ENGINE_TOKEN` 键、`backend/.env` 不存在、进程 env 未设置；`sqlite3 -readonly backend/hotspot.db "select count(*) ... name='v1_run_receipts'"` → `0`（表不存在）；`v1_runs` 4 行 / queued 0。allowlist 无默认值（空即拒绝） |

## ③ 文档-代码不一致清单（均不影响代码功能，属文档口径/陈旧引用）

1. **PI_SCOPE §1 B1 仍写「物化进 `tools-registry.json`」，实际为 `tool-policy.json`**（`grep -n "tools-registry" docs/v0.9.0/V0.9.0_PI_SCOPE.md` 仅 B1 一行；实现见 `agentdir.py:113-121`、`config.py:89-92`）。DEV_LOG/PRD 已把「分离」记为偏差，但权威 scope 原文未按仓库「spec 漂移禁止」纪律同 commit 修正。
2. **「前后摘要快照入 tool-snapshots/」**（PI_SCOPE §1 B4、PRD V2-4、CHANGELOG V2 首段同句）：代码只把**变更前**完整原文写成 `.before`；after 只有 sha256/字节数摘要，落在审计 JSONL，不在 `tool-snapshots/` 目录（`toolguard.ts:401-437`）。
3. **「快照超 `snapshotMaxBytes` 截断」**（DEV_LOG DEV-0463 B4 行）：代码为超限**跳过落盘**并审计 `snapshotSkipped`（`toolguard.ts:284` + `:382-395`），不是截断；agentdir 注释「只存摘要…不静默截断成不可还原」才是准确表述。
4. **PI_SCOPE §1 B3 引用 `config.ts:96`**：当前 `AGENT_ENGINE_TOOLS` 解析在 `config.ts:107-108`，行号陈旧（不影响结论）。
5. **演练的线上基线口径与 KPI 不同源**：`scripts/drill_v090_v2.py` 的 `auto_run_7d` 用 `trigger_source IN ('system','agent','scheduled')`，`kpi_service.run_receipt_stats` 用 `!= 'user'`；当前两者均为 0，结论不受影响，但口径应统一。
6. **迁移数说明漏记重号**：DEV_LOG 写「001-146，缺号 066-069」（146−4=142），实际另有 2 个 `046_` 前缀文件，故 `ls | wc -l` = 143；数字 143 正确，说明文字不完整。
7. **非本批残留**：`_v9shots/`（09:44，UI 截图，与 V2 无关）；`workspace/runs/` 为空目录（本次演练/job 创建，无文件）；演练 TMP 目录 `/var/folders/.../drill-v090-v2-*` 未自清理（脚本仅 `rmtree` 仓库内 `workspace/runs/<id>`），按要求未清理。

### 反事实探针（只读，未见与声明冲突，但记录为边界观察）

- **若 `commandDeny` 只物化 11 键**：`loadToolPolicy` 以空表为底合并，缺失类别会静默变成空集，`rm -rf /tmp/x`、`git push --force` 均返回 `null`（放行）。当前物化端 12 键逐键相等，默认路径无此问题；但手改 policy 文件会削弱 B2 且无告警（fail-open per key）。
- **`bash` 命令面**：B2 明示「其余放开」，故 `echo x > file`、`sh -c "rm -rf ..."` 不被 `deny_reason_command` 拦截（实测返回 `None`）。这与 B1 仅约束「路径型工具」一致，但与 `agentdir.py` docstring「allowedPaths 空 = 引擎一个目录都不能读写」的强表述不完全一致（该表述只对路径型工具成立）；默认 `TOOLS=none` 时零工具，端到端仍 fail-closed。
- **protectedPaths 引擎侧生效**：`runtime.ts` 拒绝 cwd 落入受保护树，`judgePath` 对 `isProtected` 硬拒；演练 `B1 符号链接逃逸理由含「逃逸」` PASS。
- **judgePath 真用 realpath**：`realpathNearestAncestor` 对最内层存在祖先 `realpath` 后拼接，`test/工具` 的 symlink 逃逸用例 PASS。
- **job 双闸独立**：`maintenance.py:571` 单条 `if not is_extension_enabled(...) or not config.pi_executor_enabled: skipped`；`test_run_auto_execute.py`（11 例）与 `test_agent_engine_v2_boundary.py`（14 例）分别覆盖两闸。
- **receipt 缺写场景**：`runner.py:489-507` 失败分支不写回执、改在 `missing` 报缺件；测试 `test_success_path_writes_receipt...` 与失败分支用例均在 184 通过集内。

## ④ 总体判定

**可收口（有条件）**：代码与验证类声明（1~10、12）全部成立，演练与三套测试均可独立复现；未发现功能性缺陷或安全边界失效（protectedPaths、realpath、双闸、fail-closed 默认值均在引擎侧真实生效）。

收口条件（文档债，按仓库「spec 漂移禁止」应同 commit 修正，无需改代码）：
1. PI_SCOPE §1 B1 改为 `tool-policy.json`（保留 tools-registry 职责说明）；
2. PI_SCOPE §1 B4 / PRD V2-4 / CHANGELOG 把「前后摘要快照入 tool-snapshots/」改为「变更前完整快照 + 前后摘要入审计」，并去掉「截断」改为「超限跳过快照并审计标注」；
3. 更新 PI_SCOPE B3 的 `config.ts` 行号；统一演练线上基线口径；DEV_LOG 迁移说明补 046 重号。

遗留项（明示，非本批可消除）：
- 无 `AGENT_ENGINE_TOKEN`，真实 LLM + 工具链在线取证未做（无凭据，属环境缺口，`无法判定`）；
- 线上库 migration 146 未应用、旧进程未重启；上线后需按 PRD V2 退出条件（1 周真实回执）累积；
- `AGENT_ENGINE_ALLOWED_PATHS` 首发清单待 owner 裁决（当前空 = 路径型工具全拒）；
- 建议后续把 `loadToolPolicy` 对 `commandDeny` 的合并改为缺键即告警/拒载，消除「缺键静默放行」的 fail-open 面。
