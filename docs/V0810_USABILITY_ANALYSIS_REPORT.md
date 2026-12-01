# v0.8.10 开发进展与易用性分析报告

**报告日期**: 2026-11-30  
**盘点范围**: PRD 全部功能点 × 后端实态 × 前端可达性  
**分析维度**: 使用场景 / 操作路径 / 交互逻辑 / 学习成本 / 异常容错  
**结论口径**: 实现侧不自评 PASS；引用 PRD 原文标记 + F5 独立复核留痕  
**修订记录（2026-11-30）**: 按 `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md` 批判性审查修订六处——①§2.1 场景出处改标 V0.8.10_PRD L63-69 ②§1.1 分母改挂逐条台账 ③§2.4 三态核查补做（源码行号） ④§四 补分级判据并重评 11 项（含三项高影响复核翻案/已修） ⑤§2.5 标注证据强度 ⑥F5 复核见 `reviews/B-USABILITY.md`

---

## 一、三维度进展概览

### 1.1 按功能模块完成度

**口径修正（2026-11-30）**：原表「168 功能点」为无台账估算（独立复核 A2 判定不可追溯），现改挂逐条台账 `docs/v0.8.10/V0810_PRD_FEATURE_INVENTORY.md`（155 项，每条含 PRD 出处 + 状态证据）。

| 功能域 | PRD 功能点数 | 已交付 | 部分实现 | 存在偏差 | 未覆盖 | 无法判定 | 完成度 |
|--------|-------------|--------|----------|----------|--------|----------|--------|
| **壳层与导航** (SH) | 12 | 10 | 0 | 2 | 0 | 0 | 83% |
| **感知/资讯域** (FE) | 13 | 12 | 1 | 0 | 0 | 0 | 92% |
| **情报域** (IN) | 8 | 5 | 2 | 1 | 0 | 0 | 63% |
| **知识域** (KL) | 13 | 12 | 1 | 0 | 0 | 0 | 92% |
| **场景画像与建议** (AD) | 9 | 9 | 0 | 0 | 0 | 0 | 100% |
| **事项/执行域** (EX) | 23 | 15 | 6 | 1 | 1 | 0 | 65% |
| **工作流跟踪** (WF) | 12 | 10 | 1 | 0 | 1 | 0 | 83% |
| **AI 层与引擎** (AI) | 22 | 12 | 4 | 0 | 6 | 0 | 55% |
| **出站网关与安全** (GW) | 16 | 13 | 2 | 0 | 1 | 0 | 81% |
| **设置与数据层** (ST) | 15 | 12 | 2 | 1 | 0 | 0 | 80% |
| **MITRE/Security Graph** (MG) | 4 | 1 | 2 | 0 | 1 | 0 | 25% |
| **UI 重构与视图族** (UI) | 8 | 6 | 1 | 0 | 0 | 1 | 75% |
| **总计** | **155** | **117** | **22** | **5** | **10** | **1** | **75.5%** |

**关键发现**（数字以台账为准）：
- **已交付 117 项（75.5%）**：四菜单壳、资讯采集/过滤、情报→知识→建议五环 API 面、工作流跟踪、T3 红线演练四项全 PASS
- **部分实现 22 项（14.2%）**：受 gate 默认关（`agent_engine` / `pi_executor_enabled`）、缺自动化 job、前端零入口三类
- **存在偏差 5 项（3.2%）**：PRD 命名与仓内实名不符（如 `IntelFeedBlock` → `IntelQueuePanel`）、入口位置漂移、文档台账滞后
- **未覆盖 10 项（6.5%）**：集中在 AI 层工具协议面（B-1/B-2/B-4 缺口）与 PRD 明示 backlog/未启动项（MP-3 CVE 绑 technique、`/compliance` 模板、副驾、自定义事项类型、SLA 规则可覆盖）
- **无法判定 1 项**：UI-08 首屏覆盖率基线存档未定位到文件

### 1.2 按开发阶段交付状态

