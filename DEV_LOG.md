

> **本文件只保留最近 21 条 DEV 记录（上限 25 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0443_DEV-0441.md`](docs/devlog/archive-DEV-0443_DEV-0441.md)。
> 条目数超过 25 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0464] v0.9.0 V3: 知识主线调度化 + 四轴收敛 + 死表清理（knowledge_intake job / 候选分页 / migration 147）

- **时间**: 2026-12-02
- **类型**: core 内功能（backend:services · backend:scheduler · backend:repository · backend:api）+ 1 个新 job + migration 147 + 清理/演练/补量脚本 + 单测；**无版本 bump**（`backend/version.py` 仍 0.8.12，v0.9.0 未发版）
- **关联模块**: backend:services（knowledge_intake_service / source_pipeline 注释）· backend:scheduler（maintenance / jobs.__init__ / scheduler / collect）· backend:repository（hotspot_repo / security_repo / migrations）· backend:api（security）· scripts（drill_v3 / cleanup_v3_dead_tables / backfill_intel_extraction / backfill_knowledge_intake / dump_schema / retention.json）· docs:权威PRD / CHANGELOG / SECURITY_KNOWLEDGE_GRAPH · 各 AGENTS.md 锚点
- **关联文件**: `backend/services/knowledge_intake_service.py`（`list_intake_candidates` 分页重写 / `_repair_loose_json` / `_parse_output` 三级解析） / `backend/scheduler/jobs/maintenance.py`（`knowledge_intake_job` + loguru `{}` 占位修正） / `backend/scheduler/jobs/{__init__,collect}.py` + `backend/scheduler/scheduler.py` + `backend/extensions/__init__.py`（删 `v1_signal_intake_tick`） / `backend/services/{v1_signal_bridge,v1_ingest_bridge}.py`（删除） / `backend/repository/migrations/147_drop_dead_tables.sql`（新增） / `backend/api/security.py` + `backend/repository/security_repo.py`（删 taxonomy 读接口） / `backend/repository/hotspot_repo.py`（删 `favorites_snapshot` DELETE） / `scripts/{drill_v3,cleanup_v3_dead_tables,backfill_intel_extraction,backfill_knowledge_intake}.py`（新增） / `scripts/{retention.json,dump_schema.py}` / `backend/tests/test_knowledge_intake_tick.py`（新增 8 例）+ `test_v1_{signal,ingest}_bridge.py`（删除）+ `test_feature_gates.py`（同步） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§2.2/§2.3/§3.3/§4 V3 + V3 任务表） / `docs/SECURITY_KNOWLEDGE_GRAPH.md` / `docs/ARCHITECTURE.md` / `docs/CHANGELOG.md`
- **触发**: v0.9.0 goal K1 内核（`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4 V3）；立项复诊认定「知识周增量恒 0」的结构原因 = intel → knowledge 只有人工端点、无自动推进点。
- **实现要点**:

| # | 内容 | 关键决策 / 偏差（Rule 7 显式记录） |
|---|------|-----------------------------------|
| V3-1 | `knowledge_intake` 挂调度（每 1h，`asyncio.to_thread(run_publish_tick, limit=batch)`，batch 默认 5，`HOTSPOT_KNOWLEDGE_INTAKE_BATCH` 覆盖）；core 无条件注册（同 `intel_extraction` 先例，不依赖 `agent_engine` gate） | **偏差①**：job 只推进「已 confirmed」情报；draft 不自动确认（自动确认在 V1 的 `intel_backlog_sweep`），职责不重叠 |
| V3-2 | 四轴收敛：删 `v1_signal_bridge` / `v1_ingest_bridge` 与 `v1_signal_intake_tick` 注册；`v1_materials` 收窄为 `knowledge_intake` 的 `intel_item` 溯源唯一自动写；`v1_signals`/`v1_subjects` **自动采集桥停写**（存量只读） | **F5 回改（B-V3 判不成立 → 已精确化）**：`commit_intent`（`judgment_service:308` / `POST /api/v1/evidence/commit`）仍可显式写三表，原稿「停写/只读」是过强表述 → 三处文档改为「自动采集桥停写 + 残留显式 commit」；实测桥来源 9,280/9,305 = 99.7%，最后一条桥写入 `2026-12-02T09:22:40Z`。`source_pipeline.py` 保留为独立 pipeline 库（不随桥删除），docstring 改符号锚点 |
| V3-3 | HOT 真死表 6 张 DROP（migration 147）+ WARM 孤儿 2 张（`cleanup_v3_dead_tables.py --apply`，178 行损失已披露）；`security_taxonomy` 读接口同 commit 删除 | 迁移不可回滚（DROP），已在 PRD §2.3 死表清单逐张记原因 |
| V3-4 | `hotspots` 10,387 vs 旧记 14,503 差值归因（无自动删除路径 + 一次性人工清理 + 快照时点差）；§2.2 九对象表补「唯一写入者/唯一消费者/自动化程度」三列（12 行填实）；§2.3 死表处置表回填 | 残余不可归因部分如实保留，不编造解释 |
| V3-5 | 采纳/复用验证落在收敛后对象：`v1_knowledge_adoptions` 1 条，`knowledge_id` 全部可解析 | drill `adoption_on_knowledge` 覆盖 |
| V3-6 | WikiFs 路径统一 `resolve_wiki_root()`（无硬编码写路径）；HTTP 契约 15 端点（intake 4 / query 3 / reuse 4 / write 4，PRD 旧记 7 更正）；发布台账 vs quality gate 一致 | drill `publish_ledger` 覆盖（md 存在 + `published_at` 非空 + `revision≥1`） |
| 缺陷修复 | ① 候选窗口饿死：原单窗口 `limit*3` 全部已沉淀即返回空列表 → `offset` 分页；② job 日志 loguru `%s` 不插值 → `{}`；③ 解析容错：新增 `_repair_loose_json`（直引号/裸控制字符）作第三级兜底 | **偏差②**：`_repair_loose_json` 只覆盖「引号未转义」类，**不覆盖**「花括号不平衡」类（见 fail loud ②） |

- **验证（门禁，附复跑命令）**:
  1. **V3 出口演练**: `.venv/bin/python3 scripts/drill_v3.py --json` → `ok: true`，5 项全 PASS：`conversion_rate_7d` `79/1139 = 6.9359%`（门槛 1%）、`weekly_increment` 近 7 日新增 79 条且其中 `source_intel_id` 非空 79 条 + job 注册、`traceability` 79/79、`publish_ledger` published 76 条 0 不一致、`adoption_on_knowledge` 1 条 0 悬空。（F5 指出原 `weekly_increment` 只 grep 注册字符串 → 已加「intel 沉淀路径条数」判据）
  2. **job 真实产出证据**（非注册声明）：`knowledge_intake: 候选 10 | 生成 9 | 发布 9 | 幂等 0 | 无 kind 跳过 0 | 无效跳过 0 | 失败 1`（`/tmp/v3_publish2.log`，18:53:43）。
  3. **单测**: `.venv/bin/python3 -m pytest backend/tests/test_knowledge_intake_tick.py -q` → **8 passed**（含 `test_candidate_list_pages_past_sunk_window` / `test_parse_output_repairs_unescaped_quotes_and_newlines`）。
  4. **架构门**: `python3 scripts/generate_meta.py --check` → exit 0。
- **Rule 12 fail loud（跳过/未做项，逐项披露）**:
  1. **draft 积压 260/439 ≈ 59.2%**（V1 出口线 30%，超 +29.2%）：单人评审带宽 + 下述模型输出破损；confirmed 未沉淀 = 0，故不阻塞 V3 出口，但须在 V4 呈现层可见。
  2. **1 条情报模型输出结构性破损**：`c135fa5e…` 的 body 含花括号/引号混排，4 轮 × 3 次重试均失败（`ai_failure_archive` 归档后跳过，不造伪成功）；修复后在 char 2464 提前闭合（`Extra data`），说明启发式对「内容里含字面 `}`」无效 —— 本轮**不再扩大容错改造**，按现状披露，人工链路兜底。
  3. **未重跑全量 pytest**：以 drill + 8 例定向 + 架构门取证；全量基线仍为 DEV-0461 的 4,945 passed / 5 skipped。
  4. **线上运行态**：运行中后端仍是旧代码（migration 147 未应用、`knowledge_intake` job 未装载），79 条为离线实跑产出，线上退出条件需 owner 重启后自然累积。
  5. **`AGENT_ENGINE_ALLOWED_PATHS` 首发清单**仍待 owner（承接 DEV-0463）。
  6. **F5 复核（`reviews/B-V3.md`）首轮 5 成立 / 1 不成立 / 1 无法判定**：① 「四轴停写」判不成立（残留 `commit_intent` 写路径）→ 已按事实精确化三处文档表述，不掩盖；② 「周增量由 job 产生」判无法判定（注册与链路可证、来源不可证）→ drill 已加 `source_intel_id` 判据，但「job 实际执行」仍需运行态日志，本条不宣称已证；③ 顺带修正 stale 数字：`hotspots` 10,387→10,448、`v1_signals` 9,276→9,305（DB 动态采集导致，均已标注实测时点）。
- **DEV_LOG 三层结构维护（本批）**: 写入本条后按 `--keep 25` 重新生成索引。
- **收口判定**: V3 代码态/演练态全绿；待 F5 独立复核 `reviews/B-V3.md` 后收口。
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
## [DEV-0462] v0.9.0 V1 收口: F5 复核 `reviews/B-V1.md` 12 条逐条回改（口径/锚点/时点/测试/忽略项）

- **时间**: 2026-12-02
- **类型**: non-core 文档回改为主 + 1 处代码注释 + 2 例单测；**无业务逻辑改动、无 migration**（V1 代码态不变，仅按 F5 门修正台账与取证口径）
- **关联模块**: docs:权威PRD · docs:CHANGELOG · DEV_LOG · backend:services（注释）· backend:tests · 仓根 .gitignore
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§3.6 #1/#2/#3/#4 + §4 V1 行 + 附录 B `hotspots`/`intel_items` 行） / `DEV_LOG.md`（DEV-0461 条目就地修正 8 处 + 本条） / `docs/CHANGELOG.md`（v0.9.0 V1 段 4 处 + Known gaps） / `backend/services/advice_service.py`（`active_suppression` docstring 写侧前提改符号锚点） / `backend/tests/test_advice_auto_tick.py`（+2 例 env 断言） / `.gitignore`（+3 条本地产出） / `reviews/B-V1.md`（首次入仓） / `AGENTS.md`（DEV_LOG 台账行同步：25 条 / 116KB、索引 328 条、归档 16 个文件） / `DEV_LOG_INDEX.md` + `docs/devlog/archive-DEV-0437_DEV-0437.md`（脚本重生成，非手改）
- **触发**: V1 两笔 commit（`3778641` 代码 / `3ab0022` 文档）后，无上下文只读 reviewer 出 `reviews/B-V1.md`（388 行）判 **暂不可收口**，列 12 条。收口最小动作（复核原文）＝「修 #1~#6 + 补 #7/#8 时点标注，**无需重新全量取证**；V1-5 金标集消融仍按 PRD L417『代码未达』留在 V1 出口条件内，不得因本次收口而视为达成」。
- **12 条逐条处置**:

| # | 级别 | 复核要点 | 处置 | 复跑证据 |
|---|------|----------|------|----------|
| 1 | 高 | `advice_suppressions` 数字不可复现且句内自相矛盾（126/17 vs 快照 126/13） | 三处（DEV-0461 验证段 / CHANGELOG / PRD §3.6 #2）统一为**双口径**：修复前一致性快照 `126 行 / 13 distinct / blocking_now=13 / stale_expired=0`（旧记 17 系不可复现，按快照复算更正）；修复后活库 `145 行 / 20 distinct / reverted=0`（测点 2026-12-02 06:32 +0800） | `sqlite3 -readonly /tmp/hotspot-pre-v1-20261202-0544.db "select count(*),count(distinct intel_ref) from advice_suppressions;"` → `126\|13`；`sqlite3 -readonly backend/hotspot.db "select count(*),count(distinct intel_ref),sum(reverted) from advice_suppressions;"` → `145\|20\|0`（复核时点该值为 144，活库随旧进程继续落库抖动） |
| 2 | 高 | sweep 三步语义与代码相反（文档写「超龄低置信自动确认」，代码 (a) 是 `conf ≥ θ` **无年龄条件**） | DEV-0461 要点 4 / CHANGELOG L10 / PRD §3.6 #3 三处按代码 docstring 重写：(a) `confidence ≥ θ`（`HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 默认 0.6，钳位 [0,1]）即自动确认，无年龄条件 (b) `created_at` 超 `HOTSPOT_INTEL_BACKLOG_AGE_DAYS`（默认 7，`≤0` 钳为 1）**且** conf < θ → `archived` (c) draft > `HOTSPOT_INTEL_DRAFT_QUEUE_CAP`（默认 50，`≤0` 关闭该步）溢出降级 | `sed -n '208,230p' backend/scheduler/jobs/maintenance.py`（docstring 自身即此口径）；行为断言新增 `test_intel_auto_confirm_conf_default_and_clamp_range` |
| 3 | 中 | env 名不存在：`HOTSPOT_INTEL_DRAFT_AGE_DAYS` | DEV-0461 已改正为 `HOTSPOT_INTEL_BACKLOG_AGE_DAYS`（本条与 #2 同处一并修） | `git grep -n "HOTSPOT_INTEL_DRAFT_AGE_DAYS"` → 全仓 0 命中（本批复跑确认） |
| 4 | 中 | 行号锚点错：写侧前提 `L450` 实 `L486`（复核时点）；`INTEL_DOMAIN_BOOST_BRIDGE L85-` 实 `L96` | DEV-0461 两处锚点改正；`advice_service.py` 内 `active_suppression` docstring 同错（原写「见 L450」）→ **改为符号锚点**「见 `generate_for_intel` 内 `_record_suppression` 调用点」，不再依赖行号。**行号漂移实证**：本批把该 docstring 的写侧前提行由 1 行改 2 行后，`if not created and len(blocked) == len(profiles) and blocked:` 已从复核时点的 **L486 → L487**，即「以数字行号作长期锚点」在本批内就已失效，故 DEV_LOG L51（DEV-0461 要点 3）与 PRD §3.6 全部改为符号锚点 + 一次性「DEV-0462 复跑 = L487」快照 | `git grep -n "advice_service.py:450\|L85-" -- DEV_LOG.md docs/CHANGELOG.md docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md backend/services/advice_service.py` → 0 命中（本批 06:45 复跑）；`grep -n "len(blocked) == len(profiles)" backend/services/advice_service.py` → `299`（docstring）与 `487`（代码判定） |
| 5 | 中 | `boost_uniform` 括注与代码不符（写成「命中但乘子=1」，代码是 `len(items) - applied`） | DEV-0461 要点 2 括注改为代码 docstring 口径：「乘子按 1.0 计数的条数 = `len(items) - boost_applied`，**含未入桥项**，与 `key_miss` 非互斥」 | `sed -n '406,410p' backend/scheduler/jobs/maintenance.py` |
| 6 | 中 | `pool=14 / boost_applied=14` 未标测点、当前不可复现 | DEV-0461 / CHANGELOG / PRD §3.6 #1 / §4 V1 行四处加**测点**（05:44 +0800 sweep 前 pool=14）＋「`_recent_confirmed_intel()` 为滚动 24h 窗口」＋滚动现值（06:30 pool=45）＋只读复跑命令 | 本批 06:41 +0800 复跑：`2026-12-02 06:41:06 … 45 {'boost_applied': 45, 'boost_uniform': 0, 'key_miss': 0} True`（exit 0） |
| 7 | 中 | PRD §3.6 #1 的 `8,855 other / 1,467 四域` 不可复现（两数之和 > 任一可测总行数） | **复核所指文本不可定位**（Rule 7 显式记录，不折中、不为其编造解释）：该组数字在 HEAD 与当前工作树的 PRD/DEV_LOG/CHANGELOG 中均不存在，仅出现在 `reviews/B-V1.md` 自身。按复核意图改为「以当前 SQL 复写 + 标测点」：PRD 附录 B `hotspots` 行加 06:32 +0800 复测 `10,286`（`other 8,941 / security_tech 709 / threat_intel 532 / vulnerability 72 / compliance_regulatory 32`，四域和 1,345，8,941+1,345=10,286 自洽）；`other` 占比由 93.6%（立项测点）降至 **86.9%** | `git show HEAD:docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md \| grep -c '8,855'` → `0`（DEV_LOG/CHANGELOG 同 0）；`git grep -n "8,855\|1,467" -- '*.md' \| grep -v reviews/` → 0 命中；`sqlite3 -readonly backend/hotspot.db "select intel_domain,count(*) from hotspots group by 1;"` |
| 8 | 中 | 附录 B `intel_items 155 / draft 129（83%）` 与 §3.6/§4 的 `192 / 50 / 26.04%` 并存无时点 | 附录 B 该行改为**双时点**：立项基线（2026-12-02 05:00 sweep 前）155/129 → sweep 后 192/50 = 26.04% → 旧进程未注册新 job 时 06:32 复测 202/58 = **28.7%**；并随附复跑 SQL | `sqlite3 -readonly backend/hotspot.db "select status,count(*) from intel_items group by 1;"` → `archived 82 / confirmed 57 / draft 58 / rejected 5`（本批 06:41 复跑同值） |
| 9 | 低 | 运行期表述用现在时夸大生效范围 | DEV-0461 副收益句与 PRD §3.6 #2 ✅ 段统一加「**代码态**」限定 + 「运行态待后端重启生效」；PRD §3.6 #3 加**运行期漂移（fail loud）**段：`26.04% → 26.7% → 28.7%` 持续上升，**重启后端是 V1 运行期前置** | 复核期间 `advice_suppressions` 135→144 行（本批再增至 145），新增行全为 `no_relevant_profile` → 旧进程仍在重复落库，佐证重启未发生 |
| 10 | 低 | 两个 env 在 `backend/tests/` 零引用；`AGE_DAYS ≤ 0` 钳为 1（非关闭）未写入文档 | `backend/tests/test_advice_auto_tick.py` 新增 2 例：`test_intel_backlog_age_days_default_and_clamp_floor`（默认 7 / `30` 原样 / `0` 与 `-5` 钳为 **1** / 脏值回落 7）、`test_intel_auto_confirm_conf_default_and_clamp_range`（默认 0.6 / `1.5`→1.0 / `-0.2`→0.0 / 脏值回落 0.6）；DEV-0461 要点 4 与 CHANGELOG 已写明 (b) 的 `≤0` 语义与 (c) **不同** | `.venv/bin/python3 -m pytest backend/tests/test_advice_auto_tick.py -q -p no:randomly` → **23 passed**（本批前 21） |
| 11 | 低 | 本批代码位移使 PRD §3.6 既有**修复前**锚点整体失效 | §3.6 #1/#2/#3/#4 四行统一策略：旧行号显式限定为「**修复前锚点（DEV-0461 前）**」＋同处给出符号级现行定位（`_rank_by_interest` = `maintenance.py:351`、`INTEL_DOMAIN_BOOST_BRIDGE` = `interest_engine_service.py:96`、`get_intel_domain_boost_map()` = 同文件 L384；`advice_service.py` `def _record_suppression` L243 / `def active_suppression` L282 / 生成前回读 L368 / 写侧 L393、L488；`advice_api.py` `@router.get("/suppressions")` L128 / `@router.post("/suppressions/{suppress_id}/revert")` L144）；#4 行的 `advice_service.py:334-351` 一并改符号锚点（`MATCH_THRESHOLD` L50 / `def match_score` L85 / `if score < MATCH_THRESHOLD` L413） | `grep -n "^INTEL_DOMAIN_BOOST_BRIDGE\|^def get_intel_domain_boost_map" backend/services/interest_engine_service.py`；`grep -n "def active_suppression\|def match_score\|MATCH_THRESHOLD = " backend/services/advice_service.py` |
| 12 | 低 | `_inspect_sentinel/`、`docs/sentinel-v9/`、`sentinel-v9.html` 未入 `.gitignore` | `.gitignore` 末尾新增 3 条（标注为 v0.9.0 立项期本地探索产物，权威口径已入 PRD） | `git status --porcelain` → 三项不再出现（`git check-ignore -v sentinel-v9.html docs/sentinel-v9 _inspect_sentinel`） |

