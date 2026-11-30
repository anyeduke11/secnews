# 开发进展汇报 — v0.8.10（截至 2026-11-29）

> **汇报口径**：数据全部取自仓库内既有事实源（`PROGRESS.md` / `DEV_LOG.md` / `DEV_LOG_INDEX.md` / `docs/CHANGELOG.md` / `docs/v0.8.10/V0.8.10_PRD.md` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `reviews/*.md` / git log / 真实库 `backend/hotspot.db` 现场查询），**未采用任何未落盘的推测**。
> **完成度定义**：🟢 已交付且经独立复核（`reviews/B-*.md`）+ 真实数据演练达成；🟡 已交付但存在已登记的后续增强项；🔴 未启动。
> **责任方缩写**：`实现侧` = 本仓库代理执行；`owner` = 项目所有者（裁决 / 授权 / tag）；`reviewer` = 无上下文只读独立复核方（F5 门禁）。
> **时间口径**：本报告不预测工期，改为标注**批次序位 + 依赖节点**；已固化的日历节点（观测窗满窗日）按原文照录。

---

## 0. 一页速览

| 维度 | 结论 |
|---|---|
| v0.8.10 阶段进度 | P0（a/b）· P1 · P2 · P3 · P4 · P5 **全部交付并收口**；**P6（收口）未启动** |
| 验收门达成 | G1 成立 · G2 达成 · G3 达成 · G4 达成；G5（引擎生产化）**观测中** |
| 独立复核 | 7 份 `reviews/B-*.md`，最新 `B-P5.md` 结论 **0 阻断 · 9 建议 · 可收口** |
| 全量门禁终态 | pytest **4825 passed / 5 skipped** · vitest **701 passed（104 文件）** · tsc 0 · build OK · ruff clean · `generate_meta --check` OK · `codegen_v1_ts.py --check` exit 0 · `harness_analyze.py --check` errors=0 |
| 架构数字 | 52 jobs / 19 collectors / 92 routers / 146 services / 71 core_routers / 10 gates（8 开 2 关） / 21 MCP / 迁移 001-143（139 文件） |
| 真实库现状 | `intel_items` 17 条（confirmed 12 / rejected 5，四域各 3 confirmed）· `v1_knowledge` 6 · `org_profiles` 1 · `advice_drafts` 3 · `v1_cases` 11 · `v1_runs` 4 · `v1_artifacts` 3 · `hotspots` 9529（其中 `intel_domain='other'` 8918） |
| 最大风险 | **工作区 72 项未提交变更**（40 未跟踪 + 32 已修改）——P3/P4/P5 三批成果尚未进入 git 历史，审计追溯与回滚粒度均受损 |
| 下一动作 | ① 提交切分（owner 授权后）→ ② P6 收口 → ③ P1 补齐（工具协议面 / GW-5 成本可见 / AgentEngineCard / SLA 规则可覆盖 / compliance 模板 / D4 分类器专项）→ ④ 观测窗与 tag |

---

## 1. 已完成的功能模块、开发任务及交付物清单

### 1.1 v0.8.10 主线（2026-11-21 立项 → 2026-11-29）