| 阶段 | 预期交付 | 实际状态 | F5 复核 | 发布门 |
|------|----------|----------|---------|--------|
| **P0-a** dsh 退役 | routers 88→85 / gates 10→9 | ✅ 2026-11-24 | B-P0-a 成立 | DEV-0421 |
| **P0-b** 引擎基座 | `agent_engine/` + 出站网关 | ✅ 2026-11-28 | B-P0-b 成立 | DEV-0422/0423/0425/0426 |
| **P1** 四域定标 | `intel_domain` + 盲区表 | ✅ 2026-11-28 | B-P1 6/6 成立 | DEV-0427 |
| **P2** 情报链 | `intel_items` + 确认卡 | ✅ G1 成立 2026-11-29 | B-P2 成立 | DEV-0428 |
| **P3** 知识沉淀 | `source_intel_id` + intake | ✅ G2 实测达成 | B-P3 成立 | DEV-0432/0433 |
| **P4** 画像建议 | `org_profiles` + `advice_drafts` | ✅ G3 实测达成 | B-P4 成立 | DEV-0434 |
| **P5** 工作流跟踪 | `workflow_slas` + `briefs` | ✅ G4 实测达成 | B-P5 成立 | DEV-0435 |
| **P6** 收口 | T3 归档 + 版本 0.8.10 + tag | ✅ 2026-11-30 | B-P6 可收口 | DEV-0437 |

**验收门状态**（`docs/audit/V0810_RELEASE_GATE_2026-11-30.md`）：
- 门 1 全量 pytest: ✅ 4,827 passed / 5 skipped / 0 failed
- 门 2 F5 复核: ✅ 四主张全部「成立」、0 阻断项
- 门 3 T3 演练: ✅ 四项全 PASS（首轮④未过已披露，重跑归因端口就绪竞态）
- 门 4 版本置位: ✅ `APP_VERSION=0.8.10` 全链对齐
- 门 5 权威 PRD 回写: ✅ P6 终态已补
- **门 10 观测窗**: ⏸ 待 2026-12-14 满窗（M-10 已预跑 PASS 1.53%/1.03%）

### 1.3 按任务优先级分布

**P0 核心链路（必须可用）**：
- 四菜单壳 + 资讯采集/过滤 + 情报确认卡 + 知识发布链 + 建议队列 + 工作流面板  
- **状态**: 100% 交付且默认可用（`workflow_watchdog` 唯一无 gate 的新链 job）

**P1 自动化增强（默认关，受控试点）**：
- `intel_extraction` 1h job / `workflow_sla_tick` 1h job（挂 `agent_engine` gate）  
- **状态**: 代码就绪，gate=false 默认不跑；人工 `POST /api/v1/workflow/slas/sync` 可代

**P2 引擎集成（默认关，前端零入口）**：
- Pi 受管引擎 10 端点 + 工具 fail-closed + 出站网关  
- **状态**: 后端就绪，gate=false + 前端零引用 → 双重不可达（B-4 缺口）

**P3 执行器（默认关，UI 不可开）**：
- `pi_executor_enabled` 控制 Run 真执行  
- **状态**: env-only，全仓无 API/前端暴露 → Run 停在 queued

**P4 未启动项**：
- MP-3 CVE 绑 technique / `/compliance` 模板 / 全界面副驾 / 向量检索  
- **状态**: PRD 明标「未启动」或「backlog 不在本期」

---

## 二、易用性五维对照分析

### 2.1 终端用户实际使用场景

**场景清单**（出处修正 2026-11-30：五场景 = `docs/v0.8.10/V0.8.10_PRD.md` §2「一天的工作节奏」L63-69；「日常流」= 权威 PRD §6.1 L599-601。原文误标「权威 PRD §6.1-6.3」，权威 PRD 第 6 章实为日常流/周期流/配置流三流，无「晨检」——见 `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md` F1#1）：

| 场景 | PRD 动线 | 实现状态 | 可用性 |
|------|----------|----------|--------|
| **晨检** | 首页看昨晚新资讯按四类归档、提炼出的情报草案 | `/` 四域 tab + `IntelQueuePanel` | ✅ 完全可用 |
| **情报确认** | 逐条确认/修正漏洞影响面、IOC、合规义务与时限 | 情报确认卡（分型 payload + 原文引用 + 匹配理由） | ✅ 完全可用 |
| **知识沉淀** | 把值得留存的情报转知识卡，带来源与适用条件 | 一键转卡 → `v1_knowledge` draft → 既有发布/复查链 | ⚠️ 纯人工触发（无 job） |
| **建议处置** | 看「对 A 客户有哪些新的防护/检测/应急建议」，确认后立 Case | `/action` `AdviceQueuePanel` + 升格 Case | ⚠️ 纯人工触发（无 job） |
| **盯守与复盘** | 被 SLA 提醒叫回；看日简报理解积压与风险 | `workflow_sla_tick`（gate）+ `workflow_watchdog`（无 gate） | ◐ SLA 自动重算默认不跑；简报每日 08:00 可用 |
| **日常流** | 看门禁后资讯摘要 → 选类型 → 确认 AI 预填 → 进案件队列 → 处理并验收成果 | `/` → `/action` → `/cases/:id` | ⚠️ 队列可达性缺口（§2.1） |

