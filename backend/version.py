"""应用版本号单一来源 (Single Source of Truth)。

所有需要展示应用版本的地方 (main.py FastAPI(version=...)、
exceptions.py 错误响应体、/api/health 等) 一律从这里 import,
禁止在别处再硬编码应用版本号。

注意: API 响应体内的 ``version`` 字段若表示 *数据格式/协议版本*
(如 export envelope、sync bundle), 与应用版本无关, 不受此约束。

v0.4.3 (2026-08-16): 结构收敛 + 复利引擎落地 — 软分层 Core/Extension 架构,
见 docs/v0.4.3_prd.md。

v0.5.0 (2026-08-23): llm-wiki-2.0 数据底座 + ai_hub 单出口 — M3.5 Task13/14
graph.json 6 边运行时填入 + 一次性迁移 4149 items / 96 concepts; M5 Task19
合并 llm_service+ai_service 为 ai_hub 单出口 (ai_scores 写路径唯一);
见 docs/v0.5_refactor_plan/README.md。

v0.5.1 (2026-08-25): v0.6 P0 清场第一批 — ⑥ ai_hub 双引擎收敛
(AIService sensenova 硬编码并入 llm.yaml 单一来源) + ③ scheduler/jobs.py
按域拆分为 jobs/ 包 (空壳门面) + ⑤ 凭据单一来源 (settings 明文收敛);
见 docs/v0.6_ai_workstation_plan.md §P0。

v0.6.0 (2026-08-27): CRM 业绩座舱正式发版 — security-cockpit 方案 C 完整移植。
T1 PRD (用户故事/状态机/KPI) + T2 migration 071 三表 + T3 三路由 + T4 /crm 页面
+ T5 全栈 E2E 闭环; crm feature gate 扩展域接入; 见 docs/COCKPIT_PRD.md。

v0.7.0 (2026-08-28): workbench 报纸版 100% 接管 (Step 2 物理删除)
Step 1 (D.1-D.7) 灰度通过后, 物理删除 19+4 个 .tsx (3 三层目录 + 4 cognitive mode) + 10+6 路由;
workbench_legacy gate 退役; 根路径 / 与 404 fallback 跳 /workbench;
ReviewMode + DeepReadMode 保留为主路径, 8 个 knowledge 域组件 (KnowledgeImport/Process/Compile/Compound/FavoritesView/AttentionHeatmap) 不变;
迁移 checklist docs/v0.7_migration_checklist.md (199 行) 全 ✅.

v0.8.0 (2026-09-04): v0.8 Skills — Skill/Playbook 双轨看板型 AI 智能体 (Phase A/B/C/D 全绿)
Phase A: trigger_gate 包 (限流 + trigger_tickets 持久化队列 + 三档优先级) + skill_registry 包
(20 内置 skill 静态注册 + 反模式 linter) + /api/skill-registry API + /skill-store 前端;
Phase B: agent_loop 五阶段 + agent_memory v2 + worker 执行接线 + B6 详情页/历史回放/反馈打分;
Phase C: playbook_engine (skill/api/condition 三类 Step) + cron 调度持久化 + skill_builder
(user_skills 表 + 4 步向导) + skill_eval 5 黄金 fixtures 评测框架;
Phase D: webhook/KL 事件/collector failure 三触发源 + /dashboard 看板 + i18n 双语补齐;
见 docs/V0.8_REFACTOR_PLAN.md / docs/V0.8_USER_GUIDE.md。
注: Phase A/B/C 的 trigger_gate / skill_registry / skill_builder / skill_eval / playbook_engine
(及 agent_loop / agent_memory / worker_coordinator) 已于 2026-11-19 随技能域整体退役删除,
本节仅作历史记录 (version 保持 0.8.9, 不因删除变动)。

v0.8.1 (2026-09-05): 运行时弹性层 + Skills 通电 — Day 0 graceful shutdown
(utils/shutdown.py: drain_in_flight 有界等在跑 job + wal_checkpoint) + 七 gate
开闸演练 (修复 user_skills gate 漏登记 P0, /api/skill-builder 首次可达) + 7 gate
通电 (mcp 回关); Day 1 CircuitBreaker 薄状态机 (utils/circuit_breaker.py, 无失败
计数单一真相源); Day 2 ProviderHealth (ai_hub/provider_health.py, 5min 滑窗判定
+ min_samples 防单发误熔断); Day 3 gateway/_call_provider 集中记账 + 4 循环
breaker skip + image 双直连点接入; Day 4 /api/observability/llm/health + reset
端点 + breaker 迁移 audit_log + quality/scenario_router.py deep 场景权重重排;
见 docs/V0.8.1_PRD.md / docs/V0.8.1_PLAN.md。

v0.8.2 (2026-09-05): 治理合批 — 子批 1 快赢包 X (B1 llm.yaml per-provider 断路器
阈值 + B2 全仓 ruff 167→0 + B3 死 gate 键治理/mcp 双开关契约化 16→13 gate +
B4 PROGRESS 归档/CHANGELOG 时序 + C2 GZipMiddleware/字典端点 Cache-Control);
子批 2 通电治理 Y (A1 utils/concurrency.py 全局并发单一真相源 — LLM 出站首次
强制执行 max_concurrent + 8 接入点; A2 feature_gates/llm.yaml/provider 阈值
5s TTL 热重载免重启; A4 backup_verify 备份完整性校验周一 job + 按需端点,
jobs 51→52 / services 107→108)。

v0.8.5 (2026-09-08): 反向收敛 demo — v0.8 Sentinel 三层恢复为唯一壳 (资料层 /
→ 判断层 /judge → 行动层 /action, SentinelLayout 全屏组 + 页内 SentinelShell
心跳条常驻), v1.0 九对象/三类 receipt 降级为三层能力区块 (SignalPanel /
CaseQueuePanel / ExecOverviewPanel); v1 四入口 /workbench /intel /cases 重定向
(透传 query), V1SentinelShell 物理删除; 守卫 v085_route_shell.test.tsx 反转;
spec = docs/v0.8.5/V0.8.5_PLAN.md。后端业务零改动 (仅版本号)。

v0.8.6 (2026-10-14): AI Native 证据工作台 — 换主干 (P0-P3 全绿, DEV-0269~0328)。
换的是主干而非加能力: 让已有能力围绕"可验证的安全判断"重新产生流量。四轴 AI Native
(①Agent 优先工作循环 ②模型驱动管线 ③全界面 AI 副驾 ④对话式驱动) 均入主轴; 主干 =
资讯→Signal→Case→Claim→Run→Artifact→Knowledge 全链 run record, 禁止"成功但无产物";
提案 (proposal) 未审批不得成事实 (人主律); 证据回执 (evidence receipt) 为一等公民。
- 主干流量: Run 账本 + 提案通道 + v1_evidence_receipts + /api/ops/runs|kpi 观测面;
  对话式命令栏 (轴④) 四类固定意图全命令 run record; 副驾四卡走提案通道 (轴③);
  ai_classify 零消费点收编 + 批级预算防失控 (轴②); 档位路由 task_overrides 三档锚点。
- 失败可见性: 静默失败三形态收口 (gate fail-open / 写库失败 / job misfire) 全部落显式
  outcome; 停机链 R1-R17 (SIGTERM 有界化 + 孤儿收割 + 重放线程化) + run.py 单实例守卫
  (pgid 锁 + 端口探活双检) + 清理类 job 告警全覆盖 + 备份卡滚动保留 (1 full + 3 增量
  roll-forward 合成) + 清理卡三档滚动模型 (retention.json qcl 7→21 三方同源)。
- 质量与归因: 质量规则两层模型 (专家规则 + AI 语义规则, DEV-0280); 内容偏好 AI 自动化
  (类目/来源第二轴 + 自动学习 + 建议采纳); 资讯赞/踩 reaction 状态型信号 → 推荐优化 v1。
- 数据与契约: 同步 SQL 离开 event loop + apply_bundle 事务化 (注入失败 base 不推进);
  deep-read wiki 分支原文真源切 llm-wiki-2.0 md; MP-2 事件类型实例化链路接通 (采集→
  ai_hub 抽取→候选池→人工审定, migration 135 补种 B/C/D/E 6 类) + 8 用例契约测试;
  统一检索 P4 (FTS5 主引擎 + CommandBar 收敛); paper sources 采集 + Cubox 本地化 .md
  导入增强 (NOT NULL 约束崩溃修复)。
详见 docs/HOTSPOT_V0.8.6_AI_NATIVE_PRD.md (版本族详细文档); 权威 PRD =
docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md。

v0.8.7 (2026-10-14): 公开仓库交付收口 — 非功能补丁 (v0.8.6 主干零改动)。
PII 卫生清理: 机器本机绝对路径 → __file__ 派生 / 通用占位, 个人标识中性化,
force-add 产物 frontend/test-results/.last-run.json 移除 + .gitignore knowledge/ 规则
收紧为根锚定; 版本/文档/资产全链对齐 (version.py 单一真源 + AGENTS/CLAUDE/PROJECT/
README + CHANGELOG + assets/readme/*.svg); 承接文档中已标注 v0.8.7 的 P2/P3 收口工作
(随 v0.8.6 主干一并交付)。
v0.8.8 (2026-11-14): 质量版 + 前端结构优化 — 重构/去冗余/核心链路强化 (零新业务能力)。
四硬约束保护主干 (壳冻结 C-1 / 主干冻结 C-2 / ai_hub 红线 C-3 / 存储哲学 C-4)。
- P3 移除: 零消费 router 整链下线 (trends/categories/weekly_report) + 待办域退役 (410
  Gone 垫片 → /action) + 泳道页 /garden 退役; routers 101→97。
- P2.5 数据架构热冷分层 (R-17): 备份链退役 (449MB 回收, 备份语义改「可重建」) +
  hotspots 沉降 llm-wiki-2.0/feed/ (37,317 行生产实跑) + 重建管道 (容差 0) +
  日志环形截断 (−75%) + 台账两层化 (layer=db/wiki); 主库 794MB→111MB。
- P4 强化: R-10 七段链路埋点 (trunk stage spans → audit_log + trace 查询端点) +
  R-11 幂等/错误语义 (envelope error_code/retryable + Case client_request_id +
  Artifact run_id+hash 去重)。
- P4.5: 四菜单结构优化 (R-15 四段执行指挥台) + R-16 孤儿清理 (4 service/20 死导出/
  13 组件, services 157→153) + 知识→行动「转 Case」接线 (R-13 替代链收尾)。
详见 docs/v0.8.8/V0.8.8_REFACTOR_PRD.md; 权威 PRD =
docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md。

v0.8.9 (2026-11-17): 主干流量专项 — 执行链从断点到可运营 (P0~P6 七阶段全交付, 18 commit)。
v0.8.8 是重构版 (零新业务能力), 本版是**主干流量版**: 让"资讯→Signal→Case→Claim→
Run→Artifact→Knowledge"全链真实流动, 补齐 v0.8.6 遗留的执行链六断点。
- P0 执行链勘察: 六断点 file:line 核准清单落档 (docs/v0.8.9/EXECUTION_CHAIN_AUDIT_2026-11-14.md),
  D1~D8 裁决 (D3 后于 2026-11-16 改判为确定性 argv 执行, 留偏差注②);
- P1 人工回执最小闭环: Run claim/start/finish/cancel 四端点 + Action 收口 + 四段指挥台接线
  (人是执行者, D4 采纳) → 试点演练① 达成**首个 closed case**;
- P2 观测收口: artifact_yield 口径修复 (status='done' → outcome='done'), 活体 yield_ratio=1.0;
  run 生命周期事件入 v1_outbox (v1_run_*);
- P3 边界协议: ExecutionPlan schema/状态机 + 审批 API/UI — 不变式 = **默认拒绝 + approve 即冻结 +
  仅 queued/claimed 可操作** (plan = 建议非放行);
- P4 pi 执行: enforcer 编译器 + 确定性 argv 执行体 + 终态回写/Artifact 自动登记
  (pi_executor_enabled v0.8.9 默认关 → v0.9.0 V2 起默认开, 边界见
  docs/v0.9.0/V0.9.0_PI_SCOPE.md §1 B1~B4) + 越界演练 (plan 外命令 spawn 前拦截);
- P5 L3 系统层加固: macOS sandbox-exec per-plan profile + ulimit (exec launcher 施加) +
  executor.boundary_violation 告警 (按 run 去重); 红线演练④ 6 步全达成;
- P6 Case 闭环 + 知识回流: close_case 发 v1_case_closed 事件 → retrospective_service 起草复盘
  提案 (人主律只起草) → 人批准 → v1_knowledge draft → 既有 publish/review/adoption 链 → 同类召回.
- 试点演练①~⑥ 全 PASS, 留档 docs/audit/V089_PILOT_DRILL_2026-11-14.md.
版本族文档 = docs/v0.8.9/V0.8.9_PRD.md + V0.8.9_IMPLEMENTATION_PLAN.md; 权威 PRD =
docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md。

v0.8.10 (2026-11-30): AI Native 单人安全从业者助手 — Pi 引擎嵌入 + 资讯→情报→知识→
场景化建议→工作流理解跟踪 (P0~P6 收口)。二轮/三轮裁决: dsh 整体退役 (P0-a) + pi 核心
AI 能力保留; D1=a 网关拓扑 / D2=a 正交域轴 / D4=a monorepo / D5=a gate 默认关 / B2.1=收拢
pi; 锁版本 pi CLI 1.5.2 + SDK @earendil-works/* 1.7.0。
- P0-a dsh 退役: 运行时/控制面/gate/MCP 工具/前端卡全删, 生成路径收敛 ai_hub 直调,
  argv 守卫迁 backend/services/command_guard.py (routers 88→85 / MCP 23→21 / gates 10→9)。
- P0-b B2 引擎基座: backend/agent_engine/ 受管子进程控制面 + 出站网关 (TLP/脱敏/白名单),
  feature gate agent_engine 默认关 (D5=a); B3 SDK 升 1.7.0 + SessionManager 重定向核验。
- P1 情报域④列定标 + 情报提取/确认 (intel_domain/intel_items); P2 情报→知识沉淀
  (knowledge_intake, 系统强制溯源 + 幂等 source_intel_id); P3/P4 企业画像 + 三类建议
  (org_profiles/advice_drafts, 确定性 match_score + 人工草稿纪律); P5 工作流理解跟踪
  (workflow_slas/workflow_briefs, SLA 三类 + 每日 Watchdog 只读简报 core job)。
- T3 红线演练四项全 PASS (越界工具 deny-all fail-closed / TLP:RED 出站拒 / 脱敏往返一致 /
  引擎 kill 降级恢复), 留档 docs/audit/V0810_PILOT_DRILL_2026-11-30.md。
- 引擎工具默认 fail-closed: AGENT_ENGINE_TOOLS unset/"none" → 不暴露任何工具, 仅显式配置放开。
版本族文档 = docs/v0.8.10/V0.8.10_PRD.md + V0.8.10_IMPLEMENTATION_PLAN.md; 权威 PRD =
docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md。

v0.8.11 (2026-12-01): Pi 引擎活化 + NAV3 三菜单收口 (B1~B5, DEV-0444~0450)。
- B1 引擎活化 (DEV-0444): `backend/agent_engine/sessions.py` session_key 命名会话持久化 +
  `skills.py` skill 注入组装 systemPrompt (源 `backend/config/{intel,advice,workflow,knowledge}_skills/`)
  + `tools_registry.py` builtin_fetch 受控只读取数 (端点白名单 / GET-only / 回环 / 64KB / 审计);
  **R1 裁决覆盖 v0.8.10 D5=a** — feature gate `agent_engine` 默认关 → **默认开** (一键回关即回
  v0.8.10 行为); 三重闸保留 = gate 控控制面注册+autostart / `AGENT_ENGINE_TOKEN` 缺失 fail-closed
  拒 spawn / `AGENT_ENGINE_TOOLS` 默认 "none" 零工具。T3 红线重演练 6/6 PASS
  (docs/audit/V0811_T3_REDRILL_2026-12-01.md)。
- B2 推手链路 (DEV-0446): advice 生成链 gate 早退删除 + `advice_auto_tick` 新 job +
  interest 加权 top≤10 + 连续 3 败熔断 + 链路 e2e。
- B3 埋点 (DEV-0447): migration 144 `nav_events` 表 + nav API + 前端 navTrack +
  导航效率卡 + 90 天保留。
- B4 前端重构 (DEV-0445): **NAV4 四菜单反转为 NAV3 三菜单** (`/` 资讯 → `/work` 工作台 →
  `/settings` 设置; `/knowledge` `/action` 路由树原样保留直达, 仅并菜单归属层) +
  /work 落地页 + 首屏 AI 推手轨 + /action 三子路由 + 埋点接线。
- B5 收口 (DEV-0448/0449/0450): 全站 E2E 四类浏览器实测 + spec §0/§2/§3/§6 口径对齐实装 +
  Signal 摘要 HTML 泄漏修复 (展示位统一过 plainSummary)。
版本族文档 = docs/v0.8.11/V0.8.11_PLAN.md; 权威 PRD =
docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md。

v0.8.12 (2026-12-01): AI 原生工作台 — 第一性原理剥离人工节点 + 观测打磨 (B1~B4, DEV-0451~0458)。
- 前置 (DEV-0451~0454): 第一性原理剥离三个人工节点 + pi 真实 LLM 通道 + 消融实验全矩阵
  (5 配置 × n=30) + 四指标量化; PRD v1.0→v1.2 (§13 OQ-01~05 全闭合, θ=0.6 维持) +
  V0.8.12_DEV_PLAN.md (B1~B4 / M1~M5)。
- B1 (DEV-0455): migration 145 `advice_suppressions` 阻断可审计表 + harness K1/K3 口径修正。
- B2 (DEV-0456): 联动与决策动作 — FR-P0-08 驳回联动 / FR-P1-01 adopt /
  FR-P0-03 阻断回转与按日查询。
- B3 (DEV-0457): 前端 /work 收口 — 派生状态四态 / 「已挡条目」区 / 采纳并立项单按钮 (零后端)。
- B4 (DEV-0458): 观测与打磨收尾 — 工作台 KPI 面板 K1~K5 日粒度
  (`GET /api/v1/workbench/kpi`, 口径 notes 后端下发前端透传) + 降 `knowledge:ai_fail`
  (prompt 契约 + 3 次尝试 + `ai_failure_archive` 留档) + θ=0.6 试点周抽检口径入 RUNBOOK;
  收口补强 = 生产装配断言 (`app.openapi()["paths"]`) + E2E 浏览器走查 PASS + G1 内部试点就绪。
版本族文档 = docs/v0.8.12/V0.8.12_PRD.md + V0.8.12_DEV_PLAN.md; 权威 PRD =
docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md。

"""

APP_VERSION = "0.8.12"

