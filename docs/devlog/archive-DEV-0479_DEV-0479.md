# DEV_LOG 归档：DEV-0479 ~ DEV-0479

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 17:17 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0479] 画中画双壳修复 + 复习页显示异常修复（enrich 接线 / 孤儿记录 / 路由归位）

- **时间**: 2026-12-03
- **类型**: 前端路由/数据契约修复；无版本 bump
- **触发**: owner 截图两条 —— ①「消除类似画中画问题」（/knowledge/graph 钉住时间 19:19 的截图：双壳双导航）；②「完善复习功能，修复显示异常」（/reviews 卡片只显示裸 entity_id）。
- **一、画中画（/knowledge/graph 双壳）根因**: `SentinelGraphPage` **自带** `SentinelShell layer="knowledge"`（自述 L12「壳: SentinelShell layer=knowledge」+ 今日收录心跳口径），但路由声明在 **PageLayout 组**（PageLayout 也包 SentinelShell）→ 壳套壳（截图：左双栏、双 topbar、双系统卡）。
  - **修复**: 路由移至裸 `SentinelLayout` 组（`/cases/:caseId` 旁），PageLayout 组旧声明删除；1 path 1 声明。
  - 同类排查: 其余自带壳页面（SentinelHomePage/WorkbenchPage/SentinelActionPage/CaseDetailPage）均在裸壳组，仅 graph 一处错挂。
- **二、复习页显示异常根因（三层）**:
  1. **入口错挂旧页**: 二级导航「复习」指向 `/reviews` = 旧 `ReviewPage`（v1.7 Phase 2，`ReviewCard` 正面只渲染 `entity_id` 原文，从不取详情）；主路径 `ReviewMode`（`/knowledge/review`）被闲置。
  2. **数据契约未接线**: 后端 `/api/reviews/due?enrich=1` 早已实现（`review_enrich.py`：按 entity_type 从 hotspots / knowledge_items 补 title/url/category/excerpt），**前端两版都没传 enrich**；`ReviewMode` 还一律调 `getKnowledgeItem(entity_id)` — 复习队列真实数据是 `entity_type=hotspot`（sm2_reviews 实测 2 条），hotspot id 不在 knowledge_items 表 → 永远 404 → 回退裸 ID。
  3. **孤儿记录无兜底**: 两条 sm2_reviews 的源 hotspot 均已被清理（hotspots 表查无此 id）→ enrich 也返回 null → 无任何可读标识。
- **三、复习页修复**:
  - `reviewModel.ts`: `ReviewRecord` 增 enrich 四字段（title/url/category/excerpt，可 null）。
  - `ReviewMode.tsx`: `listDueReviews(50, { enrich: true })`；详情仅对 `entity_type==='knowledge_item'` 拉取（不再对 hotspot 发必然 404 的请求）；标题合成链 `detail.title > enrich.title > '源条目已删除'`；正文 `detail.content > enrich.excerpt`。
  - `ReviewFlipCard.tsx`: 新增 `orphan/sourceLabel/sourceUrl/entityId` props —— 孤儿卡正面徽章「源条目已删除 · 评分后离开队列」，entity_id 降为次级小字（不作 h4 主标题），背面提示直接自评；正常卡正面加「打开原文 ↗」外链与来源兜底。
  - `menuOf.ts`: 二级导航「复习」→ `/knowledge/review`（最长匹配 chipIsCurrent 保证 chip 唯一点亮）。
  - `routes/index.tsx`: `/reviews` → `QueryRedirect /knowledge/review`（旧路径兼容）；**`/knowledge/review` 移出 `/knowledge` 嵌套**改挂 PageLayout 直属 —— KnowledgeLayout 的总览导航（主路径卡/4 领域/动作组/知识展示）会把复习卡挤到首屏外（截图取证：首屏只见导航不见卡片）。
  - 旧 `ReviewPage.tsx`/`shared/ReviewCard.tsx` **保留挂账**: 其 `ReviewPage.test.tsx` 是 NoteEditor 集成唯一覆盖点（ItemDetailDialog 已用 NoteEditor 但无测试），待补测试后随孤儿清理批删除。
- **四、测试**: `ReviewMode.test.tsx` mock entity_type 从旧 `concept` 改 `knowledge_item`（编码真实契约）；新增 2 用例：① hotspot enrich 渲染真实标题 + **断言不发 /api/knowledge/items 请求** + 断言 `enrich=1` 生效 + 外链存在；② 孤儿记录显示「源条目已删除」且 h4 主标题不含裸 ID。
- **验证（2026-12-03）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **116 files / 813 passed**（含新增 2 用例）；`npx vite build --logLevel error` exit 0；**e2e 19/19 passed**（含新增 2 条复习回归钉：`/reviews` 重定向 + 裸 ID 主标题负向断言）。
  - **环境波折（fail loud 记录）**: 交付中后端实例多次无栈消失 — 根因 = 本会话终端复用会杀上一命令的进程组（非外部会话）；改用工具后台模式启动后稳定。Vite 代理 500 亦为后端缺席所致，后端恢复即 200（无需重启 dev server）。
  - **浏览器实拍取证**: 复习页 = 「复习模式引导条 + 间隔复习标题 + 第 1/2 张进度 + 孤儿卡（徽章「源条目已删除 · 评分后离开队列」/ 次级 ID / hotspot 来源）」, `hasLayoutNav=false`（总览导航已不混入）, h4 主标题无裸 ID；图谱页 = `shells:1 / sidebars:1 / topbars:1 / systemCards:1 / overflowX:0`（单壳，画中画消除）。
- **挂账**: ① 旧 ReviewPage 组件树待 NoteEditor 测试迁移后删除；② `/knowledge/graph` 壳归属守卫: nav4_shell.test.tsx 仅断言 routeLine 含 SentinelGraphPage，未锁「graph 必须在裸壳组」——建议后续补 PageLayout 组不含 graph 的负向断言。
- **关联文件**: `frontend/src/routes/index.tsx` · `shell/menuOf.ts` · `components/knowledge/ReviewMode.tsx` · `ReviewMode.test.tsx` · `components/knowledge/review/{reviewModel,ReviewFlipCard}.tsx`
