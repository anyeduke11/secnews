# V0.8.11 AI-Native 资讯工作台 — Pi Agent 推手化 + 三菜单 + 全链路自动 + 埋点

## Context

用户裁决（2026-11-30，两轮 AskUserQuestion 收敛）：
1. **AI 能力深度融入资讯工作台，让 AI 助手成为关键推手**（非单纯导航精简）
2. **Pi agent 驱动自动化/智能化，须具备成熟 agent 能力：上下文管理、tool 调用、skill、系统提示词**
3. 导航一级合并为三菜单（资讯/工作台/设置），批次顺序无异议但**补 spec 规范文档**
4. 验证口径在点击效率之外**补充质量维度验收**

摸底关键事实（三轮 Explore 确认，全部 file:line 可查）：
- 链路断点：intel_extraction 默认被 `agent_engine` gate 关死（jobs/maintenance.py L90-93）；advice 纯手动无 job；`execution_runner` 代码级永久关（toggle.py L20）→ run 永停 queued，全链无人值守不成立
- Pi 引擎基座（backend/agent_engine/ 8 文件 + 仓根 agent-engine/ TS 网关）：**从未成功启动**（node_modules 缺、dist 缺、data 日志空）；client.py L137-143 每次新建一次性 AgentSession 用完 discard（无多轮/上下文管理）；resumeSession 在 runtime.ts L149-157 是死代码（server.ts 从不传 session）；工具 fail-closed 仅 SDK 内置 read/bash/edit/write（builtins.ts），无自定义工具/MCP 注册入口；系统提示词唯一注入点 client.py L119-121（AE_SYSTEM_PREFIX）；现有"skill"实为 7 个 md 模板 + ai_hub 直调（backend/config/{intel,advice,workflow,knowledge}_skills/）
- 既有红线（docs/v0.8.10/DECISION_BRIEF.md L138/L162-164、IMPLEMENTATION_PLAN.md L464）：D5=a gate 默认关是发布前提；引擎不反向调用 ai_hub 与业务 API；前端刻意无 agent UI 消费
- 前端：CopilotCards 走 ai_hub 建议卡；IntelQueuePanel 已展示情报抽取；bandnav 16 chip（khub/library/graph/review 与 KnowledgeTabs 重叠）；/action 11 区块单页堆叠；无 route 级埋点

## 裁决反转项（本计划批准 = owner 新裁决，须落审计留痕）

| # | 原裁决 | 新裁决 | 依据 |
|---|---|---|---|
| R1 | D5=a：agent_engine gate 默认关 | **默认开**（双开关 layers：feature gate true + settings.enabled true；保留一键回关） | AI 推手化前提；T3 演练四项证据保留，新增红线重评（见 R3） |
| R2 | 引擎=可选增强、失败回退 ai_hub、不阻断主链 | **引擎=主执行体**，ai_hub 直调降为降级路径（引擎不可用时回退，语义反转但回退链保留） | 用户明确要求 pi agent 推动全链路 |
| R3 | 引擎不得反向调用业务 API | **放开受控只读业务工具**（127.0.0.1 查询类端点，走既有 outbound TLP=internal 通道）；写操作仍禁（产出走结构化输出→后端落库） | tool 调用能力需求；outbound 默认 TLP=secret + INTERNAL_HOSTS 已含 localhost，不破坏脱敏/白名单机制；**替代原红线的安全阀 = 工具只读白名单** |
| R4 | NAV4 四菜单唯一壳 | **NAV3 三菜单**（资讯/工作台/设置），/knowledge /action 路由树保留不动 | 用户已裁 |

## 设计决策

