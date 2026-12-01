# v0.8.10 PRD 功能点台账（逐条可追溯口径）

> **生成日期**: 2026-11-30
> **用途**: 取代 `docs/V0810_USABILITY_ANALYSIS_REPORT.md` §1.1 中不可追溯的「PRD 全部功能点 168 项」分母（独立复核判定见 `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md` 与 `reviews/A-2026-11-30-USABILITY-AUDIT.md`）。本台账为仓内首份逐条枚举、每条带 PRD 出处与状态证据的功能点清单，供完成度表对账。

## 口径定义

- **一个功能点** = 一个可独立验收的最小单元：一个 API 端点族 / 一个 UI 区块 / 一条规则（含状态机、门禁、幂等锚等可单独验收的行为）/ 一个调度 job。
- **不拆到参数级**（如某端点的单个 query 参数不单列），**不合并到模块级**（如「intel_service 全部能力」不算一条）。
- **功能点必须来自 PRD 原文**（含权威 PRD 的「当前状态报告」「变更记录」中登记的产品能力）；仅出现在 AGENTS.md / CLAUDE.md / 状态报告而无 PRD 出处的条目不收录。
- **状态四档**：已交付（有实现+复核/演练证据）/ 部分实现（主链在、缺口已登记）/ 存在偏差（实现与 PRD 字面或预期不一致，已留痕）/ 未覆盖（PRD 承诺但无实现痕迹，或 PRD 明示 backlog 不在本期）。查不到证据写「无法判定」，不凭推测标已交付。
- 缩写：**权威** = `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`；**v0810** = `docs/v0.8.10/V0.8.10_PRD.md`；**PLAN** = `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md`；**SR** = `docs/v0.8.10/STATUS_REPORT_2026-11-29.md`。

## 来源文档清单

