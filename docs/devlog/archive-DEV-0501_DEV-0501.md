# DEV_LOG 归档：DEV-0501 ~ DEV-0501

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 16:57 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0501] v0.9.0 R2 · C-1 IA 收口（删 5 / 并 2 / 挂 1，D5 裁决落地）

- **时间**: 2026-12-06
- **类型**: 修复批（前端路由降级 + 页面组件删除 + 首页能力迁移 + 二级导航补挂；无后端改动、无 migration）
- **触发**: owner 批量采纳 §5 审计推荐（D5）；执行面 = `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` §3 R2 C-1 / 审计卡 3 选项 A。
- **内容**:
  - **删 5（保留重定向 + 组件物理删除）**：`/secnews/feed`→`/`、`/secnews/knowledge`→`/knowledge`（QueryRedirect）、`/secnews/analyze`→`/action`（QueryRedirect）、`/knowledge/khub`→`/knowledge`、`/knowledge/heatmap`→`/knowledge`；`/secnews` index 同步改指 `/`。
  - **并 2**：`/extract`→`/tags`（QueryRedirect）；`/reader/:id`→`/knowledge/deep-read/:id`（新增 `DeepReadRedirect` 参数重定向 — CR-2 深读出口保留，旧书签不失效）。
  - **挂 1**：`/secnews/observability` 进设置二级导航「系统观测」（`gate: 'secnews'`）。
  - **能力迁移（审计前置风险项）**：官方每日简报卡 `DigestCard` 先迁 `components/sentinel/feed/` 并挂入资讯雷达首页 `/`（`/api/digests/*` 能力不丢失），随后才删旧 `/secnews/feed`。
  - **组件与死接口清理**：删 `secnews/feed/*`（FeedView/FeedCard/FeedFilters/DigestCard 旧副本）、`secnews/analyze/SecNewsAnalyze.tsx`、`secnews/knowledge/WikiBrowser.tsx`、`knowledge/{KnowledgeHubPage,AttentionHeatmap,AttentionHeatmapGrid,attentionModel}`、`extract/ExtractPage.tsx`、`reader/*`（7 文件）、`scenario_deep_snapshot.test.ts`；`api/secnews.ts` 删死封装 `FeedItem/getSecNewsFeed/KnowledgeStats/getSecNewsKnowledge/evaluateContent+EvalResult/importKnowledgeUrl+ImportResult`；`lazy-imports.ts` 删 7 个死 lazy export；`config/async-state-allowlist.json` 删除指向已删文件的豁免项。
  - **守卫/台账同步**：`nav4_shell.test.tsx` 增 C-1 重定向断言组（7 条）+「lazy export 不得复活」断言；SUBNAV 计数门 3/3/5/2 → **3/3/5/3**（条目增删同批改门，注释已标 C-1）；`ROUTE_REGISTRY.md` 全表回改 + 决策行；`docs/UNIMPLEMENTED.md` 标注 khub/reader C-1 退役；`tokens.css` --read-w 消费清单注释纠偏。**CR-3 路由计数基线保持 57**（重定向仍占 `<Route>` 声明，净增 0）。
- **验证**: `tsc --noEmit` exit 0；全量 `vitest run` **800 passed / 111 files / 0 failed**（较 R1 收口 −10 用例 = 删除 4 个测试文件 + DigestCard 测试迁移；新增 C-1 守卫 8 条）；`vite build --logLevel error` exit 0。
- **风险/挂账**: ① 本批为 R2 首个子项，R2 整体（C-2 知识流水线合并 / C-3 全文率三级标识 / C-4 相关性 / C-5 死接口批量退役 / C-6 出站统一 / C-7 引擎沙箱 / C-8 行动域小项 / KPI 三内核面板）未完成 — 待后续批次；② R2 出口的 F5 独立复核须在 R2 整体收尾时派发（本子项未单独复核）；③ 删除文件的回收站恢复不可用，如需回滚以 git 历史为准（本批全部未提交）。
- **关联文件**: `frontend/src/routes/index.tsx` · `routes/lazy-imports.ts` · `routes/ROUTE_REGISTRY.md` · `routes/__tests__/nav4_shell.test.tsx` · `shell/menuOf.ts` · `components/sentinel/SentinelHomePage.tsx` · `components/sentinel/feed/DigestCard.tsx`(新，迁自 secnews) · `components/sentinel/feed/DigestCard.test.tsx`(新) · `components/sentinel/SentinelHomePage.test.tsx` · `api/secnews.ts` · `config/async-state-allowlist.json` · `tokens/tokens.css` · `docs/UNIMPLEMENTED.md` · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`(R2 状态) · `DEV_LOG.md`(本条)