- **附加就地修正（复核外的自查）**: DEV-0461 退出判据①② 行有一处重复句（「`_recent_confirmed_intel()` 是滚动窗口」写了两遍）与复跑命令内多余的 `InterestEngineService as I`（未使用，影响命令可读性），已一并清理为与 PRD §3.6 #1 同一条复跑命令。
- **DEV_LOG 三层结构维护（本批）**: 写入 DEV-0462 后主文件达 **26 条 / 123,565 B**（超 `--keep 25` 与 120KB 双阈值），运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 25`（指纹先校验 `md5 -q` = `de4a65b74f913f462232a30e14753ce6`，与 `AGENTS.md` 登记一致）→ 主文件 **25 条 / 116KB**，`DEV-0437` 归档至 `docs/devlog/archive-DEV-0437_DEV-0437.md`，`DEV_LOG_INDEX.md` 同步为 **328 条（主 25 + 归档 303）**。复跑：`grep -c '^## \[DEV-' DEV_LOG.md` → `25`；`ls docs/devlog/ | wc -l` → `16`。
- **门禁（本批实测）**: `.venv/bin/python3 -m pytest backend/tests/ -k "intel or advice or interest" -q --tb=short -p no:randomly` → **200 passed / 4752 deselected（35.29s，exit 0）**；`python3 scripts/generate_meta.py --check` → **exit 0**，`{"jobs":54,"collectors":19,"routers":94,"services":151,"core_routers":73}`（本批未动注册代码）；`.venv/bin/ruff check backend/tests/test_advice_auto_tick.py backend/services/advice_service.py backend/scheduler/jobs/maintenance.py` → All checks passed。
- **Rule 12 fail loud（跳过/未做项，逐项披露）**:
  1. **未重跑全量 pytest** —— 依复核明示「无需重新全量取证」，本批改动为文档 + 注释 + 2 例纯函数断言（`_intel_backlog_age_days` / `_intel_auto_confirm_conf` 无 DB 依赖）；全量基线仍为 DEV-0461 的 **4,945 passed / 5 skipped**（`/tmp/pytest-full-v1.log`）。若 reviewer 认为注释改动也需全量背书，此为可指认缺口。
  2. **V1 出口条件未全部达成**：V1-5 金标集 n≥30 消融脚本**仍未落地**（与 AC-13 同源），本批**不**因 F5 收口而视为达成；PRD §4 V1 行仍标 ❌ 留在出口条件内。
  3. **运行态仍为旧进程**（PID 99517）：`intel_backlog_sweep` 已注册于代码态但调度器未装载，draft 积压率因此仍在上升（26.04%→28.7%）；`kill` 类命令在本代理禁用清单内，重启归 owner。
  4. **未做（超本批范围，登记后续）**：PRD §3.6 #5 与 §6.2 前端数值仍未逐条复跑；`ruff check backend/` 全量 246 项既有债未顺手修；`/api/health` 缺 `components.exec` 归 V2/V4。
  5. `docs/CHANGELOG.md` Known gaps 中 `86.9%` 与 `93.6%` 为**不同测点**（06:32 复测 / 立项基线 `docs/v0.8.10/STATUS_REPORT_2026-11-29.md#L87`），已标来源而非改写原值。
- **收口判定**: F5 12 条处置完毕（#7 以「复核引用文本不可定位 + 按意图复写」结，#1~#12 无遗留未修项），V1 代码态与文档态一致，**V1 批次按 F5 门收口**；运行期生效与金标集消融作为两条明示遗留项继续挂在 PRD §4 V1 行。
## [DEV-0461] v0.9.0 V1: K3 学习回路真生效（boost 桥 / suppression 回读 / draft 有界队列 + 背压）

- **时间**: 2026-12-02
- **类型**: core 内功能修复（backend 调度 + 服务层）+ 新增 job 1 个 + 单测；**无 migration**
- **关联模块**: backend:scheduler/jobs · backend:services · backend:repository（只读复用）· docs:权威PRD
- **关联文件**: `backend/services/interest_engine_service.py`（`INTEL_DOMAIN_BOOST_BRIDGE` L96-、`get_intel_domain_boost_map()` L384） / `backend/scheduler/jobs/maintenance.py`（`_rank_by_interest` L351、`_run_intel_backlog_sweep` L208、`intel_backlog_sweep_job` L303、`_INTEL_DRAFT_QUEUE_CAP_DEFAULT` L181、`intel_extraction_job` 背压块） / `backend/services/advice_service.py`（`_active_profile_ids` / `active_suppression` L282、生成前回读调用点） / `backend/services/intel_service.py`（`archive()`） / `backend/scheduler/scheduler.py`（job 注册） / `backend/scheduler/jobs/__init__.py`（import + `__all__`） / `backend/tests/test_advice_auto_tick.py` / `backend/tests/test_advice_suppression.py`（`TestSuppressionReadback`） / `backend/tests/test_feature_gates.py`（jobs 53→54） / `docs/ARCHITECTURE.md`（generate_meta --fix） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§3.6 #1/#2/#3 + §4 V1 行 + V1 详细任务状态列） / `docs/CHANGELOG.md`
- **动机（PRD §3.6 三断点）**: `PRACTICE_DOMAINS`（10 实践域）∩ `IntelDomain`（4 真实域）= `set()` → advice 排序节点 boost 恒 1.0 空转；`advice_suppressions` 生成路径不回读 → 学习闭环未合上；`intel_items` draft 立项时点 129/155=83% 无降级机制。
- **实现要点**:
  1. **V1-1 桥而非改轴**（owner 裁决「新增 intel_domain 维度查表，不改全局键轴」）：`INTEL_DOMAIN_BOOST_BRIDGE` 一对多映射（值为 `PRACTICE_DOMAINS` 中文名，复跑：`.venv/bin/python3 -c "from backend.services.interest_engine_service import INTEL_DOMAIN_BOOST_BRIDGE as b; print(b)"`）`compliance_regulatory→(合规管理,数据安全)` / `security_tech→(防御运营,应用安全,密码应用,AI安全,数据安全)` / `vulnerability→(漏洞挖掘,渗透攻防)` / `threat_intel→(威胁狩猎,应急响应)`；`other` **刻意不入表**（不参与加权，走 base 分并计 `key_miss`）。聚合口径 = **mean**：`max` 会让负反馈永不生效，`min` 会因单域误伤整条情报。
  2. **V1-2 三计数**：`_rank_by_interest(items, *, stats=None)` 不改写入参，产出 `boost_applied`（乘子≠1 实际生效的条数）/ `boost_uniform`（乘子按 1.0 计数的条数 = `len(items) - boost_applied`，**含未入桥项**，与 `key_miss` 非互斥）/ `key_miss`（未入桥的条数），并计入 advice tick 返回值与日志。兴趣引擎抛异常 → 退回上游「最近优先」原序，链路不停摆（R2 可见降级）。
  3. **V1-3 回读 + 画像集覆盖过期**：`active_suppression(intel_ref, *, repo, profile_repo)` 为**唯一判定口**（服务层与 advice tick 共用）；仅 `decision='no_relevant_profile'` 且 `reverted=0` 参与阻断；`no_profile` 属环境态不永久封禁。**本批新发现并修复的设计缺陷**：若只按 `intel_ref` 阻断，「先挡 13 条、后配新画像」会让这些情报永久静默 —— 正是本版本要消灭的静默失败类型。故增加覆盖判定 `current ⊆ judged` 才继续阻断（成立前提 = 写侧 `advice_service.py::generate_for_intel` 内 `if not created and len(blocked) == len(profiles) and blocked:` 判定（DEV-0462 复跑 = L487）保证 `candidate_profiles` 是判定时全量 active 画像集）。回读/画像读取失败一律 **fail-open**（不阻断生成），与写侧 fail-soft 对称。
  4. **V1-4 有界评审队列 + 创建侧背压**：job `intel_backlog_sweep`（`IntervalTrigger(hours=6)`）三步 = (a) `confidence ≥ θ`（`HOTSPOT_INTEL_AUTO_CONFIRM_CONF`，默认 0.6，钳位 [0,1]）**即自动确认，无年龄条件**；(b) `created_at` 超 `HOTSPOT_INTEL_BACKLOG_AGE_DAYS`（默认 7，`≤0` **钳为 1** 而非关闭）且 conf < θ 降级 `archived`；(c) draft 数 > `HOTSPOT_INTEL_DRAFT_QUEUE_CAP`（默认 50，`≤0` 关闭该步，脏值回落默认）时按「低置信优先、同级取最旧」溢出降级。`intel_extraction_job` 投料前统计 draft 条数，超限 WARN 并本轮跳过。**引入 (c) 的实测理由**：161 条 draft 全部产自 2026-12-01 单日批量（age<7d 零命中），θ=0.6 仅能确认 29 条 → 132/192=68.8% 不收敛；单靠 TTL 达不到 <30% 判据。
  5. **降级态选 `archived` 而非新增 `stale`**：`IntelItemStatus` 四态已含 `ARCHIVED` 且 `intel_items.status` 无 SQL CHECK → 零 migration。`intel_service.archive()` 与 `reject()` 三点刻意差异：不记 dislike 负反馈、不联动 `dismiss_for_intel`、不计人工驳回（否则系统学习被"我没来得及看"污染）。
- **验证（真库取证，改动前已 `.backup` 一致性快照 `/tmp/hotspot-pre-v1-20261202-0544.db` 131,661,824 B）**:
  - 退出判据①②：`_recent_confirmed_intel(24)` → pool=14；`get_intel_domain_boost_map()` → `{compliance_regulatory:1.0628, security_tech:1.0025, vulnerability:0.9073, threat_intel:1.06}`；`boost_stats={boost_applied:14, boost_uniform:0, key_miss:0}`；将 `get_intel_domain_boost_map` 置空后 `ablated_stats={boost_applied:0, boost_uniform:14}` 且 `ordering_changed=True`。**测点**：以上为 2026-12-02 05:44 sweep **前**、滚动 24h 确认池口径；`_recent_confirmed_intel()` 是**滚动窗口**（非静态集合），sweep 新确认 29 条后复跑现值 **pool=45 / boost_applied=45 / boost_uniform=0 / key_miss=0 / ordering_changed=True**（2026-12-02 06:30 +0800 测点，随确认量增长）。复跑（只读）：`.venv/bin/python3 -c "from backend.scheduler.jobs import maintenance as m; s={}; p=m._recent_confirmed_intel(24); r=m._rank_by_interest(p, stats=s); print(len(p), s, r[:5]!=p[:5])"`
  - 退出判据③：实跑 `_run_intel_backlog_sweep()` → `scanned=161 confirmed=29 archived=0 archived_overflow=82 queue_cap=50 failed=0 draft 161→50 total_intel=192 backlog_rate=0.2604 threshold=0.6 age_days=7 truncated=False`；SQL 独立复核 `select status,count(*) from intel_items group by 1` → `archived 82 / confirmed 55 / draft 50 / rejected 5`。
  - 阻断回读复核（**快照口径** = `/tmp/hotspot-pre-v1-20261202-0544.db`）：`advice_suppressions` 126 行 / **13** distinct `intel_ref`（全部 `no_relevant_profile` + `judged_by='ai'`，其中 13 refs 现为 confirmed）→ 修复后 `active_profiles=1 / suppress_refs=13 / blocking_now=13 / stale_expired=0`。副收益：修复前每 tick 对 13 条重复走 AI 语义判定并重复落库（126/13≈每条 10 轮），**代码态**已于 LLM 之前剔除（运行态待后端重启生效）。**活库测点 2026-12-02 06:28 +0800**：145 行 / 20 distinct / `sum(reverted)=0` / `stale_expired=0` —— 旧进程仍在重复落库，佐证「必须重启」。复跑：`sqlite3 -readonly /tmp/hotspot-pre-v1-20261202-0544.db "select count(*),count(distinct intel_ref) from advice_suppressions;"` 与同命令换 `backend/hotspot.db`。
  - 单测：`backend/tests/test_advice_suppression.py` + `test_advice_auto_tick.py` → 37 passed；定向 `-k "intel or advice or interest or scheduler or job or meta or suppress or workbench"` → 391 passed / 4559 deselected。全量 pytest 结果见下方「门禁」行（Rule 12 披露）。
