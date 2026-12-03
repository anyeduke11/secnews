# DEV_LOG 归档：DEV-0463 ~ DEV-0463

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-03 19:17 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0463] v0.9.0 V2: 引擎边界 B1~B4 放开 + 自动执行闭环（toolguard / deny 规则集 / 回执表 migration 146 / run_auto_execute_tick）

- **时间**: 2026-12-02
- **类型**: core 内功能（backend:agent_engine · backend:services · backend:repository · backend:scheduler）+ 引擎侧新增守卫（agent-engine:src）+ 1 个新 job + migration 146 + 单测/演练脚本；**无版本 bump**（`backend/version.py` 仍 0.8.12，v0.9.0 未发版）
- **关联模块**: backend:agent_engine · backend:services（command_guard / execution_runner / intel_service / kpi_service）· backend:repository（run_repo / run_receipt_repo / migrations）· backend:scheduler（jobs / scheduler / extensions）· agent-engine:src（toolguard）· scripts（drill_v090_v2）· docs:权威PRD / PI_SCOPE / CHANGELOG
- **关联文件**: `agent-engine/src/toolguard.ts`（新增，493 行）+ `agent-engine/tests/toolguard.test.ts`（29 例） / `backend/agent_engine/{agentdir,config,client,supervisor}.py`（`write_tool_policy` / allowlist / 默认 `none`） / `backend/services/command_guard.py`（`deny_reason_argv` / `deny_reason_command` / `validate_command_exec` / `validate_command_exec_string` / `exec_deny_policy_payload`） / `backend/repository/migrations/146_v2_run_receipts.sql` + `backend/repository/run_receipt_repo.py`（新增） / `backend/repository/run_repo.py`（`list_queued_with_approved_plan`） / `backend/services/kpi_service.py`（`run_receipt_stats`） / `backend/services/execution_runner/runner.py`（`ExecutionResult.missing`） / `backend/services/intel_service.py`（接 `sessions`/`skills`） / `backend/config/__init__.py`（`pi_executor_enabled=True`） / `backend/scheduler/jobs/maintenance.py`（`_run_auto_execute_tick` / `run_auto_execute_tick_job`）+ `backend/scheduler/jobs/__init__.py` + `backend/scheduler/scheduler.py` + `backend/extensions/__init__.py` / `scripts/drill_v090_v2.py`（新增） / `backend/tests/{test_agent_engine_v2_boundary,test_run_auto_execute,test_v2_run_receipts}.py`（新增） / `docs/v0.9.0/V0.9.0_PI_SCOPE.md`（§1 B2 偏差 + §2/§3/§4 状态） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§4 V2 行 + V2 任务表 + §6 数字） / `docs/CHANGELOG.md`
- **触发**: owner「对于前期裁决限制进行全部放开……连安全闸一起放开（引擎获得写/执行能力）」+ v0.9.0 goal K2 内核（`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4 V2）。唯一实现与验收依据 = `docs/v0.9.0/V0.9.0_PI_SCOPE.md` §1 **B1 目录 allowlist / B2 复用 `command_guard` 黑名单 / B3 env 显式白名单 / B4 全工具审计 + 写快照**。
- **实现要点**:

| # | 内容 | 关键决策 / 偏差（Rule 7 显式记录） |
|---|------|-----------------------------------|
| B1 | 目录 allowlist：`AGENT_ENGINE_ALLOWED_PATHS` 默认**空**（fail-closed）；`agentdir.write_tool_policy(cfg)` 物化 **`tool-policy.json`**（`repoRoot`/`allowedPaths`/`protectedPaths`=[backend, agent-engine]/`sessionsDir`/`auditLog`/`snapshotsDir`/`snapshotMaxBytes`=2MB/`commandDeny`）；cwd 下发到引擎子进程；`toolguard.ts::judgePath` 做 `realpath` 归属判定 | **偏差①**：`tool-policy.json` 为新增策略载体，**不替代**既有 `tools-registry.json`（后者职责 = `builtin_fetch` 端点白名单，两者并存）；**偏差②**：`protectedPaths` 硬拒 backend/agent-engine，属 B1 收紧而非放开 |
| B2 | `command_guard.py` 新增 deny 规则集：`deny_reason_argv` / `deny_reason_command` / `validate_command_exec` / `validate_command_exec_string` / `exec_deny_policy_payload()`（12 键，经 `tool-policy.json` 的 `commandDeny` 下发引擎） | **偏差③**：PI_SCOPE §1 B2 原称「复用 command_guard 黑名单」，实测该文件**只有 argv[0] 白名单、无黑名单** → 新增 deny 规则集；**不改** `validate_command_argv` 的三方既有消费语义；docstring 与 PI_SCOPE §1 B2 均指向 DEV-0463 |
| B3 | `AGENT_ENGINE_TOOLS` env 显式白名单，默认 **`"none"`** → 零工具暴露；`supervisor._env` 默认 `none`；删 env 即回滚 | 与 `tools-registry.json` 的关系：前者控「暴露哪些工具」，后者控「builtin_fetch 能访问哪些端点」 |
| B4 | 全工具审计落 JSONL（**不含输出正文**）+ write/edit **变更前全文快照**入 `tool-snapshots/`（after 摘要进审计 JSONL）；`createToolGuard` 经 `tool_call`（执行前阻断）/ `tool_result`（观测）钩子 | 快照超 `snapshotMaxBytes` **跳过落盘**并审计标注 `snapshotSkipped`（非截断、不静默）；drill 验证快照可还原 `ORIGINAL` 且审计行无正文 |
| 双闸 | `pi_executor_enabled` 默认 **`True`**（原默认关）+ gate `agent_engine` 默认开 → 消除「gate 开、执行体关」语义相反 | 运行态仍受 `AGENT_ENGINE_TOKEN` fail-closed 约束（无 token 不 spawn） |
| job | `run_auto_execute_tick`（600s，`maintenance.py:550` 同步体 / L612 async 包装）：只取 `status='queued'` 且 `$.status='approved'`，逐条 claim(executor='pi')→start→`execution_runner.execute_and_settle(run_id, envelope, workspace="workspace/runs/{run_id}")`；异常 `_settle_abandoned_run` 判 failed；已在 `extensions.EXTENSION_JOBS["agent_engine"]` 登记并注册调度器 | jobs 54 → **55** |
| 回执 | migration **146 `v1_run_receipts`** + `run_receipt_repo.py`；`ExecutionResult.missing: list[str]`（"run"/"artifact"/"receipt"）；`kpi_service.run_receipt_stats(days=7)` 纯 SQL 聚合（`auto_run_7d` 口径 = `trigger_source != 'user'`；`receipt_rate = with_receipt / runs_7d`） | **偏差④**：V2-6 原计划给 `v1_runs` 补列，实测已有 `plan_json/plan_hash/executor` 满足可查性 → **改落独立回执表** `v1_run_receipts`，不补列 |
| 接线 | `intel_service.py` 接 `sessions.py` 命名会话（`client.use_session(f"intel:{anchor}", "intel", skill=domain)`）+ `skills.py::load_skill`，此前二者零生产调用方 | — |

- **验证（门禁，附复跑命令）**:
  1. **红线演练（隔离库）**: `.venv/bin/python3 scripts/drill_v090_v2.py` → **`=== 25/25 PASS ===`**：B1 allowlist=workspace/docs + protected=backend/agent-engine；`commandDeny` 12 键与 `exec_deny_policy_payload()` **逐键相等**；`judgePath` 7 用例 `bad=[]`（含 `../` 与符号链接逃逸，理由含「逃逸」）；双侧 8 拒 3 放（`漏=[]` / `误杀=[]`）；B4 审计行无输出正文 + 快照还原 `ORIGINAL`；B3 默认 `none` / 显式放开；5 run 全 `succeeded`（executor 全 `pi`、artifact 5/5、receipt 5/5）；`auto_run_7d [5]`、`receipt_rate [1.0]`、`queued>24h [0]`；第 3 轮 tick `{'attempted': 0, 'done': 0, 'failed': 0, 'skipped': 0}`（幂等）。
  2. **后端定向**: `test_v2_run_receipts.py` **8 passed**；`test_run_auto_execute + test_agent_engine_v2_boundary + test_agent_engine + test_agent_engine_b1 + test_execution_runner + test_intel_service + test_pusher_chain_e2e` 联跑 **184 passed**。
  3. **引擎侧**: `cd agent-engine && npx vitest run` → **78 passed / 6 files**（toolguard 29 / config 9 / runtimeResume 5 / persistence 7 / builtins 11 / server 17）。
  4. **架构门**: `.venv/bin/python3 scripts/generate_meta.py --check` → **exit 0**，`{"jobs":55,"collectors":19,"routers":94,"services":151,"core_routers":73}`；migration SQL 文件数 `143`（001-146 缺号 066-069 = 142 个编号；另有 046 的 up/down 双文件 +1 = 143）。
- **线上运行态（fail loud，如实记录）**: 段 6 只读基线 `{"runs_7d": 0, "auto_run_7d": 0, "receipts": "unavailable (migration 146 pending: 需重启后端 init_db)"}` —— **运行中后端仍是旧代码**，migration 146 未应用、`run_auto_execute_tick` 未装载；V2 线上退出条件需 owner 重启后端后自然累积，**不以演练数字冒充线上达成**。
- **DEV_LOG 三层结构维护（本批）**: 写入 DEV-0463 后主文件达 **26 条 / 129,444 B**（超 25 条与 120KB 双阈值），`md5 -q ~/.ai-usage/scripts/split_devlog.py` = `de4a65b74f913f462232a30e14753ce6`（与 `AGENTS.md` 登记一致）→ 运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 25` → 主文件 **23 条 / 119KB**，新归档 `docs/devlog/archive-DEV-0440_DEV-0438.md`（3 条），`DEV_LOG_INDEX.md` 重生成 **329 条（主 23 + 归档 306）**，`AGENTS.md` 台账行同步（归档 17 文件）。复跑：`grep -c '^## \[DEV-' DEV_LOG.md` → `23`；`ls docs/devlog/ | wc -l` → `17`。
- **Rule 12 fail loud（跳过/未做项，逐项披露）**:
  1. **引擎真写/快照的 LLM 工具调用链未在线取证** —— `.env` / `backend/.env` 均无 `AGENT_ENGINE_TOKEN`，引擎子进程无法 spawn；本轮以**直驱 `agent-engine/dist/toolguard.js`** + 引擎 78 单测 + drill 25 项覆盖接缝替代，未走真实模型触发路径。
  2. **未重跑全量 pytest** —— 本批以定向 184 passed + 8 passed 组合取证；全量基线仍为 DEV-0461 的 **4,945 passed / 5 skipped**。若 reviewer 要求全量背书，此为可指认缺口。
  3. **`AGENT_ENGINE_ALLOWED_PATHS` 首发目录清单待 owner 确认** —— 演练使用隔离值 `workspace/,docs/`，生产未配置默认空 → fail-closed；不代表生产选择。
  4. **`test_feature_gates.py` 与其它文件联跑失败**（cve_sync_to_security / mp2_extract / kl_pipeline_heartbeat），单独跑通过 → 既有跨文件顺序/隔离干扰，与本批改动无关，不在本批修。
  5. 已知门禁口径：`run_receipt_rate` 分母为窗口内全部 run（含 user 触发），非仅自动执行；口径已写入 `kpi_service.run_receipt_stats` docstring 与 PRD §4 V2 行。
- **收口判定**: V2 代码态/测试态/演练态全绿；待 F5 独立复核 `reviews/B-V2.md` 后收口。
- **F5 复核处置（`reviews/B-V2.md`）**: 声明 1~10/11-num/11-rule7/12 **成立**；唯一**不成立=11-snap**（旧「前后摘要/超限截断」→ 实为 `.before` 全文 + after 摘要入审计 + 超限跳过标 `snapshotSkipped`）。判**可收口（有条件）＝只修文档**：已回改 PI_SCOPE/PRD/CHANGELOG/CLAUDE/migration(143·001-146·046 双文件·146)/drill 基线(`!= 'user'`)/本条 B4 与迁移说明。**复跑** drill `25/25`+meta exit 0。**遗留**：无 token 在线取证(`无法判定`)/线上 146 待 owner 重启/建议 `loadToolPolicy` 缺 `commandDeny` 键改告警。