### D1 Pi 引擎基座活化 + 成熟 agent 能力（对应 R1-R3）
- **活化**：agent-engine/ `npm install`，supervisor 首启冒烟（/health、/status），配置 `HOTSPOT_AGENT_ENGINE_ENABLED=true`、`AE_ALLOW_HOSTS`（dashscope/deepseek/openai + 127.0.0.1）、`AE_CLI_PATH=/opt/homebrew/bin/pi`（本机实装 1.7.0，文档 1.5.2 口径过时一并修）
- **上下文管理**：修 resumeSession 死代码链（server.ts 传 session 字段 → runtime.ts 已有分支激活）；client.py 增加 `session_key` 概念——链路各环节用命名持久会话（`intel-vuln`、`advice-digest` 等，落 data/agent-sessions 既有 session_store_dir），同域抽取累积上下文（含最近 N 条已抽情报摘要防重复）
- **skill 机制**：不引入网关侧 skill 加载（避免 TS 面扩权）。后端组装：TaskRequest 增 `skill` 字段（Python 侧读 backend/config/*_skills/*.md + 本次任务上下文，拼接进 systemPrompt 注入点 client.py L119-121）——现有 7 个 md 模板升级为真 skill 载体，文档"12 个"漂移一并修
- **工具**：`AGENT_ENGINE_TOOLS` 显式配置 read（读工作区）为引擎执行工具；**业务只读工具走 R3 新机制**：网关侧新增 `builtin_fetch`（仅允许 INTERNAL_HOSTS + GET + 响应 ≤64KB + 经 outbound 代理）白名单端点由后端 `agent_tools_registry` 声明（读资讯/读知识/读兴趣标签）；bash/edit/write 保持不放开
- 安全回归：重跑 `scripts/drill_v0810_t3.py` 红线演练 + 新增 R3 只读工具越权用例（写方法拒绝、外网 host 拒绝、超量截断），证据归档 docs/audit/

### D2 AI 推手编排（后端链路）
- intel_extraction_job：解绑"gate 关即 return"（maintenance.py L90-93），改为 gate 关→ai_hub fallback（既有 intel_service.py L145-206 回退链已支持，只删早退），gate 开→引擎+skill+session 路径
- 新 job `advice_auto_tick`（每 30min，core 区注册同 DEV-0440 workflow_sla_tick 先例）：扫新 intel/knowledge → `interest_engine_service` 相关性排序 top ≤10 → 引擎（fallback ai_hub）复用 advice skill 生成 advice_drafts；去重跳过已生成；连续 3 败熔断
- 资讯→知识既有 kl_pipeline 自动流不动；首屏/行动卡消费的都是既有 API + 新 advice 列表排序参数（按 relevance_score desc）

### D3 资讯工作台首屏 = AI 推手主场（前端）
- 三菜单（R4）：`LAYER_DEFS` = 资讯 `/` · 工作台 `/work` · 设置 `/settings`；`SentinelLayer` 加 `'work'`，menuOf 将 knowledge/action/report/search/tags/extract 前缀归 work；**路由树零迁移**，/knowledge /action 路径保留（书签/API 契约不破）；/work 落地页 = 工作台总览（知识增量 + 行动队列摘要 + 管道健康）
- 首屏 AI 推手轨（右栏，不插 feed 中部）：`IntelQueuePanel` 增强「已转知识→已生成计划」链路状态徽标 + 新组件 `AdviceDigestCard`（最新 3 条自动计划，点击 → /action 深链）+ `AiPulseCard`（引擎状态/本轮抽取计数/降级提示——失败可见不造假）
- bandnav 16→10：knowledge 组 khub/library/review 收进 KnowledgeTabs 既有 tab，data 组 quality 并入管道页；/action 11 区块拆 `/action`（队列）`/action/overview`（Exec/Workflow）`/action/console`（CommandConsole/Copilot/ReviewStack），复用 KnowledgeLayout Outlet 先例；gate 降级时空转面板条件渲染（数据可用性驱动，不再无脑挂载）

### D4 完整埋点体系
- migration `144_nav_events.sql`（event: page_view/chip_click/tab_click/card_click, path, ref_path, meta, ts + 索引）；`POST /api/v1/nav/events`（批量）+ `GET /api/v1/nav/stats`（route PV/UV、核心路径漏斗、AI 卡 CTR）
- 前端 `frontend/src/lib/navTrack.ts`（AppShell 路由变化 page_view；chip/card 点击；sendBeacon 卸载兜底）；统计卡挂 `/secnews/analytics`
- AI 推送卡曝光/点击埋 `card_click`（meta 带 intel_id/advice_id + relevance_score）→ CTR 与质量维度数据闭环

### D5 spec 规范交付（用户点名补充）
- **`docs/v0.8.11/V0.8.11_PLAN.md`** 为权威 spec（格式对齐 V0.8.5_PLAN：§0 裁决、§5 路由表、§6 接口消费表、§10 一致性门），含 R1-R4 红线反转全文
- `docs/audit/V0811_AI_WORKBENCH_DECISION_2026-11-30.md` 裁决留痕 + 演练证据
- 权威 PRD §2.1 壳层改写；V0.8.5_PLAN §5 加 superseded 注记；根 AGENTS.md + frontend/src/AGENTS.md 硬规则 0 同步 NAV3+引擎主执行体口径；ROUTE_REGISTRY 登记 /work、nav API、/action 子路由
- 守卫同批改写：nav4_shell.test.tsx（LAYER_DEFS 断言 4→3、chip ≤10、/action 子视图、AI 卡存在性）+ AppShell.test.tsx；新守卫锁定"R3 只读工具白名单不得含写端点"

## 批次执行顺序

| 批 | 内容 | 验证门禁 |
|---|---|---|
| B0 | spec 文档先行（D5 全套 docs/audit/V0.8.11_PLAN.md，含 R1-R4）+ 计划批准留痕 | 文档评审通过（即本计划批准） |
| B1 引擎活化 | D1 活化+session 持久化+skill 注入+只读工具白名单+配置；旧 agent_bridge CLI 直调死代码清理登记 | 首启冒烟 /health OK；resume 多轮实测；pytest agent_engine 域测试 + 新越权用例；T3 重演练 PASS |
| B2 推手链路 | D2 全部（job 解绑改造 + advice_auto_tick + interest 加权） | pytest -k "intel_extract or advice_auto"；模拟一条资讯端到端 ≤2h 出草案集成测试 |
| B3 埋点 | D4 全部（migration+API+navTrack+stats 卡） | pytest + tsc + vitest；事件落表实查 |
| B4 前端重构 | D3 全部（三菜单+首屏推手轨+bandnav+/action 拆视图）；守卫测试同批改写 | tsc + vitest 全量 + vite build；三态主题浏览器走查 console 0 错误 |
| B5 收口 | 全量门禁、结构指标基线表、generate_meta --fix + ARCHITECTURE、F5 复核 reviews/B-V0811.md、DEV_LOG（最大号+1）+ split_devlog | 全部通过后收口 |

## 验证标准

**功能/效率**：
- 核心路径「资讯→知识点→行动计划」≤3 击（结构硬验收：feed 卡 1 击进知识详情、2 击达关联计划卡、3 击达 /action 执行位）
- 埋点上线后 7 天窗口用 nav_stats 漏斗回谈点击效率 30% 目标；bandnav chip 16→10、冗余入口（gate 空转面板 3 个）清零
- 默认配置全新资讯 ≤2h 无人工走完 采集→情报→知识→计划草案（集成测试证明，非人工点按钮）

**质量维度（用户点名补充）**：
- AI 抽取准确率：B5 抽 30 条情报草案人工核查（实体/域分类正确率 ≥85%）；重复抽取率 ≤5%（session 上下文防重效果）
- 计划可执行性：advice_drafts 字段完整率 100%（必填 action/target/deadline 建议项），动作可跳转率 ≥90%（深链有效）
- 推送相关性：AI 卡 CTR 对照行业 feed 推荐基准 2-5%；低于下限调 interest 阈值再验证（数据驱动，不预设改动）
- 时效性：从 intel 生成到对应 advice 草案 P95 ≤1h

**兼容与回滚**：
- 50 条既有路由路径不变、API 契约零破坏、attention_events 不受影响；引擎故障自动降级 ai_hub（降级提示可见，不静默）
- 回滚点：B1 引擎问题 → gate 一键回关即回 v0.8.10 行为；B4 导航问题 → 单 commit revert 回 NAV4；红线反转若复核不过 → R3 工具白名单可单独禁用而保留 R1/R2

## 风险披露（fail loud）

1. 引擎基座从未跑过，B1 首启可能暴露打包/依赖问题（node_modules 安装、pi 1.7.0 SDK 方言与文档 1.5.2 差异）——B1 独立批即为此设
2. R1-R3 红线反转推翻 T3 演练与 DECISION_BRIEF 既有结论，须本计划批准视为 owner 新裁决；复核员如判不成立则 R3 降级为纯 prompt 注入（无 fetch 工具），D1 其余不动
3. 文档"12 个 skill"与实存 7 个漂移、agent_bridge 旧 CLI 死代码——B1 一并清偿登记
4. token 预算已超本档 70% 线，执行阶段建议按批次新会话接力（每批收尾 DEV_LOG handoff）