- **测试证据强度调整（如实披露）**: 删除 `test_advice_auto_tick.py` 中以 mock 替换 `active_suppression` 的 `test_generate_for_intel_returns_empty_when_suppressed`（证据弱：断言的是 mock 而非真实判定），改为在 `test_advice_suppression.py::TestSuppressionReadback` 用真仓储 + `_FakeAI.calls` 计数断言「命中阻断 → `created==[]` 且 `ai.calls==0`（配额真实省下）」与「新增画像后 `len(created)==6`（2 画像 × 3 类）且 `ai.calls==2`」。
- **门禁**: `python3 scripts/generate_meta.py --check` → OK `{"jobs":54,"collectors":19,"routers":94,"services":151,"core_routers":73}`（新增 1 job，AGENTS.md 数字 7/7、版本一致性 OK）；`.venv/bin/ruff check <6 touched files>` All checks passed；**全量 pytest `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` → 4,945 passed / 5 skipped / 0 failed（829.58s，exit 0）**（上一基线 4,929，本批 +16 用例）。**Rule 12 跳过项逐项披露（复跑：`.venv/bin/python3 -m pytest <下列 5 文件> -q -rs`）**：① ② ③ ④ `backend/tests/test_import.py` 4 例 —— `reason: legacy backend/cache_data.json not found`（历史导入路径已废弃，环境性）；⑤ `backend/tests/test_c03_startup_health.py:79` —— `reason: 后端 8000 不可达 / /api/health 无 components.exec 字段, 跳过断言（实际返回 keys=['db','disk','scheduler_running','version']）`——**此例不是环境噪音**：暴露 `/api/health` 缺执行引擎分量，已登记为 V2/V4 输入。
- **遗留（不在本批范围，fail loud）**: ① V1-5 金标集 n≥30 消融脚本**未落地**（与 AC-13 同源），本批以「真库 14 条池消融 + 单测翻转对」替代排序变化证据，不声称金标集完成；② `intel_domain` 分类器 `other` 占比 93.6%，误标率高 → 桥收益被上游分类质量封顶，归 V3；③ `boost_applied` 未持久化到观测表，界面可见性归 V4；④ `generate-batch` API 的 `failed` 计数会包含被阻断条目（语义歧义），待 V4 一并处置；⑤ **运行中后端 PID 99517 为旧代码，调度器尚未注册 `intel_backlog_sweep`，需重启生效**（作业注册已有静态与测试证据：`test_feature_gates.py::test_registered_job_count_matches_scheduler` 断言 `add_job` 调用数 == 54、`test_core_jobs_never_gated` 断言 `intel_backlog_sweep` 属 core 永不门控；`kill` 类命令在本代理禁用清单内，故运行期生效由 owner 重启完成，本批不擅自中断其会话）；⑥ 全量 skip 复核顺带发现 **`GET /api/health` 无 `components.exec` 分量**（`test_c03_startup_health.py` 因此跳过）—— 与 V4「引擎降级上屏」和 V2「`pi_executor_enabled` 语义对齐」直接相关，已登记为 V2/V4 输入。
- **PRD 更正**: §4 V1 行旧引「owner 裁决见 `V0.9.0_PI_SCOPE.md` §3」**有误** —— 该节内容为 allowlist 目录清单，与 boost 键轴无关；已就地更正为「owner 2026-12-02 会话内裁决」并指向本条。
## [DEV-0460] v0.9.0 立项: 权威 PRD 全面改写（三内核 / V1~V5 分期 / 事实基线复跑 / 九章版物理拆分归档）

- **时间**: 2026-12-02
- **类型**: 单一权威 PRD 重大变更（non-core 文档域）+ 归档拆分 + 门禁；**业务代码零改动**
- **关联模块**: docs:权威PRD · docs:archived · docs:audit · reviews
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（改写） / `docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md`（新，物理拆分产物） / `docs/audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md`（新，裁决依据） / `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md`（新，AGENTS.md 要求的对齐留痕） / `reviews/A-2026-12-02-断言复核.md`（新，5/5 成立） / `DEV_LOG.md` / `DEV_LOG_INDEX.md` / `docs/devlog/archive-DEV-0434_DEV-0430.md`（拆分新归档） / `AGENTS.md`（DEV_LOG 计数声明同步）
- **裁决依据**: 2026-12-02 deep-audit 五框架第一性原理复诊（HEAD `a634596` / 分支 `feat/v0.9.0-agent-native`）；owner 已裁决「全部放开前期裁决限制、重构整个系统、一切以安全资讯 AI Agent 开发为方向」。**结论：原 PRD 作为方向叙述成立、作为可执行契约不成立**（事实基线失真 3 个数量级 + 飞轮仅第一环自动闭合 + 双本体未收敛）。
- **改写要点（11 处结构性 Edit）**:
  1. **状态头**: 日期 2026-12-02 / 状态 **v0.9.0 立项** / 真相源改为「每个事实性数字必须随附一条复跑命令」。
  2. **撤销 blanket 免责**: 原「行数未经复证不能当生产事实」删除线作废，§2.2/§2.3/§3.1/§3.6 全部以 `sqlite3 -readonly backend/hotspot.db` 复跑取证。
  3. **§3.1 双本体复诊**: 判定 **未收敛且比 09-14 更严重**（`v1_materials` 6→9,208 / `v1_signals` 5→9,200 / `v1_evidence_receipts` —→18,632 自动写，而主线 `v1_knowledge` 仅 6）；新增**四轴收敛裁决表**（供给 `hotspots` / 工作 `intel_items` / 经验 `v1_knowledge` / 真源 `llm-wiki-2.0/*.md`；三表降为只读投影或停写）+ 硬指标「九对象表每行三列非空，做不到 V3 不得收口」。
  4. **新增 §3.6**: 学习回路四断点（boost 轴错配恒 1.0 / `advice_suppressions` 只写不读 / draft 积压 129·83% / 相关性门实为词面压线 3/3 `match_score=0.5000`）+ **静默失败清单 5 条** + 判定纪律「只写日志不算可见」。
  5. **§4 整章改写**: F0~F5 **作废**（三条理由：研究/执行闭环混序、退出条件建在应降级的 `v1_signals` 本体上、执行器默认只读与全放开裁决冲突）→ **V1~V5** 每行给可数退出条件（V1 `boost_applied>0`+消融致排序变化+draft 积压率<30%；V2 `auto_run_7d≥5`+`run_receipt_rate=100%`+无 queued>24h；V3 转化率≥1%+周增量由 job 产生+溯源率 100%+九对象三列无空）。
  6. **详细任务三表**: F0 任务块 → V2-1~V2-8（B1~B4 落地、`pi_executor_enabled` 语义对齐、migration 146+）/ V3-1~V3-6（intake 挂调度、四轴收敛、死表处置、差值归因）/ V4-1~V4-5；保留「原 F 期来源」列做映射；**已移除任务**说明（F0-1 已有证据不重开、F0-2 非承重）。
  7. **§5.1 P1-0** 改为「已由 V2 取代」+ **Rule 7 冲突显式记录**：「workspace 外写 = 不做」被 B1 推翻，其余三条继续有效。
  8. **§7 风险**: R2 改写 + 新增 R10~R14（boost 恒 1.0 已发生 / gate 开执行体关无人报警 / 双本体稀释 KPI / 全放开与历史安全条款冲突 / DMG 内嵌后端分发面）。
  9. **附录 B 全表重写**为代码规模 + 库内事实两张表，`event_types` 旧记 5 作废改 **11**，附 ±10 行采集漂移提示。
  10. **§6.1 架构数字对齐当前权威口径**: routers 92→**94** / core_routers 71→**73** / services 146→**151** / jobs 52→**53** / Tests 4,7xx→**4,928 passed + 5 skipped**；collectors 19 / gates 10 / MCP 21 / 迁移 142 不变。**§6.2 前端如实标注为 2026-11-19 未复跑快照，禁止作验收基线**。
  11. **物理拆分（P2-2）**: PRD 803 行 → **620 行**，尾部叠加的 v0.8.6 九章版（181 行）移入 `docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md`（`status: archived` frontmatter + `# 已废止` 横幅双满足 AGENTS.md 与本仓归档惯例）→ 「唯一权威 PRD」字面恢复成立；拆分用 `python3` 按 1-indexed 行界切分并 `assert lines[622].startswith("# v0.8.6")` + `assert not out.exists()` 双保护，非手工搬运。
