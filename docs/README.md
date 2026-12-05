# docs/ 导读

> 读者 = 第一次接触本仓库的人（人类同事 / 接手 AI）。5 分钟看完本页即可定位所需文档。
> 项目接手顺序：根目录 `AGENTS.md` → `PROJECT.md` → `PROGRESS.md` 活跃段（本页不替代，只做 docs/ 的地图）。

## 当前权威（active）

| 文档 | 职责 |
|---|---|
| `HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` | **唯一权威产品文档**：能力/分期/路由/API/验收条件（设计变更先改此文件，再改其他文档） |
| `v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md` | 整站评审修复执行契约：R0–R2 发布阻断成功标准 / R3 单独审批 |
| `v0.8.5/V0.8.5_PLAN.md` | **唯一权威 spec**：路由表 §5 / 接口消费表 §6 / 一致性门 §10 |
| `v0.8.5/ACCEPTANCE.md` | v0.8.5 验收矩阵（真实证据） |
| `ARCHITECTURE.md` | 现状架构导览（数字经 `generate_meta.py --check` 门禁） |
| `CRITICAL_REVIEW_2026-09-03.md` | 审计事实源（19 finding 逐项状态，动手前先查） |
| `CHANGELOG.md` | 版本交付流水（时序真相） |
| `RUNBOOK.md` / `ADMIN_MANUAL.md` | 运维手册 / 管理员手册 |
| ~~`CodeGarden_PRD_v1.7.md`~~ | **已退役**（2026-11-19 工坊域整体删除，降为历史档案，勿作为设计入口） |
| `Observability_PRD_v1.0.md` | 可观测性 PRD（Batch 1+2 已交付，③④⑤ 排期中） |
| `SECURITY_KNOWLEDGE_GRAPH{,_PRD,_DEV_PLAN}.md` | 安全图谱域（feature gate `security_graph`） |
| `WORKBENCH_FOCUS_PRD_v1.0.md` / `WORKBENCH_FOCUS_DEV_PLAN.md` | 工作台聚焦方案（2026-09-12 裁决立项：内容相关性门禁/实践域兴趣体系；双视角方案已否决，见 PRD §0） |
| `INTEREST_ENGINE_PRD_v1.0.md` / `INTEREST_ENGINE_DEV_PLAN.md` | 兴趣引擎（内容门禁 L3 × 单用户推荐：信号权重数据校准 + 温和发现渐进收敛；feature gate `interest_engine`） |
| `POST_R2_ENHANCEMENTS_DESIGN_2026-09-12.md` | R2 收尾设计包（Mimosa triage 流水线 / 死列 DROP / 权重重校 / ai-tech 桶口径 / 恢复 scrub / 周审计 RUNBOOK；5 项裁决待 owner） |
| `UI_REFACTOR_FOLLOWUP_PLAN_2026-09-16.md` / `UNIMPLEMENTED.md` | UI 重构收尾批方案（DEV-0185）/ 未实现功能台账（五视图已闭环，占位登记口径档案） |
| `NAV4_IA_REDESIGN_2026-09-12.md` | 四大菜单 IA 重设计（资讯/知识/行动/设置；owner 2026-09-12 指令；三层壳→四菜单壳，判断层拆解归位；7 项裁决待 owner） |
| ~~`V0.8_SKILLS.md`~~ / `V0.8_USER_GUIDE.md` | Skills 双轨体系（**已退役**，随技能库域删除）/ 用户指南 |
| `DESIGN_SYSTEM.md` / `DESIGN_GUIDE.md` / `DIAGRAMS.md` | 设计契约 / 设计规范 / 图表集 |
| `v1.0/contracts.md` | v1.0 九领域对象契约（§5 状态机 / §6.4 幂等 / receipt，v0.8.5 能力区块的底层契约） |
| `quality_gates.md` / `llm_config.md` / `mcp_integration.md` | 质量门禁 / LLM 配置 / MCP 集成参考（现行 21 tools） |
| ~~`mcp_tools_schema.json`~~ | **⛔ v0.3.0 冻结快照（13 tools 旧版）** — 现行工具清单见 `mcp_integration.md` |
| ~~`code-wiki/`~~ | **⛔ 历史快照（冻结于 v0.7.4 / 2026-09-01，非现行架构）** — 见下方「归档」区说明 |