| 阶段 | 核心交付物（可追溯锚点） | 验收状态 | 证据 | 责任方 | 完成日 |
|---|---|---|---|---|---|
| **P0-a** dsh 整体退役 | `backend/services/dsh/` 全删（8 模块）+ `dsh_api`/`dsh_control_api` + 前端 `DshControlCard` + MCP 2 工具 + gate `dsh`；argv 守卫迁出为 `backend/services/command_guard.py`；生成路径收敛 ai_hub 直调（`_call_dsh`→`_call_ai`、`create_with_dsh`→`create_with_ai`）；migration 138 删 `settings` 表 `dsh.*` | 🟢 全量门禁绿 | `DEV-0421`；`reviews/B-P0b-B2.md`（12/14 成立 + 2 项修复） | 实现侧 | 2026-11-24 |
| **P0-b B1** 引擎基座（TS） | 顶层 `agent-engine/`（pnpm workspace，Node≥20）· pi SDK `@earendil-works/pi-{agent-core,ai,coding-agent}` 锁 **1.7.0** · node:http 服务 `127.0.0.1:3211`（health / sessions CRUD / prompt）· JSONL 落 `data/agent-sessions/` | 🟢 端到端实测（带 prompt 回放 PONG/「收到」，7 条 entry） | `DEV-0422` / `DEV-0423`；`reviews/B-P0b-B3.md` | 实现侧 | 2026-11-28 |
| **P0-b B2** 引擎控制面（Py） | `backend/agent_engine/{config,supervisor,client}.py`（受管子进程 + 三前置 fail-closed 校验）· `backend/api/agent_engine_api.py`（9 端点）· 出站网关 `POST /api/agent-engine/v1/chat/completions`（OpenAI 兼容包装 ai_hub，timeout→504 / 其余→503 / 空文本→503）· 新 gate `agent_engine` **默认关** | 🟢 引擎 hello 五步实测 | `DEV-0422`；`reviews/B-P0b-B2.md` | 实现侧 | 2026-11-28 |
| **P0-b B4** GW-1 引擎接出站网关 | `backend/agent_engine/agentdir.py`（幂等物化 `models.json` / `settings.json`，apiKey 占位符不落真实凭据）· 网关补 SSE（`stream:true`+`include_usage`，帧序 role→content→finish→`[DONE]`）· 引擎侧 `config.ts`/`runtime.ts`/`main.ts` 三处接线 | 🟢 定向 pytest 42 + vitest 26 + 端到端 SSE 冒烟 | `DEV-0425`；`reviews/B-P0b-B4.md` | 实现侧 | 2026-11-28 |
| **P0-b B5** GW-2/3/4 + B2.1 收拢 pi | `backend/agent_engine/outbound.py`（令牌化 / 还原 / TLP 校验 / prompt 指纹 / 审计）+ `backend/config/redaction_rules.toml`（email·private_ip·internal_host·bearer_token，凭据类 `rehydrate=false`）· GW-3 `RED`→403 且不调 ai_hub、未标注按 AMBER、未知标签 422 · GW-4 审计落 `data/agent-engine/gateway-audit.jsonl`（0600）仅 prompt_sha256 · `llm.yaml task_overrides.t1_score`→`provider: pi` | 🟢 定向 58 passed + 四管线冒烟 PASS（`llm_usage_log` provider=pi ok=1） | `DEV-0426`；`reviews/B-P0b-B5.md` | 实现侧 | 2026-11-28 |
| **P1** 四域定标 | migration 139 `hotspots.intel_domain` + `backend/services/intel_domain_service.py`（源精确表→源族正则→标题词表→LLM fail-open 三级）· `/api/hotspots?intel_domain=` + `intel_domain_counts` · 首页 `FeedDomainBar` 四域条（正交 D2=a）· 6h 回填 job + `scripts/backfill_intel_domain.py`（**默认 dry-run**）· 盘点表 `P1_INTEL_DOMAIN_INVENTORY.md` · 引擎移交项（真逐 token 流式 + tools/tool_calls 链路） | 🟢 第二轮 6/6 成立 · 可收口 | `DEV-0427`；`reviews/B-P1.md` | 实现侧 + reviewer | 2026-11-28 |
| **P2** 情报链 | migration 140 `intel_items` · `intel_service`（四域技能模板 → 引擎会话轮询 → JSON 提取 → 实体校验剔除非法 CVE/TTP/IOC → 草案/确认/驳回；驳回联动 `dislike`）· `/api/intel` 5 端点 · `intel_extraction` 1h job（`agent_engine` gate 控）· 资讯右栏 `IntelQueuePanel`（折叠+抽屉） | 🟢 **G1 成立**（第二轮 Agnes 通道，四域各 1 条 owner 人工确认；第三轮复验再增 4 条） | `DEV-0428`/`0429`/`0430`；`reviews/B-P2.md`、`reviews/B-P1P2-e2e.md`（两轮） | 实现侧 + owner（人工确认 + 通道提供）+ reviewer | 2026-11-29 |
| **P3** 知识沉淀链 | migration 141 `v1_knowledge.source_intel_id`（部分唯一索引作幂等锚）· `KnowledgeKind` +3（intel_brief / detection_pattern / compliance_obligation）· `knowledge_intake_service`（`ensure_intel_material` 强制溯源 + ai_hub 直调 `knowledge-editor` 模板，evidence_refs 系统写入不采信模型）· `/api/v1/knowledge/intake` 3 端点 · `/knowledge` 顶部 `KnowledgeIntakeBlock` | 🟢 **G2 达成**（真实库：沉淀 5 条四域各 ≥1 / published=2 / 溯源指向 material / 幂等复跑 `idempotent=True`） | `DEV-0432`/`0433`；`reviews/B-P3.md` | 实现侧 + reviewer | 2026-11-29 |
| **P4** 画像与三类建议 | migration 142 `org_profiles` + `advice_drafts`（部分唯一索引 `(intel_ref,profile_ref,advice_type)` 幂等锚）· `org_profile_service`（Q2=A 仅人工 CRUD）· `advice_service`（Q1=A ai_hub 直调 `advisor.md`；Q4=A 确定性 `match_score` 阈值 0.5；三类强制风险标注；AI/JSON 失败 fail-open；Q3=A 升格复用 `case_service.create_case` 仅回填 `case_id`）· `/api/org-profiles` CRUD + `/api/v1/advice` 5 端点 · `/settings` `OrgProfileCard` + `/action` `AdviceQueuePanel` | 🟢 **G3 达成**（画像 1 / 三类 confirmed 各 1 / protection 升格 Case `DG2U5ZY42PQNAD7BJFWWWIOM5R` 回填 / 复跑 0 新增）· 第二轮 7/7 成立 | `DEV-0434`；`reviews/B-P4.md` | 实现侧 + reviewer | 2026-11-29 |
| **P5** 跟踪与理解 | migration 143 `workflow_slas`（唯一锚 `(tracked_ref,sla_type)`）+ `workflow_briefs`（`brief_date`/`period_no` 双唯一）· `workflow_service`（8 段投影 + 三段漏斗 + 四组积压）· `sla_tracker_service`（三类 SLA：vuln_fix / obligation_deadline / advice_due；逾期落 `observability_alerts` level=warn 按 ref+日去重；临期 SSE 仅一次）· `workflow_brief_service`（ai_hub 直调 `task="workflow_watchdog"` + `reporter.md`，**不依赖 `agent_engine` gate**；AI 失败降级确定性统计）· `/api/v1/workflow/*` 10 端点（core 注册，122 行）· `workflow_sla_tick`（受 gate）/ `workflow_watchdog`（core 每日 08:00）· `/action` `WorkflowOverviewPanel`（默认折叠懒加载） | 🟢 **G4 达成**（真实库副本演练：投影 8 段 / 漏斗 12-611=1.96%·0/12·0/0=null / 积压 21 / sync 幂等 / 三类 SLA 1:2:3 / 逾期 1 且复跑去重 / backfill 5 期 `source=backfill` 幂等）· 0 阻断 9 建议 | `DEV-0435`；`reviews/B-P5.md` | 实现侧 + owner（Q1~Q5 裁决）+ reviewer | 2026-11-29 |

