# Hotspot 安全人员 AI 工作台 PRD（单一权威版本）

> **日期**: 2026-09-14  
> **状态**: 既有产品方向保留；2026-09-14 二次复审已更正事实基线，新用户定位与分期调整仍待逐轮澄清  
> **真相源**: 当前工作树代码 + 可追溯验证记录；过程文档须核对日期和后续修复，不能直接作为当前运行事实  
> **取代**: `docs/v0.8.5/V0.8.5_PLAN.md`（路由/接口事实已更新，旧文档标注 superseded）、`docs/v1.0/V1.0.0_CLOSEOUT_PLAN.md`、`docs/WORKBENCH_FOCUS_PRD_v1.0.md`、`docs/DESIGN_P10_EXECUTOR_2026-09-13.md`、`docs/DESIGN_CODEGARDEN_PRACTICE_2026-09-13.md`、`docs/DISCUSSION_MITRE_KNOWLEDGE_2026-09-13.md`、`docs/FIRST_PRINCIPLES_ANALYSIS_2026-09-11.md`

---

## 阅读前提：2026-09-14 二次复审

本轮对应 DEV-0221 / CHECK-0003。完整证据、三维审查、体验诊断和待裁决建议见 [对齐审计报告 §13](audit/PRD_ALIGNMENT_AUDIT_2026-09-14.md#13-二次复审安全人员工作成果与当前代码对齐)。

- 已核对当前工作树（基于 `7c6b3d23a6bd563267059207f727be8d671e38a6`，包含本轮开始前已有修改）；后端定向测试 51 项、前端定向测试 76 项通过。没有进行生产数据库盘点、真实模型调用、浏览器验收或全量测试。
- 下文数据库行数、备份日期和全量测试数字是初稿的历史记录，**本轮未复证，不能当作当前生产事实或验收凭据**。尤其不能由 Run 表零行推断没有执行代码，由缺省路径不存在推断生产库丢失。
- 已纠正：采集任务“未注册”、SK-01“无首页/API”、Case“只读”、WARM/COLD“仍用 copy2 备份”、前端“仍用裸 fetch”、复用“未计真实采用”等过期结论。
- 实质缺口仍包括：v1 Action 的真实执行消费、四菜单内完整事项队列可达性、非 CVE 场景输入、摘要降级可见性、知识适用条件与真实成果验收。文档更正不代表这些代码问题已修复。
- 本文仍是唯一产品入口。详细设计中的已批准选择继续保留，但其技术可行性和验收冲突须显式记录；本轮建议不自动成为新裁决。

## 阅读前提：2026-11-17 前端重构 V1 立项

owner 2026-11-17 裁决启动前端全量重构（全量重写 / 桌面端口径 / 允许完全重新设计视觉）。**实施契约** = [`FRONTEND_REWRITE_V1_PLAN.md`](FRONTEND_REWRITE_V1_PLAN.md)（分层规范、视觉语言、八件原子、B0–B6 分批与退出条件、首屏 20% 与覆盖率基线的度量算法、回滚纪律）。

- 本文的产品能力、路由语义与验收条件**不因重构而改变**；重构只改变实现与呈现。冲突时本文 > `v0.8.5/V0.8.5_PLAN.md` > 重构契约。
- 强制纪律：绞杀者模式（新旧并存、逐域切换），任一 commit 点必须可构建、可部署、可回滚；壳数量恒为 1（原地替换 `SentinelShell`，禁止新建并行壳或一级入口）。
- 视觉条款：重构契约 §3 取代 `design/UI_UX_CONTRACT.md` 的视觉 token 与组件密度条款。
- 每批交付须同步 `docs/CHANGELOG.md` 与 `DEV_LOG.md`；首屏性能与覆盖率基线实测存档于 `docs/audit/`，实现侧不得自评 PASS。

## 阅读前提：2026-11-19 四域整体删除裁决

owner 2026-11-19 裁决：**工坊 CodeGarden / 技能库 skills / 密钥 secrets / 同步 sync 四个域整体删除**（真·全删，含前端页面与路由、后端接口与 service、feature gate、数据库表、技能域内部运行时）。

- **范围**: 前端四域页面/组件/路由 + 后端 router/service/repo + `backend/services/skill_registry|skill_runner|skill_eval|skill_builder|trigger_gate|playbook_engine` + `agent_loop|agent_memory|worker_coordinator|legacy_hold_service` 内部运行时 + 调度 job（worker pump / legacy hold reap）全部移除。
- **密钥**: `llm_secrets` vault 退役，ai_hub 密钥解析改 **env-only**（env 主名 > 别名 > 无；fail-soft 不抛）。告警通道 SMTP 凭据同步改 env-only。
- **数据**: 新增销毁型迁移 `backend/repository/migrations/137_drop_four_domains.sql`（历史 SQL 文件不删，遵循 append-only）；DROP 覆盖工坊 9 表 / 技能库 4 表 / 密钥 3 表 / 同步 3 表 + 内部运行时孤儿 8 表。
- **执行链**: 工作区根由 `codegarden/` 改为 **`workspace/`**（enforcer / agent_bridge / 演练脚本 / .gitignore 同步）。
- **壳不变**: SentinelShell 四菜单（`/` `/knowledge` `/action` `/settings`）仍是唯一壳；v1 九领域对象与三类 receipt 只以嵌入区块进入。〔**2026-12-01 R4 已反转为 NAV3**：壳仍唯一，菜单收口为 `/` 资讯 → `/work` 工作台 → `/settings` 设置，本条历史叙述保留；见本文 §v0.8.11 状态「NAV3 三菜单」行与 `docs/v0.8.11/V0.8.11_PLAN.md` §0 R4〕
- **文档效力**: 本文以下章节中凡出现 CodeGarden / 技能库 / 密钥库 / 跨端同步的能力、分期、路由与验收描述，**一律视为已废止**；架构数字以 §6 更新值为准。审计留痕见 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-19.md`。

## 阅读前提：2026-11-21 v0.8.10 立项（AI Native × Pi 二次开发）

owner 2026-11-21 裁决：v0.8.10 在现有基础上重新设计——**单人安全从业者助手**：从四类资讯（合规监管 / 安全技术 / 安全漏洞 / 威胁情报）中提取情报并执行；从资讯中提取知识；通过知识针对特定场景的企业提供防护 / 检测 / 应急建议；hotspot 理解并跟踪整个安全工作流；AI native 基于 Pi（earendil-works/pi）二次开发实现。

- **版本族设计**: [`docs/v0.8.10/V0.8.10_PRD.md`](v0.8.10/V0.8.10_PRD.md)（R-1 Pi 引擎嵌入 / R-2 四域定标 / R-3 情报链 / R-4 知识链 / R-5 画像与三类建议 / R-6 工作流理解与跟踪 / R-7 出站网关；P0~P6；实现级裁决点 D1~D5 待 owner）。
- **四路线材料退场**: 2026-11-21 清理（commit `61d9a8a`；S/P/Q/L 四路线与对比分析不再有效），概念资产吸收清单见 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-21.md`。
- **既有约束不变**: 四菜单壳纪律（新能力仅以区块进入，每菜单 ≤2 区块）/ ai_hub 红线不动 / 八条底线与四层防线全继承 / 新 feature gate `agent_engine` 默认关。
  - **v0.8.11 R1 覆盖（2026-11-30 owner 批准，DEV-0444 落地）**: 上述 gate 默认关（D5=a）**改为默认开** — 一键回关即回 v0.8.10 行为；其余约束（含 `AGENT_ENGINE_TOKEN` 缺失 fail-closed 拒 spawn、`AGENT_ENGINE_TOOLS` 默认 `"none"` 零工具暴露）不变。权威口径 = `docs/v0.8.11/V0.8.11_PLAN.md` §0 R1 + §10；B1 活化（session 持久化 / skill 注入 / builtin_fetch 受控只读取数 / T3 重演练 6/6 PASS）证据 = `docs/audit/V0811_T3_REDRILL_2026-12-01.md`。
- **二轮裁决（同日）**: **dsh 整体退役**（落 P0-a；依据 = 真实 vendor 从未可运行 + 生成主路径已在 ai_hub，范围 = [`docs/v0.8.10/V0.8.10_DECISION_BRIEF.md`](v0.8.10/V0.8.10_DECISION_BRIEF.md) §2）+ **pi 作为核心 AI 能力**（token 层 ai_hub pi 主力 + 会话层 pi-agent-core 双层收敛）；D1/D2/D4/D5/B2.1 决策材料见同简报 §4~§7。
- **三轮裁决（同日, P0 首项复核后按推荐项定稿）**: D1=a 引擎→hotspot 出站网关 / D2=a intel_domain 正交新轴 / D4=a 仓库顶层 monorepo / D5=a gate 默认关+试点清单 / B2.1=收拢 pi（执行门 = P0 管线冒烟）；锁版本登记 + 实测证据 = [`docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`](v0.8.10/P0_PI_VERIFICATION_2026-11-21.md)（pi CLI 1.5.2 实测可用 / SDK @earendil-works/* 1.6.0 锁定，B3 经 DEV-0423 升 1.7.0）。
- **实施状态（2026-11-30）**: **P0-a dsh 退役已交付**（DEV-0421，2026-11-24；dsh 运行时/控制面/gate/MCP 工具/前端卡全删，生成路径收敛 ai_hub 直调，argv 守卫迁至 `backend/services/command_guard.py`，migration 138 删 `settings` 表 `dsh.*`；架构数字 routers 88→85 / MCP 23→21 / gates 10→9）；**P0-b B2 引擎基座已交付**（DEV-0422，2026-11-28；`backend/agent_engine/` 受管子进程控制面 + 出站网关 + OpenAI 兼容 `/api/agent-engine/v1/chat/completions` 包装 ai_hub；新 gate `agent_engine` 默认关，routers 85→87 / gates 9→10）；**P0-b B3 引擎基座收口已交付**（DEV-0423，2026-11-28；sessionsDir 重定向「未生效」翻案关闭 = SDK 缓冲语义；pi SDK 1.6.0→1.7.0 + `sessionFile` 透传；架构数字不变）；**P0-b B4 GW-1 引擎接网关已交付**（DEV-0425，2026-11-28；D1=a 落地：`backend/agent_engine/agentdir.py` 物料化 `models.json`（provider `hotspot` → 本机网关，`api=openai-completions`）+ `settings.json`（锁默认模型），supervisor 启动前物化并经 `AGENT_ENGINE_AGENT_DIR` 注入，引擎 `config.ts/runtime.ts/main.ts` 三处接线 `agentDir`；网关补 SSE（pi-ai 强制 `stream:true` + `include_usage`），帧序 role→content→finish→`[DONE]`，失败仍开流前 fail-closed；`data/agent-engine/` 不入库；架构数字不变）；**P0-b B5 出站边界 GW-2/3/4 + B2.1 收拢 pi 已交付**（DEV-0426，2026-11-28；GW-2 脱敏令牌化 = 邮箱/私网 IP/内部域名/Bearer 令牌替换为 `__PII_<name>_<n>__`，回显按类还原、凭据类永不还原，规则在 `backend/config/redaction_rules.toml`（env `AGENT_ENGINE_REDACTION_RULES` 可覆盖），规则/正则损坏 fail-closed → 422；GW-3 TLP 硬路由 = 请求体 `tlp` 五档（RED/AMBER/GREEN/CLEAR/WHITE），`RED` → 403 且不调 ai_hub，未标注按 AMBER，未知标签 422；GW-4 审计脱敏 = `data/agent-engine/gateway-audit.jsonl`（env `AGENT_ENGINE_AUDIT_LOG`，文件 0600）仅落 prompt_sha256 / redaction_kinds / redactions / tlp / route / 用量占位 / 耗时 / ok / error，不落原文，写失败 warning 不阻断；B2.1 = `llm.yaml task_overrides.t1_score` → `provider: pi` 且 model 留空，P0 管线冒烟四任务 PASS（score / NER / semantic_filter（§7 口径的 verdict 位，代码任务名 `semantic_filter`）实测 `llm_usage_log` provider=pi ok=1；summary 仍走 t3 override —— 首轮 sensenova ok=1，复跑命中上游 429 后由 pi fallback 兜底 ok=1，未触发「回退 sensenova」条件）；架构数字不变，routers 87 / gates 10 / services 138）；实施计划 = `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md`；**P1 四域定标已交付**（DEV-0427，2026-11-28；migration 139 `hotspots.intel_domain` + `intel_domain_service` 三级归域（源属性 / 标题词表 / ai_hub LLM fail-open）+ `/api/hotspots?intel_domain` 与 `intel_domain_counts` + 首页 `FeedDomainBar` 四域条 + 6h 回填 job（jobs 48→49）+ 盘点表 `docs/v0.8.10/P1_INTEL_DOMAIN_INVENTORY.md`；域轴与 category 正交 D2=a；独立复核 `reviews/B-P1.md` 第二轮 6/6 成立 · 可收口）；**P2 情报链代码与门禁已交付**（DEV-0428，2026-11-29；migration 140 `intel_items` + `intel_service`（分域技能模板 / JSON 契约 / 实体校验剔除非法 CVE·TTP·IOC / 锚点幂等 / confirm-reject 二次 409 / 驳回联动 dislike 容错）+ `/api/intel` 5 端点 + `intel_extraction` 1h job（agent_engine gate 控，≤10 条/批）+ 资讯右栏折叠确认卡（无新一级入口）；routers 87→88 / services 139→140 / jobs 49→50 / 迁移 136→137；全量 pytest 4779 passed / 5 skipped + 前端 685 passed；**G1 成立**（2026-11-29 第二轮：sensenova 上游 429 后改用 `agnes` 通道 `apihub.agnes-ai.com`（2026-11-29 转常驻 provider，`egress.py` 登记主机、无需 env 放行），四域各 1 条 draft 经 owner 人工确认，`intel_items` confirmed 四域各 1 / rejected 四域各 1（首轮误标 4 条已驳回）；暴露独立缺陷 `intel_domain` 分类器误标率高，未修、不属 P2 范围）；独立复核见 `reviews/B-P2.md`）；**P3 知识沉淀链代码与门禁已交付**（DEV-0432，2026-11-29；kind +3（intel_brief / detection_pattern / compliance_obligation，四域映射 vulnerability→detection_pattern / threat_intel→intel_brief / compliance_regulatory→compliance_obligation / security_tech→playbook）；迁移 141 `v1_knowledge.source_intel_id` + 部分唯一索引作幂等锚点；confirmed 情报经 `ensure_intel_material` 登记 `v1_materials(source_kind='intel_item')` 强制溯源（evidence_refs 系统写入、不采信模型）；`knowledge_intake_service`（ai_hub 同步直调 + `knowledge-editor` 模板 / JSON 解析 / 复用 create 校验 / 任一失败 fail-open 不落半截）；`/api/v1/knowledge/intake` 候选·生成·队列三端点（无条件 core 注册；routers 88→89 / services 140→141 / core_routers 67→68 / 迁移 140→141）；`/knowledge` 顶部 `KnowledgeIntakeBlock` 区块（不新增一级入口）；8 例 service 测试 + 组件测试；**G2 已实测达成**（2026-11-29，真实库 `backend/hotspot.db`：intake 知识 5 条、四域各 ≥1、published=2、每条 evidence_refs_json 指向源情报 material、幂等复跑同情报 `idempotent=True` 总数不变；详见实施计划「G2 实测结果」），独立复核 `reviews/B-P3.md`）；**P4 画像与建议代码与门禁已交付**（DEV-0434，2026-11-29；迁移 142 `org_profiles` + `advice_drafts`（部分唯一索引 `(intel_ref,profile_ref,advice_type) WHERE status!='dismissed'` 幂等锚）；`org_profile_service`（Q2=A 仅人工 CRUD）+ `advice_service`（Q1=A ai_hub 同步直调 `backend/config/advice_skills/advisor.md` / Q4=A 确定性 `match_score` 阈值 0.5 / 三类强制标注「AI 草稿需验证」「仅限授权环境」/ AI 或 JSON 失败 fail-open / Q3=A 升格复用 `case_service.create_case` 仅回填 `case_id` 维持 confirmed）；`/api/org-profiles` CRUD + `/api/v1/advice` 列表·生成·确认·忽略·升格；`/settings` 通用区 `OrgProfileCard` + `/action` `AdviceQueuePanel` 两区块（不新增一级入口）；routers 89→91 / services 141→143 / core_routers 68→70 / 迁移 141→142；**G3 已实测达成**（2026-11-29 真实库 `backend/hotspot.db`：画像 1 条真实维护 + 对 confirmed 情报 `b8561c2f` 生成 protection/detection/emergency 三类各 1 条并确认 + protection 升格 Case `DG2U5ZY42PQNAD7BJFWWWIOM5R`（tags=[protection,intel_ref]、scope=profile:{id}）回填 `case_id` + 复跑生成幂等 0 新增；详见实施计划 P4 段），独立复核见 `reviews/B-P4.md`）；**P5 跟踪与理解代码与门禁已交付**（DEV-0435，2026-11-29；owner 裁决 Q1=A ai_hub 直调（`task="workflow_watchdog"` + `reporter.md`，不依赖 agent_engine gate）/ Q2=A 新建 `workflow_briefs` 表 / Q3=B 三类 SLA 全做 / Q4=A 回填 5 期 + 定时持续（`source=backfill` 可区分）/ Q5=A 挂 `/action` 可折叠）；迁移 143 `workflow_slas`（唯一锚 `(tracked_ref,sla_type)`）+ `workflow_briefs`（`brief_date`/`period_no` 双唯一）；`workflow_service`（8 段投影 `hotspot→intel→knowledge→advice→case→run→artifact→回流知识` + 三段漏斗 + 四组积压）+ `sla_tracker_service`（vuln_fix / obligation_deadline / advice_due 三类；逾期落 `observability_alerts`（level=warn、按 ref+日去重）+ 临期 SSE `workflow.sla_reminder` 仅一次）+ `workflow_brief_service`（AI 失败降级确定性统计并首行标注）；`/api/v1/workflow/*` 10 端点（core 注册）+ `workflow_sla_tick`（core 每小时；2026-11-30 DEV-0439 移出 agent_engine gate——sync+evaluate 为确定性 DB 计算无引擎依赖）/`workflow_watchdog`（core 每日 08:00）job + `/action` `WorkflowOverviewPanel`（默认折叠懒加载，无新一级入口）；routers 91→92 / services 143→146 / core_routers 70→71 / jobs 50→52 / 迁移 142→143；**G4 已实测达成**（2026-11-29 真实库副本 `/tmp/p5_g4`，生产库零写入：投影 8 段链 / 漏斗 资讯→情报 12/611=1.96% · 情报→知识或建议 0/12 · 建议→Case 0/0=null / 积压 total=21 / `sync` 首跑 created=3 复跑全 0 / 三类 SLA 分布 advice_due 1·obligation_deadline 2·vuln_fix 3 / 强制逾期 → evaluate overdue=1 alerts=1 sse=1、再跑 overdue=0 alerts=0（去重生效）/ `backfill(5)` period 1..5 `source=backfill` 且复跑 `created=False`；详见实施计划 P5 段「G4 演练证据」），独立复核见 `reviews/B-P5.md`（0 阻断 · 9 建议 · 可收口）；**P6 收口已交付**（2026-11-30；**T3 红线演练四项全 PASS**（① 越界工具 deny-all fail-closed：负向 marker 不存在 + 正向对照 marker 存在，② TLP:RED 出站拒 403 且零上游调用，③ 脱敏代号化→云端→回水合往返一致，④ 引擎 kill 后降级与恢复 pid 78814→78819 · health true→false→true · restarts=1），逐项证据留档 `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（含首轮 ④ 未过如实披露 + 三条已知限制）；**引擎工具默认 fail-closed 收缩**（owner 裁决：核实 pi SDK `initialActiveToolNames` 默认 `[read,bash,edit,write]` 且无 `tool_call` handler 时 bash 自动执行 → T3 ① 原无防线，改为 `AGENT_ENGINE_TOOLS` unset/"none"/全空白 → `tools: []` 零工具暴露，仅显式配置放开；改动 5 文件 + 两侧单测）；**版本 0.8.9→0.8.10 置位**（`backend/version.py::APP_VERSION`（SSOT）+ `frontend/package.json` + 根 `AGENTS.md` 头部 + `PROJECT.md` + `CHANGELOG`；`generate_meta.py --check` 版本一致性通过 7/7）；**发布门预审留档** `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`（G1~G5 分档 + 发布门清单 + owner 授权清单）；owner 明示授权后 `git tag v0.8.10` 已打（2026-11-30；F5 复核 `reviews/B-P6.md` 可收口、全量 pytest 4827 passed / 5 skipped / 0 failed；远端推送未授权））；v0.8.9 观测窗（2026-12-14 满窗）流程不受影响。

## 第 1 章 · 产品概述与核心飞轮

### 1.0 v0.8.6 产品裁决增量

- 四类安全工作共用“资讯 → 知识 → 行动 → 结果验证 → 经验沉淀 → 复用”路径。
- 事项按资讯和工作类型生成标准模板；用户可以创建自定义事项类型。
- 自定义类型可由用户完整配置业务流程和规则，AI 提供结构、字段、步骤、门禁、审批和输出模板建议。
- **不可关闭的系统安全底线**：外部执行授权、执行范围限制、凭据保护、资料出站控制、审计留痕、失败/取消真实性、资源与时间上限、审批时规则快照和版本追溯。自定义业务规则不得绕过这些底线。
- 该底线是平台约束，不代表本轮已经完成全部执行器和出站控制实现；实现与验证仍须按审计记录分开验收。

### 1.1 一句话定位

**面向安全从业者的单人本地 AI 工作台**：SecNews 资讯聚合 + 知识复利 + 安全实践域执行，运行在用户自有机器上。**本地运行不等于数据不出域**：配置外部模型时相关内容可离开本机；离线模式、资料分级与外部推理限制不能视为已实现承诺。（跨端同步域已于 2026-11-19 整体退役。）

### 1.2 核心目标

| # | 目标 | 可量化指标 |
|---|---|---|
| **G1** | **感知效率** | 每日端到端：一个真实源从抓取到可被 Case 立项，失败/陈旧/部分成功可辨别 |
| **G2** | **研判可辩护性** | 每条 Judgment 带证据引用；同 case 同一 claim_type 同时只 1 个 published |
| **G3** | **行动可执行性** | 每条 Action 经审批可执行；产出 Artifact 可验证；Case 可关闭 |
| **G4** | **知识复利** | 第二个同类 Case 自动浮现知识 + 1 条真实采用回执 |
| **G5** | **系统可信度** | 零静默失败；AI 降级诚实声明；备份可恢复 |

### 1.3 飞轮模型

```
感知（资料）→ 研判（判断）→ 行动（执行）→ 沉淀（知识）→ 复利（复用）→ 更快/更准的感知
     ↓              ↓             ↓             ↓             ↓
  真实源信号     证据 Judgment   审批 Run      条件化 Knowledge  自动召回 SK-05
  v1_signals    引用/反证/未知   Artifact      review_at 复查   adoption 回执
```

**飞轮不转的三种死法**：
1. 感知无有效供给（采集任务虽已注册，实际源可用性、准入结果与新鲜度仍须运行证据）
2. 研判无产物（AI 降级为 mock、Judgment 不引用证据）
3. 行动无闭环（v1_runs 永远 queued、Artifact 造不出、Case 无法关闭）

---

## 第 2 章 · 当前状态诚实报告

> **口径**: 实现状态按二次复审核对；数据库行数等数字保留初稿记录，未经本轮复证。代码存在、隔离测试通过、真实工作验收是三个不同等级。

### 2.1 壳层与导航

| 能力 | 状态 | 说明 |
|---|---|---|
| **NAV3 三菜单** | ✅ 已落地 (B4, 2026-12-01) | 资讯 `/` / 工作台 `/work` / 设置 `/settings`；`SentinelShell` 唯一壳。owner 裁决 R4（2026-12-01）：NAV4 四菜单（2026-09-13）收口为三菜单，**只并导航层不动路由树**——`/knowledge` `/action` 保留直达，`knowledge`/`action` 成为 `work` 兼容别名（`normalizeLayer()`）；`/action` 拆 `index`(行动队列)/`overview`(执行总览)/`console`(指挥台) 三子路由；bandnav 16→10 chip；Logo 首页指 `/work`（R12） |
| **SentinelLayout 三层路由** | ⚠️ 部分退役 | `/` 资料层、`/action` 行动层、`/cases/:id` 深链 存活；`/judge` 和 `/judge/graph` 已重定向，`SentinelJudgePage` 组件存在但不可达 |
| **PageLayout 工具页** | ✅ 53 路由 | 全部 lazy 加载，通过 `menuOf()` 自动归属三菜单 |
| **SecNewsShell** | 已拆挂且工作树已删除旧文件 | 6 视图直挂 PageLayout；该删除在本轮开始前已存在 |
| **UTILITY_GROUPS** | ✅ 已删除 | 17 项更多菜单已物理删除 |
| **主题模式** | ✅ 3 态 | light / dark / paper（暖米黄纸底 + 衬线字体） |

**当前关键不一致**：旧 spec 的 `layer=action`、`/cases→/action` 已在本轮开始前回写，勿重复列为待修。真正的动线缺口是 `CaseQueuePanel` 只在已被 `/judge→/` 重定向遮蔽的旧页面挂载；行动页总览仅取前 8 个 open/in_progress 事项，不包含 blocked，不能替代完整事项队列。

### 2.2 v1.0 域对象（9 对象 + 3 receipt）

| 对象 | 迁移 | Service | API | 数据 | 状态 |
|---|---|---|---|---|---|
| Subject | ✅ 096 | ✅ | — | 1 行 | 基础就绪 |
| Material | ✅ 096 | ✅ | — | 6 行 | 基础就绪 |
| Signal | ✅ 096 | ✅ | GET | 5 行 | **只读，无写端点** |
| Case | ✅ 098 | ✅ | 查询/写入/关联/聚合 | 5 行（历史） | 已有立项/关闭；研究型可无 Action 关闭，执行型受产物等守卫约束 |
| Judgment | ✅ 100 | ✅ | 4 端点 | 1 行 | 可生成/发布 |
| Action | ✅ 101 | ✅ | 6 端点 | 1 行 | 可生成/审批/启动/取消 |
| Run | ✅ 101 | ✅ | 2 端点 | **0 行** | **永远 queued，无执行体** |
| Artifact | ✅ 101 | ✅ | 6 端点 | **0 行** | 可 verify/accept/reject，但无产物可登记 |
| Knowledge | ✅ 102 | ✅ | 7 端点 | 1 行 | 可发布/复查/采用 |
| evidence_receipts | ✅ 096 | ✅ | — | 20 行 | 幂等提交正常 |
| v1_knowledge_revisions | ✅ 102 | ✅ | — | 2 行 | append-only 正常 |
| v1_knowledge_adoptions | ✅ 102 | ✅ | — | 1 行 | 真实采用回执 |

**关联表说明**：初稿记载 `v1_case_judgments` (0)、`v1_case_actions` (0)，本轮未重新查询；两个 repo 均有 `link_to_case` 写路径。需核对具体数据来源与调用，不能以历史空表作为“无关联能力”的证据。

### 2.3 数据层

| 组件 | 状态 | 说明 |
|---|---|---|
| **HOT 库** (`hotspot.db`) | ✅ 14,503 hotspots + v1 对象 + wiki FTS | schema_version=126，正常 |
| **WARM 库** (`hotspot-warm.db`) | 生效路径待运行核验 | 缺省路径与运行时环境可不同；FTS 是检索索引，不等于业务知识表，不证明 WARM 完整或丢失 |
| **COLD 库** (`hotspot-cold.db`) | ✅ 存在 | audit_log 等归档 |
| **Backup** | 代码已有修复；本轮定向测试通过 | `_snapshot_db` 使用 SQLite backup API，侧库有 manifest + sha256；当前生产覆盖、新鲜度和恢复能力需独立演练 |
| **Wiki-first** | ✅ 7,734 FTS 条目 | `wiki_items_fts` 在 HOT 库中；`llm-wiki-2.0/` md 真源 |
| **Schema 真相源** | ⚠️ 隐式 | 启动期逐条跑 119 个 migration SQL；无独立 schema 版本快照 |
| **跨库事务** | ⚠️ 不原子 | WAL 模式下跨 ATTACH 事务不原子（已知限制） |

### 2.4 AI 能力

| 能力 | 状态 | 说明 |
|---|---|---|
| **ai_hub** | ✅ 四级链 | env → settings.kv → router → yaml；5 providers；断路器 + provider health |
| ~~dsh~~ | 已退役 | v0.8.10 P0-a (2026-11-21 A5 裁决): 运行时/控制面/gate 全删, 生成路径收敛 ai_hub (pi 主力) |
| **pi** | ⚠️ agent_bridge | stdio JSON-RPC 协议已实测对齐 0.84.4；流式 UI 未接 |
| **SK-01** daily-priority-intel | 后端/API/首页已接线 | `/api/digests/priority` + `PriorityDigestCard` 已渲染兴趣分区；摘要缺少原文/事项动作且未展示响应 mode |
| **SK-02** cve-impact-brief | 生成/发布代码路径存在 | generate → draft → publish；真实模型与来源支撑质量未由本轮验收 |
| **SK-03** inspection-materials | ✅ 生成 | 生成/审批/执行；**执行体 P1-0 待落地** |
| **SK-04** action-retrospective | 后端生成 API 存在；事项前端未接线 | `generateKnowledge` 客户端存在但无组件调用；CaseDetail 只有经验展示/采用，不能声称浏览器内复盘闭环 |
| **SK-05** reuse-experience | ✅ 自动召回 | `auto_recall_for_case`；已产生 adoption 回执 |
| **SK-06** knowledge-review-due | ✅ job | Daily 04:00 Shanghai；case blocker 机制 |

> **2026-09-18 管线 LLM 能力补齐（方案 B，三 gate 默认关）**：pi 成为 ai_hub 第 5 种 provider type（`pi -p --mode json` 子进程，prompt 走 stdin，NDJSON 解析与 agent_bridge 共享 `ai_hub/pi_transport.py`，认证由 pi 自管）；新增三项采集管线能力 — 语义门禁（`info_filter_gate` 规则 neutral 时 LLM verdict-only 判别，gate `semantic_filter`，失败 fail-open 保留）、智能分类增援（`auto_classifier` 纯规则 miss 时 LLM 补 domain，gate `ai_classify`，domain 词表严格校验）、NER 实体抽取（t1 打分成功后实体落 `knowledge_items.entities`，gate `pipeline_ner`，迁移 119）。gate 关闭时行为与现状一致；ai_hub 红线不破（管线 LLM 单出口走 gateway）。Spec: `docs/superpowers/specs/2026-09-18-pipeline-llm-pi-provider-design.md`。
>
> **2026-09-27 pi 升主力引擎（owner 裁决"pi 取代原来的 aihub"）**：`llm.yaml` `default_provider: pi` + `fallback_order` pi 带头（ollama/sensenova/qwen/openai 降兜底不删除，pi 失效时无害兜底）；`_call_provider_chat` 补 pi additive 分支（messages 经 `serialize_messages_to_prompt` 序列化单轮 prompt，max_tokens/temperature 为 http 语义不下传）。既有 `_try_order`/`_resolve_provider`/场景重排零触碰（红线纪律同方案 B）；router tier 对 light 任务（如 summary）仍按既有策略分流，不因主力化改变。实弹修正：pi models 留空 = 不下传 `--model` 用 pi 默认上游（裸名 `claude-sonnet-4-5` 在 pi 0.87.1 跨 provider 歧义且无已认证项 → rc=1）。实弹验收：score 首链 `provider=pi ok=1`（14.1s）+ chat 分支 15.5s 真回复 + pi 瞬时失败由 fallback 兜住（usage log 如实记录）。Spec: `docs/superpowers/specs/2026-09-27-pi-primary-engine-design.md`。
>
> **2026-09-27 首页四阅读模式重定义（owner 裁决，DEV-0236 P1 + DEV-0237 P2）**：四按钮语义从纯前端渲染切换升级为各自后端语义 — **全量**（原简报：当轮收录全部资讯）/ **精选**（新功能：`pick_service` 多信号合成 pick_score = quality_score + 关注域 boost ×25 + 收藏源 +10 + 时效衰减，每轮采集后 Top-30 落 `hotspots.pick_score` 列（迁移 129），视图 `GET /api/hotspots/picked` 按 pick_score DESC）/ **深度**（精读：summary≥200 字或标题命中分析类词表的候选 + 用户收藏自选）/ **告警**（收窄为"需用户执行动作"的落地资讯：4 规则词表筛 → pi 复核「是否需读者执行动作」(action_hint: patch/investigate/monitor/respond) → `alert_events` 落库 → 首页真告警列表 4 分类 tab + 未读徽标 + 已读/解决；fail-open: LLM 失败时 ≥2 强信号候选放行）。假告警（前端取最高分单条）撤除；`/api/alerts/v2` 加 rule_type/scope 过滤零新增端点。实弹：pi 复核正确拒绝 4 条评论类误中候选 + 确认真告警并输出高质量理由；pick 评分 7d 回看 evaluated=1000/picked=30。Spec: `docs/superpowers/specs/2026-09-27-four-modes-redefine-design.md`。
>
> **2026-10-01 拒收日志人话化 + 迁设置运维区（DEV-0238）**：`quality_rejection_log.reason` 的机器 flag（如 `content_hash_duplicate`）对用户不可读 — 落地为**双层解释**：前端词典兜底（`rejectionReasons.ts` 10 flag 全映射中文短语，零 LLM 恒可用）+ 后端 LLM 批量人话（`rejection_explain_service` 单次 `generate(task="rejection_explain")` 回填 `explain` 列（迁移 130），IS NULL 幂等、失败保持 NULL 下轮重试、每轮 LIMIT 200，采集尾部第 3 个异常隔离 tick 挂点）。拒收日志页从 `/quality` 校对室收缩迁出，以 `RejectionLogCard` 落位 `/settings?cat=ops` 运维区第 4 卡（explain 优先显示 + 词典 flag 恒显）；`/quality/rejection` 重定向兼容。Spec: `docs/superpowers/specs/2026-10-01-rejection-explain-design.md`。

### 2.5 MITRE ATT&CK 标签体系

| 期 | 内容 | 状态 |
|---|---|---|
| **MP-1** 图谱点火 | attack_techniques (244 条) + attack_cwe_map (714 条) + security_edges (17,616 条) | ✅ 已落地 |
| **MP-2** 事件类型 | 11 类词表 + 5 表迁移 + 4 service + 6 API + 25 语料 | ✅ 基础设施已落地；**候选池待 owner 人审** |
| **MP-3** L1 漏洞绑 CVE | CVE→technique 标注 + NVD 接入 | ❌ 未启动 |
| **MP-4** L3 响应 + 双向关联 | `knowledge_technique_ref` 表 + `attack_label_service.get_knowledge_for_techniques()` | ⚠️ Stub（返回空列表）；表未建 |

### 2.6 已批准设计待落地清单

| 设计 | 批准日期 | 实施状态 |
|---|---|---|
| **P1-0 执行器** | 2026-09-13 | v1 Run 创建桥已存在，真实消费/终态执行未落；迁移无 `plan_json`/`boundary_hash`/`executor` 列 |
| **CodeGarden 安全实践域** | 2026-09-13 | ⚠️ 部分：practice_domain 分类已落；`cg_projects.practice_domain` 列 + S1 开源信号提取未落地 |
| **MITRE MP-3 L1 漏洞** | 2026-09-13 | ❌ 未启动 |
| **MITRE MP-4 L3 响应** | 2026-09-13 | ⚠️ Stub |
| **Workbench Focus** | 2026-09-12 | 优先摘要前端分区、兴趣引擎和域词表已落；工作流与效果验收仍须补齐 |

### 2.7 B0-B7 业务闭环整改进度

| 整改进度 | 状态 | 说明 |
|---|---|---|
| **R01** 证据持久化 | ✅ 已修 | `_insert_subject/material/signal` 真实 INSERT |
| **R02** 生产调度器接线 | 代码已接线 | `v1_signal_intake_tick` 已注册并调用桥；本轮桥测试通过，持续真实供给未验收 |
| **R03** 失败后游标推进 | ✅ 已修 | `items_committed > 0` 才 advance |
| **R04** Worker 真实 dispatch | ✅ 已修 | `_c07_r04_skill_dispatcher` 传入 |
| **R05** Mock 协议移除 | ✅ 已修 | `_VALID_RUN_PROTOCOLS` 不含 mock |
| **R06** Live trace 仍用 mock | 历史结论待复核 | 本轮未运行真实 vendor trace，不据旧记录直接认定当前实现或效果 |
| **R07** Async 边界 | ✅ 已修 | `asyncio.run` 包裹 |
| **R08** Artifact 正文持久化 | ✅ 已修 | 文件存在性 + hash 校验 |
| **R09** Artifact CAS | ✅ 已修 | revision + old_status 原子比较 |
| **R10** Wiki 路径一致性 | ⚠️ 部分 | 证据服务改善；WikiFs 未复核 |
| **R11** 旧数据迁移 | ✅ 已修 | stable mapping + ULID |
| **R12** WARM/COLD 备份 | 代码已修 | `backup_side_dbs` 调 SQLite backup API；不能将恢复阶段的 copy2 误认作在线备份 |
| **R13** 前端双问号 URL | 本轮定向测试通过 | URL builder 7 项通过；不等于所有页面已浏览器验收 |
| **R14** 工作台只读 | 旧结论已失效 | CaseDetail 已有审批/启动/取消/验证/验收/拒绝/关闭；完整队列和编辑/归档覆盖另审 |
| **R15** Skill 契约 | ⚠️ 部分 | dispatcher 已修；schema 问题未复核 |
| **R16** 复用计数诚实 | 已有 adoption 计数；本轮测试通过 | 真实采用与来源引用已分离；生产有效复用效果未验证 |
| **R17** Case 可关闭 | 已有分类守卫；本轮测试通过 | 研究型无需 Action；执行型需终态/无活跃 Run/产物/发布判断，不能简化为终态或产物 |
| **R18** SSE 可靠性 | 前端已接线；本轮定向测试通过 | 统一 realtime 注册与 Case 精准失效存在；生产断网恢复未验收 |
| **R19** 契约一致性 | ⚠️ 未复核 | |
| **R20** 发布台账 | ⚠️ 部分 | ruff/version 声称已修 |

---

## 第 3 章 · 核心飞轮诊断（第一性原理更新）

> **基线**: 2026-09-11 FIRST_PRINCIPLES_ANALYSIS 的三根根因；以下用 2026-09-14 代码事实更新诊断。

### 3.1 双本体论问题：是否已收敛？

**2026-09-11 诊断**：同一批资讯在库里同时存在三套身份（hotspots / wiki-first md + warm.knowledge_items / v1_materials），互不相认。

**2026-09-14 更新**：

| 身份 | 行数 | 状态 |
|---|---|---|
| `hotspots` | 14,503 | 仍是主要资讯源，但已标注 `bid` 类剔除 |
| `v1_materials` | 6 | 新证据身份，但数据量极少 |
| `v1_signals` | 5 | 受管信号流，已接通 SK-01 |
| `wiki_items_fts` | 7,734 | FTS 嵌入 HOT 库；知识复利的"已沉淀"侧 |

**结论**：三套身份**仍共存**，当前存在部分桥接：
- `v1_ingest_bridge.py` 编排 RSS → SourcePipeline → admission → v1_materials + v1_signals（D1 点火）
- `auto_recall_for_case` 读取 Case 标题/问题，匹配 `v1_knowledge` 中已发布正文；不直接搜索全部 wiki 或 hotspots。
- **当前缺口**：首页热点、受管信号、wiki 文档与 v1 经验之间的用户动线和 ID 关联没有全面贯通证明；采集注册不等于持续有效供给。

**诚实结论**：旧采集与 v1 intake 并存。后者已注册，不能再归因于“未接线”；也不能由少量跨 Case 复用测试推断全量历史知识已被召回。

### 3.2 能力方向问题：技能是分析还是自检？

**2026-09-11 诊断**：20 个内置 skill 中 14 个（70%）是系统自我体检。

**2026-09-14 更新**：

| 类别 | 数量 | 占比 | 内容 |
|---|---|---|---|
| operations | 8 | 40% | 信源巡检、top 事件、API 健康、迁移一致性、安全扫描、数据清理、备份校验、FTS 检查 |
| compliance | 6 | 30% | 合规检查、质量门禁 |
| analysis | 4 | 20% | 实际安全分析动作（CVE、事件分析等） |
| report | 2 | 10% | 报告生成 |

加上 6 个 v1 技能（SK-01~SK-06），总技能数 = 26。

**结论**：系统自我体检占比从 70% 降至 **54%（14/26）**，改善但仍是多数。v1.0 六项能力（SK-01~SK-06）的前端消费面**部分接通**：
- SK-02 (cve-impact-brief) / SK-03 (inspection-materials)：前端已接线 CaseDetail；SK-04 生成经验尚无组件调用，不能与前两者合并标为已接线。
- SK-05 (reuse-experience)：自动召回已落地，前端 CaseDetail 召回区块
- SK-06 (knowledge-review-due)：job 55 运行，case blocker 机制
- SK-01 (daily-priority-intel)：后端/API/首页分区已存在；需补原文、事项承接与降级状态展示。

**计数使用限制**：以上技能比例沿用初稿分类，未逐技能复核。“合规”不能直接等同于系统自检；判断产品聚焦程度应看岗位任务是否完成和维护负担，不能只凭 Skill 个数。

### 3.3 数据层可靠性：备份、Schema、跨库事务

**2026-09-11 诊断**：
1. 无 schema 真相源（启动期逐条跑 106 个 SQL）
2. 写路由隐式（显式 `warm.` 写入全仓 0 处）
3. WAL 模式下跨库事务不原子
4. `backend/backups/` 无全量快照，增量全 0 字节

**2026-09-14 更新**：

| 维度 | 2026-09-11 | 2026-09-14 | 改善？ |
|---|---|---|---|
| **备份** | 无全量快照，增量 0 字节 | 当前代码已有 SQLite backup + manifest + sha256，定向测试通过 | 实现已改；生产恢复须演练 |
| **Schema 真相源** | 启动期逐条跑 106 SQL | `knowledge_items_table()` 单一真相源（`db.py:124`）；migration 117 编号连续 | ⚠️ 改善但不完整 |
| **写路由** | 显式 `warm.` 写入全仓 0 处 | 已引入 `knowledge_items_table()` accessor；DEV-0210 记录裸读收敛 | 不能用字面 warm. 数量推断无路由 |
| **跨库事务** | WAL 跨 ATTACH 不原子 | 未变化（已知限制） | ⚠️ 已知风险 |
| **WARM 库文件** | 历史称存在 899MB | 当前生效路径及覆盖未独立核验 | 待验证，不判定恶化 |

**待验证事项**：运行进程的有效 HOT/WARM/COLD 路径、各库必备表、备份 manifest 覆盖及隔离恢复。`backup_side_dbs` 对不存在的侧库会跳过，需与“本部署应有哪些库”对账；FTS 条目不能替代业务库完整性证据。本轮未访问生产数据，也不建议按缺省路径自动重建数据库。

### 3.4 前端数据层与用户可见状态

**2026-09-11 诊断**：25 处 setInterval/15 文件，无 react-query/swr。

**2026-09-14 更新**：
- `setInterval`/`setTimeout` 调用：76 处（含测试 + Toast 等 UI 延迟）
- DEV-0199~0203 已收敛域客户端与请求工具，DEV-0211 已迁移 Sentinel 的 SSE 失效注册；当前核心链使用 `lib/api` / 域 API / `realtime.ts`。
- SSE 刷新自激循环已修（DEV-0167）
- **react-query/swr 仍未引入**

**结论**：未使用 react-query/swr 本身不是缺陷。应评估在途竞态、错误保留、缓存新鲜度和用户操作成本，再决定是否引库。首页摘要虽有 mode 字段，当前组件不显示降级原因，属于实际体验缺口。

### 3.5 代码质量

| 指标 | 2026-09-11 | 2026-09-14 | 改善？ |
|---|---|---|---|
| **pytest** | 3,740 | 历史 PROGRESS 为 4,598 passed / 9 skipped；本轮仅定向 51 passed | 不声称全量零 skip |
| **vitest** | 425 | 496 | ✅ |
| **tsc** | 0 | 0 | ✅ |
| **ruff** | 166 预存错 | 触碰文件 0 错 | ✅ |
| **except Exception** | 320 处 | 431 处宽泛 + 741 处具体 | ⚠️ 总量增加（新增代码） |
| **架构数字** | 85r/141s | **86r/145s** | ✅ 同步 |
| **Migrations** | ~107 | **117** | ✅ |
| **CI** | 历史未真跑 | 本轮未查询远端 CI | 当前状态未知 |

---

## 第 4 章 · 分期路线图（以飞轮为线索）

> **原则**：先闭环再加速；每个 F 期的退出条件是**真实数据**证明该环节可用。以下保留原分期框架并纠正已失效任务；F0 要求产物而完整执行器位于 F3 存在依赖歧义，建议分开研究闭环与执行闭环，见审计 §13.7。新排序待裁决，不直接作为已批准开发清单。

| 期 | 飞轮环节 | 内容 | 前置 | 退出条件 |
|---|---|---|---|---|
| **F0** | 全部 | B0-B7 业务闭环整改 + P1-0a 止血 | 无 | Case 可关闭 / Artifact 可产出 / Junction 表可填充 |
| **F1** | 感知 | 验证已注册 intake 的真实供给、新鲜度与事项承接 | F0 | 一个真实源端到端可追溯（采集→准入→v1_signal→Case） |
| **F2** | 研判 | D2 真实出稿（dsh/pi 出稿链路接通）+ Judgment 引用/反证完整 UI | F1 | 浏览器内完成 补证→判断→发布 |
| **F3** | 行动 | P1-0 执行器（边界协议→pi 执行→Artifact 自动登记）+ SK-03 完整接线 | F2 | 一条 Action 浏览器内走完审批→执行→产物 |
| **F4** | 沉淀 | SK-04 复盘 + Knowledge 发布/复查 + MP-2/3/4 标签体系 | F3 | 一个 Case 产出可复用知识 + 事件类型标签 |
| **F5** | 复利 | 已有召回/采用/摘要基础上的适用条件、结果与真实重复使用验证 | F4 | 第二个独立 Case 自动浮现适用知识 + adoption + 实际结果记录 |

### F0 详细任务（业务闭环整改）

| 任务 | 优先级 | 来源 | 说明 |
|---|---|---|---|
| F0-1 | P0 | R06 | 先复核 live trace 与实际 vendor 路径，再修确认的缺口；不得仅凭历史 mock 记录重建 SDK 集成 |
| F0-2 | P0 | R12 | 对已实现 SQLite backup 的覆盖、新鲜度与隔离恢复做验收，不重复开发 |
| F0-3 | P0 | R14 | 修复完整事项队列可达性，复核编辑/归档覆盖；关闭等 mutation 已存在 |
| F0-4 | P0 | P1-0a | v1_runs 加 `plan_json`/`boundary_hash`/`executor` 列；人工回执通道 |
| F0-5 | P1 | R02 | 验收已注册 SourcePipeline 的真实供给与错误状态呈现 |
| F0-6 | P1 | R17 | 复议执行器设计中“终态 run 或 accepted artifact”：会允许失败运行冒充完成；当前研究/执行型守卫须保留事实区分 |
| F0-7 | P1 | R16 | 在已有 adoption 计数上验证跨事项适用性与使用结果，不重复开发计数 |
| F0-8 | P1 | R18 | SSE 端到端可靠性（outbox + 前端消费） |
| F0-9 | P1 | R13 | URL builder 定向测试已通过，后续随真实用户旅程检查链接 |
| F0-10 | P2 | R10 | WikiFs 路径一致性复核 |
| F0-11 | P2 | R19 | HTTP 契约对齐（OpenAPI spec + 前端类型） |
| F0-12 | P2 | R20 | 发布台账 vs quality gate 一致性 |

---

## 第 5 章 · 已批准设计待落地清单

### 5.1 P1-0 执行器（4 期）

| 期 | 内容 | 工作量 | 依赖 |
|---|---|---|---|
| **P1-0a 止血** | 人工回执通道 + v1_runs 列扩展 | 1-2 天 | F0-4 |
| **P1-0b 边界协议** | ExecutionPlan schema + dsh prompt + 审批 API/UI | 3-4 天 | P1-0a |
| **P1-0c pi 执行** | enforce 编译 + pi 派发 + 事件回传 + Artifact 登记 | 4-5 天 | P1-0b |
| **P1-0d 加固** | sandbox-exec 降权 + 资源上限 + 越界告警 | 2-3 天 | P1-0c |

**不做的**：shell=True、workspace 外写、交互式输入、凭据传递。

### 5.2 ~~CodeGarden 安全实践域（4 期）~~ — 已废止

**2026-11-19 裁决**: 工坊域整体删除（前端页面/路由 + 后端接口 + 9 张 `cg_*` 表 + 服务网格/资源中枢）。以下四期规划不再执行，保留原文仅作历史对照。

| 期 | 内容 | 工作量 |
|---|---|---|
| ~~CP-1~~ | ~~S1 全量开源信号提取（9,872 条实跑）+ 候选池端点~~ | 已废止 |
| ~~CP-2~~ | ~~S2 立项四阶段 + 行动侧入口~~ | 已废止 |
| ~~CP-3~~ | ~~S3 产物沉淀 + 知识联动~~ | 已废止 |
| ~~CP-4~~ | ~~S4 工具台账 + phase2b 删除裁决~~ | 已废止 |

### 5.3 MITRE ATT&CK MP-3 / MP-4

| 期 | 内容 | 工作量 | 依赖 |
|---|---|---|---|
| **MP-3** | L1 漏洞实例化（NVD 接入 + CVE→technique 标注）+ 资讯继承标签 | 2-3 天 | P1-5 联动 |
| **MP-4** | `knowledge_technique_ref` 表 + L3 响应知识 + 判断层双向关联 | 3-4 天 | MP-2 完成 |

---

## 第 6 章 · 架构现状（代码事实）

### 6.1 后端

| 指标 | 数值 | 说明 |
|---|---|---|
| **Routers** | 92 | AST 反推 (generate_meta --check 维护, 2026-11-29); 四域删除 −11 + dsh 退役 −3 (P0-a) + B2 引擎基座 +2 (P0-b) + P2 情报链 +1 + P3 知识 intake +1 + P4 画像/建议 +2 + P5 workflow +1 |
| **Services** | 146 | 13 包 + v1 域服务 (2026-11-29); 四域删除 −17 (含技能域内部运行时) + P1 `intel_domain_service` +1 + P2 `intel_service` +1 + P3 `knowledge_intake_service` +1 + P4 `org_profile_service`/`advice_service` +2 + P5 `workflow_service`/`sla_tracker_service`/`workflow_brief_service` +3 |
| **Migrations** | 142 | 001-145 (142 个 .sql 文件, 缺号 066-069 为历史编号空洞 informational 勿改名); 137 = 四域 DROP · 138 = dsh settings DROP · 139 = intel_domain · 140 = intel_items · 141 = P3 knowledge intake · 142 = P4 org_profile/advice · 143 = P5 workflow_slas/workflow_briefs · 144 = nav_events (v0.8.11 B3) · 145 = advice_suppressions (v0.8.12 B1) |
| **Jobs** | 52 | APScheduler (2026-11-29); 四域删除 −8 (worker pump / legacy hold reap 等) + dsh −1 + P1 `intel_domain_backfill` +1 + P2 `intel_extraction` +1 + P5 `workflow_sla_tick`/`workflow_watchdog` +2 |
| **Collectors** | 19 | SSRF 防护走 url_safety (2026-11-14 实测) |
| **Feature Gates** | 10 | 2026-11-19: codegarden / codegarden_phase2b / sync / skill_registry 四 gate 随域删除 |
| **Tests** | 4,7xx passed | 全量 pytest (2026-11-19); 数字随提交滚动, 以最近 DEV_LOG 为准 |
| **MCP Tools** | 21 | 14 读 + 7 写 (2026-11-21; dsh_analyze/dsh_session 2 读随 dsh 退役删除) |

### 6.2 前端

| 指标 | 数值 | 说明 |
|---|---|---|
| **Routes** | 53 | 全 lazy |
| **Components** | 239 组件 + 66 测试 | 17 组件域 (2026-11-19 四域删除后) |
| **Tests** | 675 | Vitest + jsdom (2026-11-19, 99 文件全绿) |
| **i18n keys** | 120+ | zh-CN / en-US |
| **Theme modes** | 3 | light / dark / paper |

### 6.3 数据

| 组件 | 状态 |
|---|---|
| SQLite HOT/WARM/COLD | 三库架构仍在；本轮未核验当前生产文件、数量和有效路径 |
| Wiki-first | 7,734 FTS 条目嵌入 HOT 库；`llm-wiki-2.0/` md 真源 |
| WebDAV | 已退役 (2026-11-19 同步域整体删除，不再作为出站边界) |

### 6.4 AI

| 组件 | 状态 |
|---|---|
| ai_hub | 四级链 + 5 providers + 断路器 |
| ~~dsh~~ | 已退役 (v0.8.10 P0-a, 2026-11-21) |
| pi | agent_bridge stdio JSON-RPC + ai_hub 主力 provider + (P0-b) pi-agent-core 引擎 |

---

## 第 7 章 · 风险与缓解

| # | 风险 | 概率 | 影响 | 缓解措施 | 状态 |
|---|---|---|---|---|---|
| **R1** | 缺当前远端 CI 证据 | 待核验 | 高 | 发布前取得对应提交的 CI 结果 | 本轮未查询 |
| **R2** | dsh/pi 真 vendor 未实测 | 中 | 高 | F0-1 接真 SDK + live trace 去 mock | 待排期 |
| **R3** | 有效库路径与备份覆盖未经本轮验证 | 待核验 | 高 | 只读核对生效配置并在隔离环境恢复，不直接重建生产库 | 待验证 |
| **R4** | owner 人审是关键路径瓶颈 | 高 | 中 | MP-2 11 类事件类型分 2-3 天；金融三类递进 | 进行中 |
| **R5** | 错误/降级状态未完整呈现 | 中 | 中 | 检查摘要 mode、新鲜度和可重试入口；是否引库由测量决定 | 已有源码证据 |
| **R6** | 跨库事务不原子 | 中 | 中 | v1 域对象尽量在 HOT 库；WARM 只读引用 | 已知限制 |
| **R7** | 320→431 处宽泛 except Exception | 中 | 中 | error_classifier 缺（D-a，未选） | 待排期 |
| **R8** | 生产后端绑 127.0.0.1（前端代理绕过） | 低 | 高 | dev 环境已修；生产独立部署 | 已缓解 |
| **R9** | 3800 行旧 knowledge_items 未迁移 | 低 | 中 | T16 遗留；需授权 + 备份前置 | 待授权 |

---

## 第 8 章 · 旧文档索引

> **使用规则**: 以下文档已被本文档取代或 superseded。引用时请指向本文档；如需原文，按路径查找。

| 文档 | 状态 | 说明 |
|---|---|---|
| `docs/v0.8.5/V0.8.5_PLAN.md` | ⚠️ 部分 superseded | 路由/接口事实已更新；§5 修订注③④ 仍有效但建议以本文档为准 |
| `docs/v1.0/V1.0.0_CLOSEOUT_PLAN.md` | ❌ Superseded | 被本文档取代 |
| `docs/v1.0/V1.0.0_CLOSEOUT_TASKS.md` | ❌ Superseded | 被本文档取代 |
| `docs/v1.0/REVIEW_2026-09-07.md` | 📋 只读审计 | R01-R20 历史证据保留；修复状态见本文 §2.7 |
| `docs/WORKBENCH_FOCUS_PRD_v1.0.md` | ❌ Superseded | 内容已并入本文 §2.6 + §5.1 |
| `docs/DESIGN_P10_EXECUTOR_2026-09-13.md` | 📋 已批准未落地 | 设计有效；实施状态见本文 §5.1 |
| `docs/DESIGN_CODEGARDEN_PRACTICE_2026-09-13.md` | 📋 已批准未落地 | 设计有效；实施状态见本文 §5.2 |
| `docs/DISCUSSION_MITRE_KNOWLEDGE_2026-09-13.md` | 📋 已批准未落地 | 设计有效；实施状态见本文 §5.3 |
| `docs/FIRST_PRINCIPLES_ANALYSIS_2026-09-11.md` | ❌ Superseded | 三根根因已更新为本文 §3 |
| `docs/PLAN_MP2_EVENT_TYPE_2026-09-13.md` | 📋 部分实施 | MP-2 基础设施已落地；候选池待人审 |
| `docs/v1.0/V1.0.1_V0.8_UI_CONVERGENCE_PLAN.md` | ❌ Superseded | 被 v0.8.5 反向收敛取代 |
| `docs/v1.0/V1.0.0_UI_UX_SPEC.md` | ❌ Superseded | 四入口条款被取代 |

---

## 附录 A：审计方法

本次 PRD 基于以下审计活动：

1. **前端路由审计**：对照 V0.8.5_PLAN.md §5，逐条比对 `frontend/src/routes/index.tsx` 实际注册路由 + `SentinelShell.tsx` menuOf() 映射 + `nav4_shell.test.tsx` 断言
2. **后端 API 审计**：统计 `backend/main.py` 实际 `include_router` 调用 + 逐端点 grep 验证
3. **v1.0 域对象审计**：migrations 目录计数 + `v1_0_models.py` 字段检查 + dev 数据库实际行数查询
4. **B0-B7 整改审计**：逐 finding 定位 REVIEW_2026-09-07.md 提及的文件，核对当前代码是否已修复
5. **设计落地审计**：P1-0 / CodeGarden / MITRE 设计文档承诺 vs 代码实际存在性（grep + 文件系统检查）
6. **飞轮诊断**：用 2026-09-14 代码事实更新 2026-09-11 FIRST_PRINCIPLES_ANALYSIS 的三根根因

---

## 附录 B：关键代码事实速查

> 下表为初稿快照，数字未在本轮全量复证，不应抄入发布说明；当前确认范围见文首与审计 §13.9。技能、架构数量应由各自注册源统计，业务成效需真实使用记录。

| 维度 | 数值 | 来源 |
|---|---|---|
| Routers | 88 | `backend/api/_registry.py` |
| Services | 138 | `backend/services/` (2026-11-19 四域删除后) |
| Migrations | 134 | `backend/repository/migrations/*.sql` |
| Jobs | 48 | `backend/scheduler/jobs/` |
| Frontend routes | 53 | `frontend/src/routes/index.tsx` |
| Frontend tests | 675 | Vitest (2026-11-19) |
| Backend tests | 4,7xx | pytest |
| ~~Builtin skills~~ | 已删除 | 2026-11-19 技能域整体退役 |
| ~~v1 skills~~ | 已删除 | 2026-11-19 技能域整体退役 |
| ~~Total skills~~ | 已删除 | 2026-11-19 技能域整体退役 |
| HOT hotspots | 14,503 | `backend/hotspot.db` |
| v1_materials | 6 | `backend/hotspot.db` |
| v1_signals | 5 | `backend/hotspot.db` |
| wiki FTS | 7,734 | `backend/hotspot.db` |
| v1_runs | 0 | `backend/hotspot.db` |
| v1_artifacts | 0 | `backend/hotspot.db` |
| attack_techniques | 244 | `backend/hotspot.db` |
| event_types | 5 | `backend/hotspot.db` |
| Backups (latest) | 2026-09-12 | `backend/backups/backup-manifest-20260912_200000.json` |

---

# v0.8.6 正式版产品需求文档（2026-09-15 九章版 · 路线已被 AI Native 修订取代）

> 发布日期：2026-09-15　|　状态：**产品语义基线保留，路线图（本段 §8 F0–F5）已被取代**
> **2026-10-02 owner 裁决**：0.8.6 实现路线由《v0.8.6 AI Native 改造 PRD》取代（见下方「v0.8.6-A」摘要与 `docs/HOTSPOT_V0.8.6_AI_NATIVE_PRD.md`）。本段第 1–7 章的产品语义（四类岗位事项、证据链、成果验收、知识复利）作为长期产品方向保留，后续版本（0.8.7+）设计时继续有效；本段 §8 的 F0–F5 分期不再执行，其未竟项已被 AI Native 版的 P0–P2 与 0.8.7 候选表收编。
> 本章为历史产品定义；上文审计和历史快照用于追溯，不作为当前实现状态证明。

## 第1章 产品概述与目标

### 1.1 产品定位

Hotspot 是面向安全从业者的本地优先 AI 工作台，将经过门禁的安全资讯转化为可负责、可核验、可复用的工作成果。

### 1.2 核心目标

1. **提高感知到行动的转化率**：资讯经过质量与内容门禁后，能被映射为合适的标准或自定义事项。
2. **提高成果可信度**：判断、执行和合规结论均带证据、责任人、规则版本和结果状态。
3. **形成经验复利**：完成事项的条件化经验可在后续同类事项中被召回，并记录真实采用结果。

### 1.3 成功指标

- 资讯门禁结果可解释，误收、误拒均可追踪。
- 事项建立必须由用户确认，AI 不得直接创建或授权。
- 研究、运营、合规、管理四类事项均能产生各自定义的可验收成果。
- 执行型事项的成功、失败、取消、超时与人工介入状态真实可区分。
- 知识复用必须有采用回执，不能以召回次数代替有效复用。

## 第2章 用户画像与场景

### 2.1 用户

首期用户为独立安全研究员、安全运营人员、金融安全/合规人员和安全管理者。产品先支持单用户本地部署；组织协作、租户隔离和跨组织共享不纳入本版本承诺。

### 2.2 核心场景

- **安全研究与实践**：作为研究员，我希望从技术或开源工具资讯建立研究事项，以便完成验证、复现和经验沉淀。
- **企业安全运营**：作为运营人员，我希望从漏洞和情报预警建立处置事项，以便关联资产、分派责任并验证修复结果。
- **金融合规**：作为合规人员，我希望从监管资讯建立评估或整改事项，以便形成控制项、证据包和可审计结论。
- **安全管理**：作为管理者，我希望从风险趋势建立决策事项，以便比较方案、记录审批依据和跟踪决策后果。
- **经验复用**：作为任一用户，我希望系统在新事项中提示适用经验，以便减少重复判断并记录是否有效采用。

### 2.3 使用节奏

资讯浏览和门禁结果为日常操作；事项处理按事件或项目发生；知识复查按到期时间自动提醒；备份和健康检查由系统周期性执行。

## 第3章 功能模块设计

### 3.1 模块总览

`资讯门禁 → 类型识别 → 事项工作台 → 证据与成果 → 知识复用 → 设置与治理`。四菜单只提供导航，模块通过统一事项 ID、证据引用和版本号联动。

### 3.2 功能清单

| 模块 | 功能 | 输入/输出 | 优先级 |
|---|---|---|---|
| 资讯门禁 | 质量门禁、内容门禁、规则筛选、拒绝原因 | 采集资讯 → admission 结果 | P0 |
| 类型识别 | 漏洞、情报、技术、开源、合规、管理等分类；AI 推荐和预填 | 资讯 → 事项草案 | P0 |
| 标准事项 | 漏洞治理、研究实践、情报响应、合规整改、管理决策模板 | 用户确认 → Case/Action | P0 |
| 自定义事项 | 字段、状态、步骤、规则、审批、输出模板、提醒可配置 | 配置 → 版本化流程 | P0 |
| 事项执行 | 判断、审批、执行计划、Run、Artifact、人工回执 | Action → 可验收成果 | P0/P1 |
| ~~CodeGarden~~ | 已废止 (2026-11-19 工坊域整体删除) | — | — |
| 知识复用 | 条件化经验、复查、采用回执 | 成果 → Knowledge | P0 |
| 设置治理 | AI 提供商、数据分级、出站策略、策略版本、审计 | 配置 → 生效策略 | P0 |

### 3.3 依赖关系

没有通过门禁的资讯不能推荐事项；没有用户确认的草案不能成为 Case；没有证据或规定成果的事项不能宣称完成；执行器只能消费审批时冻结的策略快照。

### 3.4 设置页能力（2026-09-22 IA 重构落账，DEV-0227）

设置页 = 用户对系统可持久化偏好的低频写入口，纯配置心智（只读监控/数据浏览/一次性动作不混入）。侧栏 **6 cat / 4 组**：`overview`（总览）· `general`（通用：主题/模式/刷新/兴趣画像/能力开关）· `models`（模型配置唯一入口：Provider/模型池/三场景；密钥读取改 env-only）· `collection`（采集与管线）· `network`（代理）· `ops`（维护/导出/dsh 启停）。原 `connectivity` 分组的同步/密钥状态面板随同步域与密钥域退役（2026-11-19）。

接口消费：GET `/api/settings/features`（10 gate 单源）、GET/PUT `/api/settings/mcp/*`（ungated 开关 + 配置）、GET/PUT `/api/settings/feature-gates*`（TOML 写入 + audit，env 覆盖 409）、GET/PATCH `/api/settings/auto-intake`（自动入管配置 + 今日已入管数，2026-09-26 DEV-0231，collection 分区设置卡消费）、settings kv 读写走 `SettingsService` 前缀契约（`collection./llm./interest./quality./feature./feature-gates./state.`，未注册前缀 fail-loud）。跨端 sync bundle 已随同步域退役（2026-11-19）。

## 第4章 系统架构设计

### 4.1 架构

React/Vite 前端通过 FastAPI 领域 API 访问 SQLite HOT/WARM/COLD 数据层；Markdown wiki 保存知识正文；调度器负责采集、门禁、复查和备份；ai_hub 负责模型路由；execution_plan 域生成执行计划，pi 在后端强制边界内运行（dsh 已于 2026-11-24 整体退役，生成路径收敛 ai_hub 直调）。

### 4.2 数据分层

- HOT：当前资讯、事项、证据、知识索引。
- WARM：可恢复的历史业务数据，必须纳入备份和恢复演练。
- COLD：审计和归档数据。
- Wiki：知识正文的 Markdown 真源，数据库保存索引和引用。

### 4.3 外部依赖

外部资讯源、模型提供商和执行环境均视为潜在出站边界。资料分级、允许目标、凭据隔离和失败可见性由平台策略控制。（WebDAV 同步域已于 2026-11-19 退役。）

情报提取（v0.8.10 P2）依赖 ai_hub 按 `fallback_order` 路由的可用 provider；上游配额 429 时整链失败，系统 fail loud 不造伪情报。2026-11-29 演练：sensenova 免费档持续 429 → 首轮判「无法判定」；改用 `agnes` 通道（`https://apihub.agnes-ai.com/v1`；2026-11-29 owner 裁决转**常驻 provider**：主机登记 `egress.py` `TRUSTED_LLM_HOSTS`，不再依赖 env 放行，`llm.yaml` 保持 `fallback_order` 第 2 位）后四域各确认 1 条，G1 成立。演练记录见 `v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` P2 段。

## 第5章 业务流分析

### 5.1 资讯到事项

`采集 → 质量门禁 → 内容门禁 → 标题/正文规则筛选 → AI 推荐/预填 → 用户选择与修改 → 建立事项`。

### 5.2 事项到成果

`事项建档 → 补充范围与责任 → 形成 Judgment 或 Action → 审批 → 执行/人工处理 → Artifact 或证据包 → 验收 → 关闭`。

### 5.3 成果到知识

`验收成果 → 生成知识草稿 → 补充适用条件/限制 → 发布 → 到期复查 → 后续事项召回 → 用户确认采用或拒绝并记录原因`。

### 5.4 异常流

门禁失败、AI 不可用、执行计划生成失败、越界、超时、取消、证据不足和备份失败都必须保留真实状态、失败原因和重试边界；不得自动伪造成功或关闭事项。

## 第6章 操作流分析

### 6.1 日常流

用户查看门禁后的资讯摘要，选择需要处理的类型，确认 AI 预填内容，进入案件队列，处理案件并验收成果。

### 6.2 周期流

系统按计划执行资讯采集、知识复查提醒、事项逾期检查、工具台账检查和数据库备份；用户定期查看未完成、阻塞和待复核事项。

### 6.3 配置流

用户创建或修改自定义事项类型，AI 提供建议；系统校验不可关闭安全约束，生成策略版本；新事项在创建和审批时记录对应版本快照。

## 第7章 数据模型设计

核心实体包括：`Material`（原始资料）、`Signal`（门禁后信号）、`Case`（事项容器）、`Judgment`（有证据判断）、`Action`（待执行行动）、`Run`（执行记录）、`Artifact`（成果）、`Knowledge`（条件化经验）、`EvidenceReceipt`（证据回执）、`WorkflowType`（标准或自定义类型）、`PolicyVersion`（安全策略版本）。

关系路径为：`Material 1—N Signal 1—N Case 1—N Judgment/Action 1—N Run 1—N Artifact → Knowledge`；所有关键关系保留来源、责任人、时间、状态和版本信息。

## 第8章 开发优先级与里程碑

| 阶段 | 交付重点 | 验收 |
|---|---|---|
| F0 基础可信 | 事项队列可达、失败状态、人工回执、生产调度接线 | 一条事项可真实进入处理和关闭判定 |
| F1 资讯转事项 | 门禁、类型模板、AI 预填、用户确认 | 五类资讯各完成一次建项 |
| F2 成果闭环 | ExecutionPlan、审批、Run、Artifact、证据验收 | 只读研究事项完成真实执行闭环 |
| F3 四类工作 | 运营、合规、管理模板与差异化验收 | 四类反例事项分别走通 |
| F4 实践复利 | CodeGarden 四阶段、知识复查、采用回执 | 一个开源实践产出并被后续事项采用 |
| F5 治理加固 | 出站控制、策略快照、资源限制、恢复演练 | 越界、超时、出站和恢复演练通过 |

阶段顺序允许并行开发，但 F2 之前不得宣称“自动执行闭环”，F5 之前不得宣称“数据绝不出域”。

## 第9章 风险与缓解

| 风险 | 概率/影响 | 缓解 |
|---|---|---|
| 四类工作被压成同一模板 | 高/高 | 共享事项内核，使用岗位模板和独立完成标准 |
| AI 推荐误导或越权建项 | 中/高 | 门禁可解释、用户确认、不可自动创建 |
| 执行隔离不足 | 中/高 | 后端 enforce、范围白名单、凭据隔离、资源上限、审计 |
| 研究/运营/合规成果无法统一验收 | 高/高 | 按类型定义 Artifact、证据包和关闭条件 |
| 本地运行导致错误的数据安全假设 | 中/高 | 资料分级、出站策略、提供商可见状态和策略快照 |
| 知识召回但无实际价值 | 中/中 | 强制采用回执、复查和拒绝原因 |
| CodeGarden 范围膨胀 | 中/中 | 仅作为实践事项域，删除与实践无关的服务网格能力 |
| 数据备份或跨库事务不可靠 | 中/高 | 统一备份清单、恢复演练、记录跨库非原子限制 |

## 三维审查结论

**逻辑一致性**：通过条件为门禁、事项、成果、知识和策略版本均有明确输入输出；当前代码仍存在 Run 消费、Artifact 产出和完整队列缺口，列入 F0/F2。

**批判性审查**：发现四类岗位的信任等级、成果标准和使用频率不能统一；已在模板、权限和指标中拆分。CodeGarden 和全能执行器均不得成为所有场景的强制前置。

**第一性原理审查**：核心价值是“把值得关注的安全资讯变成可负责、可核验、可复用的工作成果”。若功能不能改善发现、证明、行动或复用，应降级或删除。

## 变更记录

- v0.8.6：基于需求摘要确认、专题方案比较和 2026-09-14 审计结论形成正式九章版本。
- 2026-09-16 (DEV-0183, UI 重构 Phase 4)：新增 5 视图路由——资料库前厅 `/knowledge/khub`、编目室 `/knowledge/library`、通稿审核 `/action/events`（MP-2 真实端点全接入）、清样深读 `/reader/:id`（wiki 阅读 + 批注占位）、校对室 `/quality`（`/quality/rejection` 升格子标签并重定向兼容）。未实现后端缺口（hub-stats 聚合 / 编目清单 / 批注）双登记于代码 TODO 与 `docs/UNIMPLEMENTED.md` 台账，前端不展示伪造数据。
- 2026-09-16 (DEV-0184, UI 重构 Phase 5)：无限画布 paradigm 接入两视图——共享 `InfiniteCanvas` 组件（拖拽平移 / ctrl+⌘ 滚轮光标锚定缩放 / 触控板横滚平移 / 双击重置 / 缩放控件 / 点阵网格，全 token 随主题翻转）；`/knowledge/canvas` 升级双模式（DOM 画布默认 + ECharts demo 降级保留），`/knowledge/graph` 增加画布模式开关（SVG 直排保留为默认降级）。纯前端，无新增路由与端点。
- 2026-09-16 (DEV-0185, UI 重构收尾批方案设计)：五阶段全部遗留项成文 `docs/UI_REFACTOR_FOLLOWUP_PLAN_2026-09-16.md`（批次 A 快赢修整 / B 页面编辑化收尾 / C 后端缺口接线 / D 裁决项，约 5–7 工作日）。核查代码后修正 UNIMPLEMENTED 台账两处事实：编目室复用既有 `GET /api/knowledge/items`（不建新表）；批注复用既有 `annotations` 表（migration 027，仅缺薄 API，不写 wiki md）。真实后端缺口仅剩 hub-stats 聚合端点一项。
- **2026-10-08 (v0.8.7 · P2 收口 + P3 交付回流，KPI 口径裁决)**：①**P2 收口 (DEV-0286)**：G1/G2/G3 + M1-M4 全链闭环——gate-detect 失败 446/446 全显式 outcome（「失败必可见」成立）、E8 补列、JudgePage 归零、SK-04 提案化（人主律落地）、t24 正式观测达标。**结构性发现定案**：信号转化率 15-30% 带与有意义质量门槛不可兼得（7d 桥评分中位 2.5 + 行业对标），带表述退场。②**v0.8.7 P3 五工单交付 (DEV-0289~0292)**：**C KPI 口径切换**——主指标改「分诊时延 (signal→case P50/P90) + artifact 产出率 (done 且有产物)」，signals/hotspots 比率降级为参考值，经 `GET /api/ops/kpi` 可查（本文件及《AI Native PRD》§1.4 已同步改写）；**D** gate 限频预算 config 化（6→20/60s）；**E** HOT db 巡检阈值校准 300MB（137MB 全有效零膨胀取证）；**B** MCP 只读导出 ×4（19→23，外部 agent 只读观测，人主律边界——不产提案）；**F** 语义过滤 post-ingest 化（采集热路径零 LLM，tick 尾补偿判别，reject → 隐藏+flag 可回溯）。③**量化目标修订**：v0.8.6-A 之「signals 13→≥120」流量目标随口径切换降级为参考（signals 实测已 3392/7d 远超原目标，质量问题非流量问题）；30 天主指标待观测窗（t0=2026-10-08 12:03）后按分诊时延/artifact 产出率重设基线。④**运维加固 (DEV-0293/0294)**：单实例守卫（pgid 锁+端口探活双检，run.py 启动闸）；拓扑定案 dev 即生产（8000 后端 + 8898 vite dev）。详见 `docs/PLAN_P3_2026-10-07.md` + DEV_LOG。
- **2026-10-10 (DEV-0311 · 资讯赞/踩 → 推荐优化 v1)**：资讯卡片（头条/次级/快讯三挂载点）新增赞/踩按钮，点击即入兴趣引擎（`like` +2.0 / `dislike` −1.5，`POST /api/interest/signals`）。reaction 为**状态型信号**（区别于 view/dwell 等累计型）：互斥切换 + 可取消，`DELETE /api/interest/reactions/{item_id}` 取消、`GET /api/interest/reactions?days=90` 回读 UI 状态。**三项裁决**：D1 单管道（扩兴趣引擎，不另建推荐通道）；D2 双向归一（正/负各自除本侧 max → b∈[−1,1]）+ 乘子 clamp [0.45, 1.30]；D3 互斥切换 + 可取消（同键取消/异键切换）。兼容铁律：无信号时全域乘子恒定 → feed 排序退化原序（= 现状），既有排序断言保持。前端 fail-safe：回读失败（gate 关闭/端点 404）时隐藏按钮组，不渲染死键。**同日补强 (DEV-0313)**：域归因三层化（hotspot tags → 标题关键词 → category 兜底，security 类目裸条不再静默丢弃 reaction，近期实测覆盖 8%→15%）；非安全类目维持 no-domain 语义（不入权重）。**同日第三批 (DEV-0314)**：reaction 被丢弃时如实回滚 + 提示（不装成功）；首页 view/favorite 行为埋点接线（此前行为信号仅有点赞）；非安全内容偏好通道完成设计留档（三案候选，未实现，待裁决）。**次日 (2026-10-11, DEV-0315)**：A(噪音抑制)+B(显式开关) 整合落地——设置「内容偏好」按内容类目 / 全部来源设三级偏好（加强/默认/减弱），驱动 feed 排序第二轴（与实践域正交）；只升降不删（条目永远可达），无配置时排序退化原序；`GET/PATCH /api/settings/content-preferences`（存储 `interest.content_preferences`；实现自 `settings.py` 拆出为 `api/content_preferences_api.py`，routers 100→101）。**同日 AI 化 (DEV-0316)**：内容偏好转三层——统计自动学习（近 30d 赞/踩/浏览/收藏按类目/来源聚合净分自动加强/减弱，零配置默认生效，5min TTL）+ LLM 优化建议（`GET /api/interest/content-prefs/recommendations`，采纳才写入手动层，人主律）+ 手动设置折叠为高级选项（手动 key 级覆盖自动）；设置卡默认不再铺 200+ 按钮。**同日 (DEV-0317)**：/maint 健康卡契约漂移修复——四项指标 (数据库大小/表数/碎片率/可清理行) 自 DEV-0178 建页起恒显「—」(前端类型凭想象与 `maintenance_service` 真实响应全不匹配 + 三层静默兜底掩盖 + 页面零测试)；修正为按后端权威契约呈现 (`size_mb`/空闲页 `freelist_pages`/`fragmentation_pct` 直读/`quality_check_logs.older_than_7_days`)，接口失败改显式错误态 (监控 fail-loud 纪律)，新增契约测试锁真实响应形状。**同日 (DEV-0318)**：清理功能验证发现**每周 telemetry_window 清理 job 自 v0.5 分层迁移起从未真实执行**（`db_diet` 存在性检查 `sqlite_master` 只覆盖 main，WARM 表全误判 table_not_found → 每周空转且 status ok；quality_check_logs 积压 53.8 万行）；修复 = 跨 schema 存在性检查 + CLI 补 ATTACH + maintenance 写端点 `asyncio.to_thread` + /maint 清理卡想象契约改调 `/cleanup-quality-logs?days=N&dry_run=false`（与 /settings 同形态，默认 7 天对齐健康卡口径）；生产实弹归档 538,002 行至 COLD 表（可追溯 90 天）、主表降至 45,657、健康卡「可清理行」闭环归零，三处契约测试锁真实形状。**同日 (DEV-0319)**：清理 job 层告警收口——`telemetry_window_job` 非零 skip 不再静默，写 `observability_alerts`（全表 skip=critical / 部分=warn）+ SSE breach + dispatcher（复用 v0.7 Batch ④ 基建，cooldown 1 天，告警失败不拖垮周日链）；`table_not_found` 且 warm.db 未建视为单库起步合法态豁免。**同日 (DEV-0320)**：/maint 索引卡前置索引健康显示——新增 `GET /api/maintenance/index-health`（逐 schema：用户/auto 索引分列计数、integrity_check 深度检查默认 full、ANALYZE 统计绝对数；统计不作覆盖率展示因 SQLite 3.32+ 对小表/纯 autoindex 表有意跳过）+ 索引卡状态块（失败态独立 fail-loud、vacuum 后自动复检成重建前后闭环）。**同日 (DEV-0321)**：清理类 job 告警全覆盖——抽通用 `_fire_alert`（telemetry 重导行为不变），db_diet envelope 解析（逐表 skip / 表级失败 / envelope 失明 / 子进程崩溃四类，失明与全表 skip 定 critical）、interest_signals_purge 与 observability_ttl 补 `.failure` 告警（链语义保持）；合法豁免扩 `no_retention_days`（台账 null 声明防刷屏）。实弹首轮即抓获 v0.6 拆分遗留的 db_diet `parents[2]` 路径 bug——weekly 链预览自拆分日起静默空转（第三起 DEV-0318 同族事故），修复后生产真实 envelope 零误报。**同日 (DEV-0322)**：质量日志清理升级三档滚动模型——台账 qcl `retention_days` 7→21（= 3 档 × 档宽 7，weekly job 每次恰滚出最旧一档）；`GET /quality-log-tiers` 逐档行数+估算体积（含超窗口档，与归档执行同 isoformat cutoff 恒等）；/maint 清理卡近三档大小实时展示（档宽输入驱动）、按钮按档宽×3 归档、「确认删除」正名「确认归档」；`dirty-report` 口径字段 `older_than_7_days` 改名 `older_than_retention`（台账动态，可清理行 ≡ 超窗口档恒等测试锁定）。**同日 (DEV-0323)**：/maint 备份卡展示备份记录并落地滚动保留不变量「1 个最新全量 + ≤3 增量档」——`compact_backup_chain` 用页级 last-write-wins 重放做 roll-forward 合成（full+最旧超额档→新 full 后删旧 base，恢复点不丢），顺带清旧 full/残档/超额与孤儿 knowledge zip；daily 备份自动收口 + `POST /backups/compact` 手动入口 + `backup_compact.failure` 告警接线；`GET /maintenance/backups` 盘点端点 + 备份卡状态块（失败态独立）；实弹发现并修复生产存量链 malformed 29 天无人见 + `verify` 旧 glob 把 warm 库冒充 full 假报 ok（第四起想象契约同族），真实两档合成 checker 13/13 PASS 闭环。**同日 (DEV-0324)**：清理 job 告警补第三形态——`telemetry_window_job` 新增「残档不变量哨兵」：skip（DEV-0319）与 job 崩溃（DEV-0321）之外，还有「清理报 ok=True 却零实际效果」的静默（DEV-0318 的 53.8 万行积压正是此指纹，cutoff 与存储格式漂移时 to_archive=0 仍 ok）；qcl 真实成功后窗口外残档必须 =0，否则发 `telemetry_window.backlog`（≥1 万行=critical / 少量=warn），仅 qcl 本轮 ok 时检查、不与 skip 重复开火；`qcl_out_of_window_rows()` 与 `archive_quality_logs` 同 isoformat cutoff 口径（审计不变量，非事件告警）。**同日 DEV-0325 删除**：第一性原理对抗性审查判定该哨兵顶冗余——其成立前提（ok 标志与窗口外残档是两个独立信号）不成立（谓词同源 / ok 非度量 / 事务自证）；消融实验 E1 证哨兵对 DEV-0318 事故（真实机制为 skip）静默、E1' 证判别器是 ok 标志而非积压、E2 证共享谓词无独立 oracle；其声称覆盖的第三形态由清理事务同谓词结构保证不可达，真实事故已由 DEV-0319 skip 告警覆盖。删除 `telemetry_window_job` 哨兵块 + `qcl_out_of_window_rows()` + 5 用例（详见 DEV_LOG DEV-0325）。
- **2026-10-13 (DEV-0326 · 放行通用赞/踩)**：资讯赞/踩对**全部条目**放行并由后端持久化（含非安全领域/未归类），兑现「点了就记住、不回滚」。撤销 DEV-0314「非安全类目维持 no-domain 语义（不入权重）」中关于 **reaction** 的部分：无域条目的 reaction 现以**哨兵域** `_unattributed` + `weight 0.0` 落 `interest_signals`（对外仍报 `domain: None`，前端不再回滚乐观态、不再弹「未参与推荐」）。**隔离不变量**：哨兵域不属于 10 实践域 → `aggregate()` 天然跳过（不进兴趣权重、不影响 feed 排序）；内容偏好自动推导（DEV-0316）的 axis 统计 SQL 显式排除哨兵域（`AND s.domain != ?`），防 weight=0 行以 events 触发 more/less 门限。**累计型**信号（view/read/dwell/deep_read/favorite）无域时仍保持 `no_domain` 丢弃语义（`202 accepted_no_domain`）不变。接口契约：`POST /api/interest/signals` 对 reaction 无域返回 `{status: ok, domain: null}`。
- **2026-10-13 (DEV-0327 · Cubox「导入目录」支持本地化 .md)**：`/knowledge` 导入页「导入目录」由**仅扫顶层 `*.json`** 扩为**顶层 `*.json` + 递归 `*.md`**，识别 cubox 本地化知识库（`/home/user/Documents/#书籍/Cubox` 形态：frontmatter 含 `source_url`/`title`/内联 `tags: [..]`/`created`）。**双根因修复**：① 后端 `import_cubox_dir` 忽略 md → 新增 `rglob("*.md")` + `_md_to_card()`（复用 `parse_frontmatter`，兼容本地库 `source_url` 与 cubox-cli 导出 `url` 两形状；无 frontmatter/无来源 URL 的 md 如 index.md 静默跳过）+ `_normalize_md_tags()`（内联数组字符串拆回 `list`）；② 目录端点响应未透传 `imported` 致前端恒显「入库 0 条」→ 返回体补 `md_files`/`md_cards`/`imported`，前端 toast 改按 `cards→imported (新建/合并)` 报数。**顺带根治 NOT NULL 约束**：`_card_to_item` 时间字段默认值改 `or` 链（`card.get("update_time") or card.get("create_time") or now_iso()`），修 **md 无 `updated` 时产出显式 `None`** 绕过 `.get(k, default)` 回退导致 `knowledge_items.updated_at` 崩溃。未新增路由/服务（架构数字 58/19/101/161 不变）。契约与实现同 commit 落 `backend/services/cubox_sync.py` / `backend/api/cubox_import_api.py` / `frontend/src/components/knowledge/KnowledgeImport.tsx`。
- **2026-10-13 (DEV-0328 · MP-2 事件类型实例化链路修复)**：第一性原理分析「通稿审核」（`/action/events`，`EventsReviewPage`）实际功能与预期后，定位 MP-2 链路**四段断裂**并全量补齐（A+B+C+D）。**预期链路** = LLM 抽取 ATT&CK 技术候选 → 程序化校验（FK/substring/confidence≥0.4）→ 落候选池（pending）→ owner 人工审定 → `event_technique_map` + `audit_log_mp2_review`。**A1 接通调度 job（候选生产端）**：新增 `mp2_extract_job`（`backend/scheduler/jobs/security.py`，`CronTrigger(hour=3,minute=30,Asia/Shanghai)`，归 `security_graph` gate）—— `_mp2_ingest_all()` 按 **per-agent 路由** 覆盖 agent_A~E 全部 11 类（agent_A 按 5 子目录映射暴力破解/钓鱼社工/勒索软件/供应链/Web 入侵；agent_B 按 frontmatter `event_type_id`；agent_C/D/E 各固定 1 类走 `bulk_ingest_from_dir`），`_mp2_reports_with_candidates()` 增量跳过已产候选报告，job 用**真实 ai_hub LLM**（`ai_hub-extract`，失败自动降级 mock）。**A2 脚本对齐**：`scripts/agent_{B,C,D,E}_extract.py` 改调既有 `event_technique_extract_service` 接口。**B1/B2 前端契约纠偏**：候选行字段 `candidate_id`→`id`、batch 响应读 `approved_count`/`skipped_count`（原 `approved`/`total` 恒 undefined）。**C1 语料补种**：migration `135_mp2_event_types_seed_bcde.sql` 补 B/C/D/E 6 类 event_types。**D 契约锁定**：端点 docstring 六→七、空态文案、`docs/UNIMPLEMENTED.md` 台账；**新建 `backend/tests/test_mp2_api_contract.py` 8 用例**锁死 approve 链 e2e（`etc_`/`etm_` 前缀 + 审计行）/低置信度 400/未知类型 404/重复 approve 409/驳回需 reason 422/batch 响应契约/11 类路由映射全覆盖/增量过滤。修复的静默漂移：`test_feature_gates` job 计数 58→59、前端 colocated 测试 mock 契约（Rule 9）。**架构数字**：59 jobs / 19 collectors / 101 routers / 161 services（仅 job +1，无新 router/service；7/7 文档已同步）。
- **2026-11-14 (v0.8.9 立项 · 主干流量专项草案)**: v0.8.8 质量版全阶段收口后立项（DEV-0365~0366 收尾 + 执行链全链勘察）。**输入**: 生产实测 v1_runs=0 / v1_artifacts=0 / v1_proposals=2 / v1_cases=6 全 open，勘察定性六断点（run 无推进器 / Action.start 单程票 / 三协议执行体悬空 / Case 运营型死锁 / 知识回流断头 / artifact_yield 口径 bug）。**方案**: R-1 人工回执通道（direct 执行体最小闭环）→ R-2 ExecutionPlan 边界协议（继承 P1-0 设计 §5.1，D1 裁决重新 grounded）→ R-3 pi 边界内执行（**原定 agent_bridge jsonl 路线，见 D3**）→ R-4 加固 → R-5 Case 关闭闭环 + 知识回流 glue → R-6 观测收口（artifact_yield 口径修复 + v1_run 事件 + M-9/M-10 观测窗）。30 天目标: runs ≥10 / artifacts ≥5 / 首个运营型 case 关闭 / 越界演练通过。**D1~D8 已裁决**（2026-11-14 owner 指令按推荐项定稿：P10 设计继承 / ExecutionPlan 另加三列 / pi 执行路线见 D3 / direct 人担保 / 只读类试点 / close 守卫 (d) 保留 / artifact_yield 口径修复 / SK-04 事件直连）。版本族文档 = `docs/v0.8.9/V0.8.9_PRD.md` + `V0.8.9_IMPLEMENTATION_PLAN.md`（约 20 commit，人工回执先行不依赖 AI 执行体）。
- **2026-11-16 (v0.8.9 P0~P5 全交付 · D3 改判 + L3 系统层落地)**: 主干流量专项 P0~P5 六个阶段共 18 commit 全交付（DEV-0367~0386）。**阶段账**: P0 执行链勘察（六断点 file:line 证据落档）→ P1 人工回执最小闭环（Run claim/start/finish/cancel 四端点 + Action 收口 + 四段指挥台接线；演练① 达成**首个 closed case**，G2 达成）→ P2 观测收口（artifact_yield 口径修复 `status='done'`→`outcome='done'`，活体 yield_ratio=**1.0**；观测窗 t0 = 2026-11-14）→ P3 边界协议（migration 136 加 executor/boundary_hash/execution_plan_json 三列 + ExecutionPlan schema/状态机 + ai_hub 起草 + 审批 API/UI；不变式 = **默认拒绝 + approve 即冻结 + 仅 queued/claimed 可操作**）→ P4 pi 执行（enforce 编译器 + 确定性 argv 执行体 + 终态回写/Artifact 自动登记；**`pi_executor_enabled` 默认关**，生产开启须 owner 授权）→ **P5 加固（L3 系统层）**。**D3 改判（偏差注② · owner 裁决 · 实施侧回写）**: pi 执行技术路线由「agent_bridge jsonl 派发」改为**确定性 argv 执行**——plan 已审批冻结，再让 LLM 转述命令等于重新引入自由度，与 R-3 冲突；argv 级执行可与白名单机械比对、可测可复现（确定性变换交 code 不交模型）。后果：L4 `agent_runs` 语义由「agent 会话」变为「逐命令 argv 记录」（`agent='pi-executor'`, `protocol='argv'`）；`agent_bridge` 仅保留 workspace 锁定根复用。**L3 系统层（P5 交付）**: macOS `sandbox-exec` per-plan profile（文件读写隔离 + 凭据载体 `.env`/`*.db` 禁读 + 出网全禁）+ ulimit（CPU/文件大小/文件数，经 exec launcher 施加，避开 `preexec_fn` 的 fork 死锁风险）+ `executor.boundary_violation` 告警入 `observability_alerts`（level=critical，按 run 去重 — 同一 run 合并防刷屏、跨 run 各自可见）；红线演练④ 6 步全达成（写越界/读凭据/出网/CPU 限额 SIGXCPU/总预算超时/基线正常）。**已知边界**: 仅 macOS 生效（非 macOS 降级为「仅 ulimit」，audit_log 留痕 `sandbox=unavailable`，不假装有沙箱）· Seatbelt 不支持 host 级出网白名单（`plan.network` 非空仍全禁，更严不放松）· `RLIMIT_AS` 内存上限 macOS 内核拒绝收紧（未实现）。**P6 Case 闭环 + 知识回流 / P7 收口（版本 0.8.9 + tag）待启动**；观测窗 t0 = 2026-11-14 → 2026-12-14，M-9/M-10 待满窗判定。
- **2026-11-17 (v0.8.9 P6 C6-2 交付 · 知识回流 glue 闭合 + 演练⑥ PASS)**: Case 闭环第二笔交付（DEV-0388），三处断点按 D8 裁决「事件直连」补齐。**① 生产者**: `CaseService.close_case` CAS 成功后发 `v1_case_closed`（outbox，失败只 debug 不阻断关闭）。**② 订阅**: 新建 `retrospective_service`——`OutboxDispatcher` 新增 `add_handler(event_type, handler)` 订阅钩子（广播后 `asyncio.to_thread` fire-and-forget，SSE 语义与 `delivered_at` 语义不变），handler 幂等（`ProposalRepo.exists_for_case`）→ `RunLedgerService.copilot_draft("report")` **仅起草**，人主律不破。**③ 回流**: `_materialize_artifact` 尾部补 `_materialize_knowledge_draft`——人批准提案 → Run done → `v1_knowledge` **draft**（report 无 `knowledge_kind` 时默认 `playbook`，body 由 summary + 经验教训 + 后续行动合成，evidence_refs 取 case 绑定材料，review_at=+90d）→ 走既有 `KnowledgeService.publish`（CAS + wiki-first）+ 复查/采用链；失败只 `logger.error`，不改 Run 终判。**演练⑥（隔离 DB/数据/临时 wiki）**: 关闭 → outbox 事件 1 条 → 提案 `draft` 延迟 **0.015s**（<30s 门槛）→ 人批准 → 知识 `draft`（kind=playbook）→ publish=published → `auto_recall_for_case` 同类召回命中；演练⑤ 四守卫 N1~N4 同脚本同时全过。**首跑失败留痕（未伪造通过）**: ② 首跑 `no retrospective proposal created` —— 根因是 `copilot_draft` 契约要求 case 有绑定证据材料，而演练⑤ 只把路径写进 judgment 的 `evidence_refs` 自由字符串；处置 = 主链补「绑定证据材料」真实前置（`v1_materials` + `v1_case_materials`），**不放宽产品契约**。**架构数字**: 56 jobs / 19 collectors / 99 routers / **155 services** / 67 core_routers（+1 service = retrospective）。**剩余**: P7 收口待观测窗（t0 = 2026-11-14 → 2026-12-14 满窗）——`backend/version.py` → 0.8.9 + CHANGELOG + tag `v0.8.9`。
- **2026-11-17 (v0.8.9 P7 收口 · 版本 0.8.9 置位 + Run 消费缺口闭合)**: P0~P6 七阶段 18 commit 全交付后进入收口。**① 版本单一真源** `backend/version.py::APP_VERSION` 0.8.8 → **0.8.9**（v0.8.9 段落说明 + 全链对齐：AGENTS.md 头部版本门 / CLAUDE.md / PROJECT.md / README.md 中英双语版本表与 main 分支动态 / `frontend/package.json` / `assets/readme/{hero,roadmap,architecture}.svg` / `docs/CHANGELOG.md` v0.8.9 条目）；`generate_meta.py --check` 版本一致性校验通过（56 jobs / 19 collectors / 99 routers / 155 services / 67 core_routers）。**② Run 消费缺口闭合**（v0.8.6 遗留六断点全部打通）：run 无推进器 → Run 四端点人工回执（claim/start/finish/cancel）；Action.start 单程票 → Action 收口端点 + 终态校验；三协议执行体悬空 → ExecutionPlan 边界协议（默认拒绝 + approve 即冻结）+ pi 确定性 argv 执行体；Case 运营型死锁 → 四守卫关闭（演练⑤ 反向取证 N1~N4 全拦）；知识回流断头 → `v1_case_closed` 事件直连 → 复盘提案 → 知识 draft → 发布 → 同类召回（演练⑥ PASS，latency 0.008~0.015s）；artifact_yield 口径 bug → 分母改 `outcome='done'`，活体 yield_ratio=**1.0**。**③ 30 天目标达成情况（如实分档）**：**G1 主干流量 ◐ 观测中** —— 活体 `v1_runs=4` / `v1_artifacts=3`（目标 runs ≥10 / artifacts ≥5），观测窗 t0=2026-11-14 → **2026-12-14 满窗后**判定，**不宣称达标**；**G2 Case 关闭 ✅**（首个运营型 case 真实关闭，四守卫全过）；**G3 执行体 ✅**（direct 人工回执全链 + pi 边界内执行 ≥1 条真实 Action，演练② artifact 落盘 sha256 == content_hash）；**G4 安全演练 ✅**（越界命令在 spawn 前被拦 `E_ARGV_NOT_ALLOWED`，演练③④ 通过，熔断未触发）；**G5 观测可信 ◐ 部分** —— 口径已修复 + run 事件已入 outbox（`v1_run` 12 条），但 M-9（七段 p95）/ M-10（埋点开销）需满窗数据。**④ 发布门结论**：tag `v0.8.9` **留待 owner 授权**（观测窗未满 + G1 计数未达）；本版先在 main 收口，README/CHANGELOG 如实标「tag 待 owner 打点」。**⑤ 遗留如实登记**：v0.8.8 发布门两项未闭项（M-4 包体 −1.8% 未达 −3% / T8 三主题人工走查）仍未闭，v0.8.9 不继承宣称。
- **2026-11-17 (v0.8.9 M-4 包体修复 · 关闭 v0.8.8 发布门门 13)**: v0.8.8 发布门遗留项「M-4 包体 ≤ 基线×0.97」在 v0.8.8 判 ❌（742,547 B，−1.8%），当时归因「R-15 四段指挥台新增量对冲删除量」——**该归因不完整**。实测产物构成后定位真因: **echarts 整包进 vendor chunk**（`echarts-for-react` 默认入口硬编码 `import * as echarts from 'echarts'` → gzip 384,512 B = 全包 52%），而全仓仅 3 处用图、实际只用 4 种 chart (gauge/graph/line/bar) + 4 个 component。此前多轮「删文件减包体」减的都是长尾（单组件几千字节），头部 384KB 从未被触碰。**修复走「修」不「改口径」路线**: 新建统一入口 `frontend/src/components/shared/EChart.tsx`（`echarts/core` + 按需 `use([...])`，引 `echarts-for-react/lib/core` —— echarts 官方 README「按需引入」组合），三处消费方改引（option/事件/样式逐字未动）+ `vite.config.ts` `manualChunks` pin 跟随；**未改 M-4 目标定义、未减任何业务能力面**。**实测**: 745,356 → **577,813 B**（75 产物 gzip 总和）= **−23.63%** vs 基线 756,187 B（目标 ≤733,501 B，余量 155,688 B）；vendor-echarts chunk 384,512 → 213,513 B。**防回归守卫**: echarts 对未注册 series 是 `console.error` + **静默跳过**（不抛异常 → 图表空白且零信号），故守卫改为捕获 `console.error` 断言三类生产 option 无缺件，并经**消融验证**（去掉 `GaugeChart` 注册 → 测试如期失败）；另建 `scripts/verify_echarts_bundle.mjs` 用真 Chromium 加载 `frontend/dist/` **生产产物**验三类图 canvas 真绘制（排除 tree-shaking 头号风险「build 通过但运行时白屏」）。**门禁**: tsc exit 0 / vitest 99 文件 **717 passed**（+4）/ build OK / 生产产物验证 PASS / `generate_meta --check` exit 0（架构数字未变）/ 零后端改动。**遗留如实登记**: ① echarts chunk 内仍含未用图表类型约 213KB gzip（桶文件 + echarts `sideEffects` 含 `lib/chart/*.js` → Rollup 摇不掉；再压需绕过公开 API 直引 `echarts/lib/chart/*/install.js`，非公开路径升级易碎，当前余量已远超目标故不做）② **T8 三主题人工走查仍未闭**（与 M-4 无关，仍待 owner 目视）。留档 = `docs/audit/V089_M4_BUNDLE_FIX_2026-11-17.md`。
- **2026-10-02 (v0.8.6-A · AI Native 修订，owner 定稿)**：0.8.6 实现路线由《[`docs/HOTSPOT_V0.8.6_AI_NATIVE_PRD.md`](HOTSPOT_V0.8.6_AI_NATIVE_PRD.md)》（draft4，11 章）取代本文件 2026-09-15 九章版之 §8 路线。要点：**换主干**（Run 证据账本：proposal→审批→Run→Artifact，Agent 产出提案、人负责审批）+ **F0 止血 14 项**（E1 档位 model 真生效/S1 鉴权全入口/S2 迁移器幂等/E19 warm 索引/E4 misfire/DEFAULT_SCORE 删除/E2 egress 全覆盖/E13 门禁策略统一等）+ **AI Native 四轴**（owner 全选：Agent 优先循环/模型驱动管线/全界面副驾/对话式命令栏）+ 0.8.7 候选表 9 项（C1 except 分级治理[高] 领衔）。量化目标 30 天：v1_runs 0→≥10、artifacts 0→≥5、signals 13→≥120、三类静默失败 100% 显式。裁决：D1 主干优先/D2 含执行+产物/D3 保守冻结/D4 维持中文/D5 先修竞态/D6 长期单用户/D7 全入口覆盖。输入=`docs/audit/FIRST_PRINCIPLES_REDESIGN_2026-10-02.md`（六根因/19 证据/S1-S3）+ 复审修正；留痕=`docs/audit/PRD_ALIGNMENT_AUDIT_2026-10-02.md`。