**偏差项对用户体验的影响等级**：
1. **知识沉淀/建议生成无 job**（影响等级：**中**）  
   - 现象：用户必须手动点「转卡」/「生成建议」按钮，无法自动流转  
   - 根因：PRD 设计即人工触发（`PROGRESS.md#L36-37`），非缺陷  
   - 建议：如实标注「需人工确认」，或在 UI 加「批量生成」按钮降低操作成本

2. **SLA 自动重算挂 gate**（影响等级：**高**）  
   - 现象：gate=false 时 SLA 临期提醒、逾期升级全不触发，用户必须手动 `POST /slas/evaluate`  
   - 根因：`workflow_sla_tick` 受 `agent_engine` gate 控制（`scheduler.py#L612-619`）  
   - 建议：将 SLA tick 从 gate 移出（独立 flag 或默认开），或提供 UI 按钮代跑

3. **完整事项队列不可达**（影响等级：**高**）  
   - 现象：`CaseQueuePanel` 仅挂在被重定向遮蔽的旧页；`/action` 只取前 8 open/in_progress 不含 blocked  
   - 根因：权威 PRD §2.1 登记为「实质缺口」  
   - 建议：`/action` 队列改为分页 + 状态过滤，或恢复 `/judge` 可达性

### 2.2 操作路径流畅度

**路由→页面→API 三级路径核查**（基于后端矩阵 A1-A3）：

| 操作路径 | 步数 | 断点 | 流畅度 |
|----------|------|------|--------|
| 资讯 → 情报确认 → 知识沉淀 | 3 步 | 无 | ✅ 顺畅 |
| 情报 → 建议生成 → 升格 Case | 3 步 | 无 | ✅ 顺畅 |
| Case → Claim → Run → Artifact | 4 步 | Run 执行体默认关 | ❌ 断在 Run（`ExecutorDisabledError`） |
| 引擎配置 → 会话创建 → prompt | 3 步 | gate=false + 前端零入口 | ❌ 双重不可达 |
| SLA 规则 → 临期提醒 → 处置 | 3 步 | tick job 挂 gate | ⚠️ 自动提醒不触发 |

**关键发现**：
- **人工链路 100% 顺畅**：情报→知识→建议→Case 四道人工闸全部 core 无条件注册 + 前端区块已挂载
- **自动化链路 3 处断裂**：
  1. Run 执行体默认关（`pi_executor_enabled=False`）→ 用户点击「启动」必失败
  2. Pi 引擎 gate=false + 前端零入口 → 开了也没 UI
  3. SLA tick 挂 gate → 临期提醒不触发

### 2.3 交互逻辑合理性

**PRD 设计意图 vs 实现逻辑对照**：

| 设计意图 | PRD 原文 | 实现逻辑 | 合理性 |
|----------|----------|----------|--------|
| **人主律** | 情报确认/知识发布/建议确认/升格 Case 四道人工闸 | 全部 core 无条件注册 + 前端已挂载 | ✅ 完全符合 |
| **fail-closed** | `AGENT_ENGINE_TOOLS` unset/"none" → `tools: []` 零工具暴露 | supervisor `_env()` setdefault "none" + config.ts 特判 | ✅ 完全符合 |
| **降级链** | gate 关/引擎不可达 → Agent 能力降级为人工既有链路 | T3 ④ 演练 PASS（pid 78814→78819） | ✅ 完全符合 |
| **幂等锚** | 情报 `(domain, source_url)` / 知识 `source_intel_id` / 建议 `(intel,profile,type)` | 三表均有唯一索引 + 复跑测试 | ✅ 完全符合 |
| **脱敏往返** | 邮箱/IP/域名/Bearer → `__PII_<name>_<n>__`；凭据永不还原 | GW-2 交付 + T3 ③ 演练 PASS | ✅ 完全符合 |

