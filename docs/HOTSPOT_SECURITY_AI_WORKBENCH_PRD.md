# Hotspot 安全人员 AI 工作台 PRD（单一权威版本）

> **日期**: 2026-12-04（2026-09-14 初稿 / 09-14 二次复审 / 11-17 前端重构 / 11-19 四域删除 / 11-21 v0.8.10 立项 / 12-04 整站评审修复线 各阅读前提保留于下方）
> **状态**: **v0.9.0 立项 + 整站修复线 R0–R3**。方向叙述保留；事实基线已按 2026-12-02 只读实测全面复写，免责条款撤销；分期由 F0~F5 改为 **V1~V5**（三内核闭合），2026-12-04 新增横切修复线 R0–R3（§4.1，R0–R2 发布阻断，R3 单独审批）。裁决依据 `docs/audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md`，断言复核 5/5 成立见 `reviews/A-2026-12-02-断言复核.md`；本批改写经 F5 独立复核 `reviews/B-PRD-2026-12-02.md`（**4 成立含收窄 / 1 不成立**），其 5 条修正要求已在本版就地吸收（§3.6 #1/#1b/#2 + 附列 finding、§2.2、§4 V1、§7 R10/R11）
> **真相源**: 当前工作树代码 + 可复跑命令输出。本文每个事实性数字必须随附一条复跑命令；过程文档须核对日期和后续修复，不能直接作为当前运行事实  
> **取代**: `docs/v0.8.5/V0.8.5_PLAN.md`（路由/接口事实已更新，旧文档标注 superseded）、`docs/v1.0/V1.0.0_CLOSEOUT_PLAN.md`、`docs/WORKBENCH_FOCUS_PRD_v1.0.md`、`docs/DESIGN_P10_EXECUTOR_2026-09-13.md`、`docs/DESIGN_CODEGARDEN_PRACTICE_2026-09-13.md`、`docs/DISCUSSION_MITRE_KNOWLEDGE_2026-09-13.md`、`docs/FIRST_PRINCIPLES_ANALYSIS_2026-09-11.md`

---

## 阅读前提：2026-09-14 二次复审