| 文档 | 角色 |
|---|---|
| `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（667 行） | 单一权威 PRD，功能点主要出处 |
| `docs/v0.8.10/V0.8.10_PRD.md`（275 行） | v0.8.10 版本族 PRD（R-1~R-7），功能点主要出处 |
| `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` | 状态证据（交付状态、裁决点、演练记录） |
| `docs/v0.8.10/STATUS_REPORT_2026-11-29.md` | 状态证据（B-1~B-6 缺口逐项实证、G1~G5 对账） |
| `reviews/B-P0b-B1~B5 / B-P1 / B-P1P2-e2e / B-P2 / B-P3 / B-P4 / B-P5 / B-P6.md` | F5 独立复核结论 |
| `docs/audit/V0810_PILOT_DRILL_2026-11-30.md` · `docs/audit/V0810_RELEASE_GATE_2026-11-30.md` | T3 红线演练与发布门证据 |

## 汇总

| 功能域 | 前缀 | 条数 | 已交付 | 部分实现 | 存在偏差 | 未覆盖 | 无法判定 |
|---|---|---|---|---|---|---|---|
| 壳层与导航 | SH | 12 | 10 | 0 | 2 | 0 | 0 |
| 感知/资讯域 | FE | 13 | 12 | 1 | 0 | 0 | 0 |
| 情报域 | IN | 8 | 5 | 2 | 1 | 0 | 0 |
| 知识域 | KL | 13 | 12 | 1 | 0 | 0 | 0 |
| 场景画像与建议 | AD | 9 | 9 | 0 | 0 | 0 | 0 |
| 事项/执行域 | EX | 23 | 15 | 6 | 1 | 1 | 0 |
| 工作流跟踪 | WF | 12 | 10 | 1 | 0 | 1 | 0 |
| AI 层与引擎 | AI | 22 | 12 | 4 | 0 | 6 | 0 |
| 出站网关与安全 | GW | 16 | 13 | 2 | 0 | 1 | 0 |
| 设置与数据层 | ST | 15 | 12 | 2 | 1 | 0 | 0 |
| MITRE/Security Graph | MG | 4 | 1 | 2 | 0 | 1 | 0 |
| UI 重构与视图族 | UI | 8 | 6 | 1 | 0 | 0 | 1 |
| **总计** | — | **155** | **117** | **22** | **5** | **10** | **1** |

**与旧报告 168 的差异**：旧数 168 为无台账估算（分母不可追溯，已被独立复核确认）；本表逐条枚得 **155 项**，差异 = 枚举粒度与归属口径未经对账，非「功能消失」。本表为首份逐条可追溯口径，后续完成度表应以 155（或其修订值）为分母。

---

## 1. 壳层与导航（SH，12 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| SH-01 | SentinelShell 四菜单唯一壳（资讯/知识/行动/设置） | 权威 §2.1 L99 | 已交付 | 权威 L99「✅ 已落地」；nav4_shell.test.tsx（权威附录 A L450） |
| SH-02 | 三层路由存活（`/` 资料层、`/action` 行动层、`/cases/:id` 深链） | 权威 §2.1 L100 | 已交付 | 权威 L100 |
| SH-03 | `/judge`、`/judge/graph` 重定向兼容 | 权威 §2.1 L100 | 已交付 | 权威 L100 |
| SH-04 | PageLayout 工具页经 menuOf() 自动归属四菜单（53 路由全 lazy） | 权威 §2.1 L101 | 已交付 | 权威 L101；frontend/src/routes/index.tsx（权威附录 A L450） |
| SH-05 | SecNewsShell 拆挂、6 视图直挂 PageLayout | 权威 §2.1 L102 | 已交付 | 权威 L102（旧文件已删除） |
| SH-06 | UTILITY_GROUPS 17 项「更多菜单」物理删除 | 权威 §2.1 L103 | 已交付 | 权威 L103 |
| SH-07 | 主题 3 态（light/dark/paper） | 权威 §2.1 L104 | 已交付 | 权威 L104；T8 三主题人工走查未闭（权威 L666 遗留②） |
| SH-08 | v1 九对象/三类 receipt 仅以嵌入区块进四菜单（SignalPanel/CaseQueuePanel/ExecOverviewPanel） | 权威 阅读前提 L37 | 已交付 | 权威 L37；SR §5.2b L167 |
| SH-09 | 区块纪律：新能力以区块进入、每菜单 ≤2 区块、禁新壳/新一级入口 | v0810 §3.2 L106、§10 R-6 L264 | 已交付 | reviews/B-P4.md、B-P5.md（挂载描述均声明「无新一级入口」） |
| SH-10 | 管道心跳条（采集管线观测，全站常驻） | v0810 §1.1 L21（现状描述） | 已交付 | v0810 L21；根 AGENTS.md 状态行 |
| SH-11 | 行动页总览（ExecOverviewPanel 取前 8 个 open/in_progress 事项） | 权威 §2.1 L106 | 存在偏差 | 权威 L106：不含 blocked，不能替代完整事项队列 |
| SH-12 | 完整事项队列可达（CaseQueuePanel） | 权威 §2.1 L106、§4 F0-3 L320 | 存在偏差 | 权威 L106：挂载页被 `/judge→/` 重定向遮蔽；F0-3 列为待修 |

## 2. 感知/资讯域（FE，13 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| FE-01 | 19 采集器管线（BaseCollector + 解析器） | 权威 §6.1 L376 | 已交付 | `scripts/generate_meta.py --check`（ARCHITECTURE.md 19 collectors） |
| FE-02 | 14 质量门禁流水线（采集→admission 可解释） | 权威 §6.1 L376、§3.2 L541 | 已交付 | backend/quality/（14 个 *_gate.py + pipeline.py） |
| FE-03 | 首页四阅读模式后端语义化（全量/精选/深度/告警） | 权威 §2.4 L157 | 已交付 | DEV-0236/0237（权威 L157） |
| FE-04 | 精选 pick_service 多信号合成 + pick_score Top-30 + `GET /api/hotspots/picked` | 权威 §2.4 L157 | 已交付 | DEV-0237；migration 129（权威 L157） |
| FE-05 | 告警模式（4 规则词表→pi 复核 action_hint→alert_events→tab+徽标+已读/解决） | 权威 §2.4 L157 | 已交付 | DEV-0237（权威 L157 实弹记录） |
| FE-06 | 资讯赞/踩 reaction（状态型信号、互斥可取消、全条目放行） | 权威 变更记录 L657-659 | 已交付 | DEV-0311/0313/0314/0326（权威 L657-659） |
| FE-07 | 内容偏好三层（自动学习 + LLM 建议 + 手动覆盖，feed 第二轴） | 权威 变更记录 L657 | 已交付 | DEV-0315/0316；backend/api/content_preferences_api.py（权威 L657） |
| FE-08 | 首页四域 tab（intel_domain 过滤 + 计数 + 与 category 正交） | v0810 §4.2 L135 | 已交付 | DEV-0427；`FeedDomainBar`（frontend/src/components/sentinel/feed/FeedControls.tsx）；reviews/B-P1.md |
| FE-09 | intel_domain 三级归域服务 + 6h 回填 job + 回填脚本（默认 dry-run） | v0810 §4.2 L132-134 | 已交付 | backend/services/intel_domain_service.py；migration 139；DEV-0427 |
| FE-10 | 19 collectors 域归属盘点表（盲区登记） | v0810 §4.2 L136 | 已交付 | docs/v0.8.10/P1_INTEL_DOMAIN_INVENTORY.md |
| FE-11 | 拒收日志人话化（前端词典 + LLM 批量回填 + /settings?cat=ops 卡） | 权威 §2.4 L159 | 已交付 | DEV-0238；rejection_explain_service（权威 L159） |
| FE-12 | 信号面板 SignalPanel（v1_signal_intake_tick 受管信号流） | 权威 §2.7 R02 L185 | 部分实现 | 权威 L185：桥已注册、测试通过，「持续真实供给未验收」 |
| FE-13 | 自动入管设置（`/api/settings/auto-intake` + 今日计数） | 权威 §3.4 L558 | 已交付 | DEV-0231（权威 L558） |

## 3. 情报域（IN，8 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| IN-01 | intel_items 对象与状态机（draft→confirmed\|rejected→archived；锚点幂等） | v0810 §4.3 L140 | 已交付 | backend/repository/migrations/140_intel_items.sql；DEV-0428 |
| IN-02 | 分型 payload 四型模板（漏洞/威胁/合规/技术，Markdown 维护） | v0810 §4.3 L141 | 已交付 | backend/config/intel_skills/{vulnerability,threat_intel,compliance_regulatory,security_tech}.md |
| IN-03 | 情报员会话（采集尾部/定时触发 → draft） | v0810 §4.3 L142 | 部分实现 | `intel_extraction` 1h job 挂 `agent_engine` gate 默认关（SR §1.3 P1 级 L64）；DEV-0428 |
| IN-04 | 实体校验（CVE/IOC/Txxx 格式双通道，非法剔除） | v0810 §4.3 L142 | 已交付 | backend/services/intel_service.py::validate_entities；DEV-0428 |
| IN-05 | 情报层画像匹配打分（match_score + 命中理由随 draft 落库） | v0810 §4.3 L142 | 存在偏差 | P2 期固定 0.0（PLAN P2 约束 5 L127），匹配打分实际前移至 advice 阶段（DEV-0434） |
| IN-06 | 情报人主确认卡（payload 字段 + 原文引用 + 确认/修正/驳回） | v0810 §4.3 L143 | 已交付 | frontend/src/components/v1/panels/IntelQueuePanel.tsx；reviews/B-P2.md；G1 owner 人工确认（SR L141） |
| IN-07 | 驳回联动兴趣引擎 dislike 负反馈 | v0810 §4.3 L143 | 已交付 | intel_service.reject；DEV-0428（权威 L49 P2 段） |
| IN-08 | 降级语义（引擎不可用不产情报；人工创建路径恒可用） | v0810 §4.3 L144 | 部分实现 | API 人工路径无条件注册已交付（PLAN P2 C3）；UI 创建入口未提供（SR §3.3 C-4 L99） |

## 4. 知识域（KL，13 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| KL-01 | wiki-first md 真源（llm-wiki-2.0/，单根解析） | 权威 §2.3 L135 | 已交付 | 权威 L135；backend/wiki_fs/root.py（CLAUDE.md 同口径） |
| KL-02 | Knowledge 发布/复查/采用（7 端点） | 权威 §2.2 L120 | 已交付 | 权威 L120「可发布/复查/采用」 |
| KL-03 | 情报→知识沉淀链（ai_hub 直调 + knowledge-editor 模板） | v0810 §4.4 L148 | 已交付 | backend/services/knowledge_intake_service.py；DEV-0432；reviews/B-P3.md |
| KL-04 | kind 扩展（+intel_brief/detection_pattern/compliance_obligation，四域映射） | v0810 §4.4 L148 | 已交付 | backend/domain/v1_0_models.py::KnowledgeKind；DEV-0432 |
| KL-05 | 溯源强制（evidence_refs ≥1 intel，系统写入不采信模型） | v0810 §4.4 L149 | 已交付 | ensure_intel_material + migration 141；G2 实测（PLAN P3「G2 实测结果」L210-224） |
| KL-06 | 回流对称（case 复盘腿不动 + 两腿 /knowledge 汇流队列） | v0810 §4.4 L150 | 已交付 | /api/v1/knowledge/intake 队列端点；DEV-0432 |
| KL-07 | KnowledgeIntakeBlock 区块（/knowledge 顶部，候选→沉淀→发布） | v0810 §3.2 L108 | 已交付 | frontend/src/components/v1/KnowledgeIntakeBlock.tsx |
| KL-08 | Case 复盘知识回流 glue（v1_case_closed→retrospective 提案→知识 draft→发布） | 权威 变更记录 L664 | 已交付 | DEV-0388；演练⑥ PASS（权威 L664） |
| KL-09 | SK-05 自动召回 + adoption 真实采用回执 | 权威 §2.4 L150 | 已交付 | auto_recall_for_case；权威 L150、L123 |
| KL-10 | SK-06 knowledge-review-due job（Daily 04:00 + case blocker） | 权威 §2.4 L151 | 已交付 | 权威 L151 |
| KL-11 | wiki FTS5 全文检索（wiki_items_fts 嵌 HOT 库） | 权威 §2.3 L135 | 已交付 | 权威 L135（7,734 FTS 条目记录） |
| KL-12 | Cubox「导入目录」本地化（顶层 json + 递归 md + frontmatter 解析） | 权威 变更记录 L660 | 已交付 | DEV-0327；backend/services/cubox_sync.py |
| KL-13 | 批注能力（annotations 表复用 + 薄 API） | 权威 变更记录 L654/L656 | 部分实现 | 权威 L656：「仅缺薄 API」+ L654 批注占位登记 UNIMPLEMENTED |

## 5. 场景画像与建议（AD，9 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| AD-01 | org_profile 对象（industry/tech_stack/合规义务/environment/tlp_preference） | v0810 §4.5 L154 | 已交付 | backend/repository/migrations/142_p4_org_profile_advice.sql；DEV-0434 |
| AD-02 | 画像人工 CRUD（/api/org-profiles + /settings OrgProfileCard，无 AI 补项） | v0810 §4.5 L154 | 已交付 | backend/api/org_profile_api.py；frontend/src/components/settings/OrgProfileCard.tsx；reviews/B-P4.md |
| AD-03 | 建议生成（confirmed 情报 × 画像确定性匹配 ≥0.5 → advisor.md ai_hub 直调） | v0810 §4.5 L155 | 已交付 | backend/services/advice_service.py；DEV-0434（Q1=A/Q4=A 裁决替代「/advisor 角色会话」字面，PLAN L239/L242） |
| AD-04 | 防护建议 protection（加固/补丁/配置步骤，结合画像技术栈） | v0810 §4.5 L156 | 已交付 | G3 实测（PLAN P4「G3 实测结果」L299） |
| AD-05 | 检测建议 detection（Sigma/YARA/Suricata 草稿 + 强制「AI 草稿需验证」标注） | v0810 §4.5 L157 | 已交付 | 标注服务端确定性写 body.notice（SR §4.1 L114 P4 行；reviews/B-P4.md 修复轮） |
| AD-06 | 应急建议 emergency（排查/containment + 强制「仅限授权环境」标注） | v0810 §4.5 L158 | 已交付 | 同 AD-05；G3 三类各 1 confirmed（PLAN L299） |
| AD-07 | advice_draft 对象与幂等锚（(intel_ref,profile_ref,advice_type) 部分唯一索引） | v0810 §4.5 L159 | 已交付 | migration 142；G3 复跑 0 新增（PLAN L301） |
| AD-08 | 建议升格 Case（create_case(source="advice") + case_id 回填，不新建执行通道） | v0810 §4.5 L160 | 已交付 | Case `DG2U5ZY42PQNAD7BJFWWWIOM5R`（PLAN L300）；DEV-0434 |
| AD-09 | AdviceQueuePanel 区块（/action 确认/忽略/升格） | v0810 §3.2 L109 | 已交付 | frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx |

## 6. 事项/执行域（EX，23 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| EX-01 | Case 对象（立项/关闭/关联/聚合，分类守卫） | 权威 §2.2 L115 | 已交付 | 权威 L115；演练⑤ 首个 closed case（权威 L663） |
| EX-02 | Judgment（4 端点；带证据引用；同 claim_type 同时仅 1 published） | 权威 §2.2 L116、§1.2 L70 | 已交付 | 权威 L116「可生成/发布」 |
| EX-03 | Action（6 端点；生成/审批/启动/取消） | 权威 §2.2 L117 | 已交付 | 权威 L117 |
| EX-04 | Run 人工回执通道（claim/start/finish/cancel 四端点） | 权威 变更记录 L663 | 已交付 | v0.8.9 P1（DEV-0367~0378 段，权威 L663） |
| EX-05 | Run 真执行消费（pi 执行体推进终态） | 权威 §2.2 L118、变更记录 L663 | 部分实现 | 执行体已交付但 `pi_executor_enabled` 默认关、env-only 无 UI/API 暴露（权威 L663；SR §1.3 P3 级 L72-73） |
| EX-06 | ExecutionPlan 边界协议（默认拒绝 + approve 即冻结 + boundary_hash + 三列迁移 136） | 权威 变更记录 L663 | 已交付 | v0.8.9 P3（权威 L663 不变式表述） |
| EX-07 | Artifact（6 端点；verify/accept/reject；正文持久化 + CAS） | 权威 §2.2 L119、§2.7 L191-192 | 已交付 | R08/R09 已修（权威 L191-192）；演练② artifact sha256==content_hash（权威 L665） |
| EX-08 | Signal 写端点可达（受管信号流入） | 权威 §2.2 L114 | 存在偏差 | 权威 L114 明示「只读，无写端点」，与 G1 端到端目标存在缺口 |
| EX-09 | Subject/Material 证据对象 | 权威 §2.2 L112-113 | 已交付 | 权威 L112-113「基础就绪」 |
| EX-10 | 三类 receipt（evidence_receipts 幂等 / knowledge_revisions append-only / adoptions） | 权威 §2.2 L121-123 | 已交付 | 权威 L121-123 |
| EX-11 | 标准事项模板（漏洞治理/研究实践/情报响应/合规整改/管理决策五类） | 权威 §3.2 L543、§1.0 L56 | 部分实现 | 权威 L178「工作流与效果验收仍须补齐」 |
| EX-12 | 自定义事项类型（字段/步骤/门禁/审批/输出模板可配置 + 版本化） | 权威 §3.2 L544、§6.3 L609 | 未覆盖 | backend 全域 grep `WorkflowType`/`workflow_type`/`custom_type` 零命中（2026-11-30 实测）；无 DEV/reviews 交付痕迹 |
| EX-13 | Case 关闭四守卫（研究型/执行型分类守卫，N1~N4 反向取证） | 权威 §2.7 L200、变更记录 L663 | 已交付 | 演练⑤ 全拦（权威 L663/L665） |
| EX-14 | 审批时规则快照与版本追溯（PolicyVersion） | 权威 §1.0 L58、§7 L613 | 部分实现 | 审批冻结/boundary_hash 已交付（权威 L663）；PolicyVersion 独立实体无逐条台账 |
| EX-15 | SK-02 cve-impact-brief（generate→draft→publish） | 权威 §2.4 L147 | 部分实现 | 权威 L147：路径存在，「真实模型与来源支撑质量未由本轮验收」；dsh 退役后改 create_with_ai（PLAN A1-2 L14） |
| EX-16 | SK-03 inspection-materials（生成/审批/执行） | 权威 §2.4 L148 | 已交付 | 执行体缺口由 v0.8.9 P1/P4 落地闭合（权威 L663，取代 L148 旧状态） |
| EX-17 | SK-04 action-retrospective（复盘提案化→知识，事件直连 D8） | 权威 §2.4 L149、变更记录 L664 | 已交付 | DEV-0388 演练⑥（权威 L664）；L149「前端未接线」旧结论被事件直连路线取代 |
| EX-18 | SK-01 daily-priority-intel（/api/digests/priority + 首页兴趣分区卡） | 权威 §2.4 L146 | 部分实现 | 权威 L146：已接线但缺原文/事项动作/mode 展示 |
| EX-19 | v1_ingest_bridge（RSS→SourcePipeline→admission→v1_materials+v1_signals） | 权威 §3.1 L225 | 已交付 | 权威 L225（D1 点火）；R02 桥注册（L185） |
| EX-20 | SSE 实时推送（统一 realtime 注册 + Case 精准失效） | 权威 §2.7 L201 | 部分实现 | 权威 L201：前端已接线、定向测试通过，「生产断网恢复未验收」 |
| EX-21 | P1-0 执行器四期（止血/边界协议/pi 执行/加固） | 权威 §5.1 L339-342 | 已交付 | v0.8.9 P1/P3/P4/P5 全交付（权威 L663）；P1-0d = L3 沙箱 |
| EX-22 | 事项→成果→知识飞轮端到端（建档→审批→执行→验收→关闭→回流） | 权威 §5.2-5.3 L587-591 | 已交付 | 演练⑤⑥ PASS（权威 L663-664） |
| EX-23 | artifact_yield 观测口径（分母 outcome='done'）+ v1_run 事件入 outbox | 权威 变更记录 L663/L665 | 已交付 | v0.8.9 P2 活体 yield_ratio=1.0（权威 L663） |

## 7. 工作流跟踪（WF，12 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| WF-01 | 8 段链路投影（hotspot→intel→knowledge→advice→case→run→artifact→回流知识） | v0810 §4.6 L164 | 已交付 | backend/services/workflow_service.py::projection；DEV-0435；reviews/B-P5.md；G4 实测 8 段链 |
| WF-02 | 三段漏斗（资讯→情报 / 情报→知识或建议 / 建议→Case）+ 分诊时延延续口径 | v0810 §4.6 L167、§1.5 L53 | 已交付 | GET /api/v1/workflow/funnel；G4 实测 12/611=1.96%（PLAN L388） |
| WF-03 | 积压统计（各环节在途数 + 最老条目年龄） | v0810 §4.6 L164 | 已交付 | workflow_service.backlog()；G4 total=21（PLAN L388） |
| WF-04 | workflow_slas 表 + 三类 SLA 规则（vuln_fix/obligation_deadline/advice_due） | v0810 §4.6 L165、§5 L190 | 已交付 | migration 143；DEV-0435；G4 分布 1:2:3（PLAN L389） |
| WF-05 | SLA 规则「Skills 维护、可覆盖」 | v0810 §4.6 L165 | 未覆盖 | 实现为模块级硬编码常量：backend/services/sla_tracker_service.py:28-49（SR §3.2 B-5 L89，2026-11-30 复核行号仍成立） |
| WF-06 | 临期 SSE 提醒（仅一次）+ 逾期告警落 observability_alerts（ref+日去重） | v0810 §4.6 L165 | 已交付 | sla_tracker_service.evaluate；G4 演练 overdue=1 alerts=1 复跑去重（PLAN L389） |
| WF-07 | tracker job（workflow_sla_tick 每小时） | v0810 §4.6 L165 | 已交付 | DEV-0435；DEV-0439 移出 agent_engine gate（权威 L49，PRD「归属 gate」字面已回写对齐） |
| WF-08 | Watchdog 日简报（core 08:00，ai_hub reporter.md；AI 失败降级确定性统计并标注） | v0810 §4.6 L166 | 已交付 | backend/services/workflow_brief_service.py；backend/config/workflow_skills/reporter.md；DEV-0435 |
| WF-09 | workflow_briefs 表（brief_date/period_no 双唯一 + source 三值） | v0810 §5 L191 | 已交付 | migration 143；backfill(5) 幂等复跑（PLAN L390） |
| WF-10 | WorkflowOverviewPanel（/action 默认折叠懒加载：漏斗/积压/SLA/简报） | v0810 §3.2 L109 | 已交付 | frontend/src/components/sentinel/workflow/WorkflowOverviewPanel.tsx；DEV-0435 |
| WF-11 | /api/v1/workflow/* 10 端点（core 无条件注册） | PLAN P5 C5 L362-366（PRD §4.6 派生） | 已交付 | backend/api/workflow_api.py；SR 附录 B L265（11→10 纠偏） |
| WF-12 | 简报巡检覆盖面（积压/逾期/**失效源/引擎健康**） | v0810 §4.6 L166 | 部分实现 | 采集源失败（collector_runs）与引擎健康不进首批简报（PLAN L356；SR §3.3 C-3 L98） |

## 8. AI 层与引擎（AI，22 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| AI-01 | ai_hub 四级链（env→settings.kv→router→yaml）+ 5 providers + 断路器 | 权威 §2.4 L143 | 已交付 | 权威 L143；backend/services/ai_hub/ |
| AI-02 | pi 为 ai_hub 主力 provider（default_provider + fallback_order 带头） | 权威 §2.4 L155 | 已交付 | 权威 L155 实弹验收（provider=pi ok=1） |
| AI-03 | 管线 LLM 三能力（semantic_filter / ai_classify / pipeline_ner，各自 gate） | 权威 §2.4 L153 | 已交付 | backend/config/feature_gates.toml（三 gate 现默认开，与 L153「默认关」旧述已漂移——以 AGENTS.md 为准）；migration 119 |
| AI-04 | agent-engine/ TS 引擎常驻（pi SDK 1.7.0，127.0.0.1:3211，sessions CRUD+prompt） | v0810 §4.1 L122 | 已交付 | agent-engine/src/{main,runtime,server,sessionStore}.ts；DEV-0422/0423；reviews/B-P0b-B1.md |
| AI-05 | backend/agent_engine/ 受管子进程（supervisor 复用 + 健康检查 + 降级链） | v0810 §4.1 L122-123 | 已交付 | backend/agent_engine/{config,supervisor,client}.py；DEV-0422；reviews/B-P0b-B2.md |
| AI-06 | agent_engine_api 9 端点（status/health/start/stop/sessions CRUD+prompt，token 鉴权） | v0810 §3.2 L92、§4.1 L124 | 已交付 | backend/api/agent_engine_api.py（@router ×9，2026-11-30 实测计数） |
| AI-07 | 工具协议面（HTTP 回调：只读查询 hotspots/intel/knowledge/workflow + draft 写入 create_intel/create_knowledge_draft/create_advice/create_case_draft） | v0810 §4.1 L124 | 未覆盖 | 全仓 grep `create_intel`/`create_knowledge_draft`/`create_case_draft` 零命中（2026-11-30 实测）；SR §3.2 B-1 L85 |
| AI-08 | hotspot-tools TS 扩展（安全工具注册） | v0810 §3.2 L98 | 未覆盖 | agent-engine/src/ 无 hotspot-tools（SR §5.2b L166；2026-11-30 ls 复核） |
| AI-09 | hotspot-guard tool_call 前置钩子（写恒 draft / 危险命令拦截 / 出站脱敏钩子） | v0810 §3.2 L100、§4.1 L125 | 未覆盖 | guard.ts 为 HTTP 鉴权 + body 上限，非 tool_call 钩子（SR §5.2b L166） |
| AI-10 | 引擎工具 fail-closed（AGENT_ENGINE_TOOLS unset/"none" → 零工具暴露） | 权威 阅读前提 L49（P6 收缩） | 已交付 | DEV-0437；reviews/B-P6.md；T3 演练①（docs/audit/V0810_PILOT_DRILL_2026-11-30.md） |
| AI-11 | 会话 JSONL 树状落盘可回放（data/agent-sessions/） | v0810 §4.1 L126 | 已交付 | DEV-0422/0423（sessionsDir 翻案 + sessionFile 透传，权威 L49） |
| AI-12 | agent_sessions 业务索引表（engine/role/trigger/status/token 用量） | v0810 §4.1 L126、§5 L192 | 未覆盖 | migrations 无 agent_sessions 表（2026-11-30 grep 零命中）；SR §3.2 B-2 L86 |
| AI-13 | Skills Markdown SOP 族（四类资讯 SOP/漏洞 SLA/合规时限卡/应急规程/Sigma-YARA 规范） | v0810 §3.2 L101-102 | 部分实现 | intel_skills 4 型模板已交付；SLA/时限卡/应急/Sigma-YARA SOP 缺（SR §3.2 B-6 L90） |
| AI-14 | 五角色 prompt templates（/intel · /knowledge-editor · /advisor · /compliance · /reporter） | v0810 §3.2 L103-104 | 部分实现 | 4/5 交付（config/{intel,knowledge,advice,workflow}_skills/）；compliance 模板缺（SR §3.2 B-6 L90，2026-11-30 ls 复核） |
| AI-15 | 降级链（gate 关/引擎不可达→人工既有链路；恢复自动重连） | v0810 §4.1 L123 | 部分实现 | 后端降级链交付（reviews/B-P0b-B2.md）；「降级状态如实显示」前端面缺（见 AI-16） |
| AI-16 | /settings AgentEngineCard（引擎状态/启停/模型拓扑） | v0810 §3.2 L110 | 未覆盖 | v0810 L110 自标「**未交付**」；SR §3.2 B-4 L88（frontend/src 零 agent-engine 引用） |
| AI-17 | dsh 整体退役（运行时/控制面/gate/MCP 工具/前端卡全删，生成路径收敛 ai_hub 直调） | v0810 §3.1 L77、§1.3 A5 L38 | 已交付 | DEV-0421；migration 138；backend/services/command_guard.py；reviews/B-P0b-B2.md |
| AI-18 | OpenAI 兼容网关端点 /api/agent-engine/v1/chat/completions（包装 ai_hub） | 权威 阅读前提 L49（B2） | 已交付 | backend/api/agent_engine_gateway_api.py；DEV-0422/0425 |
| AI-19 | ai_hub 真逐 token 流式（chat_stream/chat_stream_events，SSE/NDJSON 解析） | PLAN P1 C5 L95（v0810 §8 P1 行 L226 移交项） | 已交付 | backend/services/ai_hub/gateway.py；DEV-0427（PLAN L68 C1~C7 已交付） |
| AI-20 | tools/tool_calls 链路（网关透传 + provider 能力过滤 + 引擎白名单接线） | PLAN P1 C6 L101-106 | 已交付 | agent_engine_gateway_api.py + agent-engine/src/config.ts；DEV-0427 |
| AI-21 | pi agent_bridge stdio JSON-RPC 会话层 | 权威 §2.4 L145 | 部分实现 | 权威 L145：协议对齐 0.84.4，「流式 UI 未接」；v0.8.9 后仅保留 workspace 锁定根复用（权威 L663） |
| AI-22 | 全界面副驾 / 对话式命令栏（AI Native 四轴其余两轴） | v0810 §11 L273 | 未覆盖 | v0810 L273 明示「不在本期（backlog）」 |

## 9. 出站网关与安全（GW，16 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| GW-01 | 引擎→本机出站网关拓扑（Agent/工具不得直连外部 API） | v0810 §4.7 L173（GW-1） | 已交付 | DEV-0425（agentdir.py 物化 models.json）；reviews/B-P0b-B4.md |
| GW-02 | 出站脱敏令牌化 + 响应重水合（规则可配置，损坏 fail-closed 422） | v0810 §4.7 L174（GW-2） | 已交付 | backend/agent_engine/outbound.py + backend/config/redaction_rules.toml；DEV-0426 |
| GW-03 | TLP 硬路由（RED→403 零上游调用；未标注按 AMBER；未知标签 422） | v0810 §4.7 L175（GW-3） | 已交付 | DEV-0426；T3 演练②（docs/audit/V0810_PILOT_DRILL_2026-11-30.md） |
| GW-04 | 调用审计脱敏（只存 prompt_sha256/分类/路由/用量占位，不落原文，0600） | v0810 §4.7 L176（GW-4） | 已交付 | data/agent-engine/gateway-audit.jsonl；DEV-0426 |
| GW-05 | 成本可见（agent_sessions token 用量 + /settings 按日汇总） | v0810 §4.7 L177（GW-5，P1 级） | 未覆盖 | 表与卡均无（SR §3.2 B-2 L86） |
| GW-06 | 网关不可用 fail-closed（拒绝出站任务，开流前 504/503） | v0810 §9.2 D1=a L247 | 已交付 | DEV-0422/0425（失败态在开流前，PLAN L45） |
| GW-07 | 八条不可关闭系统安全底线继承（授权/范围/凭据/出站/审计/真实性/上限/快照） | 权威 §1.0 L58；v0810 §4.7 L179 | 已交付 | v0.8.9 实现基座（权威 L663）+ T3 演练归档 |
| GW-08 | L1 人主律四道闸（情报确认/知识发布/建议确认/升格 Case） | v0810 §6 L203 | 已交付 | G1 owner 人工确认 + G2/G3 实测（SR §5.1 L141-143） |
| GW-09 | L2 引擎工具面只读+draft、写经 agent_engine_api 白名单 | v0810 §6 L204 | 部分实现 | 网关侧白名单/校验交付（DEV-0426）；工具回调面缺（AI-07/B-1） |
| GW-10 | L3 沙箱（Seatbelt per-plan + ulimit + 引擎子进程限权、无 shell 不给 shell） | v0810 §6 L205 | 已交付 | v0.8.9 P5（权威 L663）；红线演练④ 6 步（DEV-0386） |
| GW-11 | L4 审计（会话 JSONL + agent_sessions 索引 + GW-4 脱敏日志） | v0810 §6 L206 | 部分实现 | JSONL + GW-4 交付；agent_sessions 索引缺（AI-12） |
| GW-12 | T3 红线演练四项（越界工具拒 / RED 出站拒 / 脱敏往返 / kill 降级恢复）留档 | v0810 §7 L216 | 已交付 | docs/audit/V0810_PILOT_DRILL_2026-11-30.md（四项全 PASS，首轮④未过如实披露）；reviews/B-P6.md |
| GW-13 | LLM 出网主机白名单（TRUSTED_LLM_HOSTS / egress 登记） | 权威 §4.3 L577 | 已交付 | backend/services/ai_hub/egress.py；DEV-0429（agnes 转常驻） |
| GW-14 | 凭据 env-only（密钥 vault 退役，fail-soft 不抛） | 权威 阅读前提 L34 | 已交付 | 权威 L34（2026-11-19 裁决落地） |
| GW-15 | 越界告警（executor.boundary_violation → observability_alerts，按 run 去重） | 权威 变更记录 L663 | 已交付 | v0.8.9 P5（权威 L663）；演练④ |
| GW-16 | 告警通道 SMTP（env HOTSPOT_ALERT_SMTP_PASSWORD） | 权威 阅读前提 L34 | 已交付 | 权威 L34（CLAUDE.md 同口径） |

## 10. 设置与数据层（ST，15 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| ST-01 | 设置页 IA（6 cat / 4 组，纯配置心智） | 权威 §3.4 L556 | 已交付 | DEV-0227（权威 L556）；frontend/src/components/settings/SettingsPage.tsx |
| ST-02 | 模型配置唯一入口（Provider/模型池/三场景） | 权威 §3.4 L556 | 已交付 | 权威 L556；backend/config/llm.yaml |
| ST-03 | feature-gates 设置面（10 gate 单源 + TOML 写入 + audit + env 覆盖 409） | 权威 §3.4 L558 | 已交付 | backend/config/feature_gates.toml；GET/PATCH /api/settings/feature-gates*（权威 L558） |
| ST-04 | mcp 双开关契约（extension gate 管 /api/mcp/*，server 本体读 config.feature_mcp） | 权威 §3.4 L558 | 已交付 | mcp_config.py docstring（权威 L558；根 AGENTS.md 开关源） |
| ST-05 | 代理配置（network 分区 + proxy_config.json） | 权威 §3.4 L556 | 已交付 | 权威 L556；backend/proxy_config.json（README 配置说明） |
| ST-06 | settings kv 前缀契约（collection./llm./interest./quality./feature./state.，未注册 fail-loud） | 权威 §3.4 L558 | 已交付 | 权威 L558；SettingsService |
| ST-07 | HOT/WARM/COLD 三库分层 | 权威 §2.3 L131-133 | 部分实现 | 权威 L132「生效路径待运行核验」（R3 待验证，权威 L415） |
| ST-08 | 备份链（SQLite backup API + manifest + sha256 + 滚动保留 compact） | 权威 §2.3 L134、变更记录 L658 | 部分实现 | DEV-0323 交付；权威 L134「生产覆盖/新鲜度/恢复能力需独立演练」未闭 |
| ST-09 | 迁移链 append-only（001-143，139 文件，缺号 066-069 留痕） | 权威 §6.1 L374 | 已交付 | backend/repository/migrations/；`generate_meta.py --check` |
| ST-10 | 跨库事务原子性 | 权威 §2.3 L137 | 存在偏差 | 权威 L137：WAL 跨 ATTACH 不原子 = 已知限制未修（R6） |
| ST-11 | 单实例守卫（pgid 锁 + 端口探活双检） | 权威 变更记录 L657 | 已交付 | DEV-0293/0294（权威 L657）；run.py 启动闸 |
| ST-12 | 清理/保留三档滚动（qcl 21 天 + telemetry_window + job 告警全覆盖） | 权威 变更记录 L657-658 | 已交付 | DEV-0318~0324（权威 L657-658）；538,002 行归档实弹 |
| ST-13 | 索引健康端点（/api/maintenance/index-health + vacuum 复检闭环） | 权威 变更记录 L657 | 已交付 | DEV-0320（权威 L657） |
| ST-14 | v0.8.10 新表五张 + hotspots.intel_domain 列（全建 HOT 库） | v0810 §5 L187-193 | 已交付 | migrations 139/140/141/142/143（2026-11-30 ls 实存）；agent_sessions 除外（见 AI-12） |
| ST-15 | KPI 口径接口（分诊时延 P50/P90 + artifact 产出率，GET /api/ops/kpi） | 权威 变更记录 L657 | 已交付 | DEV-0289（权威 L657）；v0810 §1.5 L53 延续该口径 |

## 11. MITRE / Security Graph（MG，4 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| MG-01 | MP-1 图谱点火（attack_techniques 244 + attack_cwe_map 714 + security_edges 17,616） | 权威 §2.5 L165 | 已交付 | 权威 L165「✅ 已落地」 |
| MG-02 | MP-2 事件类型链路（LLM 抽取 job→校验→候选池→人工审定→映射+审计） | 权威 §2.5 L166、变更记录 L661 | 部分实现 | DEV-0328 四段断裂全补 + 8 契约测试（权威 L661）；候选池仍待 owner 人审（权威 L166） |
| MG-03 | MP-3 L1 漏洞绑 CVE（NVD 接入 + CVE→technique 标注 + 资讯继承标签） | 权威 §2.5 L167、§5.3 L361 | 未覆盖 | 权威 L167「❌ 未启动」（易用性报告亦列为未覆盖两项之一） |
| MG-04 | MP-4 L3 响应双向关联（knowledge_technique_ref 表 + get_knowledge_for_techniques） | 权威 §2.5 L168、§5.3 L362 | 部分实现 | 权威 L168「⚠️ Stub（返回空列表）；表未建」 |

## 12. UI 重构与视图族（UI，8 条）

| ID | 功能点 | PRD 出处 | 状态 | 状态证据 |
|---|---|---|---|---|
| UI-01 | 前端全量重构 V1 契约（绞杀者模式、任一 commit 可构建可回滚、壳数恒 1） | 权威 阅读前提 L22-25 | 已交付 | 权威 L22-25；docs/FRONTEND_REWRITE_V1_PLAN.md（契约文件本体） |
| UI-02 | UI 重构 Phase 4 五视图路由（/knowledge/khub · /knowledge/library · /action/events · /reader/:id · /quality） | 权威 变更记录 L654 | 已交付 | DEV-0183（权威 L654）；缺口双登记 UNIMPLEMENTED 不展示伪造数据 |
| UI-03 | 无限画布 InfiniteCanvas（拖拽/缩放/点阵网格，两视图双模式） | 权威 变更记录 L655 | 已交付 | DEV-0184（权威 L655） |
| UI-04 | 八件原子 + 视觉 token 语言（重构契约 §3 取代旧 UI_UX_CONTRACT 视觉条款） | 权威 阅读前提 L22/L26 | 部分实现 | T8 三主题人工走查未闭（权威 L666 遗留②；SR §3.3 C-2 L97） |
| UI-05 | hub-stats 聚合端点（资料库前厅统计，UI-02 遗留真实后端缺口） | 权威 变更记录 L654/L656 | 已交付 | backend/api/knowledge_api.py:32（GET /api/knowledge/hub-stats，2026-11-30 实测存在） |
| UI-06 | 编目室复用既有 GET /api/knowledge/items（不建新表） | 权威 变更记录 L656 | 已交付 | DEV-0185 核查修正（权威 L656） |
| UI-07 | DataTable/四态原语复用纪律（新面板不造第二套交互） | v0810 §10 R-6 L264 | 已交付 | 各区块四态 + data-testid 对齐既有面板（PLAN P5 C7 L376） |
| UI-08 | 首屏 20% 性能与覆盖率基线实测存档 docs/audit/ | 权威 阅读前提 L22/L27 | 无法判定 | PRD 要求存档于 docs/audit/，本台账编制时未定位到对应基线存档文件，不据旧印象标已交付 |

---

## 备注

1. **状态口径来源**：v0.8.10 各阶段交付/缺口判定优先取 `docs/v0.8.10/STATUS_REPORT_2026-11-29.md` §3.2（B-1~B-6 逐项实证）与 §5.2b（PRD 承诺未落地清单），并对关键断言做了 2026-11-30 仓库实测复核（migrations 139-143 实存、agent_engine_api @router=9、`create_intel` 等零命中、`sla_tracker_service.py:28-49` 硬编码、compliance 模板缺失、hub-stats 端点存在）。
2. **PRD 旧状态行**（如权威 §2.2「Run 永远 queued」）与后续版本族交付（v0.8.9 P1~P7）冲突时，按更晚的变更记录行取状态，并在证据列注明取代关系（Rule 7）。
3. 本台账不修改任何既有文档；对 168 分母的替代关系仅在本文件声明。