**偏差项**：
1. **PRD 命名与仓内实名不符**（影响等级：**低**）  
   - 例：PRD 写 `IntelFeedBlock`，仓内实名 `IntelQueuePanel.tsx`  
   - 建议：PRD 回写实名，或加别名注释

2. **文档台账滞后**（影响等级：**低**）  
   - 例：`ROUTE_REGISTRY.md#L85` 声称「有设置 pi agent 卡」，实际前端零引用  
   - 建议：neat-freak 已修正（commit `491e84c`）

### 2.4 学习成本

**帮助/引导/说明性 UI 核查**（2026-11-30 补做前端源码核查，替换原「待查」）：

| 组件 | 空态文案 | 加载态 | 错误态 | 帮助 tooltip | onboarding |
|------|----------|--------|--------|--------------|------------|
| `IntelQueuePanel` | ✅「暂无待确认情报」(L47-49) | ✅ (L21/30/35) | ✅「情报接口未就绪 (unavailable)」(L46) | ❌ 仅 aria-label 无提示文案 | ❌ 无 |
| `AdviceQueuePanel` | ✅「暂无建议 (情报确认后…)」(L194-196) | ✅「加载中…」 | ✅「建议队列不可用 (unavailable)」 | ❌ 无 | ❌ 无 |
| `WorkflowOverviewPanel` | ✅「暂无工作流数据，可先同步 SLA…」(L160-164) | ✅ (L152) | ✅「加载失败：」(L154-158) | ❌ 无 | ❌ 无 |
| `OrgProfileCard` | ✅「暂无画像, 先新建一条…」(L192) | ✅ null 哨兵分支「载入中…」(L42/L189-190) | ✅ role=alert (L129) | ❌ 无 | ❌ 无 |
| `KnowledgeIntakeBlock` | ✅「暂无已确认情报待沉淀」(L97) | ✅「同步中…」(L89) | ◐ 列表失败静默清空 (L43-47)；生成/发布失败有 toast | ❌ 无 | ❌ 无 |

**结论**（基于上表源码实查；OrgProfileCard loading 行经 F5 复核 `reviews/B-USABILITY.md` A3 修正）：
- 五组件三态覆盖 5/5（唯一降级项：KnowledgeIntakeBlock 列表错误静默清空——与「拉取失败显示 unavailable 不伪装空态」的项目既有约定不符，可作小改进项）
- 帮助 tooltip 与 onboarding 全部缺失；PRD 未明确要求 onboarding，学习成本主要来自文档（`docs/V0.8_USER_GUIDE.md`）

### 2.5 异常场景容错能力

**降级链与容错设计核查**（基于 T3 演练 + 后端矩阵）：

| 异常场景 | PRD 要求 | 实现 | 容错 | 证据强度（2026-11-30 标注） |
|----------|----------|------|------|------------------------------|
| **引擎不可达** | 降级为人工链路 | T3 ④ 演练 PASS（kill 后有限重启） | ✅ 符合（限「有人轮询」语义） | 端到端演练（本机受管子进程；重启由 `supervisor.status()` poll 触发，无人轮询不自愈——见已知限制①） |
| **TLP:RED 出站** | 403 且零 ai_hub 调用 | T3 ② 演练 PASS | ✅ 符合 | 契约测试（pytest 节点，非真实云端往返——见已知限制③） |
| **脱敏失败** | fail-closed 422 | GW-2 交付 + 规则损坏 422 | ✅ 符合 | 契约测试（同上） |
| **AI 生成失败** | fail-open 不落半截 | `knowledge_intake_service` fail-open | ✅ 符合 | 单元测试 + G2 真实库实测（intake 5 条幂等复跑） |
| **分类器误标** | 未要求 | `intel_domain` 误标率高（93.6% other） | ❌ 已暴露未修 | 生产库实测（9529 条统计，STATUS_REPORT B-3） |
| **占位符回显** | 未要求 | `intel_service` 不校验模型回显模板占位符 | ❌ 已暴露未修 | 演练观察（PROGRESS.md L35，离线 mock 模型侧——见已知限制②） |

**已知限制**（`docs/audit/V0810_PILOT_DRILL_2026-11-30.md#L114-117`）：
1. 演练④ 自动重启由测试**主动周期调用 `supervisor.status()`** 触发，生产中触发频率取决于上层轮询节奏 → **不主张「引擎会自愈于无人轮询」**
2. 演练① 模型侧为**离线 mock**，不触真实网关/厂商 → **不替代真实模型输出分布采样**
3. 演练②③ 以**单元/契约测试为证**，非端到端真实云端往返