### 1.2 v0.8.9 主干流量专项（已关闭阶段）

| 阶段 | 交付物要点 | 状态 | 证据 |
|---|---|---|---|
| P0~P3 | 基线盘点 / 人工回执闭环 / 观测收口（artifact_yield 活体 1.0）/ 边界协议（默认拒绝 + 审批冻结 + boundary_hash） | 🟢 已交付 | `PROGRESS.md` 2026-11-16 段 |
| P4 | pi 执行：执行计划编译器 / 确定性 argv 执行体 / 终态回写 / 越界演练④ | 🟢 已交付 | `DEV-0379~0383` |
| P5 | L3 沙箱（Seatbelt + ulimit）+ `observability_alert_service` 下沉 + 红线演练④ 6 步全达成 | 🟢 已交付 | `DEV-0386` |
| P6 | 运营型 case 全链关闭（演练⑤ PASS）+ 知识回流 glue（演练⑥ PASS） | 🟢 已交付 | `DEV-0387`/`0388` |
| P7 C7-1 | 版本 0.8.9 置位 + 全链版本对齐（7/7 文档） | 🟢 已交付 | `DEV-0389` |
| M-4 | echarts tree-shaking：745,356 → 577,813 B（**−23.63%**，目标 ≤733,501 B，余量 155,688 B） | 🟢 已交付 | `DEV-0390` |
| P7 C7-2 | `git tag v0.8.9` + 发布说明 | 🔴 **待 owner**（前置：观测窗 2026-12-14 满窗判定 M-9/M-10 + G1 计数达标 + T8 三主题走查归档） | `docs/audit/V089_RELEASE_GATE_2026-11-17.md` |

---

## 2. 正在进行中的开发任务

> **结论：当前无「正在编码」的批次**。P5 已完成收口，工作区停在「成果已落盘、尚未提交」状态。

| # | 事项 | 当前进度 | 剩余工作量 | 完成触发条件（依赖节点） | 责任方 |
|---|---|---|---|---|---|
| R-1 | **P3/P4/P5 三批成果提交** | 代码 + 测试 + 文档全部落盘并通过全量门禁；`git status` 72 项未提交（40 未跟踪新文件 / 32 已修改） | 一次提交切分（建议按 P3 / P4 / P5 + 文档联动切成 4~6 个 commit，含 `reviews/B-P3~P5.md` 与三份 DEV_LOG 条目） | owner 明确授权提交（**本会话未获提交授权，故未执行**） | owner 授权 → 实现侧执行 |
| R-2 | **v0.8.9 T4 观测窗** | 窗口已开（t0 = **2026-11-14**）；M-9 七段 p95 / M-10 埋点开销 / G1 计数需满窗判定 | 等日历推进至 **2026-12-14** 满窗，再判定 M-9/M-10 + G1 是否达标 | 2026-12-14 满窗判定（**硬日历节点，不可提前**） | owner（判定）+ 实现侧（取数） |
| R-3 | **v0.8.10 T4 观测窗** | **未开启**（PRD 定义 t0 = v0.8.10 试点开启日）；G1~G4 已有交付证据，G5 尚缺 30 天计数 | 待 P6 收口、owner 决定试点开启日 → 30 天窗口 | owner 决定试点开启日 | owner |
| R-4 | **agent_engine 试点授权** | gate 默认关（`feature_gates.toml`）；P2 演练期曾由 owner 临时授权开启，演练后已停 | 生产常态授权 / 继续关闭，取决于 P1 补齐项与成本可见能力 | owner 决策 | owner |

---

## 3. 待启动的开发任务列表及优先级排序

### 3.1 P0 级 — P6 收口（版本发布门，阻断 v0.8.10 发布）

