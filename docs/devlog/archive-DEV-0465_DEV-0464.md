# DEV_LOG 归档：DEV-0465 ~ DEV-0464

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-04 11:21 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0465] v0.9.0 V4: 呈现层 — 静默失败逐条可见 + feedback 死域回收（运行态卡 / summary_mode / migration 148/149）

- **时间**: 2026-12-02
- **类型**: core 内功能（backend:api · backend:services · backend:repository · frontend:settings/feed/knowledge）+ 2 个 migration + 死域删除 + 单测；**无版本 bump**（`backend/version.py` 仍 0.8.12，v0.9.0 未发版）
- **关联模块**: backend:api（agent_engine_api / _registry_extensions）· backend:services（digest_service / hub_stats_service / profile_service）· backend:repository（digest_repo / migrations / retention.json）· backend:extensions · frontend:api（settings/core / knowledge）· frontend:components（settings/RuntimeVisibilityCard / settings/FeatureGatesCard / settings/SettingsPage / secnews/feed/DigestCard / knowledge/KnowledgeHubPage）· frontend:i18n · docs:权威PRD / CHANGELOG / ROUTE_REGISTRY
- **关联文件**: `frontend/src/components/settings/RuntimeVisibilityCard.tsx`（新增）+ `.test.tsx`（新增 5 例） / `frontend/src/components/settings/{SettingsPage,FeatureGatesCard}.tsx`（挂载 + 第 10 键描述） / `frontend/src/components/settings/FeatureGatesCard.test.tsx`（9→10 键） / `frontend/src/api/settings/core.ts`（`AgentEngineStatus` + `getAgentEngineStatus`） / `backend/api/agent_engine_api.py`（`/status` 扩 `gate_enabled` / `pi_executor_enabled`） / `frontend/src/components/secnews/feed/DigestCard.tsx` + `.test.tsx`（新增 5 例） / `frontend/src/api/knowledge.ts`（`Digest.summary_mode`） / `frontend/src/lib/i18n/messages.{zh-CN,en-US}.ts`（各 +3 键） / `backend/services/digest_service.py`（`_summarize_with_llm` → `(md, mode)`） / `backend/repository/digest_repo.py`（`summary_mode` upsert） / `backend/repository/migrations/{148_digests_summary_mode,149_drop_feedback_domain}.sql`（新增） / `backend/services/hub_stats_service.py`（`_wiki_mainline_counts` + 3 键） / `frontend/src/components/knowledge/KnowledgeHubPage.tsx` + `.test.tsx` / `backend/tests/test_hub_stats.py`（+1 例） / 删除 `backend/api/feedback_api.py` · `backend/services/{feedback_service,user_memory_service}.py` · `backend/repository/{feedback_repo,user_memory_repo}.py` · `backend/tests/test_feedback_{api,service,analyzer}.py` / `backend/api/_registry_extensions.py` · `backend/extensions/__init__.py` · `backend/services/profile_service.py`（删 `record_feedback`） · `backend/tests/test_feature_gates.py` · `scripts/retention.json` / `frontend/src/routes/ROUTE_REGISTRY.md`
- **触发**: v0.9.0 goal V4 内核（`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §3.6 判定纪律：降级/未启用必须在界面或 `observability_alerts` 留可读痕迹；只写日志与控制面 API 不算可见）+ §4 V4-1~V4-5。
- **实现要点**:

| # | 内容 | 关键决策 / 偏差（Rule 7 显式记录） |
|---|------|-----------------------------------|
| V4-1 | 三菜单职责复核：`frontend/src/shell/menuOf.ts` 的 `LAYER_DEFS`（资讯/工作台/设置）+ `menuOf()` 归属 + bandnav（data 3 / work 5 / settings 2）已满足职责划分；首页经 `useRealtimeInvalidation`（10s 节流）+ 主列 3s 防抖重拉 | **只读复核，无代码改动**：v0.8.11 R4 已收口 NAV3，本批不重复重构；未新增一级入口/新壳 |
| V4-2 | `/settings` → 通用 → `RuntimeVisibilityCard`：调 `GET /api/agent-engine/status`，展示 `running / token_configured / entry_exists / last_error / pid`；**未运行红字**优先 `last_error`，缺失时按 `token_configured=false` → 「AGENT_ENGINE_TOKEN 未配置（fail-closed 拒绝 spawn）」、`entry_exists=false` → 产物缺失；gate 关闭（路由 404）单独红字「控制面未注册」；同卡并列 `agent_engine` gate 与 `pi_executor_enabled` 并注明「同时为真才实际执行」 | **偏差①**：gate 关闭时控制面路由本身不注册（404），卡片以 404 分支表达「未注册」而非依赖 200 快照；`FeatureGatesCard.GATE_DESCS` 补第 10 键 `agent_engine`（此前 9 键 → 该 gate 在 UI 完全不可见） |
| V4-3 | `summary_mode` 全链路：`_summarize_with_llm` 返回 `(md, mode)`（`llm/no_input/llm_unavailable/llm_failed`）→ migration 148 加列 → `digest_repo.add` upsert → API 原样返回 → `Digest.summary_mode` → `DigestCard` 按 mode 显示具体原因（历史行 null 回退 `feed.digest_no_llm`）；zh/en 各 +3 键 | 空结果（LLM 返回 `""`）归 `llm_failed`，不单列 `llm_empty`（避免枚举膨胀；前端文案覆盖「失败或返回空」） |
| V4-4 | feedback 死域回收：前端零调用 + `feedback_events`/`user_memory` 均 0 行 → 删 `feedback_api/service/repo` + `profile_service.record_feedback`（及 `SIGNAL_LIKE/DISLIKE`）+ 同消费者链的 `user_memory_service/repo` + 3 个测试；migration 149 DROP 两表；`retention.json` 两条台账删除；`test_feature_gates.py` 移除 `/api/feedback/profile` 期望 | **选删除而非前端接线**：V4 是呈现层批次，接线会新增交互面与产品决策；`attention_events` **保留**（`api/knowledge.ts` → AttentionHeatmap 有前端调用）。**偏差②**：`profile_service` 保留（`personal_profile` 仍有 mcp_adapters/secnews_dashboard 读取方 + `profile_decay` job），仅删反馈专属写函数 |
| 静默 #5 | `hub_stats()` 补 `knowledge_mainline_md / wiki_md_total / mainline_ratio`（只读扫 `resolve_wiki_root()/items`，分子 `knowledge_*.md`，分母 `items/*.md`）；`/knowledge/khub` 速览卡上屏「知识主线占比」+ `knowledge_ N / md M` | 实测 `77 / 4,995 = 1.54%`（2026-12-02；V3 intake 上线后主线从 3 篇增至 77 篇）；7 日滚动口径仍以 §4 V3 为准，本卡展示**存量占比**，两者不混用 |
| V4-5 | SSE 端到端复核：`v1_outbox` 693 行；`GET /api/events?last_id=N` 重放（`api/events.py`）；前端 `useSSE`/`useRealtimeInvalidation` + 4 处生产消费（SentinelHomePage / SentinelGraphPage / ActionCommandConsole / v1 hooks）；`test_c11_outbox_and_aggregate.py` 覆盖 | **判断为 v1.0 C11 已交付**，本批只复核不新写；P2 不产生新代码 |

- **验证（门禁，附复跑命令）**:
  1. **前端**: `cd frontend && npx tsc --noEmit` OK；`npx vitest run` → **114 文件 / 768 passed**；`npx vite build --logLevel error` OK。新增 `RuntimeVisibilityCard.test.tsx` 5 例（运行中/ token 缺失无 last_error / last_error 优先 / gate 404 / 运行时 gate 关）；`DigestCard.test.tsx` 5 例（llm 不告警 + 3 mode + null 回退）；`FeatureGatesCard` 10 键；`KnowledgeHubPage` 断言 `1.54%` + `knowledge_ 77 / md 4995`。
  2. **后端定向**: `.venv/bin/python3 -m pytest backend/tests/test_feature_gates.py backend/tests/test_profile_service.py backend/tests/test_agent_engine.py backend/tests/test_digest_narrative_p063.py backend/tests/test_digest_service.py backend/tests/test_repo_write_guard.py -q` → **197 passed**；`test_hub_stats.py` → **4 passed**。
  3. **后端全量**: `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` → **4,956 passed / 5 skipped / 0 failed**（562.48s，二次回归）。首轮全量 4,955 passed / 5 skipped / **1 failed**：`test_db_diet.py::test_retention_json_covers_all_physical_tables` 报 `v1_run_receipts` 未登记（V2 migration 146 遗留）→ 本批在 `scripts/retention.json` 补登记后 `test_db_diet.py` 11 passed，二次全量转绿。
  4. **架构门**: `python3 scripts/generate_meta.py --fix && --check` → OK（jobs 56 / collectors 19 / routers **93** / services **147** / core_routers 73）。
  5. **删除取证**: `sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*) FROM feedback_events; SELECT COUNT(*) FROM user_memory;"` → 0 / 0（删除前）；`grep -rn "feedback_api\|user_memory_service\|user_memory_repo" backend` → 仅 migration/注释。
- **Rule 12 fail loud（跳过/未做项，逐项披露）**:
  1. **迁移落库轨迹（冒烟副作用，如实披露）**：本批用 `TestClient(app)` 做运行态冒烟时，应用启动迁移器把 **147/148/149 应用到本地库**（`schema_version` 现为 `149_drop_feedback_domain`）。注意 `digests` 表实际位于 **WARM 库**（`backend/hotspot-warm.db`，38 行），SQLite 非限定名解析使 `ALTER TABLE digests` 落到 `warm.digests` — 已实测该表 `summary_md/summary_mode/last_read_at` 三列齐备；`feedback_events` / `user_memory` 已从 HOT 主库 DROP（删前各 0 行）。运行中的旧后端进程仍加载旧代码，需 owner 重启以装载本批 API/UI。
  2. **`secnews_dashboard` 的 `get_profile` boost 路径**在 feedback 删除后无写入方（`personal_profile` 实测 0 行 → boost 恒 0，回退基础排序）；行为信号主路径由 `interest_engine`（`/api/interest/*`，17 条 signals）承担，本批不迁移。
  3. **V4-5 未新增端到端测试**：以既有 `test_c11_outbox_and_aggregate.py` + 前端 `useSSE.test.ts` 为证据；真实浏览器断线重连未在本批演练。
  4. **`RuntimeVisibilityCard` 仅在「通用」区**：未在 overview 首屏重复展示，避免双取数；若 owner 要求首屏可见，需另开任务。
- **F5 复核（`reviews/B-V4.md`）**: A/B/C/D/F、V4-1/V4-5、架构数字（93/147/56/146）与 1.54%（实测 77/4995）均**成立**；**不成立 1** = Vitest 文档 767 vs 实测 768（本会话 21:58 为卡片补 1 例测试后未重跑全量所致）→ 已修正 PRD/CHANGELOG/DEV_LOG 为 768；**无法判定 2** = ① 全量 pytest 未由 reviewer 重跑（本批二次全量 `4956 passed / 5 skipped` 输出在案）；② 删除前 0 行因表已 DROP 不可复算（删除前 `SELECT COUNT(*)` 实测 0/0 输出在案）。
- **收口判定**: V4 代码态与门禁全绿；F5 复核唯一不成立项（文档计数）已回改。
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