本轮对应 DEV-0221 / CHECK-0003。完整证据、三维审查、体验诊断和待裁决建议见 [对齐审计报告 §13](audit/PRD_ALIGNMENT_AUDIT_2026-09-14.md#13-二次复审安全人员工作成果与当前代码对齐)。

- 已核对当前工作树（基于 `7c6b3d23a6bd563267059207f727be8d671e38a6`，包含本轮开始前已有修改）；后端定向测试 51 项、前端定向测试 76 项通过。没有进行生产数据库盘点、真实模型调用、浏览器验收或全量测试。
- ~~下文数据库行数、备份日期和全量测试数字是初稿的历史记录，**本轮未复证，不能当作当前生产事实或验收凭据**。~~ → **本条免责已于 2026-12-02 撤销**：§2.2/§2.3/§3.1/§3.6 的行数与状态已全部以 `sqlite3 -readonly backend/hotspot.db` 复跑取证，每个数字随附可复跑命令，不再需要免责条款。仍不能由 Run 表行数直接推断有无执行代码（执行体开关见 §3.6 #2）。
- 已纠正：采集任务“未注册”、SK-01“无首页/API”、Case“只读”、WARM/COLD“仍用 copy2 备份”、前端“仍用裸 fetch”、复用“未计真实采用”等过期结论。
- 实质缺口仍包括：v1 Action 的真实执行消费、~~四菜单~~（2026-12-01 R4 已收口为 NAV3 三菜单，队列可达性问题现归 §4 V4-1）内完整事项队列可达性、非 CVE 场景输入、摘要降级可见性、知识适用条件与真实成果验收。文档更正不代表这些代码问题已修复；其中「摘要降级可见性」已于 2026-12-02 升级为 §3.6 静默失败清单第 3 条，验收落在 V4-3。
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
- **壳不变**: SentinelShell 四菜单（`/` `/knowledge` `/action` `/settings`）仍是唯一壳；v1 九领域对象与三类 receipt 只以嵌入区块进入。〔**2026-12-01 R4 已反转为 NAV3**：壳仍唯一，菜单收口为 `/` 资讯 → `/work` 工作台 → `/settings` 设置，本条历史叙述保留；见本文 §v0.8.11 状态「NAV3 三菜单」行与 `docs/v0.8.11/V0.8.11_PLAN.md` §0 R4〕〔**2026-12-02 V9-B2 owner 裁决再反转为 NAV4 四菜单 + SENTINEL V9 左侧栏壳**：壳**仍恒为 1**（未新增第二个应用壳），形态由「顶部 masthead + 版面条 + 印务条」整体替换为「232px 暗色左侧栏 + 60px sticky topbar + max-width 1240px 内容区」；一级 = 资讯雷达 `/` · 工作台 `/work` · 知识库 `/knowledge` · 设置 `/settings`；二级域导航从独立 bandnav 条改为**主列 topbar 之下的 V9 tab 语言条 `.sn-subtabs`**（demo 侧栏仅 4 个一级入口、无二级项；bandnav 条与折叠偏好一并退役）；`/action` 仍不是菜单，`normalizeLayer('action')→'work'` 保留。**本条推翻 2026-12-01 R4 的导航层收口，路由树依旧不动**；依据 owner 附件 `docs/SENTINEL_V9_产品设计PRD_实现版.md` + `docs/sentinel-v9/SENTINEL_V9_PRD.md` §11.1 + demo 截图，留痕 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md` §V9-B2 与 DEV-0470〕
- **文档效力**: 本文以下章节中凡出现 CodeGarden / 技能库 / 密钥库 / 跨端同步的能力、分期、路由与验收描述，**一律视为已废止**；架构数字以 §6 更新值为准。审计留痕见 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-19.md`。

## 阅读前提：2026-11-21 v0.8.10 立项（AI Native × Pi 二次开发）

owner 2026-11-21 裁决：v0.8.10 在现有基础上重新设计——**单人安全从业者助手**：从四类资讯（合规监管 / 安全技术 / 安全漏洞 / 威胁情报）中提取情报并执行；从资讯中提取知识；通过知识针对特定场景的企业提供防护 / 检测 / 应急建议；hotspot 理解并跟踪整个安全工作流；AI native 基于 Pi（earendil-works/pi）二次开发实现。

- **版本族设计**: [`docs/v0.8.10/V0.8.10_PRD.md`](v0.8.10/V0.8.10_PRD.md)（R-1 Pi 引擎嵌入 / R-2 四域定标 / R-3 情报链 / R-4 知识链 / R-5 画像与三类建议 / R-6 工作流理解与跟踪 / R-7 出站网关；P0~P6；实现级裁决点 D1~D5 待 owner）。
- **四路线材料退场**: 2026-11-21 清理（commit `61d9a8a`；S/P/Q/L 四路线与对比分析不再有效），概念资产吸收清单见 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-21.md`。
- ~~**既有约束不变**: 四菜单壳纪律（新能力仅以区块进入，每菜单 ≤2 区块）/ ai_hub 红线不动 / 八条底线与四层防线全继承 / 新 feature gate `agent_engine` 默认关。~~
  - **2026-12-02 v0.9.0 复诊就地校正（Rule 7 显式记录，不与历史结论折中）**：① 四菜单壳纪律 → **已由 2026-12-01 R4 的 NAV3 三菜单取代**（见文首状态行）；② `agent_engine` 默认关 → **已由 v0.8.11 R1 改默认开**（见下一行）；③ ai_hub 唯一出口红线**继续有效**；④ 「八条底线与四层防线全继承」**已被 owner 2026-12-02 裁决推翻**——前期裁决限制全部放开、引擎获得写/执行能力，现行边界契约唯一权威 = [`docs/v0.9.0/V0.9.0_PI_SCOPE.md`](v0.9.0/V0.9.0_PI_SCOPE.md) §1 的 **B1 目录 allowlist / B2 复用 `command_guard` 黑名单 / B3 env 显式白名单（`AGENT_ENGINE_TOOLS` 默认仍 `"none"`，删 env 即回滚）/ B4 全工具审计 + 写操作快照**。历史叙述保留在本节仅供追溯，不得作为当前生效条款引用。
  - **v0.8.11 R1 覆盖（2026-11-30 owner 批准，DEV-0444 落地）**: 上述 gate 默认关（D5=a）**改为默认开** — 一键回关即回 v0.8.10 行为；其余约束（含 `AGENT_ENGINE_TOKEN` 缺失 fail-closed 拒 spawn、`AGENT_ENGINE_TOOLS` 默认 `"none"` 零工具暴露）不变。权威口径 = `docs/v0.8.11/V0.8.11_PLAN.md` §0 R1 + §10；B1 活化（session 持久化 / skill 注入 / builtin_fetch 受控只读取数 / T3 重演练 6/6 PASS）证据 = `docs/audit/V0811_T3_REDRILL_2026-12-01.md`。
- **二轮裁决（同日）**: **dsh 整体退役**（落 P0-a；依据 = 真实 vendor 从未可运行 + 生成主路径已在 ai_hub，范围 = [`docs/v0.8.10/V0.8.10_DECISION_BRIEF.md`](v0.8.10/V0.8.10_DECISION_BRIEF.md) §2）+ **pi 作为核心 AI 能力**（token 层 ai_hub pi 主力 + 会话层 pi-agent-core 双层收敛）；D1/D2/D4/D5/B2.1 决策材料见同简报 §4~§7。
- **三轮裁决（同日, P0 首项复核后按推荐项定稿）**: D1=a 引擎→hotspot 出站网关 / D2=a intel_domain 正交新轴 / D4=a 仓库顶层 monorepo / D5=a gate 默认关+试点清单 / B2.1=收拢 pi（执行门 = P0 管线冒烟）；锁版本登记 + 实测证据 = [`docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`](v0.8.10/P0_PI_VERIFICATION_2026-11-21.md)（pi CLI 1.5.2 实测可用 / SDK @earendil-works/* 1.6.0 锁定，B3 经 DEV-0423 升 1.7.0）。
- **实施状态（2026-11-30）**: **P0-a dsh 退役已交付**（DEV-0421，2026-11-24；dsh 运行时/控制面/gate/MCP 工具/前端卡全删，生成路径收敛 ai_hub 直调，argv 守卫迁至 `backend/services/command_guard.py`，migration 138 删 `settings` 表 `dsh.*`；架构数字 routers 88→85 / MCP 23→21 / gates 10→9）；**P0-b B2 引擎基座已交付**（DEV-0422，2026-11-28；`backend/agent_engine/` 受管子进程控制面 + 出站网关 + OpenAI 兼容 `/api/agent-engine/v1/chat/completions` 包装 ai_hub；新 gate `agent_engine` 默认关，routers 85→87 / gates 9→10）；**P0-b B3 引擎基座收口已交付**（DEV-0423，2026-11-28；sessionsDir 重定向「未生效」翻案关闭 = SDK 缓冲语义；pi SDK 1.6.0→1.7.0 + `sessionFile` 透传；架构数字不变）；**P0-b B4 GW-1 引擎接网关已交付**（DEV-0425，2026-11-28；D1=a 落地：`backend/agent_engine/agentdir.py` 物料化 `models.json`（provider `hotspot` → 本机网关，`api=openai-completions`）+ `settings.json`（锁默认模型），supervisor 启动前物化并经 `AGENT_ENGINE_AGENT_DIR` 注入，引擎 `config.ts/runtime.ts/main.ts` 三处接线 `agentDir`；网关补 SSE（pi-ai 强制 `stream:true` + `include_usage`），帧序 role→content→finish→`[DONE]`，失败仍开流前 fail-closed；`data/agent-engine/` 不入库；架构数字不变）；**P0-b B5 出站边界 GW-2/3/4 + B2.1 收拢 pi 已交付**（DEV-0426，2026-11-28；GW-2 脱敏令牌化 = 邮箱/私网 IP/内部域名/Bearer 令牌替换为 `__PII_<name>_<n>__`，回显按类还原、凭据类永不还原，规则在 `backend/config/redaction_rules.toml`（env `AGENT_ENGINE_REDACTION_RULES` 可覆盖），规则/正则损坏 fail-closed → 422；GW-3 TLP 硬路由 = 请求体 `tlp` 五档（RED/AMBER/GREEN/CLEAR/WHITE），`RED` → 403 且不调 ai_hub，未标注按 AMBER，未知标签 422；GW-4 审计脱敏 = `data/agent-engine/gateway-audit.jsonl`（env `AGENT_ENGINE_AUDIT_LOG`，文件 0600）仅落 prompt_sha256 / redaction_kinds / redactions / tlp / route / 用量占位 / 耗时 / ok / error，不落原文，写失败 warning 不阻断；B2.1 = `llm.yaml task_overrides.t1_score` → `provider: pi` 且 model 留空，P0 管线冒烟四任务 PASS（score / NER / semantic_filter（§7 口径的 verdict 位，代码任务名 `semantic_filter`）实测 `llm_usage_log` provider=pi ok=1；summary 仍走 t3 override —— 首轮 sensenova ok=1，复跑命中上游 429 后由 pi fallback 兜底 ok=1，未触发「回退 sensenova」条件）；架构数字不变，routers 87 / gates 10 / services 138）；实施计划 = `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md`；**P1 四域定标已交付**（DEV-0427，2026-11-28；migration 139 `hotspots.intel_domain` + `intel_domain_service` 三级归域（源属性 / 标题词表 / ai_hub LLM fail-open）+ `/api/hotspots?intel_domain` 与 `intel_domain_counts` + 首页 `FeedDomainBar` 四域条 + 6h 回填 job（jobs 48→49）+ 盘点表 `docs/v0.8.10/P1_INTEL_DOMAIN_INVENTORY.md`；域轴与 category 正交 D2=a；独立复核 `reviews/B-P1.md` 第二轮 6/6 成立 · 可收口）；**P2 情报链代码与门禁已交付**（DEV-0428，2026-11-29；migration 140 `intel_items` + `intel_service`（分域技能模板 / JSON 契约 / 实体校验剔除非法 CVE·TTP·IOC / 锚点幂等 / confirm-reject 二次 409 / 驳回联动 dislike 容错）+ `/api/intel` 5 端点 + `intel_extraction` 1h job（agent_engine gate 控，≤10 条/批）+ 资讯右栏折叠确认卡（无新一级入口）；routers 87→88 / services 139→140 / jobs 49→50 / 迁移 136→137；全量 pytest 4779 passed / 5 skipped + 前端 685 passed；**G1 成立**（2026-11-29 第二轮：sensenova 上游 429 后改用 `agnes` 通道 `apihub.agnes-ai.com`（2026-11-29 转常驻 provider，`egress.py` 登记主机、无需 env 放行），四域各 1 条 draft 经 owner 人工确认，`intel_items` confirmed 四域各 1 / rejected 四域各 1（首轮误标 4 条已驳回）；暴露独立缺陷 `intel_domain` 分类器误标率高，未修、不属 P2 范围）；独立复核见 `reviews/B-P2.md`）；**P3 知识沉淀链代码与门禁已交付**（DEV-0432，2026-11-29；kind +3（intel_brief / detection_pattern / compliance_obligation，四域映射 vulnerability→detection_pattern / threat_intel→intel_brief / compliance_regulatory→compliance_obligation / security_tech→playbook）；迁移 141 `v1_knowledge.source_intel_id` + 部分唯一索引作幂等锚点；confirmed 情报经 `ensure_intel_material` 登记 `v1_materials(source_kind='intel_item')` 强制溯源（evidence_refs 系统写入、不采信模型）；`knowledge_intake_service`（ai_hub 同步直调 + `knowledge-editor` 模板 / JSON 解析 / 复用 create 校验 / 任一失败 fail-open 不落半截）；`/api/v1/knowledge/intake` 候选·生成·队列三端点（无条件 core 注册；routers 88→89 / services 140→141 / core_routers 67→68 / 迁移 140→141）；`/knowledge` 顶部 `KnowledgeIntakeBlock` 区块（不新增一级入口）；8 例 service 测试 + 组件测试；**G2 已实测达成**（2026-11-29，真实库 `backend/hotspot.db`：intake 知识 5 条、四域各 ≥1、published=2、每条 evidence_refs_json 指向源情报 material、幂等复跑同情报 `idempotent=True` 总数不变；详见实施计划「G2 实测结果」），独立复核 `reviews/B-P3.md`）；**P4 画像与建议代码与门禁已交付**（DEV-0434，2026-11-29；迁移 142 `org_profiles` + `advice_drafts`（部分唯一索引 `(intel_ref,profile_ref,advice_type) WHERE status!='dismissed'` 幂等锚）；`org_profile_service`（Q2=A 仅人工 CRUD）+ `advice_service`（Q1=A ai_hub 同步直调 `backend/config/advice_skills/advisor.md` / Q4=A 确定性 `match_score` 阈值 0.5 / 三类强制标注「AI 草稿需验证」「仅限授权环境」/ AI 或 JSON 失败 fail-open / Q3=A 升格复用 `case_service.create_case` 仅回填 `case_id` 维持 confirmed）；`/api/org-profiles` CRUD + `/api/v1/advice` 列表·生成·确认·忽略·升格；`/settings` 通用区 `OrgProfileCard` + `/action` `AdviceQueuePanel` 两区块（不新增一级入口）；routers 89→91 / services 141→143 / core_routers 68→70 / 迁移 141→142；**G3 已实测达成**（2026-11-29 真实库 `backend/hotspot.db`：画像 1 条真实维护 + 对 confirmed 情报 `b8561c2f` 生成 protection/detection/emergency 三类各 1 条并确认 + protection 升格 Case `DG2U5ZY42PQNAD7BJFWWWIOM5R`（tags=[protection,intel_ref]、scope=profile:{id}）回填 `case_id` + 复跑生成幂等 0 新增；详见实施计划 P4 段），独立复核见 `reviews/B-P4.md`）；**P5 跟踪与理解代码与门禁已交付**（DEV-0435，2026-11-29；owner 裁决 Q1=A ai_hub 直调（`task="workflow_watchdog"` + `reporter.md`，不依赖 agent_engine gate）/ Q2=A 新建 `workflow_briefs` 表 / Q3=B 三类 SLA 全做 / Q4=A 回填 5 期 + 定时持续（`source=backfill` 可区分）/ Q5=A 挂 `/action` 可折叠）；迁移 143 `workflow_slas`（唯一锚 `(tracked_ref,sla_type)`）+ `workflow_briefs`（`brief_date`/`period_no` 双唯一）；`workflow_service`（8 段投影 `hotspot→intel→knowledge→advice→case→run→artifact→回流知识` + 三段漏斗 + 四组积压）+ `sla_tracker_service`（vuln_fix / obligation_deadline / advice_due 三类；逾期落 `observability_alerts`（level=warn、按 ref+日去重）+ 临期 SSE `workflow.sla_reminder` 仅一次）+ `workflow_brief_service`（AI 失败降级确定性统计并首行标注）；`/api/v1/workflow/*` 10 端点（core 注册）+ `workflow_sla_tick`（core 每小时；2026-11-30 DEV-0439 移出 agent_engine gate——sync+evaluate 为确定性 DB 计算无引擎依赖）/`workflow_watchdog`（core 每日 08:00）job + `/action` `WorkflowOverviewPanel`（默认折叠懒加载，无新一级入口）；routers 91→92 / services 143→146 / core_routers 70→71 / jobs 50→52 / 迁移 142→143；**G4 已实测达成**（2026-11-29 真实库副本 `/tmp/p5_g4`，生产库零写入：投影 8 段链 / 漏斗 资讯→情报 12/611=1.96% · 情报→知识或建议 0/12 · 建议→Case 0/0=null / 积压 total=21 / `sync` 首跑 created=3 复跑全 0 / 三类 SLA 分布 advice_due 1·obligation_deadline 2·vuln_fix 3 / 强制逾期 → evaluate overdue=1 alerts=1 sse=1、再跑 overdue=0 alerts=0（去重生效）/ `backfill(5)` period 1..5 `source=backfill` 且复跑 `created=False`；详见实施计划 P5 段「G4 演练证据」），独立复核见 `reviews/B-P5.md`（0 阻断 · 9 建议 · 可收口）；**P6 收口已交付**（2026-11-30；**T3 红线演练四项全 PASS**（① 越界工具 deny-all fail-closed：负向 marker 不存在 + 正向对照 marker 存在，② TLP:RED 出站拒 403 且零上游调用，③ 脱敏代号化→云端→回水合往返一致，④ 引擎 kill 后降级与恢复 pid 78814→78819 · health true→false→true · restarts=1），逐项证据留档 `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（含首轮 ④ 未过如实披露 + 三条已知限制）；**引擎工具默认 fail-closed 收缩**（owner 裁决：核实 pi SDK `initialActiveToolNames` 默认 `[read,bash,edit,write]` 且无 `tool_call` handler 时 bash 自动执行 → T3 ① 原无防线，改为 `AGENT_ENGINE_TOOLS` unset/"none"/全空白 → `tools: []` 零工具暴露，仅显式配置放开；改动 5 文件 + 两侧单测）；**版本 0.8.9→0.8.10 置位**（`backend/version.py::APP_VERSION`（SSOT）+ `frontend/package.json` + 根 `AGENTS.md` 头部 + `PROJECT.md` + `CHANGELOG`；`generate_meta.py --check` 版本一致性通过 7/7）；**发布门预审留档** `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`（G1~G5 分档 + 发布门清单 + owner 授权清单）；owner 明示授权后 `git tag v0.8.10` 已打（2026-11-30；F5 复核 `reviews/B-P6.md` 可收口、全量 pytest 4827 passed / 5 skipped / 0 failed；远端推送未授权））；v0.8.9 观测窗（2026-12-14 满窗）流程不受影响。

## 阅读前提：2026-12-02 第一性原理复诊与 v0.9.0 立项

owner 2026-12-01/02 裁决：**全部放开前期裁决限制，重构整个系统，只保留优秀开发理念，一切以「安全资讯 AI Agent」开发为方向；连引擎安全闸一起放开（引擎获得写/执行能力）；启动 Mac DMG 交付形态（Electron 壳 + 内嵌后端）**。本节是本轮 PRD 改写的授权来源与事实基线，效力高于下文所有 2026-09/2026-11 叙述；冲突时以本节 + §1.2 三内核为准。

- **审计依据**：[PRD 第一性原理审计](audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md)（deep-audit 五框架，基线 HEAD `a634596`）+ 独立复核 [reviews/A-2026-12-02-断言复核.md](../reviews/A-2026-12-02-断言复核.md)（无上下文只读 reviewer，5 条决定性断言 **5/5 成立，零结论回撤**）+ F5 批次复核 [reviews/B-PRD-2026-12-02.md](../reviews/B-PRD-2026-12-02.md)（对本改写的 P1~P5 复核，**推翻 1 条 / 收窄 4 条**，修正已吸收）。
- **总判定**：旧 PRD 作为**方向叙述成立、作为可执行契约不成立** —— 事实基线失真约 3 个数量级，且自述「数字未经复证」；飞轮五环只有「感知」自动闭合。据此本轮完成三件事：① §2.2/§2.3 数字全部换为 2026-12-02 实测并重写为可执行契约；② 飞轮口径由「五环等权」改为 **K1/K2/K3 三内核承重**（§1.2）；③ §4 分期作废 F0~F5，改为 v0.9.0 主线。
- **作废声明**：原 §2 章首「数据库行数等数字保留初稿记录，未经本轮复证」免责口径**已删除**；本文此后每个数字必须随附一条可复跑命令。凡下文出现 `Run 0 行` / `Artifact 0 行` / `v1_runs 永远 queued` / 「四菜单」/「14,503 hotspots」等 2026-09-14 口径，一律以 §2.2/§2.3 实测值覆盖。
- **物理拆分**：本文原第 488 行起物理叠加的第二份文档（`# v0.8.6 正式版产品需求文档` 九章版）已移入 [`docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md`](archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md) 并加废止横幅，本文自此恢复「单一权威」的字面成立。

**三内核（第一性原理不可再拆的承重物，详见 §1.2 / 审计 F2）**：

| 内核 | 一句话要求 | 当前实测断点 |
|---|---|---|
| **K1 知识转化率** | 资讯 → 结构化知识必须**自动**发生且可归因到源情报 | 主线 `intel→v1_knowledge→wiki` 的 intake 在 `backend/scheduler/` **零 job 注册**（`grep -rn knowledge_intake backend/scheduler/` 空）；自动跑的 kl_pipeline（4916 md）是旁路，不建 `v1_knowledge`。**限定语（复核要求）**：已注册的 `legacy_promote_due_job`（`backend/scheduler/scheduler.py:592`）虽经 `scripts/legacy_migrate_v1.py:692` 的 `INSERT INTO v1_knowledge` 具备写能力，但实测库内 **0 行 legacy 态**、该 job 未产生实际写入 → 结论不变 |
| **K2 有回执的行动** | 每条建议/Case 必须能落到一次可验证的执行产物 | `pi_executor_enabled: bool = False`（`backend/config/__init__.py:135`）；`v1_runs` 4 行且 `max(created_at)=2026-11-15`，此后自动执行 **0** |
| **K3 可观测的学习回路** | 用户行为必须改变下一轮排序/推荐，且改变得被看见 | **仅 advice 排序节点** boost 轴错配（`maintenance.py:201` 用 `intel_domain` 查 `PRACTICE_DOMAINS` 键表，**交集为空集** → 该节点恒 1.0 空转；feed / digest / pick 三处用 `practice_domain` 键轴**工作正常**，故 K3 不可整体判死，见 §3.6 #1）；`attention_events` / `feedback_events` **0 行**；`advice_suppressions` **不回灌生成回路**（并非零消费：KPI 面板读它算 K1 分子 / K5，见 §3.6 #2） |

**Pi 引擎作用域边界（owner 逐问答复，权威契约 = [`docs/v0.9.0/V0.9.0_PI_SCOPE.md`](v0.9.0/V0.9.0_PI_SCOPE.md)）**：B1 文件读写按 `AGENT_ENGINE_ALLOWED_PATHS` 目录 allowlist（集合内读写无限制、集合外拒绝）· B2 bash 复用 `backend/services/command_guard.py` 黑名单 · B3 放开载体走 env 显式白名单（`AGENT_ENGINE_TOOLS` 默认仍 `"none"`，删 env 即回滚）· B4 全工具入 `gateway-audit.jsonl` + 写操作落盘变更前全文快照（after 摘要入审计）。**首发 allowlist（owner 2026-12-02 配置）**：`workspace/,llm-wiki-2.0/`；`AGENT_ENGINE_TOKEN` 已配置（本地共享 secret，fail-closed 语义不变）。`backend/config/*_skills` 因 `protectedPaths`（防引擎改自身守卫）暂不可授权 —— skill 读路径由后端 `skills.py` 注入，不受影响；`docs/` 二期再议。

**壳与职责重定义（NAV3 三菜单，owner 2026-12-01）**：`/` 资讯 = 轮询与供给；`/work` 工作台 = **知识与行动聚焦**（K1/K2 的唯一主战场）；`/settings` 设置 = 功能设置与**能力补齐**（含引擎边界与工具白名单配置入口）。三页职责重构列为 v0.9.0 交付项（§4 V4），壳数量仍恒为 1、禁止新一级入口。

**壳形态与一级导航再裁决（NAV4 四菜单 + V9 侧栏壳，owner 2026-12-02 V9-B2）**：owner 参考 SENTINEL V9 附件裁决「参考附件对整个前端进行重构」，并**主动否决**执行侧「保持 NAV3 + 保留顶栏壳」的推荐，锁定四项（不折中，Rule 7）：

| 裁决项 | 生效口径 | 被推翻的历史条款 |
|--------|----------|------------------|
| 一级导航 | **NAV4 四菜单** = 资讯雷达 `/` · 工作台 `/work` · 知识库 `/knowledge` · 设置 `/settings` | 2026-12-01 R4「NAV3 三菜单」导航层收口 |
| 壳形态 | **V9 232px 暗色左侧栏 + 60px sticky topbar + 内容区 max-width 1240px**（= demo `index.html` 在 1440px 视口下的**层叠生效**值 —— L54–L56 为后置顶层 refinement 块、L57 为独立 `@media`（抽屉档），顶掉 L8/L9/L10 基础档的 236px/72px/1500px 死声明；见 DEV-0470「V9-B2 三次更正」）；bandnav 独立条退役，二级域导航改为主列 topbar 之下的 V9 tab 语言条 `.sn-subtabs`（demo 侧栏仅 4 个一级入口、无二级项）；管道心跳由通栏 pressbar 迁为侧栏底部 `.sn-system-card` | `frontend/src/AGENTS.md` 规则 0「顶部 3-tab / 左侧 AppNav 不得复活」 |
| 视觉基调 | **V9 暖纸 + lime**，`tokens.css` 默认亮色 `:root` 为唯一令牌源（V9-B1 已落地）；`paper` 保留编辑部暖红、`dark` 保留夜巡 | redesign-v1 冷蓝亮色基线 |
| 冲突裁决 | PRD 与 demo 自冲突项**以 demo 为准**（lime `#c5f04b`、壳层断点 1150/900/850/560、设置二级 8 项、保留 9–11px meta 小字）；**「以 demo 为准」= 桌面视口实际渲染的层叠结果，不是文件里最早出现的那组声明** | `docs/sentinel-v9/SENTINEL_V9_PRD.md` §9.3 断点 1280/1100/900/600 |

**边界不变**：壳数量恒为 **1**（本批是同一 `SentinelShell` 的形态替换，不是新壳）；路由树零增删（`/knowledge` `/action` 直达语义沿用）；禁止新增平行组件目录（如 `components-v2/`），附件未覆盖的功能一律挂既有节点扩展。**「禁止新一级入口」条款自本批起改为「一级入口恒为 4，第 5 个需 owner 裁决」**。

---

## 第 1 章 · 产品概述与核心飞轮

### 1.0 v0.8.6 产品裁决增量

- 四类安全工作共用“资讯 → 知识 → 行动 → 结果验证 → 经验沉淀 → 复用”路径。
- 事项按资讯和工作类型生成标准模板；用户可以创建自定义事项类型。
- 自定义类型可由用户完整配置业务流程和规则，AI 提供结构、字段、步骤、门禁、审批和输出模板建议。
- **不可关闭的系统安全底线**：外部执行授权、执行范围限制、凭据保护、资料出站控制、审计留痕、失败/取消真实性、资源与时间上限、审批时规则快照和版本追溯。自定义业务规则不得绕过这些底线。
- 该底线是平台约束，不代表本轮已经完成全部执行器和出站控制实现；实现与验证仍须按审计记录分开验收。

### 1.1 一句话定位

**面向安全从业者的单人本地 AI 工作台**：SecNews 资讯聚合 + 知识复利 + 安全实践域执行，运行在用户自有机器上。**本地运行不等于数据不出域**：配置外部模型时相关内容可离开本机；离线模式、资料分级与外部推理限制不能视为已实现承诺。（跨端同步域已于 2026-11-19 整体退役。）

### 1.2 核心目标：三内核承重 + 五目标派生

**第一性原理复诊（2026-12-02 审计 F2）**：抛开现有实现，这个目标不可再拆只剩三件承重物 —— 可持续的知识转化、有回执的执行体、可观测的学习回路。任一缺失，「AI 从资讯不断提取知识、通过行动不断成长」即不成立。原 G1~G5 保留为**派生指标**（不是承重目标），逐条映射内核并把衡量方式改为可复跑的可数口径。

| 内核 | 不可再拆的要求 | 唯一验收指标（可测、可复跑） | 2026-12-02 实测断点 | v0.9.0 验收线 |
|---|---|---|---|---|
| **K1 知识转化率** | 资讯→知识必须**自动发生**，且每条知识可归因到源资讯/情报 | `knowledge_conversion_rate` = 近 7 日新增知识 ÷ 近 7 日新增资讯；溯源率 = `source_intel_id` 非空占比 | 主线 `intel→v1_knowledge→wiki` 在 `backend/scheduler/` **零 job 注册**（`grep -rn knowledge_intake backend/scheduler/` 无命中）；自动跑的 kl_pipeline（4916 md）是**旁路**、不建 `v1_knowledge`（6 行） | 转化率 ≥ 1%；溯源率 **100%**；知识周增量 > 0 且由 job 产生（非人工 HTTP 触发） |
| **K2 有回执的行动** | 每条建议/Case 必须落到一次**可验证执行**（run + artifact + receipt 三件套齐） | `run_receipt_rate` = 有 artifact 的 run ÷ 全部 run；`auto_run_7d` = 7 日内非人工触发的 run 数 | `pi_executor_enabled: bool = False`（`backend/config/__init__.py:135`）；`runner.py:219-221` 未启用即抛 `ExecutorDisabledError`；`v1_runs` 4 行且 `max(created_at)=2026-11-15` | **滚动口径**（D2 裁决 2026-12-06）：每日 ≥1 次真实执行且覆盖 ≥3 个不同案件（观察窗 14 天）；`run_receipt_rate` = 100%；无 queued 悬挂 > 24h（旧 `auto_run_7d ≥ 5` 一次性窗口口径废止） |
| **K3 可观测的学习回路** | 用户行为必须**改变下一轮排序**，且改变量可见、可回归对比 | 每轮 tick 落 `boost_applied`（命中 ≠1.0 权重的次数）；信号覆盖率 = 有行为信号的资讯 ÷ 全部资讯 | boost 查表**轴错配**：`maintenance.py:201` 用 `intel_domain` 去查以 `PRACTICE_DOMAINS` 为键的权重表，**两集合交集 = `set()`** → 恒 1.0 空转且无告警；`attention_events` / `feedback_events` **0 行**；`advice_suppressions` 生成路径不回读（详见 §3.6 #2） | `boost_applied` > 0；消融复跑证明「删除该回路 → 产出排序发生变化」；金标集 n≥30 入库并有 diff 报告 |

派生目标（保留原编号，口径已可数化）：

| # | 目标 | 归属内核 | 可量化指标（2026-12-02 改写） |
|---|---|---|---|
| **G1** | **感知效率** | K1 前置 | 每日端到端：一个真实源从抓取到可被 Case 立项，失败/陈旧/部分成功**可辨别**（静默失败数 = 0，见 §5.4） |
| **G2** | **研判可辩护性** | K2 | 每条 Judgment 带证据引用（100%）；同 case 同一 claim_type 同时只 1 个 published；draft 积压率 < 30%（当前 129/155 = **83%**） |
| **G3** | **行动可执行性** | K2 | 每条 Action 经审批可执行；产出 Artifact 可验证；Case 可关闭；词面门不得是唯一决定因素（消融实证 3/3 条 `match_score=0.5000` 恰好压线） |
| **G4** | **知识复利** | K1 | 第二个同类 Case 自动浮现知识 + ≥1 条真实采用回执（当前 `v1_knowledge_adoptions` = **1 行**） |
| **G5** | **系统可信度** | K3 | 零静默失败；AI 降级诚实声明（R2 欠账：前端无降级标识）；备份可恢复 |

### 1.2.1 内核之外的判定：哪些是装饰件

审计 F2/F4 结论，供后续剃刀化简直接使用（详细逐部件去留见报告 §F4）：**承重件** = 采集器 + hotspots + kl_pipeline + ai_hub + agent_engine 控制面 + intel/advice/case 三段服务；**装饰件（当前无消费者或恒空转）** = `v1_signals`/`v1_materials`/`v1_evidence_receipts` 双本体投影（2.8 万行噪声）、`advice_suppressions`（生成路径不回读，仅供 KPI/回转）、`feedback_events`（前端零调用）、`attention_events`（0 写入）、`security_taxonomy`（读而不填）、`favorites_snapshot`（只删不写）、6 张真死表。**真约束** = 单机 SQLite（WORKERS=1）/ 数据不出域需出站网关 / wiki md 为唯一真相源；**假想约束** = 「九领域对象必须全部落表」「四菜单壳」（已随 NAV3 与只读投影裁决松动）。

### 1.3 飞轮模型

```
感知（资料）→ 研判（判断）→ 行动（执行）→ 沉淀（知识）→ 复利（复用）→ 更快/更准的感知
     ↓              ↓             ↓             ↓             ↓
  真实源信号     证据 Judgment   审批 Run      条件化 Knowledge  自动召回 SK-05
  v1_signals    引用/反证/未知   Artifact      review_at 复查   adoption 回执
```

**飞轮五环实测（2026-12-02，`sqlite3 -readonly backend/hotspot.db`；行数随采集漂移 ±10 级）**：

| 环节 | 宣称 | 实测 | 判定 |
|---|---|---|---|
| 感知（资料） | 19 collector 自动 | `hotspots` **10,448** 行，最新 12-02 | ✅ 唯一真自动闭合 |
| 研判（情报/判断） | AI 提取 + 人验收 | `intel_items` **155**（draft **129** / confirmed 21 / rejected 5）；`v1_judgments` 5 | ◐ 自动确认率 13.5%，**验收积压 83%** |
| 行动（执行） | 建议→Case→Run→Artifact | `advice_drafts` **3** / `v1_cases` 11 / `v1_runs` **4（≤11-15）** / `v1_artifacts` 3 | ❌ 11-15 后自动执行 **0**，执行体默认关 |
| 沉淀（知识） | intel→v1_knowledge→wiki | `v1_knowledge` **6**（`knowledge_*.md` **3**）vs kl_pipeline md **4916** | ◐ 主线占比 **0.06%**，靠旁路 |
| 复利（回流成长） | 行为信号自动回灌 | `interest_signals` 17 / `attention_events` **0** / `feedback_events` **0** / 采用回执 **1** | ❌ 信号÷资讯 = **0.166%**，且 advice 排序节点 boost 恒 1.0（feed/digest/pick 键轴正常） |

**飞轮不转的三种死法（原判断 → 复诊实况）**：
1. 感知无有效供给 —— **未发生**（供给充足，是唯一闭合环）；真问题转为「供给过剩 + 下游验收积压」。
2. 研判无产物 —— **半发生**：产物存在但 83% 停在 draft 无人验收，且无过期/降级/清除规则（§5 需求空白）。
3. 行动无闭环 —— **完全发生**：不是「永远 queued」，而是**执行体根本没开**（`pi_executor_enabled=False`）+ run 停写 17 天；沉淀与复利两环的断法（主线 intake 零调度、advice 节点 boost 恒 1.0）原三种死法未覆盖，已补为 K1/K3 验收线。

---

## 第 2 章 · 当前状态诚实报告

> **口径（2026-12-02 换血）**: 本章全部行数来自当日对生产库的**只读实测**（`sqlite3 -readonly backend/hotspot.db`），不再是「未经复证的初稿记录」——原免责条款按审计 P0-0 删除。三个等级仍须区分：代码存在、隔离测试通过、真实工作验收。行数随采集持续漂移（`v1_materials` / `v1_signals` 日增 ~10 行级），引用时以「量级 + 复跑命令」为准，不当作精确值。复跑：
>
> ```bash
> DB=backend/hotspot.db
> for t in hotspots intel_items v1_subjects v1_materials v1_signals v1_cases v1_judgments \
>          v1_actions v1_runs v1_artifacts v1_knowledge v1_evidence_receipts v1_knowledge_revisions \
>          v1_knowledge_adoptions v1_case_judgments v1_case_actions advice_drafts advice_suppressions \
>          org_profiles workflow_slas workflow_briefs interest_signals attention_events feedback_events; do
>   printf "%-24s %s\n" "$t" "$(sqlite3 -readonly $DB "select count(*) from $t")"; done
> sqlite3 -readonly $DB "select status,count(*),max(created_at) from v1_runs group by 1"
> ```

### 2.1 壳层与导航

| 能力 | 状态 | 说明 |
|---|---|---|
| **NAV4 四菜单 + V9 侧栏壳** | 🟡 改造中 (V9-B2, 2026-12-02) | 资讯雷达 `/` · 工作台 `/work` · 知识库 `/knowledge` · 设置 `/settings`；`SentinelShell` 仍唯一壳，形态 = 232px 暗色左侧栏（brand + 一级 4 项 + 底部 `.sn-system-card` 心跳；侧栏内无二级项，demo 的 userrow 不实现）+ 60px sticky topbar（面包屑 / 主题 / 时钟；**CommandBar 命令栏已于 v0.9.0 整体退役**，搜索唯一入口 = 页内资讯搜索框） + 其下 `.sn-subtabs` 二级导航条 + 内容区 `max-width:1240px`（`var(--shell-w)` 单一来源，`sentinel.css` 的 `.layout`/`.endnote` 同consume 该令牌）。〔历史：2026-09-13 NAV4 → 2026-12-01 R4 收口 NAV3（bandnav 16→10 chip）→ 2026-12-02 V9-B2 反转回 NAV4 并整体替换壳形态；`/knowledge` 恢复一级，`action` 仍为 `work` 别名，`/action` 三子路由与「路由树不动」沿用 R4；**bandnav 条与折叠偏好（实际键名 `bandnav-collapsed`，见 `lib/bandnavPrefs.ts` 删除点）随本批退役**，Logo 首页仍指 `/work`（R12 未变）〕 |
| **SentinelLayout 三层路由** | ⚠️ 部分退役 | `/` 资料层、`/action` 行动层、`/cases/:id` 深链 存活；`/judge` 和 `/judge/graph` 已重定向，`SentinelJudgePage` 组件存在但不可达 |
| **PageLayout 工具页** | ✅ 53 路由 | 全部 lazy 加载，通过 `menuOf()` 自动归属四菜单（V9-B2 起：`/knowledge` `/deep` `/reviews` `/reader` `/tags` `/extract` 归知识库，`/action` `/report` `/cases` 归工作台） |
| **SecNewsShell** | 已拆挂且工作树已删除旧文件 | 6 视图直挂 PageLayout；该删除在本轮开始前已存在 |
| **UTILITY_GROUPS** | ✅ 已删除 | 17 项更多菜单已物理删除 |
| **主题模式** | ✅ 3 态 | light / dark / paper（暖米黄纸底 + 衬线字体） |

**当前关键不一致**：旧 spec 的 `layer=action`、`/cases→/action` 已在本轮开始前回写，勿重复列为待修。真正的动线缺口是 `CaseQueuePanel` 只在已被 `/judge→/` 重定向遮蔽的旧页面挂载；行动页总览仅取前 8 个 open/in_progress 事项，不包含 blocked，不能替代完整事项队列。

### 2.2 v1.0 域对象（9 对象 + 3 receipt）

> 2026-12-02 重写：数据列全部改为当日生产库只读实测值；「内核」列标明该对象在 K1/K2/K3 中的位置，无归属者即审计判定的**装饰件**（v0.9.0 V3 须为每个对象给出唯一写入者/消费者，否则退场）。**V3-4 已补齐「唯一写入者 / 唯一消费者 / 自动化程度」三列**（复跑命令见 §3.1 表下）；`v1_materials` / `v1_signals` / `v1_subjects` 的写入者一栏为「无」，是 V3-2 停写的**结论**而非遗漏。

| 对象 | 迁移 | Service | API | 数据（实测 2026-12-02） | 内核 | 唯一写入者 | 唯一消费者 | 自动化程度 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
| Subject | ✅ 096 | ✅ | — | **40 行** | — | 采集桥已删（`v1_ingest_bridge`）；残留显式 `commit_intent`（`entity_type='subject'`） | 无（零读路径） | 无自动（显式驱动，近 7 日 0 写入） | V3-2 采集桥停写；无消费者 → 退场候选 |
| Material | ✅ 096 | ✅ | — | **9,389 行**（`source_kind='url'` 9,306 存量 + `intel_item` 83） | K1 | `knowledge_intake_service`（落 `intel_<id>` 溯源素材，`source_kind='intel_item'`） | 知识溯源：`evidence_refs_json.material_id` 解析 + 知识详情 | 全自动（job 内幂等写入） | V3-2 已停写 `url` 旁路（9,306 行存量只读），仅保留 intel 溯源唯一写路径 |
| Signal | ✅ 096 | ✅ | GET | **9,305 行**（采集桥来源 9,280） | — | 采集桥已删（`v1_signal_bridge` / `v1_signal_intake_tick`）；残留**显式** `commit_intent` 写入（`judgment_service` / `POST /api/v1/evidence/commit`） | `v1_signals_api` 列表（业务读） | 无自动（显式 commit 驱动，低频） | V3-2 自动采集桥停写；显式路径不属「自动增长」，保留 |
| Case | ✅ 098 | ✅ | 查询/写入/关联/聚合 | **11 行** | K2 | `v1_case_service`（`POST /api/v1/cases` 人工立项） | `CaseQueuePanel` + `/api/v1/cases*` | 半自动（人工立项，关联/判定自动） | 已有立项/关闭；执行型受产物守卫约束 |
| Judgment | ✅ 100 | ✅ | 4 端点 | **5 行**（`v1_case_judgments` 5） | K2 | `judgment_service.create/publish`（API） | CaseDetail + `/api/v1/cases/{id}/judgments` | 半自动（模型生成 + 人工发布） | 量级不足以支撑「每条带证据引用」验收 |
| Action | ✅ 101 | ✅ | 6 端点 | **9 行**（`v1_case_actions` 9） | K2 | `v1_action_service`（API 生成/审批/取消） | `run_auto_execute_tick` job（取 `queued` 且 `$.status='approved'`） | 自动执行（审批后 job 接管） | 可生成/审批/启动/取消 |
| Run | ✅ 101 | ✅ | 2 端点 | **9 行**（succeeded 8 / failed 1，max created_at = 2026-12-02） | K2 承重 | `run_auto_execute_tick`（600s，V2 新增） | `v1_run_receipts` 三件套核算 + `ExecOverviewPanel` | 全自动（gate + `pi_executor_enabled` 双闸） | 线上已闭环 5 run / 回执 100%（DEV-0468） |
| Artifact | ✅ 101 | ✅ | 6 端点 | **8 行** | K2 承重 | `execution_runner`（run 执行落产物） | 回执率核算 + `ExecOverviewPanel` | 全自动 | 可 verify/accept/reject；live 5 条 `content_ref` 文件实存 |
| Knowledge | ✅ 102 | ✅ | **15 端点**（intake 4 / query 3 / reuse 4 / write 4） | **80 行**（published 76 / draft 3 / retracted 1） | K1 承重 | `knowledge_intake_job` → `run_publish_tick`（每 1h，V3-1 新增） | `/api/v1/knowledge*` 15 端点（V3-5 实测更正，旧记 7）+ `KnowledgeService.publish` 投影 md | 全自动（job 产 draft→publish） | V3-1 已挂调度；旁路 kl_pipeline md 仍独立（见 §3.6） |
| v1_evidence_receipts | ✅ 096 | ✅ | — | **18,795 行** | K2 | `V1EvidenceService.commit_intent`（幂等） | 回执率核算（V2 判据） | 全自动 | 幂等提交正常。**表名勘误**：旧版写 `evidence_receipts`，生产库无此表 |
| v1_knowledge_revisions | ✅ 102 | ✅ | — | **23 行** | K1 | `KnowledgeService`（发布/修订） | 知识详情历史 | 全自动 | append-only 正常 |
| v1_knowledge_adoptions | ✅ 102 | ✅ | — | **1 行** | K3 承重 | `auto_recall_for_case`（SK-05 自动召回） | K3 复用指标 | 自动召回 + 人工采纳 | 真实采用回执仅 1 条 → G4 尚不可证 |

**关联表说明（已实测闭合）**：`v1_case_judgments` = **4 行**、`v1_case_actions` = **4 行**（旧版记 0 且称「本轮未重新查询」）。结论修正：关联能力**有数据、有写路径**，不得再以历史空表推断「无关联能力」，也不得据此推断「关联已验收」。

**建议/画像侧（v0.8.10 P4 域，实测 2026-12-02）**：`advice_drafts` **9**（confirmed 3 / draft 6；confirmed 三条 `match_score=0.5000` 恰压线 → 词面门是事实上的唯一闸门，V1-4 sweep 只收敛 draft 不动置信口径）、`advice_suppressions` **284**（V1-3 已改为生成前 `active_suppression()` 真回读，不再是「只写不读」）、`org_profiles` **1**、`workflow_slas` **5**、`workflow_briefs` **1**。

### 2.3 数据层

| 组件 | 状态 | 说明 |
|---|---|---|
| **HOT 库** (`hotspot.db`) | ✅ 10,448 hotspots（其中 `is_hidden=1` 3,120）+ v1 对象 + wiki FTS 8,346 | 132MB；`pragma user_version` = **0**（旧记 `schema_version=126` 无对应机制），schema 真相 = 迁移台账 **147 个 SQL 文件**（001–147，缺号 066–069；最新 = `147_drop_dead_tables`）。hotspots 少于旧记 14,503 的**差值归因见下**，残余不可归因量如实保留 |
| **WARM 库** (`hotspot-warm.db`) | 生效路径待运行核验 | 缺省路径与运行时环境可不同；FTS 是检索索引，不等于业务知识表，不证明 WARM 完整或丢失 |
| **COLD 库** (`hotspot-cold.db`) | ✅ 存在 | audit_log 等归档 |
| **Backup** | 代码已有修复；本轮定向测试通过 | `_snapshot_db` 使用 SQLite backup API，侧库有 manifest + sha256；当前生产覆盖、新鲜度和恢复能力需独立演练 |
| **Wiki-first** | ✅ 7,734 FTS 条目 | `wiki_items_fts` 在 HOT 库中；`llm-wiki-2.0/` md 真源 |
| **Schema 真相源** | ⚠️ 隐式 | 启动期逐条跑 119 个 migration SQL；无独立 schema 版本快照 |
| **跨库事务** | ⚠️ 不原子 | WAL 模式下跨 ATTACH 事务不原子（已知限制） |

**表级写路径普查（2026-12-02，审计 F4；`CREATE TABLE` 正则 raw=165 → 剔除 `IF NOT EXISTS` 伪表后 real=164）**：HOT 库 **123 表**、WARM 库另 **37 表**；有生产写路径 **116** 表（统计同时覆盖 `INSERT INTO` 字面量与 f-string 内插，`backend/repository/db.py` **无**通用 insert 助手）；7 处表名经变量拼接、AST 解析不到的计「无法判定」，其中 `content_fingerprints`（14,343 行）已由调用点确认**有写**。

- **HOT 库真死表 6 张 —— ✅ V3-3 已 DROP**（migration `147_drop_dead_tables.sql`）：`compliance_controls`、`compliance_event_map`、`favorites_snapshot`、`proxy_health_log`、`security_taxonomy`、`_migration_056_placeholder`。`security_taxonomy` 的唯一读侧 `GET /api/security/terminology/taxonomy` 与 `security_repo.get_taxonomy()` 同 commit 删除（前端零调用）；`favorites_snapshot` 的唯一 DELETE 从 `scrub_legacy_bid_rows` 移除。
- **仅 seed 无运行时写 2 张**：`alert_rule_definitions`、`event_types`（保留：前者是告警规则种子、后者是领域枚举，均有运行时读路径）。
- **WARM 孤儿 2 张 —— ✅ V3-3 已 DROP**（`scripts/cleanup_v3_dead_tables.py --apply`，因 warm 未 ATTACH 不能放迁移）：`weekly_reports`（3 行）、`trend_daily_snapshots`（175 行）。**数据损失 178 行如实披露**：两表自 v0.7.0 删除周报能力后零 Python 写入方，属历史快照；如需回溯只能依赖侧库备份。
- 注意区分「无生产写路径」与「运行时为空」：`attention_events` 属后者（表存在、repo 有 INSERT，前端 `AttentionHeatmap` 有调用；当前 0 行）。`feedback_events` 已于 V4-4 整体回收 —— 前端零调用 + 表 0 行 → 删 API/service/repo 并由 migration 149 DROP（同批 DROP `user_memory`）。

**`hotspots` 14,503 → 10,448 差值归因（2026-12-02 可复跑）**：旧记 14,503 是 2026-09 审计时点快照。现存自动路径**均不能解释删除**：① retention 对 `hotspots` 为 180 天且 `scheduled_in: none`，而 `MIN(ingested_at)=2026-08-07`（距今天数 < 180）→ 无一条到期归档；② 含 `DELETE FROM hotspots` 的 `cleanup_duplicate_hotspots` 只经 `/api/maintenance/db/*` 手工触发（默认 `dry_run=True`），非定时 job；③ `scrub_legacy_bid_rows`（旧标讯一次性清理）无任何自动调用方，只能人工执行且**未留逐条台账**。因此归因为「快照时点差 + 一次性人工清理（旧标讯/低质源），无逐条删除日志」，残余量**不再声称已完全归因**（Rule 12）。现存可量化冗余：重复 url **672 组 / 多余 726 行**（`sqlite3 -readonly backend/hotspot.db "select count(*), sum(n-1) from (select url,count(*) n from hotspots group by url having n>1)"`），即使全量去重也只影响 ~7% 的差值。

「有表无写」「有读无填」是 PRD 长期宣称的能力与库内现实之间的裂缝，v0.9.0 V3 的验收线就是**这份清单为空或已删**。**V3-3 后状态**：HOT 真死表 0 张、WARM 孤儿 0 张；余下 2 张 seed-only 表有运行时读路径，按「保留」判定，不计入死表。

### 2.4 AI 能力

| 能力 | 状态 | 说明 |
|---|---|---|
| **ai_hub** | ✅ 四级链 | env → settings.kv → router → yaml；8 providers；断路器 + provider health |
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
>
> **2026-12-08 多模型闸门 + 分阶段录入（owner 裁决，DEV-0532）**：内容准入从「一条宽 prompt 的相关性判断」改为**角色分离的四阶段**——S1 闸门（`agnes-3.0-pro`，判「对安全从业者 + vibe 开发者有没有价值」）→ S2 结构化（同模型，提炼 summary/key_points/entities/severity/tags）→ S3 导读（同模型，写 80–140 字「对你有什么用 + 可做什么」）。S2/S3 在闸门通过后并发执行，单路失败降级为 `partial` 而非整体丢弃。**不新建表**：阶段状态挂 `hotspots.gate_status` / `enrich_status`（migration 154），情报与知识沿用既有 `intel_items.status` / `v1_knowledge.status` 状态机。**判据写死**：安全（漏洞/攻击/威胁情报/合规/攻防技术）与 AI 开发（模型能力/工程实践/开源/开发者生态）才 allow；消费电子导购、外观配色、家电汽车房产、娱乐影视、招聘促销、财报股价一律 reject。**失败语义与采集热路径分离**：采集侧 `semantic_verdict` 保持 fail-open（不能阻塞采集），批处理闸门失败落 `gate_status=error` 并下轮重试，不放噪声入链。**代理范围修正**：AI 出口（`gateway.py` 7 处 + `service.py` 4 处 httpx）此前完全绕过 `proxy_config`，本批接入，与采集侧同一套 `should_use_proxy` 语义。实测依据（48 条人工标注）：精确率 0.89 / 召回率 0.94 / 单条 1.4s；`agnes-2.5-*` 因并发额度不足（10 并发仅 4/10 成功）不能承担全量闸门。Spec: `docs/audit/MULTI_MODEL_STAGING_GATE_2026-12-08.md`。
>
> **2026-12-19 LLM 三通道主链切换（owner 指令「LLM 不降级」，DEV-0582）**：owner 提供 Agnes / SenseNova / 七牛云三个 LLM 通道并要求不进入降级模式。`config/llm.yaml`：`default_provider: agnes`，`fallback_order: [agnes, sensenova, qiniu, pi, ollama, qwen, openai]`；agnes 基址切换为 `https://api.agnes-ai.cn/v1`（模型 `agnes-3.0-flash`，`chat_template_kwargs.enable_thinking=false`），sensenova 改用多模型（`sensenova-6.8-flash-lite` 通用任务 / `sensenova-6.8-flash` 摘要，`thinking.type=disabled`，`max_concurrent=1`），新增 `qiniu`（`https://api.qnaigc.com/v1`，`qiniu/conatus-free`）；pi 保留为兜底（v0.10.0 D3=b「pi 主」由 v0.11.0 PRD D18 覆盖）。凭据只从 env 读取（`AGNES_API_KEY` / `SENSENOVA_API_KEY` / `QINIU_API_KEY`）；出站白名单与平台目录同步登记新主机。历史 7 日失败统计不删除：通过可审计的「评估基线」（settings `llm_provider_baseline` + `audit_log`）限定聚合起点，`/api/observability/llm/health` 与 `ProviderHealthPanel` 展示基线说明。详证 `docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md`。
>
> **2026-12-19 D18 运行期加固（DEV-0583）**：三云 provider 增加 `retry` 配置（sensenova / agnes 各允许 1 次重试、qiniu 不自动重试；冷却 30s / 20s / 60s，上限 300s）；新增 `backend/services/ai_hub/rate_limit.py` 统一解析 `Retry-After`、记录 429 命中/冷却跳过并执行有限重试（OpenAI 兼容非流式 chat 内联有限重试；流式仅在异常路径记录 429 冷却，不内联重试），冷却期 `route_gate` 以 `429` 原因跳过且不消耗 breaker 探针；`AIService`（evaluate/gate_detect）冷却期快速失败、不写失败调用行（避免拒绝恶化 7d/24h 统计）；`image_service.py` 冷却检查先于 `breaker.allow()`，不占用半开探针，并在重试期间不占并发槽；健康快照新增 `rate_limit`（429 计数/冷却剩余/跳过数/Retry-After）与 `concurrency`（`in_flight`/`waiting`/`size`）并在 `ProviderHealthPanel` 展示；SenseNova 图像默认模型切 `sensenova-u1.6-lite`，修复 base 含 `/v1` 的 `/v1/v1` 拼接与 `understand()` 未合并 `extra_request_body`。真实探针：u1.6-lite 文生图 200（15.93s，b64_json），多模态 chat 两次 503 `NO_AVAILABLE_POOL`（无法判定，登记观察池）。复核回改（R1）：仅 2xx 成功清冷却并带请求代际 token 栅栏，非 2xx 错误不清冷却；重试等待支持 `cancel_event`/`deadline` 并递减每次尝试超时；`ProviderRetry`/`RetryPolicy` 校验 `max_retries<=10` 与 `max_backoff<=max_cooldown`，负 `Retry-After` 视为非法；并发快照聚合存活 loop；网关信号量按 attempt 取槽、限流 key 由配置反查 provider 名、流式成功清冷却、`_maybe_record_429` 不掩盖原错误；`route_gate` 仅在 429 为首要排除原因时计 skipped、异常路径仍执行冷却检查；`understand()` 的 extras 不得覆盖核心字段；`_join_url` 用 `urlsplit` 规范化并拒绝空/相对 base。详证同快照 §8。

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

**2026-12-02 复诊**：问题**未收敛，且比 09-14 更严重**——当年三套身份各占少量行，如今 v1 投影已自动长成库里最大的一块，而与飞轮主线零互通。

| 身份 | 2026-09-14 | 2026-12-02 实测 | 与飞轮主线的关系 |
|---|---|---|---|
| `hotspots` | 14,503 | **10,448**（差值归因见 §2.3；采集在跑，数字随轮次漂移） | 唯一自动供给入口（19 collector + 14 门禁） |
| `v1_materials` | 6 | **9,389**（`source_kind='url'` 9,306 存量停写 + `intel_item` 83 活跃） | 唯一活跃写入 = `knowledge_intake` 的 intel 溯源素材；`url` 旁路已停写 |
| `v1_signals` | 5 | **9,305**（采集桥 9,280 行；近 7 日新增 450 行均为桥写入） | 自动采集桥已删（V3-2）→ 零自动写入；残留显式 `commit_intent`（`judgment_service` / `POST /api/v1/evidence/commit`） |
| `v1_evidence_receipts` | — | **18,795** | 三件套回执表，V2 起被回执率核算读取（旧「无下游读取」结论已作废） |
| `intel_items` | — | **439**（draft 260 / confirmed 92 / archived 82 / rejected 5） | v0.8.10 情报链工作层，K1 漏斗中段 |
| `v1_knowledge` | — | **80**（published 76 / draft 3 / retracted 1） | 主线知识沉淀终点；`knowledge_*.md` 77 篇（V3-1 已挂调度） |
| `wiki_items_fts` | 7,734 | **8,346** / `llm-wiki-2.0/*.md` **4,938** | kl_pipeline 旁路，独立于 intel 主线 |

复跑：`DB=backend/hotspot.db; for t in hotspots v1_materials v1_signals v1_evidence_receipts intel_items v1_knowledge wiki_items_fts; do printf "%-24s %s\n" "$t" "$(sqlite3 -readonly $DB "select count(*) from $t")"; done`

**结论（2026-12-02 V3 收口更新）：写入侧已收敛，沉淀侧已打通，残余瓶颈在漏斗中段与模型输出容错。** `v1_signal_intake_tick` 注册与 `v1_signal_bridge` / `v1_ingest_bridge` 已在 V3-2 删除（`scheduler.py` 不再注册该 tick，`v1_evidence_repo` 的 subject/material/signal INSERT 只剩测试调用）→ `v1_signals`(9,305) / `v1_subjects`(40) 自动采集桥停写（桥来源 9,280 行/99.7%，最后一条桥写入 2026-12-02T09:22:40Z），`v1_materials` 收窄为单一自动写路径（`knowledge_intake` 的 `intel_item` 溯源素材，9,306 行 `url` 存量停写）；因此「约 2.8 万行自动增长」的结构原因已被拆除。V3-1 挂上 `knowledge_intake_job`（每 1h）+ 候选列表分页修复后，`v1_knowledge` 从 25 行增至 **80 行**（`knowledge_*.md` 77 篇），7 日滚动转化率 **79/1,139 = 6.94%**（§1.2 唯一验收口径，≥1% 达成）；confirmed 且尚未沉淀的情报已为 **0**。剩余瓶颈有二：① draft 积压 **260/439 ≈ 59%**（超 30% 披露阈值，见 §4 V3 行披露项）；② 极少数情报的模型输出存在花括号/引号混排的结构性破损，重试 3 次仍失败、归档 `ai_failure_archive` 后跳过（不造伪成功），当前不阻塞出口判据。

**v0.9.0 收敛裁决（四轴各一，不得再有第五套身份）**：

| 轴 | 唯一承载 | 职责 | 处置 |
|---|---|---|---|
| 供给轴 | `hotspots` | 所有资讯进入的唯一入口 | 保留并作为全部 KPI 分母 |
| 工作轴 | `intel_items` | AI 提取 + 人验收的研判工作面 | 保留，boost 轴改挂 `intel_domain`（见 §3.6） |
| 经验轴 | `v1_knowledge` | 可复用经验/规律的唯一落库形态 | 保留，必须有调度生产者（P0-3） |
| 真源轴 | `llm-wiki-2.0/*.md` | 知识内容唯一真相源，SQLite 只做投影 | 保留（wiki-first 哲学不变） |
| — | `v1_materials` / `v1_signals` / `v1_subjects` | 无独立职责的投影 | **✅ 已选「停写」并留痕（口径精确化，F5 B-V3 回改）**：V3-2 删除 `v1_ingest_bridge` / `v1_signal_bridge` / `v1_signal_intake_tick` 及其测试 → **自动采集桥零写入**；存量 18,734 行保留为只读投影。**残留**：`commit_intent`（`judgment_service` / `POST /api/v1/evidence/commit`）仍可显式写三表，属用户/判断驱动的低频路径，不计入「自动增长」（§2.2「唯一写入者」列已写明「显式 commit」，不再写「无」） |

**硬指标（验收口径）**：第 2 章九对象表每个对象必须恰好有一行「唯一写入者 / 唯一消费者 / 自动化程度」，且三列均非空、非"未知"。做不到即视为本体未收敛，V3 不得收口。**V3-4 状态：✅ 12 行全部填实**（「无」与「显式 commit」都是界定结论，不是未知）。

**2026-12-08 双本体 KPI 口径迁移（DEV-0531，设计见 `docs/audit/DUAL_ONTOLOGY_KPI_MIGRATION_2026-12-08.md`）**：V3-2 停写后，KPI/metric 仍有 3 处读 `v1_signals`（停写只读投影）。本批让 KPI 口径脱离该表：① 删 `signals_today` metric（`v1_signals` 计数恒陈旧、前端零消费位）；② 删 `KpiService.signals_ratio`（分子失真、零调用）；③ `triage_latency` 保留读 `v1_signals`（历史只读投影仍有效，无 case→intel 直连路径可替代，如实记录样本冻结于存量）；④ `GET /api/v1/signals` 登记 C-5 冻结候选第三批（审计脚本假阳性待修后再退役）。**复核更正**：`v1_materials` 非死表——`source_kind='intel_item'` 107 行是 K1 溯源链锚点（`v1_knowledge.source_intel_id` 107 一一对应），**不可删**；真正待清的是 `source_kind='url'` 9,306 行存量（阶段 B 后续批，需备份+回滚演练）。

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

### 3.6 学习回路与静默失败复诊（2026-12-02）

K3（可观测的学习回路）是三条内核里唯一"看起来已实现、实测在空转"的一条。四处断点，全部有可复跑证据：

| # | 断点 | 根因 | 实测证据 |
|---|---|---|---|
| 1 | **boost 轴错配 → 恒 1.0**（范围限定：**仅 advice 排序节点**）〔**✅ V1-1/V1-2 已修 2026-12-02 DEV-0461**：新增 `INTEL_DOMAIN_BOOST_BRIDGE` 唯一桥 + `get_intel_domain_boost_map()`（聚合口径 = mean），`_rank_by_interest` 改查桥表并落 `boost_applied/boost_uniform/key_miss` 三计数。真库实测（**测点 2026-12-02 05:44 +0800，sweep 前**滚动 24h 确认池 pool=14）`boost_applied=14 / boost_uniform=0 / key_miss=0`、boost 乘子 `{compliance_regulatory: 1.0628, security_tech: 1.0025, vulnerability: 0.9073, threat_intel: 1.06}`、消融后 `ordering_changed=True`。该池为**滚动窗口**，sweep 新确认 29 条后现值 `pool=45 / boost_applied=45`（测点 06:30 +0800）。只读复跑：`.venv/bin/python3 -c "from backend.scheduler.jobs import maintenance as m; s={}; p=m._recent_confirmed_intel(24); r=m._rank_by_interest(p, stats=s); print(len(p), s, r[:5]!=p[:5])"`〕 | 权重表按 `PRACTICE_DOMAINS`（10 实践域）建键，`maintenance._rank_by_interest` 消费点用 `intel_domain`（枚举 5 值 = 4 真实域 + `other`）查键，**交集为空** → 默认值 1.0 且无日志。注意键名陷阱：实践域 `compliance` ≠ 情报域 `compliance_regulatory`，字面不同故交集确实为空。 | **修复前锚点**（DEV-0461 前；本批代码位移已使下列行号漂移，现行位置：`_rank_by_interest` = `maintenance.py:351`、`INTEL_DOMAIN_BOOST_BRIDGE` = `interest_engine_service.py:96`、`get_intel_domain_boost_map()` = 同文件 L384）：`backend/scheduler/jobs/maintenance.py:201`；`backend/services/interest_engine_service.py:252,258`。键轴空集复跑（与该批位移无关，现仍成立）：`.venv/bin/python3 -c "from backend.services.auto_classifier import PRACTICE_DOMAINS;print(set(PRACTICE_DOMAINS)&{'vulnerability','threat_intel','compliance_regulatory','security_tech'})"` → `set()` |
| 1b | **同一 boost 表其余 3 个消费点正常**（收窄说明） | `get_boost_map()` 另有 feed / digest / pick 三处消费，键轴均为 `practice_domain`，命中正常 → **不可外推为「学习回路整体空转」** | `backend/api/hotspots.py:79`、`backend/services/digest_service.py:206-236`、`backend/services/pick_service.py:60-66` |
| 2 | **suppression 不回灌生成回路**（非「只写不读」）〔**✅ V1-3 已修 2026-12-02 DEV-0461**：新增 `advice_service.active_suppression(intel_ref)` 作**唯一判定口**（服务层 + advice tick 共用），生成前剔除未回转的 `no_relevant_profile` 记录，AI 调用配额真实省下。判定含**画像集覆盖过期**：仅当「当前 active 画像集 ⊆ 记录判定时覆盖集」才继续阻断，画像新增后旧阻断记录自动失效（防「先挡后配」永久静默）。真库**双口径**实测：修复前一致性快照 `/tmp/hotspot-pre-v1-20261202-0544.db` = `126 行 / 13 distinct intel_ref / blocking_now=13 / stale_expired=0`（旧记 17 不可复现，已按快照复算更正）；修复后活库（测点 2026-12-02 06:32 +0800，**代码态**判定 — 运行中后端仍为旧进程，无新回转写入，故 `reverted=0`）= `145 行 / 20 distinct / reverted=0`。复跑 `sqlite3 -readonly backend/hotspot.db "select count(*), count(distinct intel_ref), sum(reverted) from advice_suppressions;"` → `145|20|0`。当前仅 1 个 active 画像〕 | 生成链 `generate_for_intel` 内确实只有 `_record_suppression` → `repo.record()` = INSERT，无任何按 `intel_ref` 回读以影响下一轮排序/判定的代码 → 学习闭环未合上。**但全仓读消费点不止展示 API**：KPI 聚合与服务层回转都读 | **修复前锚点**（DEV-0461 前的行号，本批在同文件插入 `active_suppression()` 等代码已使其下移；现行按符号定位：`advice_service.py` — `def _record_suppression` L243、`def active_suppression` L282、生成前回读调用 L368、写侧调用 L393 / L488；`advice_api.py` — `@router.get("/suppressions")` L128、`@router.post("/suppressions/{suppress_id}/revert")` L144）：写侧 `backend/services/advice_service.py:255,315,410`；展示/回转 `backend/api/advice_api.py:137,156,182` + `advice_service.py:647,649`（`get` / `UPDATE reverted`）；**指标消费 `backend/services/workbench_kpi_service.py:96-98` 裸 SQL SELECT，`suppressed_ai` 参与 K1 分子（L105-109）与 K5**，经 `backend/api/workbench_kpi_api.py:30-31` 暴露 |
| 3 | **draft 积压 83%**〔**✅ V1-4 已修 2026-12-02 DEV-0461**：新增调度 job `intel_backlog_sweep`（6h 间隔）= (a) `confidence ≥ θ`（`HOTSPOT_INTEL_AUTO_CONFIRM_CONF`，默认 0.6，钳位 [0,1]）**即自动确认，无年龄条件** (b) `created_at` 超 `HOTSPOT_INTEL_BACKLOG_AGE_DAYS`（默认 7，`≤0` 钳为 1）**且** conf < θ → 降级 `archived` (c) draft 超出有界评审队列 `HOTSPOT_INTEL_DRAFT_QUEUE_CAP`（默认 50，`≤0` 关闭该步）按「低置信优先、同级取最旧」溢出降级；`intel_extraction_job` 创建侧加同款背压（draft > cap → 本轮跳过投料并 WARN）。真库实跑（测点 2026-12-02，一致性快照 `/tmp/hotspot-pre-v1-20261202-0544.db` 之后）`draft 161→50 / total=192 / backlog_rate=0.2604` → **<30% 成立**；SQL 复核 `archived 82 / confirmed 55 / draft 50 / rejected 5`。**运行期漂移（fail loud）**：运行中后端为旧进程未注册本 job，而提取 job 仍投料，复跑同 SQL 于 06:32 +0800 = `archived 82 / confirmed 57 / draft 58 / rejected 5`（total 202）→ **28.7%**（26.04% → 26.7% → 28.7% 持续上升），**重启后端是 V1 运行期前置**。降级用 `archived` 而非 `rejected` 三点差异见 DEV-0461〕 | 155 条情报中 draft 129（**立项基线，测点 2026-12-02 05:00 sweep 前**），AI 提取产出速度 > 人验收速度，且无降级/过期机制 | `sqlite3 -readonly backend/hotspot.db "select status,count(*) from intel_items group by 1"` |
| 4 | **相关性门实为词面压线** | 先算确定性 `match_score`，`<0.5` 才试 AI；现存 3 条草稿全部 `=0.5000` | **按符号定位**（行号随批次位移失效，DEV-0462 起统一改符号锚点）：`backend/services/advice_service.py` — `MATCH_THRESHOLD = 0.5`（L50）、`def match_score`（L85）、`generate_for_intel` 内判定 `if score < MATCH_THRESHOLD`（L413，其下才尝试 `relevance_caller`）；`sqlite3 -readonly backend/hotspot.db "select match_score,count(*) from advice_drafts group by 1"` |

**静默失败清单（v0.9.0 必须逐条变为可见，V4 验收项）**：

1. `AGENT_ENGINE_TOKEN` 缺失 → supervisor fail-closed 拒 spawn → 降级 ai_hub，`v1_runs` 看不出差别（`backend/agent_engine/supervisor.py:81`）。**可见性精确口径**：降级**不是完全无信号** —— `backend/main.py:143-149` 启动 `log.info(running=… last_error=…)`、`backend/api/agent_engine_api.py:64-66` `/api/agent-engine/status` 透出 `running/last_error/token_configured`、L89-92 手动 start 失败带错误 detail；**真实缺口在前端无 UI 入口**（`frontend/src/routes/ROUTE_REGISTRY.md:95`），即「只到日志与 API，界面不可见」。**V4-2 落地（2026-12-02）**：`/settings` → 通用 → 「运行态 · Pi 引擎」卡展示 `running / token_configured / entry_exists / last_error`，未运行或 token 缺失即红字；gate 关闭导致路由 404 时单独红字「控制面未注册」。
2. 两套执行开关互不呼应：`pi_executor_enabled: bool = True`（`backend/config/__init__.py:142`，V2 起默认开）门控 `execution_runner`，feature gate `agent_engine` 默认开（`backend/config/feature_gates.toml:23`）门控 `backend/agent_engine` 子进程控制面 —— 二者**分属不同子系统，不是同一执行体的相反开关**，但叙述上易让读者误判"引擎可用"；执行请求抛 `ExecutorDisabledError`（`backend/services/execution_runner/runner.py`）。**V4-2 落地**：同一张卡并列展示两个开关（注明「同时为真才实际执行」）；`FeatureGatesCard.GATE_DESCS` 补 `agent_engine` 键（此前仅 9 键，该 gate 在 UI 完全不可见）。
3. 首页摘要 mode 字段有降级位但组件不显示降级原因（§3.4）。**V4-3 落地**：`digests.summary_mode`（migration 148）落 `llm / no_input / llm_unavailable / llm_failed`，`DigestCard` 按 mode 显示具体原因（历史行 null 回退旧文案）。
4. `feedback_events` / `attention_events` 有 router 与写路径、前端零调用 → 表 0 行且无告警（`grep -rn "/feedback" frontend/src` 零命中）。**V4-4 落地**：feedback 域整体回收（前端零调用 + 表 0 行）—— 删 `feedback_api` / `feedback_service` / `feedback_repo` + `profile_service.record_feedback` + `user_memory` 服务/仓库，migration 149 DROP `feedback_events` / `user_memory`；`attention_events` 保留（前端 `AttentionHeatmap` 有调用）。
5. kl_pipeline 与 intake 双写知识，`knowledge_*.md` 仅 3 篇 vs md 总 4,916 — 主线占比 0.06% 在任何看板上都不可见。**V4 落地（2026-12-02 实测刷新）**：`GET /api/knowledge/hub-stats` 补 `knowledge_mainline_md / wiki_md_total / mainline_ratio`，`/knowledge/khub` 速览卡上屏 —— 实测 `77 / 4,995 = 1.54%`（V3 intake 上线后已从 3 篇增至 77 篇；7 日滚动口径见 §4 V3）。

**附列 finding（独立于静默失败，属未接线死代码）**：`backend/services/execution_runner/` 在 api / services / scheduler 三域**实测零生产调用者**（仅 `backend/tests/*` 与 `scripts/drill_v089_c5.py`、`c6.py` 引用），故 `pi_executor_enabled=False` 的实际影响面远小于叙述暗示 —— 它是**未接线的执行框架**，不是"接了但被关掉的执行体"。V2 建 `pi_exec` adapter 时须显式决定：接线 `execution_runner` 还是绕开直连 `backend/agent_engine/`，不得默认沿用。复跑命令：`grep -rln "execution_runner" backend/api backend/services backend/scheduler | grep -v "backend/services/execution_runner/"`。

判定纪律：以上任一项"降级/未启用"都必须在前端或 `observability_alerts` 留一条可读痕迹；只写日志与控制面 API 不算可见（须界面可达）。

---

## 第 4 章 · 分期路线图（v0.9.0，以三内核闭合为线索）

> **原则**：先修接线，再放能力，最后扩形态。每一期的退出条件必须是**库里可数的数字**或**可复跑命令的输出**，不接受"已实现/已接通"自述；每期收口前按根 AGENTS.md F5 门禁派无上下文 reviewer 出 `reviews/B-v0.9.0-V<n>.md`（V1 / V2 实际落盘文件名为 `reviews/B-V1.md` / `reviews/B-V2.md`，以实际文件为准）。
>
> **原 F0~F5 分期已作废**（2026-12-02 复诊）：作废理由三条 —— ① F 期把"研究闭环"与"执行闭环"混在同一序列，依赖歧义至今未解（原 §13.7 遗留）；② F1/F4/F5 的退出条件围绕 `v1_signals` / `v1_materials` 本体，而 §3.1 已判定该本体应降级为只读投影；③ F3 的执行器设计默认引擎只读，与 owner 2026-12-02「连安全闸一起放开」裁决冲突。历史 F0 任务中的有效项已按内核归并进 V1~V5（见每行"来源"列）。

| 期 | 闭合的内核 | 内容 | 前置 | 可数退出条件 | 来源 |
|---|---|---|---|---|---|
| **V1** | K3 | **〔✅ 代码与判据已达成 2026-12-02，DEV-0461；F5 独立复核 `reviews/B-V1.md` 判「暂不可收口」并列出 12 条，其文档/口径缺陷已由 DEV-0462 逐条回改（V1-5 金标集消融仍按本行 ❌ 留在出口条件内，不因收口而视为达成）〕仅 advice 回路**接线修复（feed/digest/pick 键轴正常，不动）：不改全局键轴，新增 `INTEL_DOMAIN_BOOST_BRIDGE`（`IntelDomain → PRACTICE_DOMAINS` 一对多，聚合口径 mean）作唯一桥，`_rank_by_interest` 经 `get_intel_domain_boost_map()` 查 intel_domain 轴（owner 2026-12-02 会话内裁决：**新增 intel_domain 维度查表而非改全局键轴**；此处旧引 `V0.9.0_PI_SCOPE.md §3` 有误 —— 该节只讲 allowlist 目录清单，已更正）；`advice_suppressions` 由"生成路径不回读"改为生成前经 `active_suppression()` 真过滤（含画像集覆盖过期）；draft 积压加 `intel_backlog_sweep`（超龄确认 / 过期降级 archived / 有界评审队列溢出）+ 创建侧背压 | 无 | `boost_applied > 0` 且 7 天内非零 ✅（真库 `boost_applied=14`，测点 2026-12-02 05:44 sweep **前**滚动 24h 池 pool=14；滚动窗口现值 `pool=45 / boost_applied=45` @06:30 +0800；只读复跑见 §3.6 #1 括号内命令）；删除 boost 后排序发生变化（消融）✅（真库 `ordering_changed=True` + 单测翻转对）；**金标集 n≥30 消融 ❌ 未落地**（遗留项，不以此替代判据、亦不声称完成）；`intel_items` draft 积压率 <30% ✅（sweep 实测 `50/192 = 26.04%`，立项基线 129/155=83%；旧进程未注册新 job 时 06:32 复测升至 `58/202 = 28.7%`；**2026-12-02 23:26 真库执行 `_run_intel_backlog_sweep`：260→50，`50/439 = 11.39%` ✅，重启后端为运行期前置**） | P0-1 · P1-1 · P1-2 |
| **V2** | K2 | **〔✅ 代码与判据已达成 2026-12-02（DEV-0463）；✅ 线上退出条件达成 2026-12-02（DEV-0468：owner 配置 token/allowlist 后驱动 5 条真实 run）〕**执行体接通：pi 工具面按 `docs/v0.9.0/V0.9.0_PI_SCOPE.md` B1~B4 放开（目录 allowlist + `command_guard` deny 规则集 + env 白名单载体 + 全工具审计/快照）；`escalate → run` 改为自动执行 job；终态回执落新表 `v1_run_receipts`（migration 146） | V1（回灌可见才谈回执） | 隔离库端到端演练 **25/25 PASS**（`.venv/bin/python3 scripts/drill_v090_v2.py`，复跑即得）：`auto_run_7d ≥ 5` ✅ `[5]`、`run_receipt_rate = 100%` ✅ `[1.0]`（5 run 全部 artifact 5/5 + receipt 5/5）、无 `queued` >24h ✅ `[0]`、写操作变更前全文快照可还原（after 摘要入审计）✅、重复 tick 幂等 ✅（第 3 轮 `attempted=0`）。**线上运行态（2026-12-02 达成，DEV-0468）**：owner 配置 `AGENT_ENGINE_TOKEN` + `AGENT_ENGINE_ALLOWED_PATHS=workspace/,llm-wiki-2.0/` 后，经产品 API 创建 1 条 published judgment + 5 个 action/run，`run_auto_execute_tick` 两轮（3+2）全部收口 —— 真库 `run_receipt_stats(7)` = `auto_run_7d=5 / receipt_rate=1.0 / queued_over_24h=0`，5 run 全部 `succeeded`+`executor=pi`，artifact 5/5（`content_ref` 文件实存）+ receipt 5/5。**如实披露**：5 条 live run 的 plan 命令为只读 `print`（由 `execution_runner` sandbox 子进程执行，stdout 即 artifact），**不是引擎工具面写操作**；`AGENT_ENGINE_TOOLS` 已于 2026-12-02 由 owner 开放为 `read,write,edit,find,grep,ls,bash,builtin_fetch`（DEV-0469，引擎启动行实测生效），live 写快照证据仍来自隔离库演练 B4（线上真实写任务取证待后续） | P0-2 |
| **V3** | K1 | **〔✅ 代码与判据已达成 2026-12-02，DEV-0464；F5 独立复核 `reviews/B-V3.md`〕** 知识主线调度化 + 本体收敛：`knowledge_intake` 挂调度（每 1h，`maintenance.py::knowledge_intake_job`）；四轴收敛（`hotspots` 供给 / `intel_items` 工作 / `v1_knowledge` 经验 / md 真源）；`v1_materials` 收窄为 intel 溯源唯一自动写路径，`v1_signals`/`v1_subjects` **自动采集桥停写**（存量只读；残留显式 `commit_intent` 路径，见 §3.1 口径）；HOT 真死表 6 张 DROP（migration 147）+ WARM 孤儿 2 张 DROP（`scripts/cleanup_v3_dead_tables.py --apply`） | V1 | **转化率口径冲突（Rule 7 显式记录）**：§1.2 定义的唯一验收口径 = **7 日滚动** 近 7 日新增知识 ÷ 近 7 日新增资讯 ≥1% → 实测 `79/1139 = 6.94%` ✅；行内旧记「0.06%」为**存量口径**（80/10,448 = 0.77%），仅披露不作判据。`v1_knowledge` 周增量 >0 且全部由 job 产生 ✅（`scripts/drill_v3.py` `weekly_increment` + 实跑 `knowledge_intake_job` 日志 `knowledge_intake: 候选 10 \\| 生成 9 \\| 发布 9`）；溯源率 100% ✅（79/79）；九对象表三列无空值 ✅（12 行填实）；发布台账一致 ✅（published 76 条 0 不一致）。**如实披露（Rule 12）**：① `intel_items` draft 积压 `260/439 ≈ 59%`（2026-12-02 23:26 真库补充执行 `intel_backlog_sweep` 后 **50/439 = 11.39%**；260/439 保留为 V3 收口时事实），超 30% 阈值 —— 单人评审带宽与「极少数情报模型输出花括号/引号混排破损（重试 3 次仍失败 → `ai_failure_archive` 归档后跳过，不造伪成功）」共同造成，当前 confirmed 未沉淀 = 0，故不阻塞出口；② 「周增量由 job 产生」的证据是实跑日志而非注册声明 | P0-3 · P0-4 · P2-1 |
| **V4** | 交付形态（三内核可用性的呈现层） | **〔✅ 代码态已达成 2026-12-02，DEV-0465；F5 复核 `reviews/B-V4.md` 待出〕** NAV3 三菜单职责复核（`menuOf.ts` 已满足 `/` 资讯=供给、`/work`=知识+行动、`/settings`=功能设置+能力补齐，无新增一级入口/新壳）；§3.6 静默失败清单逐条可见（运行态卡 / summary_mode / feedback 域回收 / 主线占比卡）；首页降级原因上屏 | V2 · V3 | 静默失败 5 条各有可见位 ✅：①token/运行态 → `/settings` 运行态卡红字；②双开关 → 同卡并列 + `FeatureGatesCard` 补 `agent_engine`；③摘要降级 → `DigestCard` 按 `summary_mode` 显示具体原因；④feedback_events → 域整体删除（migration 149）；⑤主线占比 → `/knowledge/khub` 速览卡（实测 77/4,995=1.54%）。`AGENT_ENGINE_TOKEN` 缺失时 `/settings` 明确红字 ✅（`RuntimeVisibilityCard` 4 例测试）。V4-5 SSE：outbox 693 行 + `?last_id=` 重放 + 前端 4 处消费（`SentinelHomePage`/`SentinelGraphPage`/`ActionCommandConsole`/v1 hooks），v1.0 C11 已交付，本批复核不新写 | P1-2 · P2-3 |
| **V5** | 分发 | **〔✅ 代码态与本地构建已达成 2026-12-02，DEV-0466；干净机双击与联网全链待 owner 验收〕** Mac DMG：Electron 壳（`desktop/main.js`：首启引导 + 静态层 + `/api` 同源反代 + 后端进程托管）+ 内嵌后端（PyInstaller onedir 冻结 FastAPI，显式数据清单，285MB；userData 首次启动自动建 SQLite 并跑 migration 001-149；wiki 真源 = `~/Library/Application Support/Hotspot/llm-wiki-2.0`）；构建 `bash scripts/build_v5_dmg.sh` → `desktop/release/Hotspot-0.9.0.dmg`（255MB） | V4 | 本地已验证：DMG 可挂载且含 `Hotspot.app`（`Resources/{web,backend}`）；打包 .app 冷启动冒烟 `/api/health` status=ok、静态层 200、SPA 深链 `/work` 回退 index、引擎缺 token 时 `/api/agent-engine/status` 如实 `running=false/token_configured=false`（V4 运行态卡红字数据源）；离线（proxy=off、无 token）首启不崩，采集源失败仅日志；冻结包无开发库/日志（出包闸校验）。**未验证/未达成**：① 无签名/公证，干净 macOS 双击待 owner 验收（Gatekeeper 可能拦截）；② 联网「采集→intake→run」全链需 owner 在目标机执行；③ electron-builder 的 dmg target 因 dmgbuild 外网依赖挂起 → 改用 `--dir` + 原生 `hdiutil`（Rule 7 记录，产物等价）；④ crawl4ai/playwright 浏览器未打包，依赖浏览器的源降级失败（不崩） | owner 2026-12-02 裁决 |

依赖方向：V1 → V2 → V3 可部分并行（V3 的本体收敛不依赖执行体），V4 依赖 V2/V3 的可见对象存在，V5 最后。

### 4.1 整站评审修复线（R0–R3，横切 V1–V5）

> **2026-12-04 立项**：依据 [`WHOLE_SITE_UX_CODE_AUDIT_2026-12-04.md`](audit/WHOLE_SITE_UX_CODE_AUDIT_2026-12-04.md) 与 [`FRONTEND_CONSISTENCY_DEEP_TEST_2026-12-04.md`](audit/FRONTEND_CONSISTENCY_DEEP_TEST_2026-12-04.md)，新增一条**横切修复线**，不改变 V1–V5 产品分期、K1/K2/K3 内核与 NAV4 四菜单。详细执行契约 = [`v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md`](v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md)。
>
> **目的**：先恢复“数据可信、读写正确、状态诚实”，再修可访问性与设计系统，最后才讨论 IA/代码收敛。R0–R2 为发布阻断项；R3 为后续独立审批项，不在本修复线内自动执行。

| 批次 | 修复域 | 发布阻断 | 可数退出条件（摘要） |
|---|---|---|---|
| **R0** | 数据完整性与核心读写 | **是** | FTS5 在副本并发写 soak 中 100/100 full integrity 通过，线上 24h 30 次探测 0 异常且 7 天观察窗 0 复发；Wiki 真源抽样 100/100 可读且路径穿越仍被拒；attention 合法 warm 条目写入 201、非法条目不产生 500；日报/周报/月报总数与同口径 COUNT 完全一致；到期复习队列孤儿卡=0 |
| **R1** | 前端状态与错误语义 | **是** | 设置同页 query/前进后退同步；工作台行动计数等于 API 复合键求和；故障注入时 error 与 empty 可区分；统计口径注册表 6/6 且 API/页面与注册表 SQL 一致；观测页 duplicate key=0；CaseDetail 测试连续 10 次无偶发失败 |
| **R2** | 可访问性与设计系统 | **是** | 36/36 页面恰有 1 个可见 h1；移动激活态对比度 ≥4.5:1；抽屉 Esc/焦点循环/焦点恢复通过；表单可访问名称 100%；主触控目标 ≥40px；非 token 圆角与任意 10px 字号清零或登记唯一例外 |
| **R3** | IA 与死代码收敛 | 否，单独审批 | 保留 NAV4 与旧 URL 重定向；SecNews 同义视图改为共享实现；零路由消费者 Mock 删除；后端大文件拆分不得改变 API/数据契约 |

**统一成功标准**：每条修复必须同时提交“复现命令 + 实际输出 + 自动化测试 + 独立 reviewer 三态结论”；任何 P0/P1 未关闭、完整性探测失败、写操作 500 或路由/壳回归，均不得收口。实现侧不得自评 PASS。

### 4.2 全站整改线（FULLSITE R0–R3）与 2026-12-06 裁决（D1~D9）

> **2026-12-06 立项**：依据 [`FULLSITE_AUDIT_2026-12-05.md`](audit/FULLSITE_AUDIT_2026-12-05.md)，新增第二条横切修复线，执行契约 = [`v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`](v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md)（R0 已交付 DEV-0499；R1 已交付 DEV-0500）。不改变 V1–V5 产品分期与 K1/K2/K3 内核，壳仍为 NAV4 四菜单。

**owner 裁决（2026-12-06，批量采纳审计推荐）**

| # | 裁决项 | 结论 | 落地面 |
|---|---|---|---|
| D1 | 控制面鉴权默认态 | 默认 token + Origin 校验 + TrustedHost + 引擎降权 | R2 C-6/C-7（B-4 剩余子项随之闭合） |
| D2 | K2 判定标准 | 重定义为滚动口径：每日 ≥1 次真实执行且覆盖 ≥3 个不同案件（观察窗 14 天）；旧 `auto_run_7d ≥ 5` 废止 | §1.2 K2 行已同步改写；复跑脚本随 R2 |
| D3 | LLM 密钥配置 | env-only + 首启代写 env | 冷启动闭环（R2） |
| D4 | 自动确认阈值 | 0.6→0.9 + 人审队列 | A-6 已按 0.9 实现（DEV-0499），人审入口随 R2 |
| D5 | 无入口页面 | 删 5（保留重定向）、并 2、挂 1；CR-3 只降不升 | R2 C-1 |
| D6 | 知识加工页 | 合并流水线页 | R2 C-2 |
| D7 | KPI 面板 | 按三内核重做，旧 K1~K5 折叠为「决策漏斗」 | R2 |
| D8 | 已发布 102 条知识 | 抽检 30 条批量 retract；7.3/7.4 移出本计划（随卡 6 暂缓） | R2 C-8 范围收敛 |
| D9 | i18n | 默认恒中文 | R3 D-6 |

> 留痕：[`audit/PRD_ALIGNMENT_AUDIT_2026-12-06.md`](audit/PRD_ALIGNMENT_AUDIT_2026-12-06.md) §5。本线收口门 = 计划 §7（含 F5 独立复核文件）。

### V1 详细任务（学习回路接线）

| 任务 | 优先级 | 说明 | 状态（DEV-0461） |
|---|---|---|---|
| V1-1 | P0 | 显式建 `IntelDomain → PRACTICE_DOMAINS` 映射表并让映射成为**唯一桥**，杜绝静默落默认 1.0（不改全局键轴，owner 裁决） | ✅ `INTEL_DOMAIN_BOOST_BRIDGE` + `get_intel_domain_boost_map()`（`interest_engine_service.py:384`），mean 聚合 |
| V1-2 | P0 | advice 排序节点查键失配不再静默取默认；补 `boost_applied` 计数 | ✅ `_rank_by_interest`（`maintenance.py:351`）落 `boost_applied / boost_uniform / key_miss` 三计数并写 tick 日志。**口径偏离**：计数落 advice tick 返回值与日志，**未**入 `workflow_briefs`/观测表 —— 持久化观测面并入 V4（避免为单指标先动表） |
| V1-3 | P0 | `advice_service` 生成前读 `advice_suppressions`，已挡条目直接跳过（真阻断，不只是留痕） | ✅ `active_suppression()`（`advice_service.py:282`）为唯一判定口；粒度为 `intel_ref` 级（非 `intel_ref + advice_type`，画像无关则三类同免），判定含**画像集覆盖过期** |
| V1-4 | P1 | `intel_items` draft 加 TTL/降级并从候选中剔除 | ✅ job `intel_backlog_sweep`（6h）+ `intel_service.archive()`；**降级态用既有 `archived` 而非新增 `stale`**（`IntelItemStatus` 四态无 stale，避免 migration）。溢出队列是 TTL 之外的第二条收敛路径 —— 单靠年龄无法收敛，见 DEV-0461 实测 |
| V1-5 | P1 | 金标集 n≥30 落地为可复跑脚本，支撑"删除 boost 即排序变化"的消融断言（P1-3） | ❌ **未完成**（本批仅交付单测翻转对 + 真库 14 条池消融复跑，脚本与 n≥30 金标集仍缺，与 AC-13 同源遗留） |

### V2 详细任务（执行体接通）

| 任务 | 优先级 | 说明 | 状态与证据（DEV-0463 · 原 F 期来源） |
|---|---|---|---|
| V2-1 | P0 | `AGENT_ENGINE_ALLOWED_PATHS` 物化进 `tool-policy.json`（`agentdir.write_tool_policy`；与既有 `tools-registry.json` 的 `builtin_fetch` 端点白名单职责分离，后者不动），策略内含 `repoRoot`/`allowedPaths`/`protectedPaths`；引擎侧 `realpath` 归属判定，防 `../` 与符号链接逃逸；集合内读写无限制、集合外拒绝 | ✅ `agent-engine/src/toolguard.ts` `judgePath`（7 用例含 `os.symlink` 逃逸，理由含「逃逸」）；后端显式下发 cwd（§2 必做项已落地）。**偏差**：`backend/`、`agent-engine/` 进 `protectedPaths` 硬拒（防引擎改自己的守卫），与 `V0.9.0_PI_SCOPE.md` §3「首发不放」一致 · 新增（B1） |
| V2-2 | P0 | bash 工具复用 `backend/services/command_guard.py` 黑名单，不新建第二套守卫 | ✅ `command_guard.py` 新增 `deny_reason_argv()` / `validate_command_exec()` / `exec_deny_policy_payload()`（12 键）；**偏差**：该模块原有语义只有 argv[0] 白名单、无黑名单，故新增 deny 规则集而非改 `validate_command_argv` 三方消费语义（Rule 7 已在 PI_SCOPE §1 B2 与 docstring 留痕） · 新增（B2） |
| V2-3 | P0 | 放开载体 = env 显式白名单，`AGENT_ENGINE_TOOLS` 默认仍 `"none"`；删 env 即回滚到当前行为 | ✅ `supervisor._env(cfg)` 默认 `none` → `tools: []`；显式透传通过演练段 4；策略路径随 env 下发 · 新增（B3） |
| V2-4 | P0 | 全工具入 `data/agent-engine/gateway-audit.jsonl`；写操作变更前全文快照入 `tool-snapshots/`，after 摘要入审计 JSONL（超限跳过并标注 `snapshotSkipped`） | ✅ `createToolGuard` beforeCall/afterCall 双路径落审计（演练断言审计行**不含**输出正文）+ 快照可还原变更前内容（`ORIGINAL`）· 新增（B4） |
| V2-5 | P0 | `pi_executor_enabled` 与 gate `agent_engine` 语义对齐（消除"gate 开、执行体关"的相反叙述），并把 `escalate → run` 从人工 HTTP 改为自动 | ✅ `config.pi_executor_enabled` 默认 `True`（v0.9.0 V2 起；版本注记见 `backend/version.py`）；新增 `run_auto_execute_tick` job（600s，`maintenance.py:550`），双闸 = gate + `pi_executor_enabled`，只取 `queued` 且 `$.status='approved'` · F0-4 部分 |
| V2-6 | P1 | migration 146+：`v1_runs` 补 `plan_json`/`boundary_hash`/`executor`，让"谁执行、按什么边界执行"可查 | ✅ 已有 `v1_runs.plan_json/plan_hash/executor` 字段满足可查性，故 **146 改落回执表 `v1_run_receipts`**（run/artifact/receipt 三件套齐备判定）；**偏差显式记录**：未给 `v1_runs` 补列（避免为重复信息加列） · F0-4 |
| V2-7 | P1 | `sessions.py` / `skills.py` 接生产（当前零调用方） | ✅ `intel_service` 经 `use_session` 走 `sessions.py` 命名会话；`skills.py` 组装 systemPrompt 由会话创建路径调用 · 新增 |
| V2-8 | P1 | 终态判定不收窄：仍须区分 succeeded/failed，禁止"终态 run 或 accepted artifact"混同冒充完成（原 R17 复议结论保留） | ✅ `finish(outcome='done')` 要求 ≥1 artifact（RA-9）；`ExecutionResult.missing` 显式列 `run`/`artifact`/`receipt` 缺失项，回执率按 run 级三件套核算 · F0-6 |

### V3 详细任务（知识主线与本体）

| 任务 | 优先级 | 说明 | 状态（DEV-0464） | 原 F 期来源 |
|---|---|---|---|---|
| V3-1 | P0 | `knowledge_intake_service` 挂调度 job（当前 `grep -rn knowledge_intake backend/scheduler/` 零命中，只有人工端点） | ✅ `maintenance.py::knowledge_intake_job`（每 1h，`asyncio.to_thread(run_publish_tick, limit=batch)`）；单测 `backend/tests/test_knowledge_intake_tick.py` 8 用例（含候选分页、直引号修复） | 新增（P0-3） |
| V3-2 | P0 | 四轴收敛：`v1_materials`/`v1_signals`/`v1_subjects` 停写或转只读投影，`v1_signal_intake_tick` 处置方案留痕 | ✅ 自动采集桥删除（`v1_signal_bridge.py` / `v1_ingest_bridge.py` / `v1_signal_intake_tick` 注册同批删除）→ `v1_signals`/`v1_subjects` 零自动写入（桥来源占 99.7%）；**残留显式 `commit_intent` 路径**（`judgment_service` / `POST /api/v1/evidence/commit`），不属自动增长；`v1_materials` 收窄为 `knowledge_intake` 的 intel 溯源唯一自动写（`source_kind='intel_item'`，83 行），`url` 9,306 行存量停写 | F1 退出条件重写 |
| V3-3 | P1 | HOT 真死表 6 张（`compliance_controls`、`compliance_event_map`、`favorites_snapshot`、`proxy_health_log`、`security_taxonomy`、`_migration_056_placeholder`）+ WARM 孤儿 2 张（`weekly_reports`、`trend_daily_snapshots`）逐个判定：接上生产写路径或 DROP | ✅ migration 147 DROP 8 张；`security_taxonomy` 读接口 `GET /api/security/terminology/taxonomy` 与 `security_repo.get_taxonomy()` 同 commit 删除；WARM 2 张由 `scripts/cleanup_v3_dead_tables.py --apply` 清理（178 行损失已披露） | 新增（§2.3 普查） |
| V3-4 | P1 | `hotspots` 10,448 vs 旧记 14,503 差值归因（§2.3 已落：无自动删除路径 + 一次性人工清理 + 快照时点差，残余不可归因如实保留）；九对象表补「唯一写入者/唯一消费者/自动化程度」三列（§2.2 已填 12 行）；死表处置表回填（§2.3） | ✅ 已完成 | 新增 |
| V3-5 | P1 | 采纳/复用验证落在收敛后的对象上，不在 `v1_signals` 上验证 | ✅ `v1_knowledge_adoptions` 1 条，`knowledge_id` 全部可解析（drill `adoption_on_knowledge`） | F0-7 |
| V3-6 | P2 | WikiFs 路径一致性复核、HTTP 契约对齐、发布台账 vs quality gate 一致性 | ✅ 无硬编码 `llm-wiki-2.0` 写路径（统一 `resolve_wiki_root()`）；HTTP 15 端点（intake 4 / query 3 / reuse 4 / write 4，PRD 旧记 7 已更正）；发布台账由 drill `publish_ledger` 覆盖（published 76 条 0 不一致；md 文件存在 + `published_at` 非空 + `revision≥1`） | F0-10 / F0-11 / F0-12 |

### V4 详细任务（呈现与可见性）

| 任务 | 优先级 | 说明 | 原 F 期来源 |
|---|---|---|---|
| V4-1 | P0 | 三菜单职责重构：`/` 轮询供给、`/work` 知识与行动聚焦、`/settings` 功能设置 + 能力补齐（✅ 复核：`frontend/src/shell/menuOf.ts` 三菜单定义 + `menuOf()` 归属已满足；首页经 `useRealtimeInvalidation` 10s 节流 + 3s 防抖重拉，无需要改的重构项；未新增入口/壳） | F0-3（队列可达性归此） |
| V4-2 | P0 | §3.6 静默失败清单 5 条逐条变可见；引擎未 spawn 时 `/settings` 显式红字（✅ `/settings` 通用区新增 `RuntimeVisibilityCard`（`/api/agent-engine/status` + `gate_enabled`/`pi_executor_enabled` 扩字段），未运行/缺 token/gate 404 三种红字；`FeatureGatesCard` 补第 10 键 `agent_engine`） | 新增（P1-2） |
| V4-3 | P1 | 首页摘要降级原因上屏（✅ `summary_mode` 全链路：service→migration 148→repo→`Digest` 类型→`DigestCard`；4 个枚举 + 历史 null 回退，zh/en i18n 各 3 键） | F0-5 |
| V4-4 | P1 | 死接口回收：`feedback_events` 前端接线或删除该域残余（✅ 选删除：前端零调用 + 表 0 行 → 删 API/service/repo + `profile_service.record_feedback` + `user_memory` 服务/仓库；migration 149 DROP 两表；`attention_events` 有前端调用故保留） | 新增（P2-1） |
| V4-5 | P2 | SSE 端到端可靠性（outbox + 前端消费）（✅ 复核为 v1.0 C11 已交付：`v1_outbox` 693 行、`GET /api/events?last_id=N` 重放、`useSSE`/`useRealtimeInvalidation` + 4 处生产消费；`test_c11_outbox_and_aggregate.py` 覆盖；本批不新写） | F0-8 / F0-9 |

**已从路线图中移除的历史任务**：F0-1（live trace / vendor 路径复核 —— v0.8.10 B2~B5 已交付并有 `docs/audit/V0810_PILOT_DRILL_2026-11-30.md` 证据，不再重开）、F0-2（SQLite backup 验收 —— 已由既有备份机制覆盖，非 v0.9.0 承重项）。

---

## 第 5 章 · 已批准设计待落地清单

### 5.1 P1-0 执行器（4 期）→ **已由 V2 取代**

> **2026-12-02 状态更新**：本节是 2026-09-13 的设计快照，现作为 §4 V2 的历史前置阅读，**不再独立排期**。三处必须校正后才可复用：① `dsh` 已于 2026-11-24 整体退役（P1-0b 的"dsh prompt"改为 pi 引擎 systemPrompt/skill 注入）；② pi 基座 B2~B5 已交付（`backend/agent_engine/` 受管子进程 + 出站网关），P1-0c 的"enforce 编译 + 派发"已有现成通道，剩余缺口是 `pi_executor_enabled=False` 与 `escalate→run` 未自动化；③ 依赖列的 F0-4 已并入 V2-6。

| 期 | 内容 | 归入 |
|---|---|---|
| **P1-0a 止血** | 人工回执通道 + v1_runs 列扩展 | V2-5 / V2-6 |
| **P1-0b 边界协议** | ExecutionPlan schema + 审批 API/UI（~~dsh prompt~~ → 引擎 skill 注入） | V2-1 ~ V2-4 |
| **P1-0c pi 执行** | 派发 + 事件回传 + Artifact 登记 | V2-5 / V2-7 |
| **P1-0d 加固** | 资源上限 + 越界告警 | V2-1 / V2-4 |

**"不做的"清单已被 owner 2026-12-02 裁决部分推翻（冲突显式记录，Rule 7）**：原条款「workspace 外写 = 不做」现改为 **B1 目录 allowlist 内读写无限制、集合外拒绝**；`shell=True`、交互式输入、凭据传递三条**继续有效**，其中 bash 面复用 `backend/services/command_guard.py` 黑名单（B2）。唯一待 owner 确认项 = `AGENT_ENGINE_ALLOWED_PATHS` 首发目录清单（**已确认 2026-12-02**：`workspace/,llm-wiki-2.0/`；skills 目录受 `protectedPaths` 限制暂不放；见 `docs/v0.9.0/V0.9.0_PI_SCOPE.md` §3）。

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

### 5.4 SecNews工作台 浅色重设计演示版（2026-12-31 立项；2027-01-01 统一命名并闭合原生 Safari 验收）

> **范围裁决**：本节只授权设计演示包 `frontend/design-demo/`，不替换生产壳、不改 `frontend/src/` 业务组件、不接后端。既有生产壳与三主题现状（§2.1 / §6.2）继续如实有效；`.ui-preview/` 与既有演示稿不作为本演示的视觉或代码输入。

- **定位与方向**：主技能 `redesign-existing-projects`，辅以 `ui-ux-pro-max`。系统统一命名为 **SecNews工作台**，视觉风格方向为「Editorial Signal」：浅矿物灰绿画布、白色内容面、深杉绿单一主强调色，衬线仅用于编辑标题点睛，正文使用系统无衬线，数值使用等宽/tabular figures；用「事实证据 / AI 推断 / 人工裁决」三层视觉语义承载安全研判可信度。
- **系统命名与品牌单一源（2027-01-01 更新）**：演示与后续设计统一使用系统名 `SecNews工作台`；品牌文案集中在 `frontend/design-demo/app/brand.ts` 的 `APP_BRAND`，侧栏品牌位、顶部根面包屑、浏览器页签 `<title>`、页脚、设计标本页与 Token 注释全部对齐，守卫测试断言非测试源码无旧代号残留（原演示内部代号不再作为系统名使用）。
- **浅色唯一主题（仅演示包）**：`frontend/design-demo/` 只定义 `:root` 浅色 Token；无主题切换器、无暗色变量、无 `prefers-color-scheme` 分支、无 `data-theme` 适配逻辑；所有文本/状态标签对比度 ≥4.5:1，控件边界与焦点环 ≥3:1。生产侧存量主题不在本批删除（本批不生产落地）。
- **信息架构兼容**：一级菜单恒为 4 项（资讯雷达 `/`、工作台 `/work`、知识库 `/knowledge`、设置 `/settings`）；完整组件标本与 Token 文档从工具入口 `/__design` 进入，不计入一级菜单。生产既有路由路径在演示路由表中登记映射；保留底部系统心跳五项指标。组件以受控 props + 原生 HTML 属性透传设计，后续业务接入通过 `WorkbenchDataSource` 接口替换 `MockWorkbenchDataSource`，演示期零 `/api/` 网络请求。
- **诚实状态**：顶栏与页面固定显示「设计演示 · 示例数据 · 未连接后端」；提供正常 / 加载骨架 / 空态 / 错误 / 降级五种场景切换，演示错误与空态分离、降级原因可见、人工审批闸可见。
- **分层架构**：`design-system/`（CSS Variables Token + 基础样式）→ `components/`（primitives / charts / patterns，零页面业务依赖）→ `layouts/`（浅色单壳）→ `pages/`（四域页面 + 设计标本 + 404）→ `services/`（TS 契约 + Mock 实现）与 `mocks/`（确定性中文安全情报夹具）。样式方案 = CSS Variables + 语义化 CSS 类（与 React 分层解耦，支持 HMR）。
- **演示验收线（先定义后实现）**：
  1. `npm run design:demo` 在 `127.0.0.1:8906` 独立启动并支持 HMR，不依赖后端；`npx tsc -p tsconfig.design-demo.json --noEmit` 与演示构建通过。
  2. 生产现有页面级路由在演示路由清单中 100% 有映射：对 `frontend/src/routes/index.tsx` 以引号/大括号深度感知扫描实测为 **53 个 `<Route>` 声明**，归一后为 **26 个业务页面 URL、23 个具名重定向与 1 个通配兜底**；演示 26 页面 URL 与 23 具名重定向 100% 覆盖，`/`、`/work`、`/action` 等深层旧路径保留，`?section=`、`?step=`、`?cat=`（含 `general/collection/models/ops` 旧映射）与 `?tab=` 透传；唯二显式设计差异：① 未匹配的 `*` 在演示中呈现友好 404 页而非静默跳 `/`；② 演示二级条从生产 14 项扩展为 20 项（补齐 `/secnews/analytics`、`/quality`、`/action/overview`、`/action/console` 与知识子页持久入口，一级入口仍恒为 4 项），另设非一级菜单的「全部模块目录」工具弹层与 `/__design` 标本入口。设计标本页展示完整 Token 与基础/数据展示/反馈/覆盖层组件全状态。
  3. 静态守卫断言演示包无暗色模式代码/变量/媒体查询、运行时零 `/api/` 请求，并断言系统名等于 `SecNews工作台` 且非测试源码无旧名称残留。
  4. 360px、768px、1200px（加测 1440px）无文档级横向溢出、无弹窗裁切、移动端触控目标 ≥44px；键盘焦点可见，尊重 `prefers-reduced-motion`。
  5. 关键交互反馈（筛选、Tab、抽屉、弹窗、Toast、场景切换）点击到 DOM 更新 <100ms；动效只使用 transform/opacity/color，实测动画帧间隔中位数接近 16.7ms（60fps 目标，记录实测值）。
  6. 浏览器矩阵：本机 Google Chrome（`channel: 'chrome'`）、Chromium、Playwright Firefox、Playwright WebKit 自动化全绿并记录版本与 UA；**原生 Safari App** 在开启「允许远程自动化」后必须经 `python3 scripts/check_design_demo_safari.py` 实测通过（覆盖 26 业务页面、23 重定向、原生键盘焦点陷阱与焦点归还、360/768/1200 响应式、WCAG 计算对比度与 60fps/<100ms 基准），并记录 `safaridriver` 返回的真实版本与 UA；仅在运行环境未开启系统开关且无法授权时才标「无法判定」，严禁用 WebKit 冒充原生 Safari 通过。

### 5.5 生产工作台追加批次（2027-01-01 owner 直接指令）

> **授权与边界**：owner 于 2027-01-01 直接指令「根据 PRD、PRD 对齐审计、UI 复核报告、DEV_LOG 与截图完成前后端开发」。本轮对**生产工作台**（`/work`、`/action` 建议队列及对应工作流/建议/SLA API）的前后端改动属于该指令授权的独立追加批次，**不是**设计演示包交付。原设计演示批 §5.4（SecNews工作台浅色重设计演示版）仍只约束该设计演示批；§5.4 原为主库工作区未提交基线，2027-01-01 已随 `anyeduke11/security-ai-workbench` 合入 `main` 与本 §5.5 并存（两批边界互不覆盖，合并留痕见 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-31.md`）。本批不改 `frontend/design-demo/`、不替换生产壳与主题、不接演示 Mock 数据。

- **实际修改范围**：
  - 后端 API / 校验：`POST /api/v1/workflow/briefs/generate`、`POST /api/v1/workflow/briefs/backfill`（严格 `YYYY-MM-DD`；回填日期下界校验——合法格式但无法安全回推的窗口返回 400 `INVALID_PARAM` 且不落任何行，`days=1,end_date=0001-01-01` 与 `days=2,end_date=0001-01-02` 保持合法）；`POST /api/v1/advice/generate`、`POST /api/v1/advice/generate-batch`（`intel_ref`/`profile_ref`/`limit` 校验）；`GET /api/v1/advice`、`GET /api/v1/workflow/slas`（枚举过滤白名单）；不存在/未确认情报维持 404/409。
  - 前端错误态/加载态：`/work` 的简报、行动建议、SLA、hotspots、context（今日情报/知识库/到期复习）、管道状态（`fetchPipeStrict`）分别维护 loading/error/retry，失败不伪装为空态、不显示假零计数（未知显示 `—`/加载占位）；`IntelPipelineCard` 加载占位 + 失败重试；`/action` 建议队列加载失败独占错误态 + 重试，不与「暂无建议」空态混显。
  - 深链与上下文：`/work` 识别并同步 `?tab=action|actions`；「去行动」携带 `?advice_id=`，`/action` 在列表（含加载失败重试恢复后）定位并高亮目标建议，缺失时显式提示。
- **验收口径**：
  1. 上述接口非法入参均返回 400 `INVALID_PARAM` 且无脏行；合法边界路径 200。
  2. 前端每个失败分支显示后端错误信息与可点击重试，重试成功后错误清除、状态正确重置；加载/失败期间不出现「暂无建议 / 暂无资讯输入 / 0 项跟踪中 / 0% 完成 / 0 / 0 已确认 / 0 sources registered」等误导计数。
  3. `?tab=` 与 `?advice_id=` 深链往返可用。
- **2027-01-01 合入与增强（同授权延续）**：分支 `anyeduke11/security-ai-workbench`（`1ca01278` + `a9210f9c`）已合入本地 `main`，§5.4 设计演示批与本 §5.5 生产工作台批并存。合入后同授权完成：`/work` 管道严格结果经 `PipeContext` 单次共享（消除首载重复请求）、context 能力格按项重试、`/action` 运行期 `?advice_id=`/`?intel_ref=` 变化即时定位、简报复制失败可见提示、重试控件可访问语义、异步过期响应丢弃；并修复合入后全量后端测试暴露的线程连接缓存缺陷（复用 worker 线程跨库串读）与 `.venv` 中 `mcp` 版本偏离 lock 的环境问题。设计演示包 `frontend/design-demo/` 按 §5.4 独立验证（类型检查 / 守卫 / 构建 / 四引擎 Playwright 24 例），演示 Vite 预构建缓存与生产隔离。
- **留痕**：自动化命令、实测数字与剩余风险见 `DEV_LOG.md` `DEV-0620`（复核修复）与 `DEV-0621`（合入 main + 后端存量失败根治 + 增强与浏览器矩阵）；同批审计见 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-31.md`。

---

## 第 6 章 · 架构现状（代码事实）

### 6.1 后端

> **口径提示（2026-12-07）**：下表数字已按 `scripts/generate_meta.py` AST 反推值复跑同步（v0.9.0 收口批）。
> **本 PRD 不在 `generate_meta --check` 受管文档集合内**（受管 = `AGENTS_DOC_SOURCES` 7 项 + `docs/ARCHITECTURE.md`，清单见 `scripts/generate_meta.py:80-88`），
> 故本表数字**必须人工随批同步**，不得依赖 CI 发现漂移 —— 2026-12-02→12-07 期间正是因此多行数字漂移、未被任何守卫发现（留痕 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-07.md` §1.2）。

| 指标 | 数值 | 说明 |
|---|---|---|
| **Routers / core_routers** | **81 / 71** | AST 反推，**2026-12-07 收口批复跑** `python3 scripts/generate_meta.py`（历史：feedback_api 随 V4-4 死域回收 94→93 → v0.8.12 批 → **C-5 第二批退役 6 路由文件 87→81**，DEV-0520） |
| **Services** | **149** | 同上复跑命令（V3 删 2 桥 + V4 删 feedback/user_memory 2 → 151→147；此后各批净增 → **149**。注：`tech_stack_service.py` 已零外部引用但文件仍在仓，孤儿清理待 C-5 第三批，DEV-0520 口径） |
| **Migrations** | 150 文件（编号至 153） | 001-153 (缺号 066-069 为历史编号空洞 informational 勿改名; 046 有 up/down 双文件); 137 = 四域 DROP · 138 = dsh settings DROP · 139 = intel_domain · 140 = intel_items · 141 = P3 knowledge intake · 142 = P4 org_profile/advice · 143 = P5 workflow_slas/workflow_briefs · 144 = nav_events (v0.8.11 B3) · 145 = advice_suppressions (v0.8.12 B1) · 146 = v1_run_receipts (v0.9.0 V2, DEV-0463) · 147 = 死表 DROP (V3, DEV-0464) · 148 = digests.summary_mode / 149 = feedback 死域 DROP (V4, DEV-0465) · **150 = attention_events DROP FK · 151 = quality_logs 归档主表 · 152 = hotspot_url_dedup (R1 B-3) · 153 = command_log 退役 (R2 C-5)** |
| **Jobs** | **56** | APScheduler，2026-12-07 复跑 `python3 scripts/generate_meta.py`（v0.9.0 V1 +1 `intel_backlog_sweep` / V2 +1 `run_auto_execute_tick`；逐批明细见 `DEV_LOG.md`） |
| **Collectors** | 19 | SSRF 防护走 url_safety (2026-11-14 实测) |
| **Feature Gates** | **9**（默认开 8 / 默认关 1 = mcp） | 2026-11-19: codegarden / codegarden_phase2b / sync / skill_registry 四 gate 随域删除；2026-11-24 dsh 退役；2026-11-28 新增 agent_engine；**2026-12-07 `tech_stack` 键随 C-5 第二批退役（10→9，DEV-0520）** |
| **Tests** | **4,943 passed / 5 skipped / 0 failed** | `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short`（**2026-12-07 v0.9.0 收口批 tip commit `589a244e` 复跑：480.42s / exit 0**；CI `backend` job run `47765714514` **1020s success** 为独立复验。5 skip 为环境性豁免，逐项原因以当次 `-rs` 输出为准 —— 原 2026-12-02 记的 4 例 `test_import.py` / 1 例 `test_c03_startup_health.py` 已在 DEV-0523 批前提化改造） |
| **MCP Tools** | 21 | 14 读 + 7 写 (2026-11-21; dsh_analyze/dsh_session 2 读随 dsh 退役删除) |

### 6.2 前端

> **口径提示（2026-12-02）**：下表数值为 **2026-11-19 四域删除后快照，本批复诊未复跑**（NAV3 三菜单收口发生在 v0.8.11/v0.8.12，路由与组件数已变）。当前有效数值以 `docs/CHANGELOG.md` 最新批次条目为准；复跑命令 = `cd frontend && npx tsc --noEmit && npx vitest run`。**本表不得作为验收基线引用**（Rule 12：如实标注未复证，不用旧值冒充现状）。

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
| ai_hub | 四级链 + 8 providers + 断路器 |
| ~~dsh~~ | 已退役 (v0.8.10 P0-a, 2026-11-21) |
| pi | agent_bridge stdio JSON-RPC + ai_hub 兜底 provider（2026-12-19 D18 起三云主链） + (P0-b) pi-agent-core 引擎 |

---

## 第 7 章 · 风险与缓解

| # | 风险 | 概率 | 影响 | 缓解措施 | 状态 |
|---|---|---|---|---|---|
| **R1** | 缺当前远端 CI 证据 | 待核验 | 高 | 发布前取得对应提交的 CI 结果 | 本轮未查询 |
| **R2** | ~~dsh/pi 真 vendor 未实测~~ → **引擎工具面放开后的越权写**（dsh 已退役，pi 基座 B2~B5 已交付并有演练证据） | 中 | 高 | V2 按 B1~B4 落地：目录 allowlist + `realpath` 防逃逸 + command_guard 黑名单 + 全工具审计/写快照；删 env 即回滚 | V2 |
| **R3** | 有效库路径与备份覆盖未经本轮验证 | 待核验 | 高 | 只读核对生效配置并在隔离环境恢复，不直接重建生产库 | 待验证 |
| **R4** | owner 人审是关键路径瓶颈 | 高 | 中 | MP-2 11 类事件类型分 2-3 天；金融三类递进 | 进行中 |
| **R5** | 错误/降级状态未完整呈现 | 中 | 中 | 检查摘要 mode、新鲜度和可重试入口；是否引库由测量决定 | 已有源码证据 |
| **R6** | 跨库事务不原子 | 中 | 中 | v1 域对象尽量在 HOT 库；WARM 只读引用 | 已知限制 |
| **R7** | 320→431 处宽泛 except Exception | 中 | 中 | error_classifier 缺（D-a，未选） | 待排期 |
| **R8** | 生产后端绑 127.0.0.1（前端代理绕过） | 低 | 高 | dev 环境已修；生产独立部署 | 已缓解 |
| **R9** | 3800 行旧 knowledge_items 未迁移 | 低 | 中 | T16 遗留；需授权 + 备份前置 | 待授权 |
| **R10** | **advice 回路空转被误判为"已成长"**：advice 节点 boost 恒 1.0、suppression 不回灌生成链，看板无任何异常（范围限定见 §3.6 #1/#1b/#2） | 高（已发生） | 高 | V1 修轴 + `boost_applied` 计数落表 + 消融断言入验收 | 实测确认 |
| **R11** | **两套执行开关互不呼应 + 界面不可见**：`agent_engine` gate（引擎）与 `pi_executor_enabled`（`execution_runner`，实测零生产调用者）分属不同执行体；`AGENT_ENGINE_TOKEN` 缺失时日志与 `/api/agent-engine/status` 有 `last_error`，但**前端无 UI 入口**；`v1_runs` 最新行 2026-11-15，停更无人报警 | 高（已发生） | 高 | V2-5 语义对齐 + V4-2 `/settings` 显式红字；runs 停更纳入心跳告警 | 实测确认 |
| **R12** | **双本体自动增长稀释全部 KPI**：约 2.8 万行 v1 投影对飞轮零贡献，转化率/信号率口径失真 | 高 | 中 | V3-2 四轴收敛（停写或转只读投影）；指标分母统一为 `hotspots` | 实测确认 |
| **R13** | **owner 全放开裁决与历史安全条款冲突**（八条底线 / 四层防线 / 默认关 fail-closed 散落各版本族文档） | 中 | 中 | 以 `docs/v0.9.0/V0.9.0_PI_SCOPE.md` 为唯一边界契约；冲突条款就地标注 superseded，不留双结论 | V2 前置 |
| **R14** | **Mac DMG 内嵌后端引入新分发面**：单机 SQLite / 无鉴权假设在打包后是否仍成立未核验 | 中 | 中 | V5 开工前做打包可行性核验，不可行即回报而非临时改架构 | V5 |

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
| `docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md` | ❌ Superseded（2026-12-02 归档） | 原物理叠加于本文正文之后的九章版，整体移入归档；§8 F0–F5 分期已由本文第 4 章 V1–V5 取代 |
| `docs/audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md` | 📋 本次改写依据 | 五框架审计 + 行动清单 P0-0~P2-3；本文 §1.2/§1.3/§2/§3.1/§3.6/§4 的事实来源 |
| `reviews/A-2026-12-02-断言复核.md` | 📋 独立复核 | 无上下文 reviewer 对 A1~A5 五条断言逐条复核，全部「成立」（含 `IntelDomain` 5 值与行数采集漂移两处口径细化） |
| `reviews/B-PRD-2026-12-02.md` | 📋 F5 批次复核 | 对改写后 PRD 的 P1~P5 五断言复核：P1 成立、P2 成立但范围须收窄（仅 advice 节点）、**P3 不成立**（`advice_suppressions` 有 KPI 读消费点）、P4 成立但「静默」措辞与开关归属须修正、P5 成立但须加限定语。5 条修正要求已吸收进本版 |
| `docs/v0.9.0/V0.9.0_PI_SCOPE.md` | ✅ 当前有效（边界契约） | pi 二次开发 B1~B4 作用域边界唯一权威；§4 V2 的前置 |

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

> 本表已于 **2026-12-07 复跑更新**（上一版 2026-12-02），来源列即复跑命令所在文件。受 `scripts/generate_meta.py --check` 门禁的文档集合 = `AGENTS_DOC_SOURCES`（根 `AGENTS.md` / `CLAUDE.md` / `backend/api`·`backend/services`·`scripts` 三个 scoped `AGENTS.md` / `README.md` / `PROJECT.md`，清单见 `scripts/generate_meta.py:80-88`）+ `docs/ARCHITECTURE.md`——**本 PRD 不在受管集合内**，下表数字须**人工随批同步**（2026-12-07 DEV-0526 发现 2026-12-02 版因 C-5 第二批退役而整体过时：Routers 93→81、Services 147→149、Migrations 146→150、gates 10→9、pytest 4,956→4,943、vitest 768→845）。**采集漂移提示**：`hotspots` / `v1_materials` / `v1_signals` 随采集与 intake job 持续增长，复跑出现 ±10 行属正常（独立复核已在 `reviews/A-2026-12-02-断言复核.md` 记录此抖动），不要把瞬时行数写进发布说明。

**代码规模（可复跑：`python3 scripts/generate_meta.py`）**

| 维度 | 数值 | 来源 |
|---|---|---|
| Routers / core_routers | **81 / 71** | `python3 scripts/generate_meta.py` 输出（2026-12-07 复跑；C-5 第二批退役 6 路由文件） |
| Services | **149** | 同上（`tech_stack` service 文件仍在仓，孤儿待 C-5 第三批） |
| Jobs / Collectors | **56** / 19 | 同上（v0.9.0 V1 +1 `intel_backlog_sweep` / V2 +1 `run_auto_execute_tick`） |
| Migrations | **150** 文件（编号至 153，缺号 066–069） | `ls backend/repository/migrations/*.sql \| wc -l` |
| Feature gates | **9**（默认开 8 / 默认关 1 = mcp） | `backend/config/feature_gates.toml`（`tech_stack` 键随 C-5 第二批退役，DEV-0520） |
| pytest | **4,943 passed / 5 skipped / 0 failed**（2026-12-07 收口批 tip commit `589a244e` 复跑 480.42s；CI `backend` job run `47765714514` 1020s success 独立复验） | `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` |
| Vitest | **845 passed / 117 文件**（2026-12-07 收口批 DEV-0520 实测；CI `frontend` job run `47765714514` success 复验） | `cd frontend && npx vitest run` |
| ~~技能域三行（builtin/v1/total skills）~~ | 已删除 | 2026-11-19 技能域整体退役 |

**库内事实（可复跑：`sqlite3 -readonly backend/hotspot.db "select count(*) from <表>"`，2026-12-02 实测）**

| 表 | 数值 | 备注 |
|---|---|---|
| `hotspots` | **10,448** | 旧记 14,503 作废；差值归因见 §2.3（无自动删除路径 + 一次性人工清理 + 快照时点差）。历史同日复测 10,232 / 10,238 / 10,286 的抖动为采集写入所致，非矛盾。复跑 `sqlite3 -readonly backend/hotspot.db "select count(*) from hotspots;"`；域分布 `sqlite3 -readonly backend/hotspot.db "select intel_domain,count(*) from hotspots group by 1;"` |
| `v1_materials` / `v1_signals` | **9,212 / 9,204** | 自动增长，飞轮无消费者（§3.1） |
| `v1_evidence_receipts` | **18,632** | 真名带 `v1_` 前缀；旧文档 `evidence_receipts` 20 行不可复现 |
| `v1_subjects` | 40 | 收敛候选：降为只读投影 |
| `intel_items` | **155**〔立项基线，测点 2026-12-02 05:00（sweep 前）〕 | draft 129（83% 积压）= 同测点值，**已被 DEV-0461 后续测点取代**：sweep 后 `draft 50 / total 192 = 26.04%`；旧进程未注册新 job 时 06:32 +0800 复测 `draft 58 / total 202 = 28.7%`。复跑 `sqlite3 -readonly backend/hotspot.db "select status,count(*) from intel_items group by 1"` |
| `v1_cases` / `v1_judgments` / `v1_actions` | 11 / 5 / 5 | |
| `v1_runs` / `v1_artifacts` | **4 / 3** | 最新 run 2026-11-15；旧记 0/0 作废 |
| `v1_knowledge` | **6** | 对应 `knowledge_*.md` 仅 3 篇 |
| `advice_drafts` / `org_profiles` | 3 / 1 | 3/3 `match_score=0.5000` 压线 |
| `wiki_items_fts` | **8,324** | md 真源侧 4,916 篇 |
| `attack_techniques` | 244 | |
| `event_types` | **11** | 旧记 5 作废（MP-2 已扩） |
| `pragma user_version` | **0** | 本仓无版本号迁移机制，schema 真相 = 迁移文件序列；旧「schema_version=126」无对应实现 |
| Backups | `backend/backups/`（2026-09-12 快照引用作废） | 以目录内最新 manifest 为准 |