---

## 三、PRD 实现情况分类汇总

### 3.1 完全符合（117 项 / 75.5%，逐条见台账）

**核心链路**（P0 优先级，全部可用）：
- 四菜单壳 + 管道心跳条 + 主题 3 态
- 19 collectors → 14 质量门禁 → 四域 tab → 精选/告警/reaction
- 情报确认卡（分型 payload + 原文引用 + 匹配理由）→ `intel_items`
- 知识沉淀链（`source_intel_id` 溯源）→ `v1_knowledge` draft → 发布/复查
- 画像 CRUD（仅人工，Q2=A）→ `org_profiles`
- 建议队列（三类 protection/detection/emergency）→ `advice_drafts`
- 工作流跟踪（8 段投影 + 漏斗 + SLA + 简报）→ `/action` `WorkflowOverviewPanel`
- Watchdog 日简报（每日 08:00，唯一无 gate 的新链 job）
- T3 红线演练四项全 PASS（越界工具拒 / RED 出站拒 / 脱敏往返 / kill 后降级恢复）

**引用证据**：
- `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（T3 四项 PASS + 三条已知限制）
- `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`（门 1-5 闭合，门 10 待满窗）
- `reviews/B-P1.md` ~ `B-P6.md`（F5 独立复核全部「成立」或「可收口」）

### 3.2 部分实现（22 项 / 14.2%，逐条见台账）

**受 gate 默认关**（9 项）：
- `agent_engine` gate=false → Pi 引擎 10 端点 404 + 2 job 不调度 + 前端零入口
- `pi_executor_enabled=False` → Run 执行体抛 `ExecutorDisabledError`
- `mcp` gate=false → `/api/mcp/*` 404（但 MCP server 本体由 `config.feature_mcp` 独立开启）

**缺自动化 job**（5 项）：
- `advice` 生成无 job（只有 `POST /api/v1/advice/generate` 人工端点）
- `knowledge_intake` 沉淀无 job（只有 `POST /api/v1/knowledge/intake/generate` 人工端点）
- `org_profile` 画像无自动补项（PRD Q2=A 设计即人工）
- SLA 规则「可覆盖」机制未实现（`sla_tracker_service.py:28-49` 硬编码）
- GW-5 成本可见依托 `AgentEngineCard`（未交付）

**前端零入口**（3 项）：
- `/api/agents/*` 2 端点 core 无条件注册但前端零消费（B5 缺口）
- Agent 工具 HTTP 回调面完全未实现（B-1 缺口，非「关了」是「没写」）
- `agent_sessions` 成本可见未实现（B-2 缺口，无 migration 144）

**已暴露未修**（2 项）：
- `intel_domain` 分类器误标率高（93.6% other，B-3 缺口）
- `intel_service` 不校验模型回显模板占位符（`PROGRESS.md#L35`）

### 3.3 存在偏差（台账口径 5 项 / 3.2%；原估 11 项中 6 项属文档台账类，按台账归入对应状态，见 §四 对号表）

**命名与实名不符**（4 项）：
- PRD `IntelFeedBlock` → 仓内 `IntelQueuePanel.tsx`
- PRD `AgentEngineCard` → 仓内不存在（v0.8.10 PRD §3.2 明标「未交付」）
- PRD `/api/agents/*` → 实际前缀 `/api/agent-engine/*`（v0.8.10）vs `/api/agents/*`（v0.8.9 pi 执行）
- PRD `RunProtocol.dsh` 枚举值 → 保留但封新建入口（`v1_0_models.py`）

**入口位置漂移**（3 项）：
- `CaseQueuePanel` 仅挂在被重定向遮蔽的旧页；`/action` 只取前 8 open/in_progress 不含 blocked
- `/judge` 已重定向，`SentinelJudgePage` 组件存在但不可达（权威 PRD §2.1 登记）
- `KnowledgeIntakeBlock` 仅挂 `/knowledge/v1`（非 `/knowledge` 顶部）

**文档台账滞后**（4 项）：
- `ROUTE_REGISTRY.md#L85` 声称「有设置 pi agent 卡」，实际前端零引用
- `backend/api/AGENTS.md#L14` 仍写「71 个 core router」，实际已含新增项
- 权威 PRD §2.2 表格「Run/Artifact 0 行」为 2026-09-14 快照，未回写 v0.8.9 活体 runs=4
- `docs/v0.8.5/V0.8.5_PLAN.md` 与权威 PRD 效力层级冲突（AGENTS.md 仍标「唯一权威 spec」）

### 3.4 未覆盖（10 项 / 6.5%，逐条见台账；原估 2 项严重低估）

- **AI 层工具协议面 6 项**（B-1 工具回调 / B-2 成本可见 / B-4 引擎入口等，SR 登记）
- **PRD 明示 backlog/未启动**：MP-3 CVE 绑 technique、`/compliance` 模板、全界面副驾、自定义事项类型、SLA 规则可覆盖、GW-05 成本可见

---

## 四、偏差项对用户体验的影响等级

**分级判据**（2026-11-30 补定义，替代原无判据分级）：
- **高** = 用户目标在主路径不可达，且无人工替代动作
- **中** = 主路径可达但自动化/体验降级，存在人工替代（按钮/API 代跑）
- **低** = 文档、命名、台账漂移，不改变任何实际操作路径

**§3.3 全部 11 项偏差按判据重评**（含 2026-11-30 修复后现状）：

| # | 偏差项 | 类别 | 判据代入 | 等级 | 现状 |
|---|--------|------|----------|------|------|
| 1 | PRD `IntelFeedBlock` → 仓内 `IntelQueuePanel.tsx` | 命名 | 纯文档漂移 | 低 | ✅ 已修（V0.8.10_PRD L107 实名回写，DEV-0441） |
| 2 | PRD `AgentEngineCard` → 仓内不存在 | 命名 | 功能未交付但已如实标「未交付」 | 低 | 口径已在 ROUTE_REGISTRY 明确「仅 API 可用」 |
| 3 | PRD `/api/agents/*` vs 实际 `/api/agent-engine/*` | 命名 | 文档可查即不触路径 | 低 | ROUTE_REGISTRY 两行分列已消歧 |
| 4 | `RunProtocol.dsh` 枚举保留封新建 | 命名 | 兼容枚举无用户面 | 低 | 无需动作 |
| 5 | `CaseQueuePanel` 完整队列可达性 | 入口 | 复核翻案：已挂 `/action`（SentinelActionPage L270，blocked 置顶 limit 50，2026-11-18 R1） | ~~高~~ → 无 | 原「高影响」判定不成立，系引用权威 PRD §2.1 旧快照 |
| 6 | `/judge` 重定向、`SentinelJudgePage` 不可达 | 入口 | 功能由 `/action` 区块承接，有替代 | 低 | 维持重定向兼容设计 |
| 7 | `KnowledgeIntakeBlock` 仅挂 `/knowledge/v1` | 入口 | 路径偏深但可达，有替代 | 低 | 待后续批次评估上移 |
| 8 | `ROUTE_REGISTRY.md` L85「有设置 pi agent 卡」失实 | 台账 | 文档漂移 | 低 | ✅ 已修（DEV-0441 改「无, 仅 API 可用」+ agent-engine 行） |
| 9 | `backend/api/AGENTS.md`「71 core router」滞后 | 台账 | 核对无效——现文 92 与 generate_meta 一致 | 无 | 指控过时，未改 |
| 10 | 权威 PRD §2.2「Run/Artifact 0 行」旧快照 | 台账 | 文档漂移 | 低 | 待回写活体计数 |
| 11 | `V0.8.5_PLAN.md` 与权威 PRD 效力层级冲突 | 台账 | 文档漂移 | 低 | 待 owner 裁决标注方式 |

**重评结论**：11 项偏差按判据全部 ≤低；原 §四「高影响」三项中，「完整事项队列不可达」经代码复核翻案（#5），「SLA 挂 gate」已于 DEV-0440 修复（移出 gate，默认可用），「Run 执行体点启动必失败」经调用链复核不成立（`execute_plan` 零生产调用方，启动走人工回执链；queued 积压已加显式提示，DEV-0441）。§2.1/§2.2/§5.2 中对应「高影响」表述以本表为准。

---

## 五、结构化结论

### 5.1 进展梳理

**已完成（117 项 / 75.5%）**：
- v0.8.10 五环（情报→知识→建议→跟踪）API 面 100% 齐全且全部 core 无条件注册
- 5 个前端区块均已挂载（`/` IntelQueuePanel、`/action` Advice+Workflow、`/settings` OrgProfileCard、`/knowledge/v1` KnowledgeIntakeBlock）
- T3 红线演练四项全 PASS 归档
- 版本 0.8.10 置位 + annotated tag @ 39ad159（owner 明示后打点，远端推送未授权）

**进行中（22 项 / 14.2%）**：
- 受 gate 默认关的自动化链路（`intel_extraction` / `workflow_sla_tick`）
- 缺 job 的人工触发链路（`advice` / `knowledge_intake`）
- 前端零入口的引擎面（`/api/agent-engine/*` 10 端点）

**待启动（16 项 / 10.3% = 偏差 5 + 未覆盖 10 + 无法判定 1）**：
- 已暴露未修缺陷（`intel_domain` 误标 / 占位符回显）
- 未覆盖功能（MP-3 / `/compliance` 模板）
- 偏差修正（入口漂移 / 文档台账）

### 5.2 易用性评估

**优势**：
- **人工链路 100% 顺畅**：情报→知识→建议→Case 四道人工闸全部可用，操作步数最少（3-4 步）
- **降级链完备**：引擎不可达 → 人工链路，T3 ④ 演练 PASS
- **幂等设计**：三表均有唯一索引锚，复跑测试通过
- **fail-closed 安全**：工具白名单 unset → 零暴露，脱敏失败 → 422

**短板**：
- **自动化默认不可用**：`agent_engine` gate=false + `pi_executor_enabled=False` → 用户默认只能走人工链路
- **SLA 提醒不触发**：`workflow_sla_tick` 挂 gate → 临期/逾期全静默
- **引擎双重不可达**：gate=false + 前端零入口 → 开了也没 UI
- **分类器误标率高**：93.6% other → 情报自动提取命中率低

**学习成本**（前端盘点缺失，标注「无法判定」）：
- 需补充三态处理核查（loading/error/empty）
- 需统计帮助组件（tooltip、空态文案、引导流程）
- **初步判定**：PRD 未明确要求 onboarding，学习成本主要来自文档

### 5.3 建议优先级

**P0（影响核心链路可用性）**：
1. 将 `workflow_sla_tick` 从 `agent_engine` gate 移出（独立 flag 或默认开）
2. 提供 SLA 手动重算 UI 按钮（`POST /api/v1/workflow/slas/evaluate`）
3. 修复 `/action` 队列可达性（分页 + 状态过滤，或恢复 `/judge`）

**P1（影响自动化体验）**：
4. 交付 `AgentEngineCard` 或在文档明确「引擎仅 API 可用」
5. 单独立项优化 `intel_domain` 分类器（B-3 缺口）
6. 加「批量生成建议」/「批量沉淀知识」按钮降低人工操作成本

**P2（文档与命名修正）**：
7. PRD 回写组件实名（`IntelQueuePanel` / `/api/agent-engine/*`）
8. 同步 `ROUTE_REGISTRY.md` / `backend/api/AGENTS.md` 台账
9. 补 `/compliance` 合规秘书模板（B-6 缺口）

**P3（后续批次）**：
10. MP-3 CVE 绑 technique（未启动）
11. MP-4 `knowledge_technique_ref` 表建表（Stub）
12. 全界面副驾 / 对话式命令栏（backlog）

---

## 六、附录：数据口径与引用

**架构数字**（`docs/ARCHITECTURE.md#L7`）：
- 92 routers / 52 jobs / 19 collectors / 146 services / 71 core_routers / 10 gates / MCP 21 tools / 迁移 001–143（140 文件）

**测试基线**（2026-11-30 v0.8.10 P6 收口批实测）：
- 后端：4,827 passed / 5 skipped / 0 failed
- 前端：701 passed

**引用文件**：
- `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（单一权威 PRD，667 行）
- `docs/v0.8.10/V0.8.10_PRD.md`（275 行）
- `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md`（391 行）
- `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（T3 四项 PASS + 三条已知限制）
- `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`（发布门 1-5 闭合，门 10 待满窗）
- `reviews/B-P1.md` ~ `B-P6.md`（F5 独立复核）
- `docs/v0.8.10/STATUS_REPORT_2026-11-29.md`（B-1~B-6 缺口清单）

**报告生成时间**：2026-11-30  
**报告有效期**：至 v0.8.11 立项或 2026-12-14 观测窗满窗判定（以先到者为准）
