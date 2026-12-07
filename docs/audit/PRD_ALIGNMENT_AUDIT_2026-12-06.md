# PRD 对齐审计 — v0.9.0 R1 可信批（批次 B）留痕

- **日期**: 2026-12-06
- **关联**: `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` §3 R1 / §6.1、`docs/audit/FULLSITE_AUDIT_2026-12-05.md` §7 批次 B、`DEV_LOG.md [DEV-0500]`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`
- **性质**: 本批为执行既有审计方案（非新增产品设计）。本留痕仅登记「执行中对权威 PRD/计划口径的偏差与不变更声明」，避免静默漂移（根 AGENTS.md §1）。

## 1. 与权威 PRD 的关系

R1 八项（B-1~B-7 + B-3 数据卫生）均为**修复/收口**既有问题，未引入新的一级能力、路由或子系统：

- **B-1 口径注册表 / B-2 失败落账 / B-4 安全头与告警掩码 / B-5 文案与开发者模式 / B-6 signals 面板下线**：属既有 PRD 能力的实现纠偏与 IA 收口，不改写 PRD 能力定义。SignalPanel 下线与 NAV4 四菜单壳一致性已在 `frontend/src/AGENTS.md` 硬规则 0 约束内，`/` 资讯雷达不新增第 5 入口。
- **B-3 数据卫生**：仅数据质量与保留策略执行，不改 `hotspots` 业务语义。

> 结论：本批不触发权威 PRD 正文重写；待卡 1（D1）/ 卡 2（D4）等裁决拍板后，相关能力（默认鉴权态、自动确认阈值）再同批改写 PRD。

## 2. 显式偏差登记（Rule 7 / 不静默）

| # | 计划条款 | 实际执行 | 理由 | 影响与验收 |
|---|---|---|---|---|
| 1 | 「`hotspots.url` 唯一索引」（审计 L178 / 计划 §3 B-3 动作） | **未建 DB 硬唯一索引**；改为写入层不变量（`item_builder` id=URL 规范化哈希 + `upsert_many` 按 url 复用已有行 id）+ migration 152 存量去重 | 50+ 测试 fixture 故意插同 URL 多行（FTS 召回 / 看板聚合 / cross_source 跨源），硬索引大面积误伤；且历史 `{collector}_{source}_{hash}` 非哈希 id 行重采会撞约束致整批 `upsert_many` ROLLBACK（采集 job 崩） | 验收「同 URL 重复组 = 0」**达成**（821→0，实跑断言）；`test_hotspot_url_dedup.py` 以行为不变量替代约束断言。硬唯一索引列为 R2+ 可选加固项（需先做 id 重写 + 子表 remap） |
| 2 | B-4「默认 token + TrustedHost + Origin 校验 + 引擎降权」 | **仅完成不依赖鉴权默认态子项**（告警掩码回传 / CSP 安全响应头 / Electron 加固） | 卡 1 / D1 未拍板 | 鉴权默认态留待 D1；本批不引入未决行为 |
| 3 | 保留策略真值 | 主库 `hotspot.db` 无 `quality_check_logs`（位于 warm），migration 151 在 main 补建 `quality_check_logs_archive`，归档跨库 INSERT SELECT 落 main | 062 漂移（表已迁 warm 后 main 归档表被 `migrate_archive_to_warm.py` 删除，warm 亦无） | 归档 `no such table` → telemetry_window.skip 异常修复；超窗口行 155,313→0 |

## 3. 数据卫生执行与可逆性

- **先快照后清理**：`backend/hotspot.db.bak-B3-20261206`、`backend/hotspot-warm.db.bak-B3-20261206`（gitignored）；migration 152 与 `archive_quality_logs` 均可由快照回滚。
- **趋势图断点**：2026-11-23~28 六天空窗归因 = 宿主/调度器停摆（非采集/门禁问题，见计划 §6.1）；本批 hotspots 存量合并（11,386→10,511）致「入库量」序列口径变化，跨此点不得判异常。
- **既存遗留（非本批引入，登记不清理）**：`ai_scores` 29,455 条孤儿引用（历史 retention/db_diet 删 hotspots 未级联）→ 列后续卫生清理项。

## 4. 验收映射（审计 §7 批次 B 原表）

- 超窗口行 < 1 万 → **实测 0** ✅
- 同 URL 重复组 = 0 → **实测 0**（SQL 断言，`test_hotspot_url_dedup.py::test_migration_152_dedup_sql`）✅
- 趋势图断点登记 → 本文件 §3 + 计划 §6.1 ✅

## 5. §5 裁决批量拍板（D1~D9，2026-12-06 owner）

owner 批量采纳 `V0.9.0_FULLSITE_REMEDIATION_PLAN.md` §5 的审计推荐（D2 取审计 X-4 滚动口径）。回写位置：PRD §4.2 裁决表 + §1.2 K2 行（`auto_run_7d ≥ 5` → 「每日 ≥1 且覆盖 ≥3 个不同案件，观察窗 14 天」）。

| # | 结论 | 执行批 |
|---|---|---|
| D1 | 默认 token + Origin 校验 + TrustedHost + 引擎降权 | R2（闭合 B-4 剩余子项） |
| D2 | K2 滚动口径（每日 ≥1 且覆盖 ≥3 案件，窗口 14 天） | 口径已回写；复跑脚本随 R2 |
| D3 | LLM 密钥 env-only + 首启代写 env | 冷启动闭环（R2） |
| D4 | 自动确认阈值 0.9 + 人审队列 | 0.9 已实现（DEV-0499 A-6），人审入口随 R2 |
| D5 | 删 5（保留重定向）/ 并 2 / 挂 1 | R2 C-1 |
| D6 | 合并知识加工流水线页 | R2 C-2 |
| D7 | KPI 面板按 K1/K2/K3 三内核重做 | R2 |
| D8 | 抽检 30 条 retract；7.3/7.4 移出本计划 | R2 C-8 范围收敛 |
| D9 | i18n 默认恒中文 | R3 D-6 |

> 前置约束不变：本线不新增一级路由入口（NAV4 四菜单），CR-1 端点净增 ≤0、CR-2 深读出口保留、CR-3 路由只降不升（守卫基线 57，删页保留重定向不新增 `<Route>` 净量）。

## 6. D5 / C-1 执行留痕（2026-12-06，DEV-0501）

- **删除面**：`/secnews/feed`→`/`、`/secnews/knowledge`→`/knowledge`、`/secnews/analyze`→`/action`、`/knowledge/khub`→`/knowledge`、`/knowledge/heatmap`→`/knowledge`（均保留重定向；页面组件物理删除）。
- **合并面**：`/extract`→`/tags`；`/reader/:id`→`/knowledge/deep-read/:id`（参数重定向，**CR-2 深读出口保留**）。
- **挂回面**：`/secnews/observability` 进设置二级导航「系统观测」（SUBNAV 计数门 3/3/5/2 → 3/3/5/3，同批改门）。
- **能力不丢失证据**：官方每日简报卡先迁 `/` 首页并带测试（`DigestCard.test.tsx` 4 用例），再删旧 feed——满足审计卡 3「简报降级卡需先迁走」的前置风险项。
- **CR-3**：`<Route` 计数保持 57（重定向仍占声明），守卫 `≤57` 通过；无新增一级入口。

## 7. D6 / C-2 执行留痕（2026-12-06，DEV-0502）

- **合并面**：4 个知识加工页（`/knowledge/import|process|compile|compound`）合并为 `/knowledge/pipeline?step=<key>` 单页；步骤条（导入→处理→编译→复利）为唯一导航，原 KnowledgeLayout 四卡片同构头部在该页不再渲染。
- **深链兼容**：旧 4 深链由 `/knowledge` 下**单段动态兜底**（`:legacyStep`）重定向到对应步骤；不逐条声明、不与全局 `*` 兜底重复（守卫「1 path 1 声明」保持零冲突）。
- **CR-3**：`<Route` 计数 57 → **55**（−4 加工页子路由 +1 兜底 +1 流水线页），守卫基线同步下调并留痕。
- **能力不丢失**：4 个既有加工组件原样复用为步骤正文（不重写业务）；`KnowledgeHomePage` / `WikiView` / `KnowledgeActionBar` 入口改指流水线深链。

## 8. C-3 全文率三级标识执行留痕（2026-12-06，DEV-0503）

- **口径**：`llm-wiki-2.0/items/*.md` 文件字节（与审计 §PRD-3 的 574B / 89.1%<1KB 同源）；full ≥1024 / summary 200–1023 / stub <200（仅元数据）。
- **暴露面**：hub-stats `content_tiers`（首页全文率条）+ `/api/knowledge/items` 每行 `content_tier`（编目室「内容」列徽标）。
- **门控**：`deep_read_service` wiki 分支拒绝 stub（「仅元数据条目不进入深读」）；前端编目室 stub 行不给深读入口、DeepReadMode 渲染阻断卡。
- **DEVIATION（Rule 7）**：C-3 验收原文「首页占比与 SQL 复算一致」——知识正文真源是 md 文件系统，`knowledge_items` 表无 content 列，**不存在可复算的 SQL**；改以独立 `os.stat` 逐文件复算等价（`test_content_tier.py` 断言 hub-stats 值 == 独立复算值），复算命令已写入服务 docstring。
- **范围收敛**：stub 不进「知识沉淀」（compile 队列）未在本批实现（影响编译吞吐，需单独口径）；`entity_type=knowledge` 旧深读兼容分支未加闸（既有测试依赖，登记）。