## 审计报告（按需阅读）

| 文档 | 一句话结论 | 何时读 |
|---|---|---|
| `audit/FRONTEND_CONSISTENCY_DEEP_TEST_2026-12-04.md` | 前端 59 次路由巡检、静态门禁与一致性专项审计：NAV4 壳通过，发现 4 项 P1 与多项 P2 一致性缺口 | 修复前端可访问性、深读链路、设计 token 与状态一致性前 |
| `audit/P1_REPAIR_2026-12-04.md` | P1 修复留痕：Wiki 单根、attention 跨库 FK、报告全量统计、复习孤儿隔离、移动导航与抽屉；含临时 API/浏览器证据 | 复核 R0-2～R0-5、R2-2 或执行生产迁移/重启前 |

## 版本目录（快照，不再更新）

- `v0.8.10/` — **当前立项**（单人 AI Native 重构）：`V0.8.10_PRD.md` · `V0.8.10_IMPLEMENTATION_PLAN.md` · `V0.8.10_DECISION_BRIEF.md` · `P0_PI_VERIFICATION_2026-11-21.md`（P0-a dsh 退役 + P0-b B2 引擎基座已交付 2026-11-28, DEV-0421/DEV-0422）
- `v0.8.5/` — 反向收敛 demo（已交付，spec 仍为唯一权威）
- `v1.0/` — v1.0 任务制交付台账（closeout/review/任务状态；UI 四入口路线已被 v0.8.5 裁决取代，见各文件横幅）

## 归档（archived/）

`archived/` = 已交付版本的计划/PRD/审计 + 被后续裁决取代的方案。**只读参考，不再维护**；引用它们的活跃文档均已改指本目录。

- `2026-09-09-sweep/` — 全仓整理批归档（49 项）：v0.4/v0.5/v1.7/爬虫 v2/CodeGarden v1.0 等已交付版本族、Phase 8 验收等一次性审计、被 v0.8.5 裁决取代的 v1.0 四入口 PRD 族、v1.4 时代 `superpowers/`、过期 HTML 产物
- `code-wiki/` — **历史快照**：冻结于 v0.7.4-cleanup (2026-09-01)，6 个分章文件（含 V0.8.1 版）。架构数字与路由清单均已过时，**勿用于理解现行系统**；现行以 `ARCHITECTURE.md` + `generate_meta.py --check` 为准
- 其余更早归档（v0.5/v0.6 计划分片、旧 ACCEPTANCE/AGENTS 等）

## 设计资产（design/，root）

- `UI_UX_CONTRACT.md` — v1.0.0 视觉契约（**壳层条款已 superseded**，指向 `v0.8.5/V0.8.5_PLAN.md`；视觉 token / 状态语义 / 组件密度条款继续有效）
- `_research/` — **2026-11-17 现状实测盘点**：`routes-status.md`（44 页面路由 + 16 重定向 + 4 个 ◐ API 域 + 10 gate）· `prd-capabilities.md`（PRD 92 条能力覆盖地图，分布 61/19/7/5）· `frontend-visual.md`（三态 token 实测值 hex）
- `redesign-v1/` — 基于上述底账的可视化 demo（纯静态零依赖，`index.html` file:// 直开 / `canvas.html` 画布视图）。**原型参考，非生产代码**

> 零生产依赖：全仓无 import / CI 门 / 构建步骤引用这些文件。

## 台账（root，不在 docs/）

- `PROGRESS.md` / `DEV_LOG.md` / `CHECK_LOG.md` — 执行/开发/检查台账（只追加）
- 历史文档若在台账中出现旧路径，以 `archived/2026-09-09-sweep/` 内同名文件为准