| # | 任务 | 交付物 | 前置 | 责任方 |
|---|---|---|---|---|
| **P6-1** | **T3 红线演练归档** | `docs/audit/V0810_PILOT_DRILL_2026-*.md`：① 越界工具调用被拒（spawn/回调前拦截）② TLP:RED 出站被拒（403 且零 ai_hub 调用）③ 脱敏演练（代号化→云端→重水合一致）④ 引擎 kill 后降级链与恢复 | 现有单测已覆盖 GW-2/3/4 断言（`test_agent_engine.py`），需转为**可复跑演练留档**（PRD §7 T3 行「实现侧不得自评 PASS」） | 实现侧（编排演练）+ reviewer（独立复核） |
| **P6-2** | 版本置位 0.8.9 → 0.8.10 | `backend/version.py::APP_VERSION` + `frontend/package.json` + 根 `AGENTS.md` / `CLAUDE.md` / `PROJECT.md` / `README.md` 中英版本表 + `docs/CHANGELOG.md` v0.8.10 条目（`generate_meta.py --check` 版本一致性 7/7 为验收） | 无（可立即做） | 实现侧 |
| **P6-3** | 权威 PRD 回写 | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`「实施状态」段补 P5（**本次汇报已补**）+ P6 最终状态 | P6-2 完成 | 实现侧 |
| **P6-4** | 发布门预审留档 | 仿 `docs/audit/V089_RELEASE_GATE_2026-11-17.md`：G1~G5 分档 + 发布门清单 + owner 授权清单 | P6-1 / P6-2 完成 | 实现侧 + owner 复核 |
| **P6-5** | `git tag v0.8.10` + 发布说明 | tag + 发布说明 | P6-1~P6-4 全绿 | **owner** |

### 3.2 P1 级 — v0.8.10 能力补齐（PRD 已承诺但未落地）

| # | 任务 | 缺口证据 | 落点 | 责任方 |
|---|---|---|---|---|
| **B-1** | **R-1 工具协议面（只读查询 + draft 写入）** | PRD §4.1 承诺「Agent 工具经 HTTP 回调 `agent_engine_api` 暴露三类能力：只读查询 hotspots/intel/knowledge/workflow、draft 写入 create_intel/create_knowledge_draft/create_advice/create_case_draft、引擎管理」；实测 `backend/api/agent_engine_api.py` 现仅 status/health/start/stop/sessions CRUD+prompt，**两类工具回调端点均无** | 新增受管回调端点（读接口白名单 + 写接口恒 draft 态） | 实现侧 |
| **B-2** | **GW-5 成本可见** | PRD §4.7 + §5 登记 `agent_sessions` 索引表（engine/session_file/role/trigger/status/tokens_in/tokens_out）与「`/settings` 呈现按日汇总」；实测 `backend/repository/migrations/` **无该表**、前端 settings 无 token 汇总卡 | migration 144 + `/settings` 成本卡（依「每菜单 ≤2 区块」纪律择位） | 实现侧 |
| **B-3** | **D4 `intel_domain` 分类器精度专项** | P2/P3 e2e 两轮实锤：首轮 4 条候选全误标、第二轮 4 条锚点中 3 条靠显式域覆盖才落到正确域；现场统计 `hotspots` 9529 条中 `other` **8918**（93.6%）、security_tech 331 / threat_intel 249 / vulnerability 26 / compliance_regulatory 5 | 单独立项（源名精确表扩容 + 标题词表提准 + 抽取期人工选域兜底） | owner（立项裁决）+ 实现侧 |
| **B-4** | **`/settings` AgentEngineCard** | PRD §3.2 模块总览与 §4.1 降级链均要求「`/settings` AgentEngineCard（引擎状态/启停/模型拓扑）+ 工作流面板如实显示降级状态」；实测 `frontend/src/` 全域**零** `agent-engine` / `agent_engine` 引用，前端无引擎状态卡 | 新增 `/settings` 区块卡（复用 `agent_engine_api` 9 端点；写操作恒 draft 的既有纪律） | 实现侧 |
| **B-5** | **SLA 规则「可覆盖」机制** | PRD §4.6 与实施计划 C3 均写「SLA 规则来自画像义务 / 严重级默认时限（**Skills 维护、可覆盖**）」；实现为模块级硬编码常量 `SEVERITY_HOURS` / `OBLIGATION_RULES` / `ADVICE_HOURS`（`backend/services/sla_tracker_service.py:28-49`），**无配置/Skills 覆盖入口** | 规则外置为可配置源（TOML 或 Skills 文件）+ 现有常量作默认值 | 实现侧 |
| **B-6** | **`/compliance 合规秘书` 角色模板** | PRD §3.2 登记五角色 prompt templates（/intel · /knowledge-editor · /advisor · /compliance · /reporter）；实测 `backend/config/` 下仅 `intel_skills/`（4 型）+ `knowledge_skills/knowledge-editor.md` + `advice_skills/advisor.md` + `workflow_skills/reporter.md`，**缺 compliance 模板**（且无合规期限卡 Skill） | 补 `backend/config/compliance_skills/compliance.md` + 接入路径裁决（若有消费方） | owner（是否纳入）+ 实现侧 |

### 3.3 P2 级 — 收尾与体验增强

| # | 任务 | 说明 | 责任方 |
|---|---|---|---|
| **C-1** | v0.8.9 C7-2 `git tag v0.8.9` | 前置：2026-12-14 满窗 + G1 计数达标 + T8 三主题走查归档 | owner |
| **C-2** | T8 三主题人工走查 | light/dark/paper × 四菜单，留档 `docs/audit/P45_ACCEPTANCE_TAIL_2026-11-14.md` §2 | owner（目视） |
| **C-3** | Watchdog 简报增「采集源最近失败」统计列 | P5 已登记为后续增强（`collector_runs` 统计当前不进简报） | 实现侧 |
| **C-4** | `intel_item` 人工创建 UI 入口 | P2 实施计划 C4 明示「人工创建本期仅 API 可用，UI 未提供入口」 | 实现侧 |
| **C-5** | P5 复核剩余 7 项建议落地评估 | 建议 3~9（投影 `upstream/downstream` 视图键、`SentinelActionPage` 292 行口径、`_chain` case 归一化、ack 后同日可重复告警等）已在同批对齐 spec 或登记不改，**未决于是否追加** | owner + 实现侧 |

---

## 4. 阻塞问题、风险点及已采取的应对措施

### 4.1 已解除的阻塞

| 阻塞 | 根因 | 应对措施 | 现状 |
|---|---|---|---|
| LLM provider 配额 429，情报链整链失败 | sensenova 免费档持续 429；qwen/openai 无 key、breaker open | owner 提供 Agnes 通道（`apihub.agnes-ai.com` / `agnes-3.0-flash`；原 `agnes-2.0-flash` 已下架，实测 500 `get_channel_failed`）→ `egress.py` 登记主机转**常驻 provider**、`llm.yaml` `fallback_order` 第 2 位（不再依赖 env 放行） | 🟢 已解除；`DEV-0429` |
| dsh 运行时拖累生成链 | 真实 vendor 从未可运行，生成主路径已在 ai_hub | P0-a 整体退役 + 生成路径收敛 ai_hub 直调 | 🟢 已解除；`DEV-0421` |
| 引擎模型调用绕过平台网关 | 引擎未接线到 hotspot 网关，链路实际不可用 | P0-b B4 物化 `models.json` + 网关补 SSE 协议兼容层 | 🟢 已解除；`DEV-0425` |
| pi SDK `sessionsDir` 重定向「未生效」 | 误判：hello 未发 prompt，`appendCustomEntry` 仅入缓冲，首个 message flush 才建文件 | 复现翻案关闭 + SDK 升 1.7.0 + `sessionFile` 透传 + 断言对齐**已装**版本 | 🟢 已解除；`DEV-0423` |
| P4 风险标注缺失 / 假阳性断言 | 标注仅写在 PRD 未落实现；去重用例 fake 不落库使断言永真 | 标注改服务端确定性写 `body.notice` + 用例断言；fake 改真实落 `observability_alerts`（Rule 9） | 🟢 已解除；`DEV-0434`/`0435` |
| P5 告警级别不在枚举 | `level="warning"` 不在 {warn,critical}，横幅无配色、`warn_count` 不计 | 改 `warn` + 用例断言 | 🟢 已解除；`DEV-0435` |

### 4.2 仍然开放的风险

| # | 风险 | 概率/影响 | 当前缓解 | 责任方 |
|---|---|---|---|---|
| **RK-1** | **工作区 72 项未提交**，P3/P4/P5 成果不在 git 历史 → 回滚粒度粗、审计追溯断链 | 高/高 | 已过全量门禁（4825 passed / 701 vitest / meta --check OK）；待 owner 授权后按批切分提交 | owner → 实现侧 |
| **RK-2** | **单一免费 LLM 通道依赖**：现依赖 agnes 常驻 provider（fallback 第 2 位），无第二可用通道 | 中/高 | `fallback_order` 多级 + breaker 熔断 + fail-open/fail-loud 语义分离；建议保留第二通道凭据 | owner |
| **RK-3** | **D4 分类器误标率高**（§3.2 B-3），直接影响自动提取命中率与漏斗口径 | 高/中 | 已用「显式域覆盖 + 人工确认卡」兜底；4 条误标已 reject 留理由 | owner（立项）+ 实现侧 |
| **RK-4** | **pi 上游迭代快**（曾有 badlogic→earendil-works 迁移史） | 中/中 | 锁版本 1.7.0 + 适配层隔离 + 引擎侧独立 workspace | 实现侧 |
| **RK-5** | **未实现能力被 PRD 承诺**（B-1 工具协议面 / B-2 `agent_sessions` 成本可见 / B-4 AgentEngineCard / B-5 SLA 规则可覆盖 / B-6 compliance 模板）→ 文档与实现存在缺口 | 高/中 | 已在本次汇报中显式登记为待启动项（P1 级），不再以「已交付」表述；PRD 模块总览图中已把 AgentEngineCard 标注为「未交付」 | owner + 实现侧 |
| **RK-6** | **混合栈复杂度**（Python 业务层 + Node 引擎） | 中/中 | 边界收敛为「HTTP 工具回调 + 受管子进程」两个接口面；TS 侧无业务状态；引擎缺席不伤主干（降级链） | 实现侧 |
| **RK-7** | 迁移编号存在历史空洞（066-069）+ `046_v1.7_lifecycle_down.sql` 成对文件 | 低/低 | informational，勿改名；文件数 139 ≠ 最大编号 143 | 实现侧 |
| **RK-8** | 观测窗未满（v0.8.9 t0=2026-11-14 → 2026-12-14）时发布判定数据不足 | 中/中 | 发布门预审已要求满窗判定；tag 由 owner 掌握 | owner |

---

## 5. 与原定里程碑计划的对比（偏差说明）

### 5.1 PRD §8 发布计划（P0~P6）逐行对账

| 原定阶段 | 原定退出条件 | 实际 | 偏差 |
|---|---|---|---|
| P0-a dsh 退役 | dsh 全删 + 全量门禁绿 | ✅ 达成（2026-11-24） | 无 |
| P0-b 引擎基座 | 引擎可启停监控 / hello 会话 JSONL 可回放 / **GW-1~GW-4 齐备** / **B2.1 t1 收拢 pi 且四管线冒烟 PASS** | ✅ 全部达成（2026-11-28，B1~B5 五批） | 无（且**超出**原计划：原定 2 commit，实为 B1/B2/B3/B4/B5 五批） |
| P1 四域定标 | 四域过滤真实数据可用 + 盲区表留档 | ✅ 达成（2026-11-28） | 无 |
| P2 情报链 | G1 四类各 ≥1 真实情报人工确认 | ✅ **成立**（2026-11-29，第二轮） | 过程偏差：首轮判「无法判定」（provider 429），第二轮换通道后成立；**G1 判定依赖 owner 人工确认** |
| P3 知识链 | G2 draft ≥5 / 发布 ≥2 / 带溯源 | ✅ 达成（2026-11-29） | 无 |
| P4 画像与建议 | G3 画像 ≥1 / 三类各 ≥1 / ≥1 条升格 | ✅ 达成（2026-11-29） | 无 |
| P5 跟踪与理解 | G4 投影可答 / ≥1 类 SLA 真实提醒 / 简报 ≥5 期 | ✅ 达成（2026-11-29） | 口径偏差：简报 5 期以 **`backfill` 回填 + 定时持续**（Q4=A）达成，非等 5 个自然日 |
| **P6 收口** | 版本 0.8.10 置位 + CHANGELOG + 权威 PRD 回写 + T3 演练归档 + tag | 🔴 **未启动** | **本计划唯一的未完成阶段**；version.py 现为 0.8.9；无 v0.8.10 T3 演练留档；未打 tag |

### 5.2 PRD §1.4 三十天目标（G1~G5）对账

| 目标 | 基线 | 目标 | 实际 | 判定 |
|---|---|---|---|---|
| G1 情报链路真实流量 | intel_items = 0 | 四类各 ≥1 端到端走通 | 四域各 **3 条 confirmed**（共 12 confirmed / 5 rejected） | 🟢 达成（量级口径 `intel_items ≥40` 仍处观测期，未判定） |
| G2 知识直接沉淀 | 仅 case 回流一条腿 | draft ≥5 / 发布 ≥2 / 带溯源 | intake 5 条 + published 2 + 溯源全指向 material | 🟢 达成 |
| G3 场景化建议 | org_profiles = 0 | 画像 ≥1 / 三类各 ≥1 / ≥1 升格 | 画像 1 / 三类 confirmed 各 1 / 1 条升格回填 | 🟢 达成 |
| G4 工作流可理解可跟踪 | 无投影、无 SLA | 投影可答 / SLA 真实提醒 / 简报 ≥5 期 | 8 段投影 + 三类 SLA + 5 期简报 | 🟢 达成 |
| G5 Pi 引擎生产化 | pi 仅 provider/argv 形态 | 常驻受管子进程 + JSONL 全留痕可回放 + **出站脱敏演练通过** | 前两项达成；**T3 脱敏演练未归档** | 🟡 部分（**演练留档为 P6-1 缺口**） |

### 5.2b PRD 承诺但未落地的能力（逐项实证）

| PRD 承诺 | 出处 | 现场实证 | 状态 |
|---|---|---|---|
| Agent 工具经 HTTP 回调 `agent_engine_api`，暴露三类能力（只读查询 hotspots/intel/knowledge/workflow、draft 写入 create_intel/create_knowledge_draft/create_advice/create_case_draft、引擎管理） | §4.1 R-1 工具协议 | `backend/api/agent_engine_api.py` 仅 9 端点（status/health/start/stop/sessions CRUD+prompt）；全仓 `create_intel`/`create_knowledge_draft`/`create_advice`/`create_case_draft` **零命中** | 🔴 未落地（B-1） |
| `agent_sessions` 索引表记 engine/session_file/role/trigger/status/token 用量 + `/settings` 按日汇总 | §4.7 GW-5 · §5 数据模型 | `backend/repository/migrations/` 无 `agent_sessions` 表；前端 settings 无成本卡 | 🔴 未落地（B-2） |
| 降级状态在 `/settings` AgentEngineCard 与工作流面板如实显示 | §4.1 降级链 · §3.2 模块总览 | `frontend/src/` 全域零 `agent-engine` 引用 | 🔴 未落地（B-4） |
| SLA 规则「Skills 维护、可覆盖」 | §4.6 跟踪 | 规则为 `sla_tracker_service.py` 模块级硬编码常量，无配置入口 | 🔴 未落地（B-5） |
| 五角色 prompt templates（含 `/compliance` 合规秘书）+ 合规时限卡 / 应急处置规程 / Sigma-YARA 规范等 Skills | §3.2 模块总览 | 仅 4 型 intel + knowledge-editor + advisor + reporter 共 7 个模板；compliance 与三类 SOP 缺失 | 🔴 未落地（B-6） |
| 引擎 `hotspot-tools` / `hotspot-guard` TS 扩展（工具注册 + tool_call 前置钩子） | §3.2 Agent 层架构图 | `agent-engine/src/` 仅 main/runtime/types/config/server/sessionStore/guard；`guard.ts` 为 HTTP 鉴权与 body 上限，**非 tool_call 钩子**；无 hotspot-tools | 🔴 未落地（B-1 同源） |
| `/knowledge` `KnowledgeIntakeBlock` + `/` `IntelFeedBlock` + `/action` `AdviceQueuePanel`/`WorkflowOverviewPanel` + `/settings` `OrgProfileCard` | §3.2 前端四菜单区块 | 四个区块均已落地（`IntelQueuePanel` 为实际组件名，与 PRD 草图名 `IntelFeedBlock` 命名不同，功能一致） | 🟢 已落地 |

### 5.3 数字口径偏差

| 项 | PRD 预期 | 实际 | 判定 |
|---|---|---|---|
| routers | 88 → ~93 | 92 | 在区间内 |
| services | 138 → ~144 | **146** | **略超预期上限 +2**（P5 三服务 + P4 两服务） |
| jobs | 48 → ~52 | 52 | 达上限 |
| feature gates | 10 → 11 | **10** | **比预期少 1**：PRD 设想「新增 gate（默认关）」，实际新 gate `agent_engine` 计入既有 10 之内（9+1=10），口径需回写 |
| Migrations | 「001-137」 | 001-143（139 文件） | PRD §5 该句为**立项时快照**，需随收口更新 |

### 5.4 实施计划与实现的已登记漂移（已同批对齐 spec，无静默漂移）

| 项 | 实施计划原文 | 实现 | 处置 |
|---|---|---|---|
| C5 路由前缀 | `/api/workflow/*` | `/api/v1/workflow/*`（10 端点） | spec 已改写对齐实现 |
| C4 AI task 名 | `watchdog_brief` | `workflow_watchdog` | spec 已改写对齐实现 |
| C4 `source` 取值 | 未定义 | `watchdog \| deterministic \| backfill` | spec 已补 |
| C3 evaluate 返回 | 未定义 | `{scanned, overdue, reminded, alerts, sse}` | spec 已补 |
| C2 投影返回 | 含 `upstream` / `downstream` | `{ref, stage, focus_id, chain, next_hint}`（上下游由 chain 的 present 位序可推） | spec 已收窄 + 复核建议项 |
| C4 简报统计 | 另要求「采集源最近失败 + 待办计数」 | 未实现 | 登记为后续增强（C-3） |

---

## 6. 下一阶段的开发计划和核心工作安排

### 阶段 A · 提交切分与版本收口（当前唯一在途动作）

| 步 | 内容 | 交付物 | 责任方 | 依赖 |
|---|---|---|---|---|
| A1 | owner 授权提交 | 明确指令 | **owner** | — |
| A2 | 按批切分提交（P3 / P4 / P5 / 文档联动 + `reviews/`），每 commit 可构建可回滚 | 4~6 个 commit | 实现侧 | A1 |
| A3 | 提交后复跑关键门禁（`generate_meta --check` / `codegen_v1_ts.py --check` / 定向 pytest / tsc / vitest） | 门禁复跑记录 | 实现侧 | A2 |

### 阶段 B · P6 收口（v0.8.10 发布门）

| 步 | 内容 | 责任方 | 依赖 |
|---|---|---|---|
| B1 | **T3 红线演练**（越界工具调用被拒 / TLP:RED 出站 403 / 脱敏代号化→重水合 / 引擎 kill 降级恢复）并留档 `docs/audit/` | 实现侧（演练）+ reviewer（独立复核） | A2（需已提交代码供复核方复算） |
| B2 | 版本置位 0.8.9 → 0.8.10 + 全链版本对齐（`version.py` / `package.json` / AGENTS.md / CLAUDE.md / PROJECT.md / README.md / CHANGELOG） | 实现侧 | A1 |
| B3 | 权威 PRD 回写 P6 终态 + `docs/CHANGELOG.md` v0.8.10 条目 + `PROGRESS.md` 收口段 | 实现侧 | B2 |
| B4 | 发布门预审留档（G1~G5 分档 + 授权清单） | 实现侧 + owner | B1、B3 |
| B5 | `git tag v0.8.10` + 发布说明 | **owner** | B4 |

### 阶段 C · 能力补齐（v0.8.10 剩余承诺）

| 序 | 内容 | 责任方 | 依赖 |
|---|---|---|---|
| C1 | B-1 工具协议面（只读查询 + draft 写入回调） | owner（范围裁决）+ 实现侧 | B5 前后均可启动（**建议在 P6 之后独立批次**，避免与发布门混批） |
| C2 | B-2 GW-5 成本可见（`agent_sessions` migration 144 + `/settings` 成本卡） | 实现侧 | 同上 |
| C3 | B-4 `/settings` AgentEngineCard（引擎状态/启停/模型拓扑 + 降级状态显示） | 实现侧 | 同上 |
| C4 | B-5 SLA 规则外置为可配置源（保持现有常量为默认） | 实现侧 | 同上 |
| C5 | B-6 `/compliance` 角色模板 + 合规期限卡 Skill | owner（是否纳入）+ 实现侧 | 需 owner 先裁决消费路径 |
| C6 | B-3 D4 分类器精度专项立项与实施 | owner（立项）+ 实现侧 | 需 owner 先给范围裁决 |

### 阶段 D · 观测与版本收尾（跨日历）

| 序 | 内容 | 关键时间节点 | 责任方 |
|---|---|---|---|
| D1 | v0.8.9 观测窗满窗判定（M-9 七段 p95 / M-10 埋点开销 / G1 计数） | **2026-12-14**（不可提前） | owner + 实现侧 |
| D2 | T8 三主题人工走查（light/dark/paper × 四菜单） | owner 排期 | owner |
| D3 | v0.8.9 `git tag` + 发布说明 | D1、D2 后 | **owner** |
| D4 | v0.8.10 试点开启日确定 → T4 观测窗开启 → 30 天后判定 G5 | owner 决定开启日 | owner |

### 关键节点时间轴

```
2026-11-21  v0.8.10 立项（PRD 定稿，三轮裁决）
2026-11-24  P0-a dsh 退役交付
2026-11-28  P0-b B1~B5 交付  →  P1 交付
2026-11-29  P2 → P3 → P4 → P5 交付（G1~G4 达成）   ◄── 当前节点
──────────  待办：提交切分 → P6 收口（T3 演练 / 版本置位 / tag）
2026-12-14  v0.8.9 观测窗满窗判定（硬节点）
──────────  owner：v0.8.9 tag → v0.8.10 试点开启日 → v0.8.10 观测窗
```

---

## 附录 A · 数据来源清单（可追溯）

| 结论 | 事实源 |
|---|---|
| 各阶段交付内容与裁决 | `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md`（P0~P5 各段，含 G1~G4 实测证据块）、`docs/v0.8.10/V0.8.10_PRD.md` §4 / §5 / §8 |
| 阶段账与门禁数字 | `PROGRESS.md` 当前活跃段 2026-11-21 条目、2026-11-29 P2~P5 条目 |
| 逐条 DEV 记录 | `DEV_LOG.md`（DEV-0421~0435 全文）、`DEV_LOG_INDEX.md`（298 条全量索引） |
| 版本流水 | `docs/CHANGELOG.md` `[Unreleased]` 段（P5/P4/P3 各节） |
| 独立复核结论 | `reviews/B-P0b-B2~B5.md`、`B-P1.md`、`B-P1P2-e2e.md`、`B-P2.md`、`B-P3.md`、`B-P4.md`、`B-P5.md` |
| 架构数字 | `scripts/generate_meta.py --check` 实跑输出（jobs 52 / collectors 19 / routers 92 / services 146 / core_routers 71） |
| 真实库现场数据 | `backend/hotspot.db` 直查：`intel_items` / `v1_knowledge` / `org_profiles` / `advice_drafts` / `v1_cases` / `v1_runs` / `v1_artifacts` / `hotspots` 计数与 `intel_domain` 分布 |
| 提交状态 | `git status --short`（72 项：40 未跟踪 + 32 已修改）、`git log --oneline -15`（HEAD = `85a16d4` DEV-0431） |
| v0.8.9 收尾条件 | `docs/audit/V089_RELEASE_GATE_2026-11-17.md`、`docs/audit/P45_ACCEPTANCE_TAIL_2026-11-14.md` §2 |

## 附录 B · 本次汇报同步修正的文档漂移（已落盘）

| 文件 | 修正内容 |
|---|---|
| `docs/CHANGELOG.md` / `PROGRESS.md` / `DEV_LOG.md` | P5 迁移文件名 `143_p5_workflow.sql` → `143_p5_workflow_sla_brief.sql`（与磁盘一致） |
| `PROGRESS.md` / `V0.8.10_PRD.md` / 权威 PRD | `/api/v1/workflow/*` 端点数 11 → **10**（与 `workflow_api.py` 实测 `@router` 装饰器数一致） |
| `docs/CHANGELOG.md` | workflow 端点清单由 11 项别名写法收敛为实际 10 个路径 |
| `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §6.1 | 架构数字 routers 91→**92**、services 143→**146**、jobs 50→**52**、migrations 补 143 说明 |
| `docs/v0.8.10/V0.8.10_PRD.md` §8 | 补 P3 / P5 行的交付状态与 G2 / G4 达成证据 |
| `docs/v0.8.10/V0.8.10_PRD.md` §3.2 | 模块总览图 `/settings` 区块：删除已随四域删除退役的「Skills 目录卡」，`AgentEngineCard` 标注「未交付」 |
| `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §阅读前提 | 实施状态段补 P5 交付与 G4 达成证据 |
| `AGENTS.md` | DEV_LOG 三层结构计数随拆分同步（30 条/115KB·303 行·4 文件 271 条 → **31 条/118KB·311 行·5 文件 278 条**） |
| `DEV_LOG.md` + `docs/devlog/archive-DEV-0406_DEV-0400.md`（新）+ `DEV_LOG_INDEX.md` | DEV_LOG 体积超 120KB 上限（148KB，HEAD 时已 123.9KB）→ 按规则跑仓外拆分脚本：主文件 38→**保留 31 条（118KB）**，归档 7 条；**拆分前后条目集合逐条 diff 完全一致（302 条零丢失）** |

> 复跑门禁：`python scripts/generate_meta.py --check` → `OK: ARCHITECTURE.md matches code {"jobs": 52, "collectors": 19, "routers": 92, "services": 146, "core_routers": 71}` + `AGENTS.md 数字一致性校验通过 (7/7 文档)` + 版本一致性通过；`python scripts/codegen_v1_ts.py --check` → exit 0；`python scripts/harness_analyze.py --check` → errors=0 / warnings=5。**纯文档改动，未触碰后端/前端代码，故未重跑 pytest/vitest**（沿用 P5 终态：全量 pytest 4825 passed / 5 skipped、vitest 701 passed）。