- **验证（强证据优先）**: `grep -n "^# v0.8.6" docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` → **零命中**（拆分完成）；`grep -n "未经本轮复证"` → 命中 1 处 = 我自己新写的 L15 作废声明中对旧口径的**引述**，非残留免责条款（如实披露，Rule 12）；`sqlite3 -readonly` 逐表复跑行数与附录 B 一致；boost 交集复跑 `set(PRACTICE_DOMAINS)&{4域}` → `set()` 成立。
- **门禁**: `python3 scripts/generate_meta.py --check` exit 0（`{"jobs":53,"collectors":19,"routers":94,"services":151,"core_routers":73}` + 数字一致性 7/7 + 版本一致性）· `python3 scripts/harness_analyze.py --check` errors=0 / warnings=5（waived）· `.venv/bin/ruff check backend/` All checks passed。**纯文档改动未触碰代码，故未重跑 pytest/vitest**（沿用 v0.8.12 B4 终态）。
- **DEV_LOG 三层结构维护**: 本批开工前 `DEV_LOG.md` = 118,957 B / 30 条，贴近 120KB 上限 → 跑 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 25`，主文件保留 **25 条 / 102,276 B**，归档 5 条 → 新文件 `docs/devlog/archive-DEV-0434_DEV-0430.md`。
- **待 owner 确认（唯一未决项）**: `AGENT_ENGINE_ALLOWED_PATHS` 首发目录清单（提议 `workspace/` + `llm-wiki-2.0/` + `backend/config/*_skills/`；`docs/` 二期；`backend/` 源码树不放）。
- **F5 复核处置（`reviews/B-PRD-2026-12-02.md`，无上下文只读 reviewer）**: 五断言结论 = P1 成立 / P2 成立但范围须收窄 / **P3 不成立** / P4 成立但措辞与结构须修正 / P5 成立但须加限定语。据此回改 PRD 11 处：
  1. **P3 必改（事实错误）**：原「`advice_suppressions` 只写不读、消费点仅 `advice_api.py`」被反证 —— `backend/services/workbench_kpi_service.py:96-98` 有裸 SQL SELECT，`suppressed_ai` 参与 **K1 分子与 K5**，经 `backend/api/workbench_kpi_api.py:30-31` 暴露；另有 `backend/services/advice_service.py:647,649` `revert_suppression` 回转写。措辞统一收窄为「**生成路径只 INSERT 不回读 → 不参与下一轮排序/判定**」，消除与 K1 口径的自相矛盾（L68/L98/L112/L188/§3.6 #2/L417/§7 R10 共 7 处）。
  2. **P2 收窄**：boost 空转**仅限 advice 排序节点**；`get_boost_map()` 另有 feed（`backend/api/hotspots.py:79`）/ digest（`digest_service.py:206-236`）/ pick（`pick_service.py:60-66`）三处 `practice_domain` 键轴正常 → 新增 §3.6 **#1b** 行明示「K3 不可整体判死」，并补 `compliance` ≠ `compliance_regulatory` 键名陷阱。
  3. **P4 措辞**：引擎降级**非「无任何信号」** —— `backend/main.py:143-149` 启动 log、`backend/api/agent_engine_api.py:64-66` status 透出 `last_error/token_configured`、L89-92 手动 start 带 detail；真实缺口 = 前端无 UI 入口。判定纪律同步改为「只写日志与控制面 API 不算可见（须界面可达）」。
  4. **P4 结构**：`pi_executor_enabled`（`execution_runner` 子系统）与 `agent_engine` gate（引擎控制面）**非同一执行体的相反语义**，§3.6 #2 与 R11 改写；并新增 **§3.6 附列 finding** —— `execution_runner` 在 api/services/scheduler 三域实测零生产调用者（仅 tests + `scripts/drill_v089_c5.py`/`c6.py`），属**未接线死代码**，V2 须显式决定接线或绕开（附复跑 grep 命令）。
  5. **P5 限定**：`legacy_promote_due_job`（`backend/scheduler/scheduler.py:592`，经 `scripts/legacy_migrate_v1.py:692` 写 `v1_knowledge`）已注册 → 在 L66/L181 补「实测库内 0 行 legacy 态、该 job 未产生实际写入，结论不变」。
  6. 数字对齐：`advice_suppressions` 30 → **39**、`v1_knowledge` 行数改标「复核复跑数」；§0 状态头与附录 A 复核登记新增 B-PRD 条目（4 成立含收窄 / 1 不成立）。
- **复核后门禁复跑**: `python3 scripts/generate_meta.py --check` exit 0（`{"jobs":53,"collectors":19,"routers":94,"services":151,"core_routers":73}` + 数字一致性 7/7 + 版本一致性）。
- **下一步**: 创建 v0.9.0 Goal 正式启动开发（V1 实现批另开会话，DEV-0461 起号）。
## [DEV-0459] v0.8.12 收口增强①②③: 版本真源对齐 / KPI 代理口径注记 / 路由断言约定固化

- **时间**: 2026-12-01
- **类型**: 治理增强（non-core：版本真源 + 文档台账 + 1 面板文案 + 1 AGENTS 约定 + 1 测试类）
- **关联模块**: backend.version · docs.changelog · docs.progress · frontend.components.sentinel.advice · backend.api.agents
- **关联文件**: `backend/version.py` · `frontend/package.json` · `docs/CHANGELOG.md` · `PROGRESS.md` · `AGENTS.md` · `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx` · `backend/api/AGENTS.md` · `backend/tests/test_advice_api.py`
- **明细**:
  - **① 版本真源与台账脱钩修复**: `APP_VERSION` 0.8.10 → **0.8.12**（owner 裁决「直接 bump」），
    `version.py` docstring 按既有模板补 **v0.8.11**（引擎活化三件 / gate `agent_engine` 默认开 R1
    覆盖 D5=a / NAV4→NAV3 R4 / B2~B5）与 **v0.8.12**（KPI 面板 / `advice_suppressions` migration 145 /
    降 ai_fail / θ 周抽检）两段版本族说明；`frontend/package.json` 同步 0.8.12。
    `docs/CHANGELOG.md` 补 `[0.8.12]` / `[0.8.11]` 两节（原顶部只有 `[Unreleased]` + v0.8.10 P6）；
    `PROGRESS.md` 活跃段头从停在 2026-11-17 v0.8.9 刷到 2026-12-01 v0.8.12（含 G1 即日启动、
    全部改动未 commit、v0.9.0 重构裁决、v0.8.9 tag 待 2026-12-14 满窗）。
  - **② KPI 面板目标文案与生产量纲错配收敛**: `METRICS` 中 K3 / K4 目标串加 **「代理口径」** 标注
    （生产 `match_score` 为画像词面确定性分、K4 无独立人工动作台账）—— 原先表头只显示
    `目标 ≥0.70 / ≤0.10 次/条` 的验收阈值，与 tooltip 里的后端 notes 免责声明并存，
    G1 试点期 owner 易把代理值当真实达标度。
  - **③ `_IncludedRouter` 假阴性坑固化 + 断言推广**: `backend/api/AGENTS.md` 新增**硬约束 8** ——
    路由可达性断言必须走 `app.openapi()["paths"]`，**严禁** `{r.path for r in app.routes}`
    （本版本 `include_router` 生成 `_IncludedRouter` 节点无 `.path`，实测 97 routes 仅 8 个
    distinct path → 假阴性），并给出裸 `FastAPI()` 用例不证明生产装配的模板；
    同型断言从 `test_workbench_kpi_api.py` 推广到 `test_advice_api.py::TestRealAppRegistration`
    （`/api/v1/advice` + `/generate` + `/{advice_id}/adopt` + `/suppressions` 四端点 + 方法断言）。
- **门禁盲区修复（fail loud）**: `generate_meta.py` 的 `check_agents_version()` 正则要求
  `当前状态 (YYYY-MM-DD, vX.Y.Z)` **右括号紧邻版本号**，而根 `AGENTS.md` L3 实际写成
  `v0.8.10 · annotated tag ...)` → **不匹配即 `return []` 静默通过**，版本一致性校验长期失效。
  本次把 tag/release 留痕移出括号（改 `〔发布留痕：…〕`）使门禁**复活**，实证：
  正则现捕获 `0.8.12` 且与 `version.py` 一致 → `--check` 三行 OK。
- **验证**:
  - `.venv/bin/python3 -m pytest backend/tests/test_advice_api.py test_workbench_kpi_api.py
    test_agent_engine_b1.py -q` → **45 passed**（含新增生产装配断言；首轮该断言以
    `/api/v1/advice/adopt` 误判失败 → 核实真实路径为 `/{advice_id}/adopt` 后改正，
    证明该断言确有鉴别力）；`ruff check` → All checks passed。
  - `scripts/generate_meta.py --check` → exit 0（数字 94/53/151/73 + AGENTS 7/7 + **版本一致性复活**）。
  - `cd frontend && npx tsc --noEmit` → exit 0。
- **遗留**: `AGENTS.md` / `CLAUDE.md` / `PROJECT.md` / `README.md` / `docs/ARCHITECTURE.md`
  正文仍有多处「v0.8.10 主线」叙述（非头部声明，门禁不覆盖），随 v0.9.0 重构治理批统一改写。

- **落盘**: 还原点 commit **781ccd7**（main，工作树 0 脏文件，5 门禁全 Passed）；
  重构分支 **feat/v0.9.0-agent-native** 已从该点切出。拆四批提交**不成立**——pre-commit 的
  `generate_meta --check` 会 stash 未暂存改动，使文档批与代码批的数字/版本门禁互相失明
  （实测假失配 routers 94 vs 92、AGENTS v0.8.12 vs version 0.8.10），故合为单次基线提交。
  另: `gitleaks` 拦下 `generic-api-key` **误报**（同一条 `from backend.api import ...` 里并列两个
  以 `_api` 结尾的模块名，被正则当作 key=value），`gitleaks stdin` 复现证明拆行即不复现，
  未建 allowlist、未 `--no-verify`。
- **下一步 (v0.9.0 / owner 2026-12-01 裁决)**: ①写 `docs/v0.9.0/` 版本族计划 +
  治理改写（`frontend/src/AGENTS.md` 硬规则 0 解禁、权威 PRD 同步、
  `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-01.md` 留痕、DEV-0460 起号）；
  ②pi 二次开发四件（工具面放开 read/write/edit/bash —— **owner 已裁决连安全闸一并放开**，
  建议仍限 workspace 根 + 全量审计，作用域边界待 owner 确认 / R2 降级可见 API 字段 + 前端标识 /
  sessions+skills 接生产链路（现零调用方）/ P1-0 执行器接 `v1_runs` 需 migration 146+）；
  ③三页职责重构（资讯＝轮询 / 工作台＝知识+行动聚焦 / 设置＝功能设置+能力补齐）；
  ④Mac DMG（Electron 壳 + 内嵌后端，签名/公证凭据不入仓）。
## [DEV-0458] v0.8.12 B4: 观测与打磨收尾 (KPI 面板 K1~K5 / 降 knowledge:ai_fail / θ 周抽检口径)

- **时间**: 2026-12-01
- **类型**: 批次实现（core：1 service + 1 router + 1 core_router + 1 留档模块；non-core：面板组件 + API 客户端 + colocated 测试；docs：RUNBOOK / ARCHITECTURE / CLAUDE）+ F5 复核收口
- **关联模块**: backend.services.workbench_kpi · backend.api.workbench_kpi · backend.services.ai_failure_archive · frontend.components.sentinel.advice · docs.runbook
- **关联文件**: `backend/services/workbench_kpi_service.py` (新) · `backend/services/ai_failure_archive.py` (新) · `backend/api/workbench_kpi_api.py` (新) · `backend/api/_registry_extensions.py` (include_router) · `backend/core/routers.py` (白名单) · `backend/services/knowledge_intake_service.py` (重试+契约+留档) · `backend/tests/test_workbench_kpi_api.py` (新, 6) · `backend/tests/test_workbench_pilot_retry.py` (新, 6) · `frontend/src/api/workbenchKpi.ts` (新) · `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx` (新) + colocated test (4) · `frontend/src/components/sentinel/WorkbenchPage.tsx` (挂载) · `docs/RUNBOOK.md` §θ 抽检 (新段) · `docs/ARCHITECTURE.md` (数字+NAV3 对账) · `CLAUDE.md` (repo 数) · `reviews/B-v0.8.12-B4.md` (F5)
- **明细**:
  - **B4.1 KPI 面板 (FR-P1-02 / AC-15)**: 只读聚合 `get_daily_kpi(days≤90)` — 分母基座 = 当日有
    `advice_drafts.created_at` 或 `advice_suppressions.created_at` 痕迹的 distinct `intel_ref`;
    K1 = (建建议且已回填 case_id) ∪ (`decision=no_relevant_profile` 且 `judged_by=ai`) ÷ 参与条目;
    K2 = 有建议条目 ÷ 参与条目; K3 双口径 (`overall` 分母=参与条目 / `with_advice` 分母=有建议条目,
    面板主列) — **每条目取建议行最高 match_score 后求均值**; K4 代理 = 当日 `updated_at` 落窗且
    `≠created_at` 且非 `intel_rejected` 自动联动的状态变迁行数 ÷ 参与条目 (**分子/分母不同池**);
    K5 = decision 与 reason_summary 均非空的阻断行 ÷ 当日阻断行, 0 行 → `null` (从 0% 起算, 不伪装 0)。
    `GET /api/v1/workbench/kpi?days=7` 每格带 value+分子/分母+细分, **口径 notes 由后端下发、
    前端 tooltip 原样透传** (禁前端自造解释文案); 零图表库、零新路由/菜单/壳 (NAV3 硬规则 0)。
  - **B4.2 降 knowledge:ai_fail (FR-P1-03 / AC-13)**: ①prompt 更严输出契约 (首字符 `{`、末字符 `}`、
    禁代码围栏与前后解释、顶层键固定 + 类型约束); ②`_MAX_ATTEMPTS = 3` (1 + 最多 2 次重试, pi 串行
    无 sleep), `_parse_output` 两级鲁棒 (ai_hub 容错 → 截取首个平衡 `{...}` 再解析); ③重试耗尽仍失败
    → 新模块 `ai_failure_archive` 落 `workspace/ai-failures/ai-failures-YYYY-MM-DD.jsonl`
    (字段白名单 ts/stage/ref/input_sha256(16)/input_head(200)/raw(2KB)/error(500), **无自动保留策略**,
    写失败仅 warning 不影响主链, env `HOTSPOT_AI_FAILURE_ARCHIVE_DIR` 隔离)。打点判据
    `detail="ok" if out else "ai_fail"` 未改; advice 侧 2 次尝试口径未回退。
  - **B4.3 θ=0.6 试点周抽检 (OQ-04 校准依据)**: `docs/RUNBOOK.md` 新增「θ 自动确认周抽检」段 —
    θ 现状与代码真值 (`_INTEL_AUTO_CONFIRM_DEFAULT=0.6` / env 覆盖 / clamp[0,1] / 判定 `conf >= θ`)、
    正向抽检与反向抽检 SQL、每周 10 条记录表列定义、误判判据 (AC-03/S2/S1/S6)、回转与告警动作、
    只读铁律。**回滚底线纠正**: `θ=1.0` 为「≈停自动确认」**非绝对全停** (confidence 恰为 1.0 仍会确认)。
  - **F5 复核与文档对账收口**: 复核 `reviews/B-v0.8.12-B4.md` (两轮: 首轮输出未落盘已丢失, 第二轮
    reviewer 换视角重跑并复验修复)。修 reviewer findings — NOTES 三处口径漂移 (K3 条目级 max /
    K4 不同池 / 孤儿键 `k1_suppressed` 并入 `k1` 使 tooltip 可达)、RUNBOOK 97 条快照化、留档 docstring
    补齐; **数字口径对账**: `docs/ARCHITECTURE.md:7/:31` 旧值 92/52/146/71 → AST 实测 **routers 94 /
    jobs 53 / services 151 / core_routers 73**, `repository/ 48`→53 且 `CLAUDE.md` 46→53;
    **门禁盲区**记录: `generate_meta.py --check` 的 `_ARCH_NUM_PATTERNS` 只核对五类槽位, 覆盖不到
    叙述行与 ASCII 图行 → 这类文档行须人工同步 (已在 L7 注记)。顺带闭合 DEV-0448 遗留: ARCHITECTURE
    的「SentinelShell 四菜单」两行改 NAV3 三菜单 + `/knowledge` `/action` 路由直达注记。
  - **口径对账纠正 (记录)**: ai_fail 基线「8 次」为**全矩阵**口径 (full 4 + no_advice 2 + no_action 2,
    每配置 n=30; B4 短跑 5 配置产物各 ai_fail=0), 出处 `V0.8.12_PRD.md:155` (RQ-11) 与
    `V0.8.12_ABLATION_REPORT.md:61` — 此前引用的 `V0.8.12_DEV_PLAN.md:46` 实际不含该数字。
- **验证**:
  - 后端全量 `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` → **4,928 passed / 5 skipped,
    0 failed** (首轮 585.83s)；**补强后复跑 → 4,929 passed / 5 skipped, 0 failed** (528.72s;
    +1 = `TestRealAppRegistration` 生产装配断言，见「收口补强」)。**+1 例归因**: 基线 4,915 系 B2 时点数, B3.1 新增
    `test_dismiss_with_reason_persists_trace` (+1) 后 B3 仅跑定向未跑全量, 4,915+1+12(B4)=4,928 自洽。
  - 定向 `test_workbench_kpi_api.py + test_workbench_pilot_retry.py` → **12 passed**（补强后 **13 passed**）;
    `ruff check backend/` → All checks passed; `generate_meta.py --check` → exit 0 (数字 + AGENTS 7/7)。
  - 前端 `npx tsc --noEmit` → exit 0; 全量 `npx vitest run` → **112 files / 758 passed**
    (较 DEV-0457 的 753 +5, 其中 B4.1 colocated 4 例, 余 1 例未逐文件归因 — 0 失败不影响结论);
    `npx vite build` → **exit 0** (仅既有 browserslist / chunk>500kB 告警)。
- **收口补强 (owner 拍板同批执行)**:
  - **测试隔离加固**: 新增 `TestRealAppRegistration::test_route_reachable_in_production_app` — 断言
    `backend.main.app.openapi()["paths"]` 含 `/api/v1/workbench/kpi` 且方法为 `get`, 闭合「裸
    `FastAPI()` 用例不证明生产装配可达」缺口。踩坑实录: 本仓 FastAPI 版本 `include_router` 生成
    **`_IncludedRouter` 节点 (实测 90 个, 无 `.path` 属性)**, 以 `{r.path for r in app.routes}` 取路径
    会**假阴性** (实测 97 routes / 仅 8 个 distinct path), 首版补强用例因此误判「未注册」→ 断言必须走
    openapi 契约面。首轮 review 所称「conftest 留档 env 在 try 内 setdefault」经 `git diff` 核实
    **不成立** (实为 `backend/tests/conftest.py:80` 模块级强制赋值), 已按 fail loud 在 review §6-① 更正。
  - **E2E 浏览器走查 (PASS)**: `scripts/restart_backend.sh` 重启 8000 (旧进程早于 router 落地, curl 返
    `E_NOT_FOUND`) 后走查 `http://localhost:8898/work` — 面板唯一 `<table>` 7 列齐; 2026-12-01 行
    `K1 100.0% 1/1 · K2 0.0% 0/1 · K3 — · K4 0.00/条 0/1 · K5 100.0% 3/3 · 判定条目 1` 与后端
    `GET /api/v1/workbench/kpi` 实测**逐格一致**; 空样本日 (11-30) 五列渲染 `—` 非伪装 0.0%;
    表头/单元格 `[title]` 透传后端 NOTES 6 段原文 (含 K4 不同池警示); console **0 条 error**
    (仅 React Router v7 future-flag 提示 2 条, 既有无关)。
  - **G1 内部试点即日启动** (owner 单机 1 周、只观察不采纳; KPI 面板 + θ 周抽检为观察工具):
    就绪性实证 `/api/health` → scheduler.ok=True、53 jobs 含 `advice_auto_tick`;
    `GET /api/v1/advice/suppressions?date=2026-12-01` → 今日 3 条真实阻断
    (`decision=no_relevant_profile` + `reason_summary` 非空 + `candidate_profiles` 有值)。
- **遗留 (如实)**: ①全批未 commit (owner 禁 git), B4 新文件多为未跟踪态, 「干净检出 + CI」不可验证;
  ②AC-13 正式 n=30 消融 **owner 裁决暂缓**, 并入 G1 试点期观察 (本批以定向单测 + 短跑零 ai_fail 留档);
  ③θ 周抽检记录表只给口径未建实体表, 由 owner 按 RUNBOOK 手工落;
  ④K3/K4 为代理口径 (词面分 / 无动作台账), 面板目标文案与生产量纲并存, G1 试点期观察是否改文案;
  ⑤E2E 只验桌面宽度, 窄屏 (≤768px) 面板横向溢出待 G1 期实机复看。
## [DEV-0457] v0.8.12 B3: 前端 /work 收口 (派生状态四态 / 「已挡条目」区 / 采纳并立项单按钮)

- **时间**: 2026-12-01
- **类型**: 批次实现（前端 non-core：组件 + API 客户端 + colocated 测试，零后端 / 零 gate / 零路由树 / 零一级菜单）
- **关联模块**: frontend.components.sentinel · frontend.api
- **关联文件**: `frontend/src/api/advice.ts` (新增 adoptAdvice / listSuppressions / revertSuppression + AdoptAdviceResponse / AdviceSuppression 等类型; buildQuery 放宽 boolean) · `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx` (派生四态 + adopt 按钮 + 驳回理由引导) · `frontend/src/components/sentinel/advice/SuppressedItemsPanel.tsx` (新组件) · `frontend/src/components/sentinel/WorkbenchPage.tsx` (挂载已挡区块) · 三个 colocated 测试 (`AdviceQueuePanel.test.tsx` 重写 / `SuppressedItemsPanel.test.tsx` 新建 / `WorkbenchPage.test.tsx` 补 suppressions mock + 区块挂载断言)
- **明细**:
  - **T1 派生状态四态 (AC-08 / R-08)**: `deriveAdviceState(d)` (export, 供测试直断) 按 PRD §6.3
    定义表渲染: draft→「待你审」/ confirmed±case_id→「已采纳，可立项」或「已立项 CASE-xxxx」/
    dismissed→「已驳回（可重新生成）」。**已立项判定只用 `case_id IS NOT NULL`, 不看 status**
    (escalate 只回填 case_id 不改 status 的后端事实)。回归用例编码 WHY: confirmed+case_id 行
    必须显示「已立项」且不得出现「待审/可立项」、不再有立项按钮。原「草稿/已确认/已忽略」
    status 直显与「已升格 Case」文案全部替换。
  - **T2 「已挡条目」区 (AC-06)**: 新组件 `SuppressedItemsPanel` 放既有 `sentinel/advice/` 域,
    消费 `GET /api/v1/advice/suppressions` 按日查看 (date 输入, 缺省今天); 每条显示 intel_ref /
    decision 中文文案 (no_relevant_profile=画像均判无关 · no_profile=未配置画像 · other=其他) /
    judged_by (ai=AI · literal_fallback=字面兜底) / 候选画像数 / 判定时点 / reason_summary;
    单条「我不同意」→ `POST …/suppressions/{id}/revert`, 成功后**行标「已回转」保留不消失**
    (审计留行, 按钮置 disabled)。空态「今日无阻断」/ 非今日「{date} 无阻断记录」; 错误态
    role=alert 提示条不白屏。挂载 = WorkbenchPage (/work) 尾部能力区块, NAV3 硬规则 0 合规
    (零新路由/零新菜单/零新壳; nav4_shell 守卫测试绿)。
  - **T3 采纳并立项 (AC-09) + 驳回理由引导 (AC-07 入口)**: draft 行单按钮「采纳并立项」调
    `adoptAdvice`; 响应 `ok:true` → 行转「已立项 CASE-xxx」+ 提示, `ok:false && retry:true` →
    提示「已采纳，立项失败可重试：{error}」且行保持 confirmed 露出「立项」重试按钮 (不静默吞
    中间态)。confirmed+case_id 行无动作按钮 (已立项)。驳回按钮改为两段式: 点击展开理由输入
    (placeholder 引导, 不强校验, PRD §6.3「可选但强引导」) →「确认驳回」调 dismiss。
  - **已知边界**: 后端 `POST /{id}/dismiss` 无 reason 参数 (B2 契约只读不改), 驳回理由当前仅
    UI 引导、不持久化、不回灌 — 记入遗留, 理由落库需后端补参 (B4/下版)。
- **验证** (三门实跑末行):
  - `npx tsc --noEmit` → **exit 0**。
  - `npx vitest run src/components` → **Test Files 79 passed (79) / Tests 471 passed (471)**
    (改前基线 78 files / 461 tests, +1 文件 +10 例, 0 失败)。全量 `npx vitest run` →
    **111 files / 753 tests passed** (NAV3 壳守卫无回归)。
  - `npx vite build --logLevel error` → **exit 0** (browserslist 6 个月旧提示为既有 warning)。
  - **命令偏离如实**: DEV_PLAN 3.1 验收命令带 `-q`, vitest 2.1.9 不支持该 flag (CLI 解析报错),
    按无 `-q` 等价执行。
- **跳过项 (如实)**: DEV_PLAN 3.4 E2E 浏览器走查 (TRAE-browseruse 8898/8001) 未做 — 由父任务
  另行执行; F5 独立复核 `reviews/B-v0.8.12-B3.md` 未派发 — 批次收口由父任务组织。
- **未触碰**: `backend/` 全部 (契约只读) · `routes/index.tsx` · SentinelShell/bandnav ·
  feature_gates · 任何 git 操作 (无 commit/push)。
- **B3.1 收口补记（同日，F5 前置自查发现 AC-07 半接线）**: 前端收集驳回理由但 `dismissAdvice` 不传、后端 `POST /{id}/dismiss` 无 reason 参数 → 理由静默丢弃（既有测试只断言 POST 不断言 body，弱断言放过）。最小闭合五处：`advice_repo.dismiss_manual`（留痕 body_json `dismiss_reason='manual'+dismiss_note`，同联动模式不加列，WHERE 守卫防覆盖历史行）· `advice_service.dismiss(reason=None)` · `advice_api` dismiss 端点 `Body(None, embed=True)`（文件仍 147 行 ≤150）· 前端 `dismissAdvice(id, reason?)` + 面板传参 · 测试双向强化（后端 `test_dismiss_with_reason_persists_trace` 断言留痕与无理由旧行为；前端断言 **请求体含理由**——编码 WHY）。验证：后端定向 **36 passed** + ruff 绿 + meta exit 0；前端 tsc OK + vitest **471 passed**（与 B3 基线持平，强化不加数）+ build OK。原「未触碰 backend」声明作废，本条为唯一后端增量。
- **F5 复核（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B3.md` — 7 项全部**成立**（四态判定用 case_id/NAV3 无违规/AC-09 强断言/B3.1 双向留痕/实跑 91+36 passed/tsc+build 绿/红线零触、backend 43 脏文件全部可归因、DEV 数字一致）。低危 2 条记录性（理由文本消费属后续校准；真实库 145 待重启）。流程偏离同 B2（Explore reviewer 仅回证据摘录，实跑由主 agent 补验，已在复核文件披露）。**B3 收口，M2 里程碑达成。**
- **E2E 走查（DEV_PLAN 3.4，2026-12-01 15:45 补）**: owner 批准重启 8000（单实例闸自动收割旧进程组 32524，日志实证）→ migration 145 落真实库（sqlite_master 确认表存在）+ 新端点生效。浏览器实测：①`/work` — NAV3 壳 + 10 能力区块 + ADVICE 摘要空态（真实 draft=0 正确）+ **「已挡条目」区渲染**（空态文案「今日无阻断」，`GET /api/v1/advice/suppressions` 200）；②`/action` AdviceQueuePanel **真实数据四态** — 2 行「已采纳，可立项」（confirmed 无 case_id，露出立项+驳回按钮）+ 1 行「已立项 DG2U5ZY4…」（case_id 判定，无立项按钮）**AC-08 实证**；③驳回两段式 — 点驳回展开理由输入（placeholder 引导文案在）→ 取消后输入消失、状态未变（无写操作）；④console 唯一 error 为**既有** `JudgingQueuePanel.tsx` svg `stroke-linejoin` DOM 属性警告（非本批组件，记已知问题）。未点真 adopt/立项（G1 gate=只观察不采纳）；「已挡」区非空态待 tick 自然积累（vitest mock 已覆盖）。**注意**：当前 8000 后端由本会话后台命令托管（tabjxqhyiy），会话结束可能随之退出，建议 owner 用自有方式常驻重启。
- **遗留**:
  1. ~~E2E 走查未做~~ **已完成（上记 E2E 段）**；真实库 145 已落、四态/已挡区/驳回两段式实测通过。
  2. ~~驳回理由不持久化~~ **已闭合（B3.1 上记）**；AC-07 完整回灌（理由文本→兴趣权重语义）仍属 `_rank_by_interest` 既有状态信号消费，理由文本仅留痕待后续校准消费。
  3. ~~`DEV_LOG_INDEX.md` 的 DEV-0457 行待手工补写~~ 已补（323 条 / 主文件 28 条口径同步）。

---
## [DEV-0456] v0.8.12 B2: 联动与决策动作 (FR-P0-08 驳回联动 / FR-P1-01 adopt / FR-P0-03 阻断回转与按日查询)

- **时间**: 2026-12-01
- **类型**: 批次实现（API 端点 + service 薄层 + 测试，零前端 / 零 gate / 不触 ai_hub / 不改注册代码）
- **关联模块**: backend.services · backend.api · backend.tests
- **关联文件**: `backend/services/advice_service.py` (list_suppressions + 既有 dismiss_for_intel/adopt/revert_suppression 已落地 B1 工作树) · `backend/api/advice_api.py` (新增 3 端点: POST /{id}/adopt · GET /suppressions · POST /suppressions/{id}/revert) · `backend/tests/test_advice_service.py` (reject 联动 2 + adopt 4) · `backend/tests/test_advice_suppression.py` (service 回转/按日查询 2) · `backend/tests/test_advice_api.py` (端点级 4)
- **明细**:
  - **T1 FR-P0-08 情报驳回联动**: 服务层已就绪 (B1 工作树) — `intel_service.reject()`
    try/except 调用 `advice_service.dismiss_for_intel(item_id)`，联动失败 fail-soft 不回滚
    情报驳回本身；`AdviceRepository.dismiss_open_by_intel` 把 `intel_ref` 指向该情报且
    `status != 'dismissed'` 的建议全部转 dismissed，留痕写 `body_json.dismiss_reason =
    "intel_rejected"` / `dismiss_note`，已 dismissed 行不改写其理由链路 (PRD §5.4 边界卡
    要求不改写历史)。OQ-02 已闭合：存量=0，无需回填脚本。
  - **T2 FR-P1-01 (D1 升 P0) 采纳并立项**: `advice_service.adopt(id, case_service=...)`
    已就绪 (B1 工作树) — draft → confirm → escalate；escalate 失败保留 confirmed 并返回
    `{ok: False, phase: "escalate", retry: True, error: ..., advice: ...}` (AC-09 反例防线：
    不得出现「已采纳但无 Case 且无提示」被静默吞掉)；重复 adopt 幂等复用既有 Case (E-13)。
    本次新增 API 端点 `POST /api/v1/advice/{id}/adopt` 透传组合语义 (响应体保留 ok/phase/retry
    供 B3 前端重试提示消费)。单步 confirm/escalate 端点保留兼容不删。
  - **T3 FR-P0-03 阻断回转 + 按日查询**: `advice_service.revert_suppression(id)` 已就绪
    (B1 工作树) — 置 reverted=1 不删行 (审计链保留)；新增 `advice_service.list_suppressions(
    date_str=None, include_reverted=True, limit=200)` 按日查「已挡条目」(B3 前端消费)，
    缺省日期 = 今天 UTC，非法日期格式 → InvalidParamException (不静默回退今天，防前端
    拿错数据归档)。API 端点: `POST /api/v1/advice/suppressions/{id}/revert` + `GET
    /api/v1/advice/suppressions?date=YYYY-MM-DD&include_reverted=true|false`。
    tick 逻辑 (`_run_advice_tick`) 不读 advice_suppressions 表，回转条目下轮 tick 自然
    重新进判定队列 (无需额外接线)。
  - **T4 测试**: 新增 12 例 (test_advice_service +6 / test_advice_suppression +2 /
    test_advice_api +4)：reject 联动 (draft/confirmed 转 dismissed + 留痕 + 已 dismissed
    不改写 + 幂等 + 无建议不报错 + fail-soft)；adopt (成功 / escalate 失败保留 confirmed
    + retry / 重复幂等 / dismissed 409)；service 回转 (置位留行 / 按日过滤 / 非法日期 400)；
    端点 (adopt 200+ok / escalate 失败 200+retry / 未知 advice 404 / suppressions GET+revert
    + 非法日期 400 + 不存在 404)。
  - **未触碰**: `backend/api/__init__.py` (未改 include_router，仅加端点) ·
    `backend/services/ai_hub/` · `backend/repository/migrations/` · feature_gates ·
    前端 · 单步 confirm/dismiss/escalate 端点。
- **验证**:
  - 定向 pytest (任务指定 7 文件) **63 passed**；DEV_PLAN B2 三条验收 `-k` 命令分别
    **3 / 17 / 16 passed**（reject and advice / adopt or escalate / suppress）。
  - gates 全闭矩阵 `HOTSPOT_FEATURE_GATES='{"extensions": {"agent_engine": false}}'`
    跑 `-k "advice or intel"` **106 passed**。
  - `ruff check backend/` **All checks passed** (ruff --fix 自动整理 advice_service.py
    import 块为 ruff 规范形态)。
  - `scripts/generate_meta.py --check` **exit 0** (未改注册代码，数字无漂移：53 jobs /
    19 collectors / 93 routers / 149 services / 72 core_routers)。
  - **全量回归 `4915 passed, 5 skipped, 1 warning in 703.76s`**（基线 4902+5skip；
    +13 = 本批 12 例 + B1 F5 处置后补的 `test_relevance_exception_records_literal_fallback`
    未计入 4902 快照；**0 新增失败**；两次独立跑末行一致）。
  - openapi 路由冒烟：`/api/v1/advice/suppressions` · `/api/v1/advice/suppressions/{id}/revert`
    · `/api/v1/advice/{id}/adopt` 三新端点在 `backend.main:app` schema 可见。
- **F5 复核与处置（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B2.md` — 7 项全部**成立**（联动 fail-soft/双守卫/留痕不加列、adopt 先 confirm 后 escalate/失败保留 confirmed+retry/幂等/409、suppressions 端点无路由遮蔽且 tick 不读表无拦截、测试强断言、数字复算一致、红线零触、文档一致）。主 agent 补验：定向四文件 **35 passed**、gates 全闭 **106 passed**（与声称逐值一致）、ruff/meta 绿、`ai_hub` diff 空、feature_gates.toml diff 确认为 v0.8.11 R1 遗留非本批。低危 2 条记录性（真实库 145 待重启落表；工作树跨批归因）。**流程偏离如实**：reviewer 两轮按 Explore 输出格式仅回证据摘录未出判定表，结论由 reviewer 证据 + 主 agent 实跑合成，已在复核文件顶部披露。**B2 收口，M1 里程碑（B1+B2 后端面）达成。**
- **遗留**:
  1. ~~F5 独立复核未派发~~ 已完成（见上）。
  2. B3 前端 (「已挡条目」区 + 「采纳并立项」按钮) 未触碰，本批只交付后端 API 面。
  3. 按批次硬约束**未做任何 git 操作** (无 commit / push / checkout)。
  4. `DEV_LOG_INDEX.md` 的 DEV-0456 行待手工补写 (脚本判定 27 条 / ≤120KB 未越线不重建索引)。

---
## [DEV-0455] v0.8.12 B1: advice_suppressions 阻断可审计 (migration 145) + harness K1/K3 口径修正（含 F5 处置）

- **F5 复核与处置（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B1.md` — 九项复算六项通过；问题 5 条，**4 修复 + 1 记录性**：①judged_by 误标（pilot 相关性判定异常被记 `ai`）→ pilot 三成因显式区分（异常上抛 → `literal_fallback` + reason「判定异常」文案），补回归用例 `test_relevance_exception_records_literal_fallback`；②harness K1 混同三成因 → `_item_decision` 新增 `config_or_error` 桶 + detail 标记（`no_active_profile`/`judge_error`），旧 n=30 无标记维持启发式并加 `metric_notes.k1_caveat`；③K2 分母改「参与判定条目」+ 显式字段；④gates 全闭矩阵补跑（`HOTSPOT_FEATURE_GATES agent_engine=false` 三文件 → **68 passed**）；⑤工作树跨批不可归因 = 禁 commit 硬约束必然结果，提请收口批处理。处置后定向 **32 passed** + ruff All checks passed + harness 分类 6/6 + 基线回放逐格一致（full K1=1.0/decisions 18+12/K2=0.6）。**处置后结论：成立，B1 收口。**

- **时间**: 2026-12-01
- **类型**: 批次实现（口径修正 + 数据面，零前端 / 零 gate / 不触 ai_hub）
- **关联模块**: backend.repository · backend.services · scripts · docs.v0.8.12
- **关联文件**: `backend/repository/migrations/145_advice_suppressions.sql` · `backend/repository/advice_suppress_repo.py` · `backend/services/advice_service.py` · `backend/tests/test_advice_suppression.py` · `scripts/ablation_workbench.py` · `scripts/retention.json` · `docs/v0.8.12/V0.8.12_ABLATION_REPORT.md` · `docs/v0.8.12/ablation_results/ablation_summary_smoke_b1.json` · `CLAUDE.md` · `docs/ARCHITECTURE.md` · `AGENTS.md` · `DEV_LOG_INDEX.md`
- **明细**:
  - **T1 migration 145 `advice_suppressions`**（OQ-03 拍板新建专表，不复用 audit_log：需
    `judged_by` / `reverted` 专属列）：`id / intel_ref NOT NULL / candidate_profiles（画像 id 的
    JSON 数组文本）/ decision CHECK IN ('no_relevant_profile','no_profile','other') /
    reason_summary / judged_by CHECK IN ('ai','literal_fallback') / reverted DEFAULT 0 /
    created_at NOT NULL` + 索引 `idx_suppress_intel(intel_ref, created_at)`、
    `idx_suppress_date(created_at)`。**表内无 prompt / 原文列**（敏感信息不落库，沿用既有脱敏纪律）。
  - **T2 `advice_suppress_repo.py`**（写法对齐 nav_repo：走 `db.get_connection()` 单点、写方法
    自 commit、可注入 conn）：`record()` / `list_by_date(date_str, include_reverted, limit)`
    （UTC 日区间 `[day, day+1)` 命中 created_at 索引）/ `list_by_intel()` /
    `mark_reverted(id)`（置 1 **不删行** = 回转锚点 + 审计留痕）/ `get()` + `row_to_dict()` 归一。
  - **T3 服务写点（FR-P0-03）**：`advice_service` 增模块级 `_record_suppression()`
    （try/except + `logger.warning`，**fail-soft 不炸主链**）与 `generate_for_intel(...,
    suppress_repo=)` 注入参。三个写点：① 无 active 画像 → `no_profile` +
    `judged_by=literal_fallback`（判定来自确定性代码而非 LLM）；② 候选画像**全部**被判无关且
    零产出 → `no_relevant_profile`，`judged_by` 按 `relevance_caller` 是否 None 取
    `ai` / `literal_fallback`（判定抛异常按 PRD §7 E-03 记 `literal_fallback`）；③ 有建议产出
    或仅 `ai_fail`（生成失败 ≠ 判无关）的条目**不写**阻断记录，防「已挡」区被污染。
    **未触碰 `backend/services/ai_hub/`、未新增 feature gate、未改 `advice_drafts` 现有列语义**。
  - **T4 测试 `test_advice_suppression.py`（10 例）**：repo 写读回环 / 按日分窗 / 回转留行 /
    CHECK 越界拒写（decision、judged_by 各一）+ 服务三写点接线（ai · literal_fallback ·
    no_profile）+ 两条负向锚点（有建议不记、ai_fail 不记）+ fail-soft（monkeypatch
    `advice_service.AdviceSuppressRepository` 抛 RuntimeError，主链仍产出 3 条建议且无画像路径不抛）。
  - **T5 harness 口径修正（AC-15）**：新增 `_item_decision()`（按 stage detail 判
    `case / suppressed（advice 真实执行且 profiles=0）/ open / fail`）；per-config 输出
    **K1 `decision_completion_rate` =（产出 Case ∪ AI 明确判无相关）÷ 参与条目** + `decisions{}`
    分解、**K3 双口径 `advice_match_overall` / `advice_match_with_advice`（含 `_n`）**、
    `advice_coverage` / `action_coverage`；`full_chain_success_rate` 保留但带
    `full_chain_success_rate_deprecated: true`（主表改用 K1）；summary 级
    `accuracy_by_knowledge`（AC-15 knowledge 有/无分组）+ `metric_notes` 口径自述；
    新增 `--tag`（冒烟后缀，避免覆盖 n=30 基线）；**修 `_worker` schema 落后**：隔离副本先
    `init_db()` 再跑链路（首轮冒烟实测生产库副本无 145 → 阻断记录 fail-soft 告警 2 次、
    主链未断，据此定位）。
  - **T6 台账与文档同步**：`scripts/retention.json` 登记 `advice_suppressions`
    （temp=HOT · source=event · recovery=evidence · action=keep · retention_days=null，
    理由＝阻断记录即审计证据与 prompt 校准样本、不自动删，量级 ≤3 条/日 tick）——
    `test_db_diet.py::test_retention_json_covers_all_physical_tables`（M4 双向差集门）要求逐表登记；
    消融报告 §2 口径说明补「口径已落进 harness」、§8 P0 行标已落地；
    CLAUDE.md / ARCHITECTURE.md / 权威 PRD §6.1 迁移数 **139→142 文件（编号至 145）**，
    一并补记 144 = nav_events（v0.8.11 B3 遗留的文档漂移）；根 AGENTS.md「DEV_LOG 三层结构」
    数字同步（26 条 / 90KB · 索引 321 条 · 归档 13 文件）。
  - **开工前置**：DEV_LOG 120.7KB 贴上限 → 运行 `split_devlog.py --keep 25` 拆分
    （31→25 条，新归档 `docs/devlog/archive-DEV-0429_DEV-0424.md`，索引重建 320 条）。
- **验证**:
  - 定向 **53 passed**（test_advice_suppression 10 + test_pusher_chain_e2e +
    test_advice_auto_tick + test_advice_service + test_db_diet + test_telemetry_window）。
  - `ruff check backend/` 与 `ruff check scripts/ablation_workbench.py` 均 All checks passed。
  - `generate_meta.py --fix` 无数字变化（新增 repo 不计入 services）→ `--check` **exit 0**
    （53 jobs / 19 collectors / 93 routers / 149 services / 72 core_routers；7/7 文档数字一致；
    版本一致）。
  - **全量回归 `4902 passed, 5 skipped, 1 warning in 560.35s (0:09:20)`**（基线 4892+5skip；
    +10 = 本批新测试；**0 新增失败**；首轮曾 1 failed = 新表未登记 retention 台账，
    补登记后复跑全量绿）。
  - 冒烟 `python3 scripts/ablation_workbench.py --configs full --limit 3 --tag smoke_b1`
    **exit 0**，真实 pi 通道 **13 次 LLM 调用**（预算 ≤20 内），K1=1.0（3/3 = 1 case +
    2 suppressed）、K3 整体 0.7143 / 有建议 0.6667、accuracy 0.7143 →
    `docs/v0.8.12/ablation_results/ablation_summary_smoke_b1.json` + `ablation_full_smoke_b1.json`
    （n=30 基线文件未被覆盖）。
  - **离线回放既有 n=30 逐条 JSON 重算**与新指标实现逐格一致：full K1=1.0(30/30) ·
    no_extraction 1.0(30/30) · no_knowledge 0.9333(28/30) · no_action 0.4(12/30) ·
    no_advice 0.0；K3 0.3700/0.6167 · 0.3417/0.5395 · 0.2967/0.6357 · 0.3783/0.6306 ·
    0.0000/n/a（报告 §2 表无需改数）。
  - 生产库**副本** + `init_db()`：迁移至 145 → repo `record/list_by_intel/mark_reverted`
    回环通过（生产库本身未动）；`--configs full --limit 0 --tag initcheck --out /tmp/...`
    走真实 harness 路径复验（隔离断言 + init_db + 画像 seed 全过，**0 次 pi 调用**）。
- **遗留**:
  1. **F5 独立复核未派发**（`reviews/B-v0.8.12-B1.md` 为批次收口前置，须无上下文只读 reviewer）。
  2. 生产库 `backend/hotspot.db` 的 145 待应用重启由 `init_db()` 自动落；`advice_suppressions`
     查询/回转端点与 /work「已挡条目」展示属 B2/B3，本批只交付数据面。
  3. 冒烟首轮（13 次调用）跑在 `_worker` init_db 修复前，该轮 `advice_suppressions` 写入未生效
     （fail-soft 告警，K1/K3 数值不受影响）；补跑真实冒烟约再耗 9 次 → 越出 ≤20 预算，
     故改用离线副本验证 schema + 写点，未伪报「端到端已跑」。
  4. 冒烟文件名按 `--tag` 约定落 `ablation_summary_smoke_b1.json`（非任务书示例的
     `smoke_b1.json`），为不覆盖 n=30 基线。
  5. `DEV_LOG_INDEX.md` 的 DEV-0455 行系手工补写（脚本判定 26 条 / ≤120KB 未越线不重建索引）。
  6. 按批次硬约束**未做任何 git 操作**（无 commit / push / checkout）。

---
## [DEV-0454] docs(v0.8.12): V0.8.12_DEV_PLAN.md — 开发计划（B1~B4 批次 / M1~M5 里程碑）

- **时间**: 2026-12-01
- **类型**: 计划文档（零代码改动）
- **关联文件**: `docs/v0.8.12/V0.8.12_DEV_PLAN.md`
- **明细**: 基于 PRD v1.2（OQ 全闭合）制定 — B1 口径修正+suppressions 表(migration 145)+判定写点；B2 驳回联动/adopt 采纳并立项/阻断回转端点；B3 /work 前端收口（派生状态 AC-08 + 已挡区 + 单按钮，NAV3 硬规则 0）；B4 KPI 面板/降 ai_fail/θ 抽检机制。里程碑 M1~M5 对齐 PRD §12 Gate（G1 试点验 K1≥90%+K5=100%，G2 验驳回率≤50%+K3≥0.65）；每任务附可直接执行的验收命令与改动边界；每批一 session + F5 复核 + Rule 6 交接点；风险 DP-1~4（migration 撞号实取最大号+1、escalate 幂等保护、已挡区数据量、G1 反馈样本分层）
- **验证**: 纯文档；split_devlog 预跑（30 条 ≤ keep 50，体积 119.5KB→本条后约 120.3KB，越 120KB 时按仓规拆分——脚本按条数判定不触发，需人工留意）
- **遗留**: 计划待 owner 确认后开工 B1；DEV_LOG 体积已贴上限，下批开工首步即拆分
## [DEV-0453] docs(v0.8.12 PRD): v1.1→v1.2 — §13 OQ-01~05 全部闭合（owner 拍板 + 事实取证）

- **时间**: 2026-12-01
- **类型**: 文档（PRD 未决问题闭合；零代码改动）
- **关联文件**: `docs/v0.8.12/V0.8.12_PRD.md`
- **明细**: ①OQ-01/D1 **拍板合并「采纳并立项」**→ FR-P1-01 升 P0、RQ-09 入 MoSCoW Must、K4 目标 ≤1 次/条定稿、§5.4 补其改动边界卡；②OQ-03 **拍板新建 `advice_suppressions`**（migration 145，含双索引），不复用 `audit_log`（通用表 13k 行混用、JSON 字段查询语义差）；③OQ-04 **维持 θ=0.6**——生产库取证：`intel_items` 67 条 confidence 双峰分布（<0.3=27 / 0.3–0.59=8 / 0.6–0.79=14 / ≥0.8=18），中间带仅 12%，0.6 处自然分界；④OQ-02 **事实闭合**：「依据 rejected 情报且非 dismissed 的建议」实测 **0 条**，无存量回填，仅 FR-P0-08 增量联动；⑤OQ-05 **事实闭合**：`pi --help` 全量核对无 batch/并发模式（session=续聊），RQ-12 E=3 维持留 P2，§4.2 敏感性分支删除。§0.5/§0.2/§12 G0 同步（G0 决策前置解除，直接开工）。
- **验证**: 纯文档；取证命令 = sqlite3 只读 URI 模式查 `backend/hotspot.db` + `/opt/homebrew/bin/pi --help`；PRD grep 校验 §13 五行全为闭合态、版本号 v1.2、变更日志两行
- **遗留（如实）**: PRD 状态「评审中·OQ 全闭合，待确认定稿」——定稿需 owner 一句话；主权威 PRD 回写仍待裁决；未 commit（批次硬约束）。
## [DEV-0452] docs(v0.8.12 PRD): V0.8.12_PRD.md v1.0→v1.1 — vibe-project 四维审查问题全部回写

- **时间**: 2026-12-01
- **类型**: 文档（PRD 定稿前评审修订；零代码改动）
- **关联模块**: docs:v0.8.12
- **关联文件**: `docs/v0.8.12/V0.8.12_PRD.md`
- **明细**: 用 vibe-project（prd-only 审查口径）对 v1.0 做四维审查后按用户口令回写 P0/P1/P2 — ①P0：补文末变更日志；新增 §5.4 八条 P0 功能「改动边界卡」（允许改/禁止触碰/必须遵守/可直接执行的验收命令/失败判定，命令全部对应仓内既有或 G0 待建测试文件）；§12 G0 加 owner 拍板 OQ-01/02/03 为 Gate 前置；新增 §14 四域总览（总览表 + 数据单点/依赖方向/出网面三类边界 + 四域关系表，pi 子进程登记为唯一新增出网面）。②P1：E-10「情报驳回未联动建议」落为 RQ-14/FR-P0-08 并入需求池/MoSCoW Must/功能清单/RTM；AC-16 拆为机器可判代理指标（每条 ≤2 次点击、无跨页）+ 人工计时（G2 采集，未采集记「未跑」不得自评）。③P2：附录 D 备忘（RICE E 值区分度不足、无 mermaid 主图、界面规则待 OQ-03 选型后补）。另：状态「定稿候选」→「评审中」（对齐 skill 状态枚举）、勘误两处失效引用 §9.1→§10.1。
- **验证**: 章节结构 grep 校验 §0~§14 + 附录 A~D + 变更日志齐备（659 行）；遗留引用清零（仅变更日志行内保留勘误记录）；零代码/零数据改动，无需重跑测试门。
- **遗留（如实）**: OQ-01~05 仍开放（PRD 定稿前提）；主权威 PRD `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` 未回写 v0.8.12 能力承诺（前批约束"勿改主 PRD"，owner 另行裁决）；未 commit（批次硬约束）。
## [DEV-0451] feat(v0.8.12 AI 原生工作台): 第一性原理剥离三个人工节点 + pi 真实 LLM 通道 + 消融实验全矩阵 + 四指标量化

- **时间**: 2026-12-01
- **类型**: 批次实现（第一性原理重构 + 多维消融验证 + 全流程无人工介入 + 量化指标 + 前后对比与迭代路径）
- **关联模块**: backend.services(pi 适配层 / pilot 推进器 / advice 增量) · backend.scheduler(maintenance 接线) · scripts(消融 harness) · docs.v0.8.12（3 份文档 + 数据） · reviews
- **关联文件**: 新增 `backend/services/llm_pi_service.py`（pi CLI 1.7.0 适配层，`pi -p --mode text --no-tools --thinking off`，进程内 `threading.Lock` 串行，env `HOTSPOT_PI_BIN/TIMEOUT/THINKING`） / `backend/services/workbench_pilot_service.py`（四阶段推进器 A→B→C→D + `ai_relevant_profile_ids` 语义相关性） / `scripts/ablation_workbench.py`（5 配置 × 30 条矩阵 harness，临时 DB 隔离 + 主连接 `PRAGMA database_list` 断言） / `docs/v0.8.12/V0.8.12_FIRST_PRINCIPLES.md` / `V0.8.12_IMPLEMENTATION.md` / `V0.8.12_ABLATION_REPORT.md` / `docs/v0.8.12/ablation_results/`（`ablation_full|no_extraction|no_knowledge|no_advice|no_action.json` + `ablation_summary.json`）/ `reviews/B-v0.8.12.md` · 修改 `backend/services/advice_service.py`（`generate_for_intel` 增 `ai_caller` / `relevance_caller` 两个可选注入点，默认 None 与 v0.8.11 行为一致；JSON 解析加一次重试） / `backend/scheduler/jobs/maintenance.py`（`intel_extraction_job` 增 `confidence ≥ HOTSPOT_INTEL_AUTO_CONFIRM_CONF`(默认 0.6) 自动确认；`advice_auto_tick` 接 pi 通道 + AI 语义相关性，落 draft 供人工事后审核） / `backend/tests/test_pusher_chain_e2e.py`（断链防线改断言到 `confirmed`，并禁 pi 保证确定性） / `docs/ARCHITECTURE.md` + 各 AGENTS.md 数字（services 147→149，由 `generate_meta.py --fix` 同步）
- **明细**: ①第一性原理拆 3 段原子能力（理解/关联/决策）、6 环节，剥离 B'情报确认 / D'相关性判定 / D 生成三处人工，保留 E 建议确认 + F 立项两处**事后**审核（owner 裁决）; ②pi 为唯一真实 LLM 通道（ai_hub 各 provider 实测全不可用），**未触碰** `ai_hub/gateway._try_order` / `service._resolve_provider` 红线; ③不新增 feature gate，直接改默认行为（情报自动确认 + 建议自动 tick）; ④生产建议**保持 draft**，不自动 confirm/escalate。
- **数据结论**（30 条 × 5 配置，全矩阵 exit 0）: `full` automation 0.8519 / knowledge_accuracy 0.8133 / advice_match(有建议) 0.617(n=18) / 决策完成 30/30 / LLM 143 次; `no_extraction` accuracy **0.5250**（−0.2883，−35%，最大单点降幅 = 抽取是准确率地基）; `no_knowledge` Case 18→14、advice 覆盖 0.600→0.4667（知识收益体现在落地率而非准确率）; `no_advice` match/覆盖 0（建议是可执行性唯一来源）; `no_action` LLM 141 vs 143（立项零额外 AI 成本）。
- **指标如实披露（3 处口径缺陷）**: `full_chain_success_rate` 对留一配置恒为 0（改用决策完成数/30）; `knowledge_accuracy` 对 knowledge 模块不敏感（仅抽取忠实度，不可读作端到端准确率）; `full` 的 12 次 advice「失败」实为 AI 正确判定「无画像相关、主动不推送」。
- **F5 独立复核**: `reviews/B-v0.8.12.md` — A/B/C/E/F/G 成立，**D（人工干预 −90 口径不对称）与 H（"字面兜底"与 pilot fail-closed 代码漂移）不成立**；另发现 §3.3 知识失败计数错（6→8）。四项**已全部处置**：报告 §5 拆「生产默认 3→2（90→60）」与「pilot `full` 上限 3→0（−90，非生产默认）」两口径；§3.3 更正为 8 次；IMPLEMENTATION §3.2 / FIRST_PRINCIPLES §2.1 区分两路径兜底语义；§2 补口径说明两条。均属文档文字与口径修正，**零运行逻辑改动**。
- **架构数字**: `python scripts/generate_meta.py --check` → exit 0（jobs 53 / collectors 19 / routers 93 / services 149 / core_routers 72）；7/7 文档数字一致（新增 2 个 service 文件触发 147→149）
- **验证**: 定向回归 `pytest backend/tests/test_pusher_chain_e2e.py test_intel_extraction_job.py test_advice_auto_tick.py test_intel_service.py -q` → **32 passed, 1 warning in 4.73s** · `ruff check`（6 文件）→ 11 fixed / 0 remaining（并补回被 `--fix` 误删的中文说明注释） · 全量 `pytest backend/tests/ -q --tb=line` → 见下方「全量回归」行 · 前端**零改动**，未跑 `tsc/vitest/vite build`（如实声明，不声称通过）
- **全量回归**: `pytest backend/tests/ -q --tb=line` → **4892 passed, 5 skipped, 1 warning in 881.48s (0:14:41)**，exit 0（5 项为环境性 skip，1 warning 为 fastapi/starlette 弃用提示，与本批无关）
- **遗留（如实）**: ①前端零改动，本批未跑前端门禁；②生产 8000 后端为旧代码进程（未停机），新接线的真实实例验证受限于上述 3 个测试文件的覆盖，未做 8000 实例端到端实跑；③`knowledge:ai_fail` 全矩阵 8 次（pi 偶发空输出/非严格 JSON），已加一次重试但未根治（P0 迭代项）; ④`ablation_results/` 5 份原始 json 合计 ~490KB 已随文档入库，`docs/v0.8.12/` 尚未纳入版本控制；⑤全部改动未 commit（批次硬约束禁 git）。
- **预算（Rule 6 超线披露）**: 本任务属 repo-wide maintenance 档（15,000 tokens/任务、100,000/会话），实际多轮探针 + 全矩阵实跑 + 文档撰写 + 复核处置，会话累计**显著超出 100,000 上限**；如实披露，未隐瞒。原因：消融实验需真实 LLM 全矩阵（3 小时墙钟，多次上下文压缩）且伴随 4 轮脚本调试与复核返工。
## [DEV-0450] fix(v0.8.11 遗留): Signal 摘要 HTML 泄漏 — 展示位统一过 plainSummary

- **时间**: 2026-12-01
- **类型**: 缺陷修复（DEV-0449 遗留项「Signal 摘要 listitem 泄漏原文 HTML」处置，owner 点名修复）
- **根因**: `v1_signal_bridge.py` L258 直接把 `hotspots.summary`（RSS 原文可含 `<p>Article URL:…</p>` 元数据）拷贝进 `v1_signals.summary`；`SignalPanel.tsx`（主列表 L150 / 抽屉 L68 / 立项 title+question L109-111）与 `SignalPanelCompact.tsx`（首页右栏 L45）是全站仅有的两处 `V1Signal.summary` 消费组件，且都是**裸渲染**未过仓内既有展示净化函数 `plainSummary`（types/index.ts，FeedMustRead/CommandBar/standfirst 等摘要位既有约定）
- **处置（仓内既有模式 = 展示层净化，不改 bridge/DB 存量，与 hotspot 摘要族口径一致）**: `SignalPanelCompact.tsx` L45、`SignalPanel.tsx` L68/L150 改 `{plainSummary(s.summary)}`；`openCase` 立项 title/question 同过 plainSummary（防脏 HTML 经立项写入 case 域二次泄漏）
- **测试**: `SignalPanel.test.tsx` 新增回归用例「HTML 残留摘要 → 双面板展示剥离标签、立项 title 不带标签」（Rule 9: 编码 WHY = bridge 拷贝源可带 RSS 残留）
- **验证**: `npx tsc --noEmit` exit 0 · `npx vitest run src/components/v1 src/components/sentinel` → **176 passed / 23 files** · `npx vite build` exit 0 · 浏览器实测 8898 首页 `document.body.innerText` 无 `<p` 字面（修复前右栏 listitem 直接显示 `<p>Article URL:…`）
- **遗留（如实）**: DB 存量 `v1_signals.summary` 脏行未回填（展示层已免疫，如需源头净化属数据迁移批另裁）；立项进 case 的**历史**脏 title 不在本批范围。
## [DEV-0449] test(v0.8.11 B5 全站 E2E): NAV3 壳/推手轨/埋点四类浏览器实测 + AiPulseCard 概念契约缺陷修复

- **时间**: 2026-12-01
- **类型**: 全站 E2E 验收（goal「完成 v0.8.11 开发后直接全站 E2E」收口）+ E2E 发现的真实缺陷修复（fix frontend:ai-push）
- **关联模块**: frontend:components/sentinel/ai-push · 验收面 shell/routes/nav 埋点/推手链路
- **关联文件**: 修改 `frontend/src/components/sentinel/ai-push/AiPulseCard.tsx`（PulseConcept 本地契约 + source_items 排序 + 空 title 过滤） · `AiPulseCard.test.tsx`（mock 对齐真实契约 + 空 title 回归断言）
- **E2E 环境**: 旧 8000 后端不可动（kill 在命令黑名单）→ 非侵入双实例：`HOTSPOT_PORT=8001 HOTSPOT_DISABLE_SCHEDULER=1 run.py` + `HOTSPOT_BACKEND_URL=http://127.0.0.1:8001 npx vite --port 8899`（均复用既有 env 钩子, 零代码改动）; TRAE-browseruse 实测。
- **通过清单**: ①NAV3 三菜单渲染 + active 归属（`/` 资讯 current / `/work` 工作台 current / `/settings` 设置 current / `/knowledge` `/action` `/cases→/action` 归工作台 / `/secnews/analytics` 归资讯）; ②bandnav chip 数 data 3 / work 5 / settings 2, 点击跳转正确; ③`/work` 落地页 = 10 能力区块卡 + 增量摘要（近 7 日 4922 条）+ 建议空态兜底「暂无待确认建议」; ④首页 `<aside>` AI 推手轨渲染（AiPulseCard + Signal 摘要区）; ⑤埋点四类全落库并经 `GET /api/v1/nav/stats` 验证（page_view/tab_click/chip_click/card_click, CTR 计算正常, top_paths 含 /work /knowledge）; ⑥console 无错误; ⑦旧路径 `/knowledge` `/action` 直达兼容。
- **缺陷与修复**: E2E 实拍「最活跃概念「」」空渲染 — 根因 = `GET /api/knowledge/concepts` 列表行真实契约是 `title + source_items[]`（curl 实证, 无 `name`/`item_count`）, 而 `api/knowledge.ts` 的 `KnowledgeConcept` 是 `concepts/{slug}` 详情端点口径, AiPulseCard 误用致排序恒 false + 名字 undefined。修复 = 组件本地 `PulseConcept` 类型（WikiItemBrowser 同款规避先例）按 `source_items.length` 选最活跃并过滤空 title; 测试 mock 同步真实契约, 新增「空 title 行即使关联更多也不当选」回归断言（Rule 9: 编码 WHY）。修复后浏览器复验渲染「AI Agent」（与 API source_items=12 一致）。
- **验证**: `npx tsc --noEmit` exit 0 · `npx vitest run src/components/sentinel/ai-push` → **6 passed** · `npx vite build` exit 0 · E2E 交互证据 = 浏览器实测 stats `card_click.target="concept:ai-agent"`。
- **环境副作用（fail loud）**: ①起 8001 实例时 `refuse_if_locked` 单实例闸自动 SIGTERM 回收了旧 8000 进程组（pgid 10033, 原 `python run.py` 无 --reload）——非本批主动 kill, 但结果等价于旧后端下线; 收口后已用新代码恢复默认 8000 后端（含调度器）。②E2E 操作向生产库 `nav_events` 写入约 10 条真实交互事件（正常埋点数据, 非污染, 90d 自然保留）。③Signal 摘要 listitem 泄漏原文 HTML（`<p>Article URL:…`）= intel summary 字段的既有数据质量问题, 非 v0.8.11 引入, 未在本批处置。
- **遗留**: `api/knowledge.ts::KnowledgeConcept` 列表口径类型仍与实装不符（两处消费点已本地规避）, 建议后续统一修正类型而非继续本地分叉; spec §8 质量四维抽检需真实观测窗数据, 本轮仅给口径; 全部改动未 commit（批次硬约束禁 git）。
## [DEV-0448] docs(v0.8.11 B5 治理收尾): spec §0/§2/§3/§6 口径对齐实装 + NAV4→NAV3 文案 + B2/B3 补登 DEV 号

- **时间**: 2026-12-01
- **类型**: 治理与文档收口（零运行逻辑改动；依据 F5 独立复核 `reviews/B-V0811-B123-backend.md` §6/§7 与 `reviews/B-B4.md`、`reviews/B-V0811-B1.md` 遗留清单；owner 授权本批处置）
- **关联模块**: docs:spec · docs:PRD · docs:audit · frontend:lib · backend:scheduler(注释) · DEV_LOG
- **关联文件**: `docs/v0.8.11/V0.8.11_PLAN.md`（§0 R1/R3、§2 tool 行、§3 推手链路块+注记、§6 advice 行） / `docs/audit/V0811_AI_WORKBENCH_DECISION_2026-11-30.md`（文末追加「B5 收口补记」，历史正文未改写） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` L37（四菜单叙述保留 + R4 反转注记） / 根 `AGENTS.md` L3（壳口径改 NAV3 + 历史括注） / `CLAUDE.md` L7/L47/L116 / `frontend/src/lib/navTrack.ts` L18（注释 四菜单→NAV3） / `backend/scheduler/scheduler.py` L429+L627、`backend/scheduler/jobs/__init__.py` L133、`backend/scheduler/jobs/maintenance.py` L86、`backend/extensions/__init__.py` L101、`backend/tests/test_feature_gates.py` L193+L209（6 处 `DEV-0441` 误引 → `DEV-0446`，纯注释）
- **①§6 order=relevance（择一处置 = 改 spec，非补实现）**: `advice_api.list_advice` 无 `order` 入参，`advice_repo.list_drafts` L85 固定 `ORDER BY created_at DESC`；前端 `listAdvice` 三处消费点（`AdviceDigestCard.tsx` L85 / `AdviceQueuePanel.tsx` L56 / `WorkbenchPage.tsx` L41）params 不含 `order`，`ListAdviceParams`（`api/advice.ts` L60-67）亦无该字段 → **前端零消费 relevance 排序**，补参数属无消费点的扩展，故 spec 行改为实装口径并写明裁决：相关性排序的实际位置在 `advice_auto_tick` job 侧（interest 加权 top≤10）。
- **②§3 status 口径**: `advice_drafts(status=generated)` → `status=draft`（`AdviceStatus` 枚举 `v1_0_models.py` L203-206 仅 draft/confirmed/dismissed；`advice_service.py` L309 落 `AdviceStatus.draft.value`；`test_pusher_chain_e2e.py` L134 断言 `{"draft"}`），段下加「2026-12-01 owner 口径修正 · B5」注记。
- **③§2 路径失效**: `backend/agent_engine/command_guard.py` → `backend/services/command_guard.py`（spawn argv 守卫）+ 登记侧 `backend/agent_engine/tools_registry.py`；同批 §0 R3 模块名 `agent_tools_registry` → `tools_registry.py`，§3 `maintenance.py L90-93` 行号引用改为函数锚（`intel_extraction_job`，gate 判定下沉 `intel_service._agent_engine_enabled`）。
- **④R1 双开关措辞**: PLAN §0 R1 行与回滚列改写为实装的**三重闸**（feature gate 控控制面路由注册+autostart / `AGENT_ENGINE_TOKEN` 缺失 fail-closed 拒 spawn `supervisor.py` L81 / `AGENT_ENGINE_TOOLS` 默认 `"none"` 零工具 `supervisor.py` L44），并声明 `settings.agent_engine.enabled` **未实现**（口径承接 DEV-0444 漂移登记 + `feature_gates.toml` L23-29 注释）；审计件追加 B5 补记（追加节，不重写历史正文）。
- **⑤NAV4 残留文案**: 根 `AGENTS.md` / `CLAUDE.md` / `navTrack.ts` 的「四菜单 / 4-tab」当前态描述改 NAV3 三菜单（`/` 资讯 → `/work` 工作台 → `/settings` 设置；bandnav ≤10 chip），历史裁决句以「2026-12-01 R4 已反转为 NAV3」注记保留、不抹历史。
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "advice" -q -p no:randomly` → **21 passed, 4876 deselected**（本批未改后端逻辑，纯回归确认；advice_api 测试集另由 `-k "intel or advice or extraction"` 91 passed 覆盖） · `ruff check backend/api backend/tests/` → All checks passed · `python3 scripts/generate_meta.py --check` → exit 0（jobs 53 / routers 93 / services 147 / core_routers 72；数字与版本一致性 7/7 文档绿） · 前端 `npx tsc --noEmit` exit 0 + `npx vitest run src/lib/navTrack.test.ts` → **8 passed**（navTrack.ts 仅注释改动）。**注**: 本批动了 6 处后端注释（`DEV-0441`→`DEV-0446`），故补跑定向门 `-k "advice or intel or nav or feature_gate or telemetry"` → **202 passed, 4695 deselected, 1 warning (30.11s)**。
- **数字口径**: 零架构数字变更（纯注释与文档）。
- **遗留（如实）**: ①复核 §7.5 两条**非阻断建议**未纳入本批——`test_telemetry_window.py` 缺 `nav_events` 真删 >90d 行的自动化用例（本轮仅 reviewer 手工实证）、`agent-engine/src/builtins.ts` IPv6 `::1` 注释与 hostname 判定未对齐。②`frontend/src` 非壳文件仍有 2026-09-13 时代的「四菜单」历史注释（`PageLayout.tsx` L4、`CommandBar.tsx` L4、`routes/index.tsx` L24/L159、`lazy-imports.ts` L99、`components/v1/*`、i18n 两处），属带日期的历史叙述或 B4 未覆盖的次要注释，未在本批逐条改写。③`docs/v0.8.11/` 目录仍未纳入版本控制、全部改动未 commit（批次硬约束禁 git）。
## [DEV-0447] feat(v0.8.11 B3 埋点): nav_events 表 + nav API + 前端 navTrack + 导航效率卡 + 90 天保留

- **时间**: 2026-12-01（**B5 补登**：本批当时未写 DEV 条目，按 F5 复核 `reviews/B-V0811-B123-backend.md` §7.1 要求补记，取当时最大号 +1）
- **类型**: 批次实现补登（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §7 埋点口径 / §6 接口消费表；owner 裁决 R3：nav 埋点是引擎唯一允许的 API 白名单场景）
- **关联模块**: backend:repository · backend:services · backend:api · frontend:lib · frontend:components/secnews/analytics · scripts:retention
- **关联文件**: `backend/repository/migrations/144_nav_events.sql`（25 行：`nav_events` 表 + `event` 四类 CHECK `page_view|chip_click|tab_click|card_click` + 双索引 `idx_nav_events_path_ts` / `idx_nav_events_ts`；layer/target/relevance_score 落 `meta` JSON，表不设专列） / `backend/repository/nav_repo.py`（批量写入 + 聚合查询） / `backend/services/nav_service.py`（70 行：`VALID_EVENTS` L15 / `MAX_BATCH=50` L17 / `_build_row` 非法 event 丢弃 L35 / `record_events` L53 / `stats()` days clamp 1..365 L66） / `backend/api/nav_api.py`（58 行，core 无条件注册：`POST /api/v1/nav/events` 201 + 批量 `max_length=MAX_BATCH` 超限 422；`GET /api/v1/nav/stats?days=` Query ge=1 le=365） / `frontend/src/lib/navTrack.ts`（130 行：`trackNav` / `buildNavPayload` / `sendNavEvents`，四类事件与 DB CHECK 对齐，fire-and-forget） / `frontend/src/components/secnews/analytics/NavEfficiencyCard.tsx`+`.test.tsx`（消费 `GET /api/v1/nav/stats`：KPI 路径数/PV/点击/CTR + menu/chip 分布 + 空态/错误态） / `scripts/retention.json`（`nav_events` 90d · `truncate` · `scheduled_in=telemetry_window`） / 测试 `backend/tests/test_nav_events.py`（13 例） · `backend/tests/test_telemetry_window.py`（`by_name["nav_events"] == 90` 断言）
- **接线（B4 承接）**: 前端埋点调用点由 DEV-0445 批在壳层接通（`AppShell.tsx` pathname→page_view、`MenuNav.tsx` tab/chip 点击），本批交付埋点库与后端面。
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "nav" -q` → **54 passed**（复核窗口复跑） · DB 层 CHECK 实跑：插入 `'nav_click'` → `CHECK constraint failed`；迁移后索引集合 = `['idx_nav_events_path_ts','idx_nav_events_ts']` · `run_telemetry_window(dry_run=False)` 手工实证 120 天前行被删、2 天前行保留 · `ruff check backend/` → All checks passed · `generate_meta.py --check` exit 0（本批贡献 routers 92→93、services 146→147）。
- **遗留（如实）**: `test_telemetry_window.py` 尚无「nav_events >90d 真删」自动化用例（仅台账 90d 值断言，删除行为由 reviewer 手工实证）——B5 记为待补；`card_impression` 类事件未入 CHECK（spec §7 三类漏斗事件的 impression 维度留 B6 由 page_view 关联派生，见 DEV-0445 spec 偏离①）；全部改动未 commit。
## [DEV-0446] feat(v0.8.11 B2 推手链路): gate 早退删除 + advice_auto_tick 新 job + interest 加权 top≤10 + 连续 3 败熔断 + 链路 e2e

- **时间**: 2026-12-01（**B5 补登**：本批当时未写 DEV 条目，按 F5 复核 `reviews/B-V0811-B123-backend.md` §7.1 要求补记；同时把仓内 6 处误引 `DEV-0441` 的 B2 注释改指本条——原引用系「同号异事」，违反 DEV 号唯一性纪律）
- **类型**: 批次实现补登（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §3 四类资讯→情报→知识→建议推手链路；gate 判定不再拦第一段 job）
- **关联模块**: backend:scheduler · backend:services · backend:extensions · backend:tests
- **关联文件**: `backend/scheduler/jobs/maintenance.py`（`advice_auto_tick` 段 L118-216：常量 `_ADVICE_TICK_WINDOW_HOURS=24` / `_ADVICE_TICK_TOP=10` / `_ADVICE_TICK_FAIL_LIMIT=3` / KV 键 `advice_auto_tick_fail_count`；`_rank_by_interest()` 兴趣加权排序、interest 不可用 fail-open 原序截断 L156-159；熔断进 tick 先判 `return {"skipped": "circuit_open"}` L182-188，失败 +1 落 KV 且 `>=3` break L204-211，成功清零 L216；`intel_extraction_job` L83 起**函数体零 gate 判定**=早退删除） / `backend/scheduler/scheduler.py` L429（intel_extraction core 无条件注释）+ L627-635（`add_job(advice_auto_tick_job, IntervalTrigger(seconds=1800), id="advice_auto_tick")`，与相邻 core job 同块、无 `_is_job_enabled` 包裹） / `backend/scheduler/jobs/__init__.py` L133 / `backend/extensions/__init__.py` L101（`intel_extraction` 移出扩展映射：推手链路须无条件跑） / `backend/services/intel_service.py` L155-160 `_agent_engine_enabled()`（gate 判定下沉服务层）+ L176 引擎路径入口 + L222 降级日志 `intel 提取降级 ai_hub (agent_engine 关闭或不可用)` / `backend/services/advice_service.py` L249-252（`find_active_anchor` 去重 → `skipped.append("dedup")`） / `backend/repository/intel_repo.py` L95（候选 SQL 幂等 `NOT EXISTS intel_items.anchor_hotspot_id`） / 测试 `backend/tests/test_advice_auto_tick.py`（9 例：熔断 break / circuit_open 跳过 / 成功清零 / 异常计败 / 空列表属去重非失败 / job 吞异常 / 排序与 top≤10） · `backend/tests/test_pusher_chain_e2e.py`（3 例：引擎全链路 / gate 关走 ai_hub / 无 profile 的 intel 跳过） · `backend/tests/test_feature_gates.py` L193+L209（53 jobs 口径）
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "intel or advice or extraction" -q` → **91 passed, 4806 deselected**（复核窗口复跑 exit 0） · `ruff check backend/` → All checks passed · `generate_meta.py --check` exit 0（本批贡献 jobs 52→53：新增 `advice_auto_tick`） · 全仓 `grep -n "is_extension_enabled" backend/scheduler/jobs/maintenance.py` → 零命中（早退删除实证）。
- **遗留（如实）**: 引擎侧仍为 mock 模型级端到端（B1 遗留，真实 provider 首轮对话未演练）；`advice_auto_tick` 依赖已确认情报 + `org_profile`，首轮真实产出待生产窗口观测；全部改动未 commit。
## [DEV-0445] feat(v0.8.11 B4 前端重构): NAV4→NAV3 三菜单壳 + /work 落地页 + 首屏 AI 推手轨 + /action 三子路由 + 埋点接线

- **时间**: 2026-12-01
- **类型**: 前端重构批次实现（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §4/§5/§7/§8/§9；owner 裁决 R4「只并导航层不动路由树」/ R12「Logo→/work」/ R3「nav 埋点唯一 API 白名单」）
- **关联模块**: frontend:shell · frontend:routes · frontend:components/sentinel · frontend:components/v1 · docs:PRD/spec/registry
- **关联文件**: `frontend/src/shell/types.ts`（SentinelLayer 增 `work`, `knowledge`/`action` 降兼容别名） / `shell/menuOf.ts`（LAYER_DEFS 4→3 + `normalizeLayer()` + BANDNAV_DEFS 16→10 chip: data 3 / work 5 / settings 2 + 归属重写） / `shell/AppShell.tsx`（pathname→page_view 埋点 + bandItems 归一） / `shell/MenuNav.tsx`（tab/chip 埋点 + aria「四菜单导航」→「主导航」+ Logo→/work） / `routes/index.tsx`+`lazy-imports.ts`（新增 /work；/action 拆 index/console/overview 嵌套 Outlet） / `components/sentinel/SentinelActionPage.tsx`（重写为布局壳: SentinelShell+Outlet, 写操作链逐字迁出） / `action/ActionQueueView.tsx`·`ActionConsoleView.tsx`·`ActionOverviewView.tsx`（新） / `WorkbenchPage.tsx`+test（新: 能力卡+advice 摘要+增量, 零新 API） / `sentinel.css`（wb-* 卡片样式, token 化） / `ai-push/{AdviceDigestCard,AiPulseCard,AiPushTrack}.tsx`+前两卡 test（新） / `SentinelHomePage.tsx`（rail 顶挂 AiPushTrack） / `v1/panels/IntelQueuePanel.tsx`（采集→知识→建议链路徽标） / 守卫: `nav4_shell.test.tsx`（NAV3 口径全改写+新用例） · `AppShell.test.tsx`（别名归一/chips/Logo） · `SentinelActionPage.test.tsx`（按三子路由重挂） · `PageLayout.test.tsx`（aria） · `IntelQueuePanel.test.tsx`（Link 需 MemoryRouter） · 文档门: `frontend/src/AGENTS.md` 硬规则 0 → NAV3 / PRD §2.1 / `V0.8.5_PLAN.md` 顶部 NAV3 注记（不改正文） / `ROUTE_REGISTRY.md`（标题/历史/工作台节//action 四行/决策记录）
- **验证**: `tsc --noEmit` 0 错 · 全量 `npx vitest run` **110 files / 742 passed**（含 B4 改写守卫与新组件测试）· `npx vite build --logLevel error` exit 0 · 残留 grep 复核: `layer="action"|"knowledge"` 仅剩 AppShell.test 别名用例 3 处（有意保留）, 「四菜单导航」仅剩 nav4_shell 负断言与历史注（PageLayout.tsx L5 系 2026-09-10 历史叙述, 不改）。
- **spec 偏离（未静默）**: ①任务书要求推手卡 `card_impression` 埋点，但后端 `nav_events` kind CHECK 仅 4 类（page_view/chip_click/tab_click/card_click, `backend/services/nav_service.py` L35）——本批**只接 card_click**（点击上报）, impression 事件留待 B6 漏斗指标派生（impression≈page_view 关联）。②AppShell.test 原「gate 关闭 chip 不渲染」用例被 work 域用例替换：useFeatureFlags mock 返回 {} 时 fail-open, 该 mock 无法构造 gate 关闭场景（bandnav gate 过滤逻辑仍在 `filterBandItems` 且被 nav4_shell 源码守卫锁定）。
- **遗留（如实）**: 全部改动未 commit（批次硬约束禁 git）；F5 独立复核 `reviews/B-B4.md` 待收口批派发；AiPulseCard 对「响应存在但 total=0」渲染「今日 0 条」（数据形态可信）, 仅空形态/失败整条不渲染——首屏打扰度实测后如仍嫌噪可在 B6 收紧阈值。
## [DEV-0444] feat(v0.8.11 B1 引擎活化): session_key 持久化 + skill 注入 + builtin_fetch 白名单取数 + R1 gate 默认开 + T3 重演练 6/6 PASS

- **时间**: 2026-12-01
- **类型**: 引擎活化批次实现（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §0 裁决 R1 / §10 批次与回滚；红线口径承接 v0.8.10 T3）
- **关联模块**: backend:agent_engine · agent-engine:src · backend:config · scripts:drill · docs:audit
- **关联文件**: `backend/agent_engine/tools_registry.py`（新：端点白名单 registry，内置 hotspots.list/knowledge.items/interest.weights，登记源头拒写方法·动态路径·空 id，按 agent_dir 派生物化 `<agentDir>/tools-registry.json`） / `backend/agent_engine/skills.py`（新：`compose_system_prompt()` = `AE_SYSTEM_PREFIX` + `config/intel_skills/<skill>.md` 正文，后端组装 systemPrompt） / `backend/agent_engine/sessions.py`（新：`resolve_session()` 三模式 live→resume→create + session_key 索引 + JSONL） / `backend/agent_engine/{client,config,supervisor,agentdir}.py`（配套） / `agent-engine/src/{builtins,runtime,server,config,main}.ts`（builtin_fetch：GET-only · host 必须回环 · `redirect:"manual"` 3xx 不跟随 · 64KB 截断 · 审计 `action=agent_engine.tool.fetch`） / `agent-engine/tests/{builtins,runtimeResume,server,persistence}.test.ts` / `backend/tests/test_agent_engine_b1.py`（33 用例） / `backend/config/feature_gates.toml`（R1：`agent_engine = true`） / `scripts/drill_v0811_t3.py`（新） / `docs/audit/V0811_T3_REDRILL_2026-12-01.md`（新） / 根 `AGENTS.md` L3+L31 / `CLAUDE.md` L7+L180 / `backend/main.py` L139 注释
- **R1 落地**: gate 由 v0.8.10 D5=a 默认关转**默认开**，一键回关即回 v0.8.10 行为；三重闸不变——gate 控控制面 → `AGENT_ENGINE_TOKEN` 缺失 fail-closed 拒 spawn → `AGENT_ENGINE_TOOLS` 默认 `"none"` 零工具（builtin_fetch 另需 operator 点名 + registry 非空）。
- **验证**: `ruff check backend/ scripts/drill_v0811_t3.py` → All checks passed · `pytest backend/tests/ -k "agent_engine or engine" -q -p no:randomly` → **163 passed, 4719 deselected (17.65s)** · gate 翻 true 后定向三文件 158 passed · `agent-engine`: `tsc --noEmit` 零错 + `npm test`（vitest）**49 passed / 5 files** · 全量回归（前序窗口 `/tmp/pytest_full_b1.log`）4844 passed / 5 skipped / 872.80s · **T3 重演练 6/6 PASS**：B1-① 点名即取数（后端命中 `GET /api/hotspots` + 审计 status=200，对照未点名零命中）· B1-② 越权七检全拒（`endpoint "secret.get" not in whitelist` / `host "example.com" is not internal` / `redirect 302 not followed` / 64KB truncated / 写方法条目装载层丢弃且从未发请求）· B1-③ SIGKILL 重启后 `mode=resume` 且请求含 TURN1+TURN2+TURN3 · B1-④ PREFIX+SKILL 均到达模型请求 · B1-⑤ start→health(200, sdkVersion 1.7.0)→session CRUD→delete 404→stop 后不可达 · B1-⑥ v0.8.10 T3 四项复跑全 PASS。
- **探索修正（如实）**: 首轮 B1-③ 报 409 `already has a running prompt`，一度疑似引擎状态机缺陷；最小复现（同 mock，有/无 systemPrompt 两组均 1.1s 到 `idle`）定位为**演练脚本漏 `model.start()`**（`_MockModel` 只 bind+listen，`serve_forever` 未起 → 引擎请求进 TCP backlog 永久挂起）——产品侧零改动。另修两处脚本债：B1-③ 原断言 `new_session_after_restart` 与 SDK 语义相反（`SessionManager.open(<jsonl>)` 从 JSONL 头恢复 → id 稳定、文件不变），改为 `resume_same_file`+`session_id_stable`，主证据换成重启后请求含三轮 marker；`drill_v0810_t3.py` 在 `----- JSON -----` 之后还打印「临时数据目录」行，解析须截数组本体并附 exit/stderr 以区分"崩溃"与"解析失败"。
- **spec 漂移登记（未静默）**: `V0.8.11_PLAN.md` §0 R1 的「settings `agent_engine.enabled=true` 双开关」全仓 grep **零命中**（`agent_engine.enabled` / `agent_engine_enabled` 无实现），第二/第三道闸实为 TOKEN + TOOLS 两枚 env；该 spec 文件本批正被并行批次改写，为避免丢更新**未同文件改措辞**，留 B5 收口同步（登记表见审计文档）。另 B1 四要素是 `backend/agent_engine/` **库层 API**，按批次硬约束未动 `backend/api/`，**未新增 HTTP 端点**，消费接线属 B2。
- **F5 独立复核**: `reviews/B-V0811-B1.md`（无上下文只读 reviewer，独立复跑 `--only guard` / `--only session_skill` + ruff/pytest + supervisor 实跑）——A1 builtin_fetch fail-closed / A2 三模式+崩溃续接 / A3 skill 注入到达模型 / A4 gate 默认开+三重 fail-closed / A5 实测 vs 审计自洽 / A6 一致性与漂移登记 = **6 项全部「成立」，0 阻断项，总判定「可收口」**；非阻断观察 2 条（R1「settings 双开关」spec 措辞待 B5 收口；演练为 mock 模型，真实 provider 端到端属 B2）。
- **数字口径**: 架构数字零变更（未新增 router/service/job/collector；`scripts/generate_meta.py --check` 不受本批影响）。
- **遗留（如实）**: R1 后后端启动即尝试 spawn 引擎，无 node/无 `dist/` 产物时走 fail-soft 告警（`backend/main.py` L139-151，可 `/api/agent-engine/start` 手动拉起并读 `last_error`），RUNBOOK 面向使用者的说明本批未补；演练模型侧为 mock，真实 provider 端到端首轮对话属 B2 验收；全量 pytest 未在本窗口复跑（仅定向 + ruff）；DEV_LOG 体积 121KB→已超 120KB 阈值，但 `split_devlog.py` 拆分**刻意推迟**——并行批次正在同文件写入 DEV-0443/0444，先拆分有丢更新风险，收口时由 owner 或 B5 执行；全部改动未 commit（批次硬约束禁 git）。
