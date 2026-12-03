

> **本文件只保留最近 15 条 DEV 记录（上限 25 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0463_DEV-0463.md`](docs/devlog/archive-DEV-0463_DEV-0463.md)。
> 条目数超过 25 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0481] design-taste-frontend 风格契约收敛批（外部遗留纳入 + 宽度/圆角/内边距令牌化）

- **时间**: 2026-12-04
- **类型**: 前端样式契约批；无版本 bump
- **触发**: owner 指令「Use Skill: design-taste-frontend 选择合适的风格继续优化整个前端布局和UI」。Design Read = 单机安全 AI 工作台密集产品 UI（skill §11 redesign–preserve；dials 继承 VARIANCE 4 / MOTION 3 / DENSITY 6，不拉升）。
- **一、外部会话遗留纳入（fail loud 注来源，20 文件 +794/−203 中占大头）**: 开工时工作区已有 10 文件未提交改动（polish.css 403→941 行总体重写为 `.sentinel.sn-shell` 前缀分层 + `--page-gutter` + 统一排版；SentinelHomePage 频道/归域收纳为 `FeedFilterPanel`；feed 卡重构 flash-card 三段式；MenuNav 首页去双条；SignalPanel 溢出防护；3 测试同步）。diff 审阅判定与 V9 口径一致、数据接线未被顶替（`useHotspotData` 调用与 HEAD 逐字一致，复核确认）→ 按 DEV-0480 先例纳入本批统一验证。
- **二、主会话契约修复（审计清单执行）**:
  1. `sentinel-action.css .ac-scr` / `sentinel-graph.css .kg-scr`：`max-width:1440px` → `var(--shell-w)`（与全站 1240px 壳宽对齐）；`editorial/pages.css .ed-wrap` 裸 `1240px` 同步令牌化。
  2. `PageLayout.tsx` tool-main 去掉 `px-4 sm:px-8`（与壳内 `.tool-main{padding:28px var(--page-gutter) 48px}` 分叉的内边距双轨归一，左右轨唯一来源 `--page-gutter`）。
  3. 圆角令牌化：10 个 CSS 文件单值 `border-radius` 精确匹配 8/12/16/999px → `var(--radius-sm/--radius-md/--radius-lg/--radius-full)`（999→9999 为等价 pill，复核指出非字面「精确」）；多值声明与非档位值（5/6/7/9/10/11/13/14px 单值 + 24/34px 等）按 preserve 原则未动。
  4. 死代码清理：`FeedDomainBar` 组件 + `FeedDomainBarProps`（复核确认含测试/e2e 全仓 0 调用方，归域 chips 已由 FeedFilterPanel 承接）+ polish `.sn-domainbar` selector。
  5. 审计遗留项核实消解：`@keyframes blink` 重复不存在（外部已删）；polish 单类特异度失效点已被外部 `.sentinel.sn-shell` 前缀总体重写消解；图表 DOM 色字面量已走 `var(--chart-N)`。
- **三、F5 独立复核（reviews/DEV-0481.md，修复有效性视角）**: 主会话复算 reviewer 数值。1 阻断 B1 = `nav4_shell.test.tsx:417` 壳守卫仍锁旧串 `sm:px-8`（本批改 PageLayout 后 vitest 1 failed）→ 断言更新为锁新契约全串 + 负向 `not px-[0-9]` 防分叉复活，复跑全绿。计数纠正：改动实为 20 tracked 文件（非 14），polish 属追加非重写。非阻断备注 7 条中 FeedDomainBar/`.sn-domainbar` 两条本批已修，余转挂账。
- **验证（2026-12-04 全独立复跑）**: `npx tsc --noEmit` exit 0；`npx vitest run` **116 files / 813 passed / 0 failed**（B1 修复前后各一轮）；`npx vite build --logLevel error` exit 0；`npx playwright test` **19/19 passed**×2（外部改动后 + 死代码删除后）；三主题（light/paper/dark）× 四路由（/ /work /knowledge /settings）取证 12 张截图：**docOverflowX=0 / shells=1 / topbars=1 / sidebars=1 / pageerrors=0** 全项达成（截图为仓外中间产物 `/tmp/dev0481-shots/`）。`generate_meta.py --check` 未跑 —— 本批零后端文件改动（显式声明非静默）。
- **挂账**: ① 非档位单值圆角（5/6/7/9/10/11/13/14px ≈ 130 处）与 4px 以下装饰值未收敛，待「圆角档位统一」批（涉及视觉微调需三主题比对）；② 外部 polish 新增 2 处裸 `border-radius:9px` 未令牌化；③ polish `@media(max-width:~1180px)` 内容左右内边距 32→24px 属外部未声明行为变更，本批接受未回改；④ `.flash-side` 孤儿 CSS（feed 卡重构后遗留）；⑤ P0 未迁移目录 report/search/tags/extract/quality 的 sn-* 语言迁移（d3 未动，下批）；⑥ demo 版 /work 无真实接线（DEV-0480 遗留）。
- **关联文件**: `frontend/src/components/sentinel/{sentinel-action.css,sentinel-graph.css,personal-agent.css,sentinel.css,SentinelHomePage.tsx,SentinelHomePage.test.tsx}` · `feed/{FeedControls,FeedAtoms,FeedStream}.tsx` · `frontend/src/styles/sentinel-polish.css` · `frontend/src/shell/{MenuNav.tsx,AppShell.test.tsx}` · `frontend/src/components/{PageLayout.tsx,PageLayout.test.tsx,v1/panels/SignalPanel.tsx,settings/settings-shell.css,shared/editorial/pages.css,knowledge/home/knowledge-home.css}` · `frontend/src/routes/__tests__/nav4_shell.test.tsx` · `reviews/DEV-0481.md`

## [DEV-0480] 保留外部会话遗留并单独提交（/work Personal Agent 工作站 + 全局视觉打磨 + dark 色板）

- **时间**: 2026-12-03
- **类型**: owner 裁决批（保留 + 单独提交）；无版本 bump
- **触发**: DEV-0479 收口时 F5 复核将工作区外部会话遗留判为阻断（不属本批 + 与 DEV-0478 裁决相反）；owner 裁决「全部保留并单独提交」。
- **内容（三组，均为外部会话产出，本批仅验证 + 落账）**:
  1. **/work 工作台重做**: `WorkbenchPage.tsx` → 「card-based Personal Agent workstation」（-188 行，自述 *self-contained interactive demo with local state*，零 fetch/api 调用）+ 新增 `PersonalAgentWorkbench.tsx`（596 行）+ `personal-agent.css`（378 行）；`WorkbenchPage.test.tsx` 同步改写为 demo 版测试（-~100 行）。
  2. **全局视觉打磨**: 新增 `frontend/src/styles/sentinel-polish.css`（403 行，自述 *No business logic, routing, or API behavior is changed*），`main.tsx` 追加 import。
  3. **dark 主题色板**: `tokens/tokens.css` dark 块由「近黑深蓝夜巡」（#0a1628 系）改为「深绿炭黑」（#0b1512 系，与暖纸亮色共享墨色/信号色），173 行改动。
- **⚠️ 裁决冲突留痕（fail loud，Rule 7/12）**: 第 1 组与两项既有约束**相反** —— ① DEV-0478 期间 owner 曾裁决「逐个恢复接入真实数据」→ WorkbenchPage 恢复 B4/DEV-0472 真实接线版、demo 文件进回收站（DEV_LOG DEV-0478 条目在案）；② `frontend/src/AGENTS.md` 硬约束「**真实后端接线不可替换**: demo 仅作视觉语言 + IA 参考, 禁止用 localStorage mock 顶替 `/api/*`」。**本次 owner 重新裁决保留 demo 版并提交**，属显式推翻前次裁决 —— 不以「折中」处理，前后两版均留痕可溯。后续若需 /work 接真实数据，须重做（B4 真实版可从 git 历史 DEV-0479 之前的 HEAD 取回）。
- **验证（独立复跑，非沿用他批结论）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **116 files / 813 passed**（含改写后的 WorkbenchPage.test）；`npx vite build --logLevel error` exit 0；`npx playwright test` → **19/19 passed**（smoke 四菜单 `/work` 壳可达用例覆盖，未覆盖 demo 内部交互）。
- **挂账**: ① demo 版 /work 无真实 API 接线（e2e 仅验壳可达）；② `sentinel-polish.css` 与既有 `shell.css`/`sentinel.css` 的样式分层关系未审计（403 行全局规则，后续视觉批应确认无重复定义/特异度冲突）；③ dark 色板改动未做三主题截图比对（paper/lime 语义令牌未动，仅 dark 物理值）。
- **关联文件**: `frontend/src/main.tsx` · `frontend/src/tokens/tokens.css` · `components/sentinel/{WorkbenchPage.tsx,WorkbenchPage.test.tsx,PersonalAgentWorkbench.tsx,personal-agent.css}` · `frontend/src/styles/sentinel-polish.css`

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

## [DEV-0478] e2e 全面实跑 + 排版一致性批（HTML 泄漏 / 侧栏溢出 / 叠字 / 脏数据 500）

- **时间**: 2026-12-03
- **类型**: e2e 基建修复 + 排版债务批；无版本 bump
- **触发**: owner 指令「e2e 全面测试所有功能 + layout-retrofit 全站一致性（截图取证：卡片/按钮间距、字体悬浮、进度条超界）」。
- **e2e 基建**: 基线 14 failed 根因 = Playwright 浏览器缺失（1234 构建下载中断残留，INSTALLATION_COMPLETE 标记说谎）。沙箱限速 ~20KB/s 无法完成 160MB 下载 → **workaround**: 复制完整 1243 构建到 1234 路径（CDP 前向兼容，冒烟+全量 17/17 实证）。〔环境性处置，不入仓；正规路径 = CI 的 playwright install〕
- **e2e 套件重写 V9 NAV4 口径**（旧 spec 断言 / → /data 重定向为 pre-V9 世界观，/data 路由不存在）:
  - `smoke.spec.ts`: / 直渲染资讯雷达 + 侧栏 4 navitem + 四菜单直达 current 唯一 + **系统卡 scrollWidth 溢出断言**
  - `data-layer.spec.ts`: / 资讯雷达（频道条/检索条/feed 渲染）+ **摘要 HTML 泄漏回归钉**（article 内不得出现 `<p>`/`&amp;` 字面量）
  - action-layer/knowledge-flow: 保留（浏览器装好后全过）
- **摘要 HTML 泄漏修复 5 处**（RSS summary 带 `<p>IT之家…` 字面量直渲）: `FeedRadar.tsx`(reg 卡, 截图主诉) · `HotspotCard.tsx` · `secnews/feed/FeedCard.tsx` · `KnowledgeFavoritesView.tsx` · `UnifiedSearchPage.tsx`（summary 走 plainSummary, fts_snippet 的 `[`/`]` 标记非 HTML 保留）。
- **排版债务修复**（layout-retrofit Step 4, 全部有实测数字支撑）:
  1. `shell.css .beat-lights` 加 `flex-wrap:wrap` — 16 灯×14px+gap=254px > 卡内宽 168px，横向溢出 86px（截图「36 / 38」截断元凶）。
  2. `shell.css .brandsub` 加 `overflow:hidden;text-overflow:ellipsis` — nowrap 文本 172px > 容器 147px，侧栏 scrollWidth 236>232（全路由 4-5px 溢出元凶）。
  3. `PipeBar.tsx` 漏斗 `<i>{stage}</i>` 改为 `<i/>`+文本节点 — 阶段名塞进 6×6px 圆点元素，文字溢出叠排（截图左下乱字「raw0 refine0…」元凶）。
  4. `sentinel.css`×3 + `knowledge-home.css`×7 共 10 处 `repeat(N,1fr)` → `repeat(N,minmax(0,1fr))` — grid blowout 防护（1fr=minmax(auto,1fr) 长不可断内容撑破轨道）。〔F5 复核纠正: 首版误记 8 处〕
- **DOM 缺陷修复**（e2e console error 捕获）: `JudgingQueuePanel.tsx`/`ReviewStackPanel.tsx` `stroke-linejoin`→`strokeLinejoin`（React 驼峰属性）· `TaskMonitor.tsx` 标题栏 button 内嵌 button（validateDOMNesting）→ div 容器 + 平级按钮，折叠/自动/手动三交互语义不变。
- **数据修复**: `/api/v1/cases` 500 根因 = `v1_cases` 表 2026-09-07 验收遗留行 `C12LIVE000000000000000001` 不合 `Case.id` ULID 契约（`^[A-Z2-7]{26}$`）→ pydantic ValidationError 整列 500。owner 裁决删除：先备份 `backups/v1_cases_demo_row_backup_2026-12-03.json` 再 DELETE，接口恢复 200（表余 10 行）。
- **外部写入者事件**（owner 裁决处置）: 18:59-19:02 另一会话将 `WorkbenchPage.tsx` 替换为「self-contained demo」版（-188 行，违反真实接线约束）+ 新增 PersonalAgentWorkbench.tsx/personal-agent.css。owner 裁决「逐个恢复接入真实数据」→ WorkbenchPage.tsx/.test.tsx 恢复 HEAD（B4/DEV-0472 真实版, diff 归零）、demo 两文件进回收站。
- **F5 独立复核（`reviews/DEV-0478.md`，修复有效性视角）**: 7 项全过、0 阻断；3 条备注主会话复算：① V9 设计源 untracked = 既有 owner 待决项（每批排除）；② minmax 实为 10 处（本条已纠正）；③ smoke `.sn-navitem.current` 确为空断言（类名不存在）→ 已改 `.navitem.active` 并复跑。
- **验证（2026-12-03）**: tsc 0 · vitest **116 files / 813 passed** · **e2e 17/17 passed**（首轮 14 failed→0）· vite build 0 · generate_meta OK（无后端代码改动）· 五路由取证扫描 docOverflowX=0 / 容器溢出=0 / 子元素越界=0 / console error=0（/ /work /knowledge /settings /action）。
- **挂账**: ① Playwright 浏览器本地缓存仍靠 1243→1234 复制，网络配额恢复后应 `playwright install chromium --force` 正规化；② 「历史设计迁移 V9」大项 — 工具页已在壳内（PageLayout→SentinelShell），DEV-0475 已收口色板/圆角/阴影/字号，本批收口溢出/叠字/间距类；页面级结构差异（如 secnews 子页卡片语言 vs sn-* 语言）待独立批；③ 截图类「按钮间距不合理」经取证未复现具体项（五路由溢出清零），若 owner 指认具体页面再修。
- **关联文件**: `e2e/smoke.spec.ts` · `e2e/data-layer.spec.ts` · `feed/FeedRadar.tsx` · `HotspotCard.tsx` · `secnews/feed/FeedCard.tsx` · `knowledge/KnowledgeFavoritesView.tsx` · `search/UnifiedSearchPage.tsx` · `shell/shell.css` · `shell/PipeBar.tsx` · `sentinel/sentinel.css` · `knowledge/home/knowledge-home.css` · `sentinel/action/{JudgingQueuePanel,ReviewStackPanel}.tsx` · `TaskMonitor.tsx` · `WorkbenchPage.tsx`(恢复) · `backend/hotspot.db`(删 1 行) · `backups/v1_cases_demo_row_backup_2026-12-03.json`
## [DEV-0477] 挂账测试撑活模块裁决批（oauth_provider 删 / source_pipeline 删 / todo_repo 留）

- **时间**: 2026-12-03
- **类型**: 孤儿清理批延续（DEV-0476 F5 挂账的 owner 裁决落地）；无功能改动、无版本 bump
- **触发**: owner 指令「先裁决挂账的测试模块清理问题」。
- **三件裁决**:
  1. **`backend/services/oauth_provider.py` → 删**。依据三重：① 密钥域 2026-11-19 退役**漏删本体**——`/oauth-callback` 路由同批已删（`nav4_shell.test.tsx:346` 明文记录），provider 是残留；② 生产零 import（仅 conftest autouse mock + test_pipeline_p1_fix 两个源码契约用例撑活）；③ 与 CLAUDE.md 核心设计决策「Single-user: no multi-user auth」矛盾，v0.9.0 PRD 零提及 OAuth。〔修正 DEV-0476 期间判断链：子代理初判「sync 残留」→ 主会话首复算「活跃不删」→ F5 复算「仅测试消费者」→ 本批终判「域退役漏删，删」〕
  2. **`backend/services/source_pipeline.py` → 删**。v1.0 T06 上层并行管道，docstring 自述「不动现有 source_scheduler_service / collection_service; 调用方任选」= 刻意未接线、从未有生产调用方；v0.9.0 权威 PRD 与 docs/v0.9.0/ 零提及（T06 语境随 F0~F5 作废失效）；与 dsh / 四域物理删除先例一致。
  3. **`backend/repository/todo_repo.py` → 留**。R-13 为 owner 显式裁决「repo/表保留, 仅 router 退场」（core/routers.py:37），无新事实不推翻既有裁决；test_todos_repo.py 是其合法契约消费者。
- **删除文件 5**: `oauth_provider.py` · `source_pipeline.py` · `test_source_pipeline.py` · `test_c05_collection_to_source_pipeline.py` · `test_c05_pipeline_watermark.py`（后四件 = source_pipeline 专属测试链）。
- **联动编辑 4 处**: `conftest.py` 删 `_oauth_provider_mock` autouse fixture · `test_pipeline_p1_fix.py` 删 TestP18SessionContextManager 整类（仅 2 oauth 用例, DSHClient 用例早已随 dsh 退役消失）+ docstring P1.8 行 · `settings_service.py` `_ALLOWED_PREFIXES` 删 `secrets.oauth_allowlist` 精确键（oauth 删后该键写入自然 fail-loud, 符合 namespace 契约本意）· `test_settings_service.py` 删对应放行用例 ×1 + docstring 两处。
- **验证（2026-12-03）**: 后端全量 `pytest backend/tests/` → **4875 passed / 5 skipped**（5 为既有环境性 skip）；`import backend.main` OK；`generate_meta --fix/--check` OK（**services 146→144**）；全仓 grep oauth/source_pipeline 零残留引用（test_credential_egress_guard 注释与 agent_engine 的 pi provider 配置字段 `oauth` 为无关域, 保留）。
- **F5 独立复核（`reviews/DEV-0477.md`，裁决执行审计视角）**: 7 项 = 5 成立 / 1 部分成立 / 1 基本成立，**0 阻断，允许收口**。主会话复算：① 被删 c05 文件含 2 条 aggregator R03 **负向守卫**（断言 aggregator.py 不存在）复算属实 → 该守卫绑定 v1.0 C05「SourcePipeline 是新采集路径」语境，source_pipeline 已判删、aggregator 域已退役，守卫语义整体失效，**接受覆盖丢失**（不移植，fail-loud 记录于此）；② CHANGELOG DEV-0476 段旧措辞「实为活跃模块」与终判矛盾 → **已回改**为判断链四段式表述；③ code-wiki 两行「漂移」复算**驳回本批修复**——`docs/code-wiki/02-backend.md` 头部明文声明「基准: v0.7.x」= 版本化历史快照而非现行真源，部分修改反而破坏快照自洽；整体鲜度挂账后续文档整洁批。
- **关联文件**: `backend/services/{oauth_provider,source_pipeline}.py`(删) · `backend/tests/{test_source_pipeline,test_c05_collection_to_source_pipeline,test_c05_pipeline_watermark}.py`(删) · `backend/tests/conftest.py` · `backend/tests/test_pipeline_p1_fix.py` · `backend/services/settings_service.py` · `backend/tests/test_settings_service.py`
## [DEV-0476] 孤儿代码全面清理批（死文件 20 + 死导出 49 + 本地垃圾 86）

- **时间**: 2026-12-03
- **类型**: 孤儿/死代码删除批；无功能改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: owner 指令「Use Skill: neat-freak 对于无关代码，孤儿代码进行全面分析和整洁」。
- **方法**: 只读子代理从 `main.tsx`/`App.tsx`/routes 做 import 图可达性盘点 → **主会话逐项 grep 复核后才删**（trust but verify 双向生效：子代理把 `oauth_provider.py` 判为 sync 域残留，主会话首复算纠正为「有测试链消费者不删」；F5 再复算精确化为「仅测试消费者的次级孤儿」→ 挂账 owner 裁决，见下）。
- **删除文件 20 个**（回收站）:
  - 前端 15: `TodoItem.tsx`/`TodoItemActions.tsx`（todo 域 R-13 退役残留）· `layout/LayerCard*.tsx` ×3（零入边孤儿）· `secnews/settings/dshControlCard.types.ts`（dsh 退役残留）· `primitives/{Inspector,Panel,SplitPane,Toolbar}.tsx+test` ×8（仅自身测试引用）· `lib/boundedParallel.ts`（仅 c11 测试引用）
  - 后端 4: `services/webdav_client.py` + `tests/test_webdav.py`（sync 域 2026-11-19 退役**漏删**）· `repository/reading_states_repo.py` + `tests/test_reading_states_repo.py`（死包装 — planning_service.py:50 直用裸 SQL 访问 reading_states 表，repo 单例零消费者）
  - e2e 1: `judge-layer.spec.ts`（整 spec 陈旧：/judge 现为 redirect，/judge/trends、/judge/bid-analysis 路由不存在）
- **修引用链 4 处**: `index.css` 删 layer-card 死样式块（L176-204）· `c11_aggregate_and_sse.test.tsx` 删 boundedParallel import + R19.2 用例 · `action-layer.spec.ts` PAGES 删不存在的 `/action/report`、`/action/review` · `shell-tokens.test.ts` LayerCard 注释收口为历史留痕口径。
- **死导出删除 49 个**（全仓 grep 零外部引用后删）:
  - `types/index.ts` 43 个（885→505 行）: HotspotTag/GetHotspotResponse/HealthResponse/QualityRulesResponse/QualitySummary/ConsistencyDrift/ConsistencyCheck/FavoritesCountResponse/StatsResponse/TIME_OPTIONS/AvailableFavorite + Todo*×8 + Skill*×6 + Secret*×9 + Sync*×9（后四组为 2026-11-19 四域删除的类型残留；Consistency* 为 StatsResponse 传递孤儿）
  - api 6 个: `secnews.ts` DshTaskResult（dsh 残留）· `commands.ts` CommandLogItem · `knowledge.ts` KnowledgeItemsResponse · `v1.ts` T14 Skill Registry 整节（SkillV1Status/SkillV1Target/SkillV1，skills 域残留）
- **死样式块 1**：index.css `.view-more-link`（全仓零消费者，LayerCardStates.tsx 已删）。
- **本地垃圾 86 文件**（gitignored，回收站）: `_v9shots/` 18 png + `.DS_Store` 68 个。
- **保留裁决**（不删，防后续误清）: `source_pipeline.py`（仅 3 测试引用 = 设计未接线非废弃，挂账待裁决）· `todo_repo.py`（core/routers.py:37 注明「R-13: repo/表保留, 仅 router 退场」）· `pi_adapter/v1_admission/knowledge_intake/workbench_pilot_service`（scripts 合法消费者）· `OnboardingHint.tsx`（ReviewMode+DeepReadHeader 消费）· `QualityRule`（3 外部引用）· `reading_states` **表**（planning_service.py:50 裸 SQL 消费，删的是 repo 包装非表）。
- **F5 独立复核（`reviews/DEV-0476.md`，删除行审计视角）**: 6 项验证 **5 成立 / 1 部分不成立 / 0 阻断**；主会话复算：① `.view-more-link` 死 CSS **成立** → 本批已补删（index.css L179-192）；② `reading_states` 表补 DROP migration 建议 **不成立** → 表仍被 planning_service 裸 SQL 消费（活表，仅 repo 死）；③ oauth_provider「活跃模块」原判断 **被推翻** → 复算证实生产零 import、仅 conftest autouse mock + test_pipeline_p1_fix 源码契约测试消费 = 次级孤儿，**改判挂账待 owner 裁决**（删需联动 conftest，风险出本批范围）；todo_repo/source_pipeline 同款（后者本批已挂账）。
- **四门证据（2026-12-03）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 116 passed / Tests 813 passed**（120/829 → 116/813：primitives 4 测试文件 + c11 R19.2 用例随删）；`npx vite build --logLevel error` exit 0；`generate_meta.py --check` OK（**services 147→146**，jobs/collectors/routers 不变；`--fix` 同步 7 文档）。后端 `import backend.main` 冒烟 OK；已删模块全仓零残留引用。
- **文档漂移修正**: CLAUDE.md「53 *_repo.py」为既有陈旧声明（删前实际 52）→ 按实测 51 修正（generate_meta 不跟踪 repo 数，属手工口径）。
- **关联文件**: `frontend/src/types/index.ts` · `api/{secnews,commands,knowledge,v1}.ts` · `index.css` · `c11_aggregate_and_sse.test.tsx` · `action-layer.spec.ts` · `shell-tokens.test.ts` · 删除清单见上
## [DEV-0475] 全站设计系统一致性批（字号下限 / 色板对齐 / 令牌化 / 冷阴影 / 圆角）

- **时间**: 2026-12-03
- **类型**: 前端样式与色板一致性批（非页面重构）；无后端改动、无版本 bump
- **触发**: owner 指令「处理 index.css 悬空 token 和 e2e 陈旧 MODES 清理」+「全站风格一致性检查」。本批按 design-taste-frontend skill 的 audit-first 纪律执行机械审计 → 修复。
- **审计发现与修复（16 项）**:
  1. **index.css 悬空 token 复核为误报**：`--layer-color` / `--layer-accent` 是 LayerCard.tsx:108-109 按 props 条件注入的 inline 槽位变量，消费选择器全部带 `[style*="--layer-*"]` 守卫，与 `--sn-dot` 同属合法模式。shell-tokens.test.ts 注释更正。
  2. **e2e 陈旧 MODES 重写**：`e2e/knowledge-flow.spec.ts` 的 6 模式清单（briefing/scan/alert/outbox）为 v0.7.0 删除的 4 个认知模式 → 重写为 V9-B5 现存路由（/knowledge 主页 + import/process/compile/compound/review）。
  3. **全站字号下限统一 10px**：CSS 域 15 处（shell.css / sentinel.css / knowledge-home.css / settings-shell.css 的 9px/9.5px → 10px）；TSX 域 4 文件（LayerCardParts / DeepReadArticle / ReviewFlipCard / DailyReport 的 `text-[8px]` / `text-[9px]` → `text-[10px]`）。
  4. **Tailwind 内置冷阴影 → shadow-card**：3 处（ExecOverviewPanel / CaseQueuePanel / KnowledgeSearchBar 的 `shadow-md` / `shadow-lg` → `shadow-card`，随主题切换）。
  5. **bare rounded 收口**：tailwind.config.js 加 `borderRadius.DEFAULT: var(--radius-sm)` 单点映射 206 处 `rounded` 消费（原 DEFAULT 0.25rem=4px 不在 V9 圆角档 8/12/16/22 内）。
  6. **分类色板 CATEGORIES hex 与亮色主题令牌对齐**：旧冷霓虹（#00bcd4/#e85d5d/#f0c929/#7c6aff/#9b8bff/#4ecdc4/#a48bff）→ 当前亮色 --color-* 值（#0e7490/#be185d/#8a6508/#6d28d9/#4338ca/#0f766e）；paper 复用 startup 紫不新造变量。
  7. **getCategoryColorVar 补 paper 分支**：旧实现返回悬空 `var(--color-paper)`（tokens.css 从未定义 → IACVT 色退化）→ 复用 startup 紫（与 feedModel.tagColorOf 同款决策）。
  8. **getQualityColor 与亮色主题对齐**：旧值（#2F7D4F/#8A6400/#A32014）→ 当前 --color-success/warning/error（#2f7a55/#8f6417/#c4392a）。
  9. **DOM 内联统一走 var**：HistoryPageFilters / report/shared 旧用 canvas 油墨 hex `c.color` → 改 `getCategoryColorVar(c.id)` 随主题切换。
  10. **过时 fallback hex 更新**：FeedAtoms / ContentPreferencesCardParts / FeedCard / PracticeDomainsCard / FeatureGatesCard / ReactionButtons 的 `var(--sn-mint, #00e5a0)` 等旧夜航 fallback → 当前令牌值。
  11. **LifecycleProgress STAGE_COLORS → 语义令牌**：旧 Tailwind 默认冷色板 hex → `var(--text-muted/color-info/color-startup/color-warning/color-success)`，DOM 内联随主题。
  12. **planningModel ACTION_CONFIG + priorityBadgeStyle → 语义令牌**：同上迁移。
  13. **compoundingDashboardModel canvas 消费走 useThemeColors 解析**：`buildStageData` 加 `themeColors` 参数（ECharts canvas 不解析 CSS var，必须传 getComputedStyle 解析值），Dashboard 扩 keys 覆盖 KL 阶段令牌。
  14. **测试断言同步新值**：types/index.test.ts（9 处）+ hooks/useHooks.test.ts（3 处）的 hex 断言更新。
  15. **CSS hex 字面 → 令牌**：sentinel.css 2 处（`#fff` → `var(--text-on-color)`、rgba mint → `color-mix(--sn-mint)`）；pages.css 3 处（`#fff` → `var(--text-on-color)`、`#06231a` → `var(--sn-lime-ink)`）。
  16. **shell-tokens.test.ts 注释更正**：index.css `--layer-color` / `--layer-accent` 登记为「历史债」→ 更正为「合法槽位模式（LayerCard 按 props 注入 + 选择器守卫）」。
- **四门证据（2026-12-03）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 120 passed (120) / Tests 829 passed (829)**；`npx vite build --logLevel error` exit 0；`generate_meta.py --check` → OK（56/19/93/147/73）。
- **F5 独立复核（`reviews/DEV-0475.md`）**: 11 项 **10 成立 / 1 不成立（条目 9, 建议级）/ 0 阻断**。canvas 路径成立（STAGE_THEME_KEYS 5 键被 useThemeColors 全覆盖；jsdom/首帧 fallback 仅致 canvas 静默退化不抛错，严重度低）；bare rounded 收口 0 风险点（圆形元素均已 rounded-full，无 `w-2 rounded` 误用；副作用 rounded≡rounded-sm 属 V9 档收敛）。
  - **条目 9 已采纳修复**: 逐条 `toBe('#…')` 只抄值，tokens.css 亮色块改动不会变红 = 同步契约无守卫 → `types/index.test.ts` 追加 3 用例「ink == light tokens」：解析 tokens.css 全部**无属性选择器** `:root` 块按序合并为亮色生效值，断言 CATEGORIES 油墨 / getQualityColor 三色逐字节对齐 + `getCategoryColorVar` 返回的每个 var 名在 tokens.css 有定义（防 paper 类悬空复发）。令牌一改即红。
- **挂账**：① report/utils.tsx 的 `catColors` 序列色（8 个 hex）为报告模式刻意三主题恒定（跨报告可比性优先），保留；② 206 处 bare rounded 已收口到 --radius-sm，但仍有 12 处 `rounded-[3px]` / `rounded-[5px]` 任意值（非 V9 档，属历史债，待独立清理）；③ 浏览器像素取证仍受 browser guest 不可用阻塞。
- **关联文件**: `types/index.ts` · `types/index.test.ts` · `hooks/useHooks.test.ts` · `components/HistoryPageFilters.tsx` · `components/report/shared.tsx` · `components/v1/panels/ExecOverviewPanel.tsx` · `CaseQueuePanel.tsx` · `KnowledgeSearchBar.tsx` · `components/knowledge/LifecycleProgress.tsx` · `planningModel.ts` · `compoundingDashboardModel.ts` · `KnowledgeCompoundingDashboard.tsx` · `components/sentinel/feed/FeedAtoms.tsx` · `ReactionButtons.tsx` · `components/settings/ContentPreferencesCard.tsx` · `ContentPreferencesCardParts.tsx` · `PracticeDomainsCard.tsx` · `FeatureGatesCard.tsx` · `shell/shell.css` · `components/sentinel/sentinel.css` · `components/shared/editorial/pages.css` · `components/knowledge/home/knowledge-home.css` · `components/settings/settings-shell.css` · `shell/shell-tokens.test.ts` · `tailwind.config.js` · `e2e/knowledge-flow.spec.ts`
## [DEV-0474] V9-B6 前端重构：/settings 迁 V9 八项 IA（pagehead + 210px 平铺导航）

- **时间**: 2026-12-03
- **类型**: 前端页面重构（批 6/7：V9-B6）；无后端改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: 承接 DEV-0470 六项裁决，把 `/settings`（demo `#page-settings`）落地。
- **结构（demo 保真）**: pagehead（`CONTROL CENTER / 05` + h1 `设置.` + 描述「配置你的情报源与分析引擎，打造专属安全雷达。」+ `CONFIGURATION` 标记 + 就绪徽章 + 返回）→ `.sn-set-grid`（**210px 导航 + minmax(0,1fr) 内容**，demo `.settings-grid`）→ 导航 9 项平铺（demo 8 项 + 既有「总览」体检首屏置首）。
- **IA 重排（demo 8 项，内容零新造）**: profile 个人画像（ModeSwitcher + GeneralSettings + PracticeDomainsCard + ContentPreferencesCard + OrgProfileCard）· knowledge 知识管理（RuntimeVisibilityCard + KLQueueCard + AutoIntakeCard）· sources 情报源管理（SourceSettings + QualitySettings + InfoFilterCard + ProxySettings + MCPSettingsCard）· ai AI 分析引擎（ModelsSettings + FeatureGatesCard）· polling 轮询策略（CollectionScheduleInfo）· notify 通知与输出（ExportActionsCard + RejectionLogCard）· tasks 定时任务（OpsRunsPanel）· data 数据与隐私（DatabaseMaintenance）。**8 项全部有真实面板，无空壳**。
- **退役项**: 原 4 组 `SectionGroup` / `SECTION_GROUP_LABELS` / 6 cat（overview/collection/network/models/general/ops）→ demo 平铺无组标签（组字段与组标签函数无消费者后删除，Rule 3）。
- **旧深链兼容**: `LEGACY_CAT_MAP`（general→profile / collection→sources / network→sources / models→ai / **ops→notify**）+ `resolveSection()`；`routes/index.tsx` 的 `/sentinel/settings → ?cat=general`、`/quality/rejection → ?cat=ops` 均不改，落点正确（ops 映射到通知与输出 = 拒收日志所在区段）。
- **缺陷修复（本批发现）**:
  1. **`?cat=` 读取绕过路由**：原实现读 `window.location.search`，MemoryRouter/路由切换下失效 → 改 `useLocation().search`（路由单一真源）。
  2. **`ModelPoolPanel` 三处字段缺失即白屏**：`snap.platforms.map` / `snap.agent_channels.length` / `p.models[0]` 对 undefined 不设防（后端字段漂移或缺省时整页崩溃）→ 全部加 `?? []` / `?.` 防御。
  3. **`PracticeDomainsCard` 同款**：`recs.recommended.filter` 在字段缺失时崩溃 → `(recs.recommended ?? [])`。
- **样式**: `settings-shell.css` 追加 V9-B6 段（`.sn-set-*`：pagehead / grid / nav / navitem / active 态 / 内容区；demo `.settings-grid` 210px、`.settings-nav button` 12px 14px/radius 8/active paper+border+700；@1150 导航转横向滚动条、@600 h1 28）。**既有 `.st-*` 设计系统（卡/规则/输入原子）零改动**，18 张面板全部复用。
- **令牌守卫扩展**: 检查域加入 `components/settings/settings-shell.css`；第 3 条「`.sentinel` 的 `--sn-*` 必须由 shell 层转发」**排除 settings-shell.css** —— 它是自洽的平行 token 体系（`.settings-shell` 作用域自定 11 个字号/间距/圆角档，`tokens.css` 头注释已登记），仍有全局定义检查兜底。
- **测试**: `sections.test.ts` 重写 3 用例（8 项顺序与标签逐项锁、每项有图标/描述、旧 cat 兼容映射含「映射目标必须存在」）；新增 `SettingsPage.test.tsx` 6 用例（pagehead demo 文案、9 项导航顺序、点击切换内容非仅高亮、`?cat=general`/`?cat=ops` 旧深链、未知回落总览）；`SettingsDashboard.test` 的 5 张快捷卡断言迁新 key（profile/ai/sources/notify/tasks）。
- **F5 双视角独立复核（`reviews/V9-B6-A.md` 保真复算 / `reviews/V9-B6-B.md` IA 迁移与接线）→ 9 项修复**:
  1. **`sn-set-content-mixed` 死类名（A N1，高优回归）**: 重命名 `.set-content-mixed → .sn-set-content-mixed` 时漏带规则 → `layout:'mixed'` 的 4 个区段（profile/knowledge/sources/ai）多卡并排失效。补规则（`repeat(auto-fit,minmax(400px,1fr))`，与既有 `.set-content-mixed` 同值）。
  2. **导航生效值（A #3，主会话复算）**: demo L55 后置 refinement 把 `.settings-nav button` font-size 覆盖为 **13px**（非基础 12px）；`align-items:center`（非 flex-start）；非激活色 demo `#798174` 取最近令牌 `--sn-ink-3`。
  3. **断点错位（A #2/#6/#7）**: demo `.settings-grid` 收 1 列与 `.settings-nav` 隐藏/移动下拉 = **@850**（实现原写 @1150）→ 改 @850；@600 补 `.sn-set-pagehead{display:block}` + `.sn-set-head-actions{margin-top:15px;flex-wrap:wrap}` + h1 28px。**demo 窄屏用 mobile select、实现保留横向滚动条（全部导航项可见）** → 断点已对齐，交互方案为可接受替代（登记）。
  4. **`ROUTE_REGISTRY.md` 漂移（B #2 阻断）**: 仍写「6 配置分区（overview/general/models/collection/network/ops）」→ 更新为 V9 八项 IA + 总览 + 旧 cat 兼容说明（spec 漂移禁令）。
  5. **「8 区段无空壳」未机械化（B #1 阻断，M4 变异不红）**: 删 ai 区段的 FeatureGatesCard 全量仍绿 → 新增用例「8 个区段全部渲染真实面板」，逐区段用 testid/文本锚点（practice-domains-card / runtime-visibility-card / source-settings / model-pool-panel / collection-schedule-info / 数据导出 / 任务失败面板 / 数据库维护），删任一面板必红。
  6. **`OpsRunsPanel` 字段缺失白屏（本批测试新暴露，第 5 处防御）**: `/api/ops/runs` 返回缺 `runs` 字段时 `DataTable rows={data.runs}` 崩（`rows.length`）→ `data.runs ?? []`。此前已修 ModelPoolPanel ×3（platforms/agent_channels/models[0]）与 PracticeDomainsCard ×1（recommended）。
  7. **`.settings-section` 不复刻（A #4，判定为已登记偏离而非缺陷）**: demo 的 `settings-section{radius 13/padding 25 27/h3 16}` 是 demo 内联设置卡的视觉；实现沿用既有 `.st-section/.st-card` 设计系统（18 张面板共用、`.settings-shell` 作用域自洽 token），逐个改卡容器属大面积重写、违背「分批增量 + 复用组件」裁决 → 保持 st-*，登记视觉差异。
  8. **A 其余小项**: `sn-set-navfoot` 文案「9 个区段」为派生值（无需改）；行内静态 style（pagehead minHeight）保留（既有写法）；`ROUTE_REGISTRY` 已改。
  9. **A 判成立项（不改）**: DOM 顺序与 8 项标签逐字一致、总览置首不属顺序错误、9 项不违反「一级导航恒为 4」（设置页内部导航非一级菜单）、`.toggle-row/.switch` 由既有 `st-switch` 原子等价覆盖、文案全对。
- **四门证据（2026-12-03，F5 修复后复跑）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 120 passed (120) / Tests 826 passed (826)**；`npx vite build --logLevel error` exit 0；`generate_meta.py --check` → OK（56/19/93/147/73）。
- **B 视角面板盘点**: `git show HEAD:SettingsPage.tsx` 的 **21 个面板逐一到 9 区段，丢失 0**；深链 4 条运行时重定向全部可解析（`/quality/rejection → ?cat=ops` 能看到拒收日志）；变异 M1（顺序）/M2（LEGACY map）/M3（切换）全红，M4 即上述第 5 项已补。
- **后续补修（2026-12-03, owner 指令「先修复 ROUTE_REGISTRY 漂移」）**: 对 `frontend/src/routes/ROUTE_REGISTRY.md` 做全量对账（非只 settings 一行），共修正 **11 处**：
  1. `/quality/rejection` 落点文案「迁设置运维区」→「落通知与输出区（`?cat=ops` 经 LEGACY_CAT_MAP）」；
  2. 工作台节标题「B4 新增, NAV3 唯一一级入口」→「v0.8.11 R4 新增; V9-B4 重构为双 tab; NAV4 四菜单之一」；
  3. `/work` 描述从旧「能力区块卡 + advice 摘要」→ V9-B4 双 tab（今日简报/本周行动 + 运行分析端点）；
  4. `/knowledge` 描述 → V9-B5 四视图主页 + index 不再重定向 import（子路由 9 项仍走 KnowledgeLayout）；
  5. 行动节标题「B4 拆三子路由」→「v0.8.12 B4」以区分 V9-B4；
  6. `/workbench` `/intel` 文案「NAV3 新落地页」→「V9 工作台」；
  7. `/secnews/image → ?cat=models` 文案补「AI 分析引擎（models→ai 兼容）」；
  8. `/secnews/settings → ?cat=collection` 文案补「情报源管理（collection→sources 兼容）」；
  9. 第二节 API 域表 agent-engine 消费点「设置 → 通用 → 运行态卡」→「设置 → 知识管理 → 运行态卡」（V9-B6 八项 IA 归位）；
  10. 第四节 NAV4 历史条括注补「2026-12-02 V9-B2 再反转为 NAV4」；
  11. 旧路径重定向汇总补 `*`（未匹配）→ `/` 兜底行。
  - **机械化对账证据**: 自写缩进层级解析器（`/tmp/route_audit.py`，不落仓）从 `routes/index.tsx` 提取 52 条路由（含嵌套拼接/自闭合/通配归一），与 md 表格首列路径做双向差集 = **0 / 0**。校准确认 `/deep/:type/:id` 的组件名 `DeepReadPage` 正确（lazy 键 `DeepReadView` 指向 `components/DeepReadPage`，非漂移）。
- **挂账**: ① demo 的「个人画像」表单字段（姓名/角色/关注领域）无对应后端画像 CRUD 完整端点，复用既有 PracticeDomainsCard/OrgProfileCard 承载（未新造表单）；② 浏览器像素取证仍受 browser guest 不可用阻塞；③ `e2e/knowledge-flow.spec.ts` 的 6 模式 MODES 遗留（B5 登记）未清。
- **关联文件**: `components/settings/SettingsPage.tsx` / `.test.tsx` · `settings/sections.tsx` / `.test.ts` · `settings/SettingsDashboard.types.ts` · `settings/SettingsDashboard.tsx` / `.test.tsx` · `settings/settings-shell.css`（V9-B6 段）· `settings/ModelPoolPanel.tsx` / `PracticeDomainsCard.tsx`（防御）· `shell/shell-tokens.test.ts`（检查域 + 作用域门例外）
## [DEV-0473] V9-B5 前端重构：/knowledge 主页迁 V9 四视图（图谱/体系/Wiki/卡片）

- **时间**: 2026-12-03
- **类型**: 前端页面重构（批 5/7：V9-B5）；无后端改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: 承接 DEV-0470 六项裁决，把 `/knowledge`（demo `#page-knowledge`）落地。
- **结构（demo 保真）**: pagehead（`KNOWLEDGE GRAPH / 03` + h1 `知识库.` + 描述 + head-actions）→ 知识统计 6 格（demo `.kb-stats`）→ 对象总览条（demo `.unified-status`）→ 四视图 tab（知识图谱 / 知识体系 / LLM-Wiki / 知识卡片，demo `.hub-tabs`）→ 既有工作区入口（4 领域卡 + 复习/深读主路径，原 KnowledgeLayout 骨架保留在主页底部，功能不丢）。
- **路由变更（最小侵入）**: `/knowledge` index 不再 `<Navigate to="import">`；在 `KnowledgePage` 内用 `isKnowledgeIndex(pathname)` 分支 —— index 渲染 `KnowledgeHomePage`，其余子路由仍走 `KnowledgeLayout`（路由树 / 子页面 / nav4 守卫不动）。原 `KnowledgePage.test` 的「index 重定向 import」用例改写为「index 渲染四视图主页」。
- **真实 API 接线（零 mock）**:
  1. 知识统计 6 格 = `GET /api/knowledge/hub-stats`（wiki_items / wiki_chunks / review_total / review_due / queue_pending / quality_checked_24h，逐源容错 null → `…`）。
  2. 知识图谱 = `GET /api/knowledge/graph`（概念同现图）→ **确定性环形布局**（`ringLayout`：按 count 降序取前 26、半径 9~22 缩放、同输入同输出，不引第三方力导向库）；边只画两端都在布局内的（`visibleEdges`）；点击节点 → `GET /api/knowledge/concepts/{slug}` 真实详情（关联条目 / wiki ref）。
  3. 知识体系 = `GET /api/knowledge/concepts`（slug/name/item_count）+ graph 节点按 domain 聚合的领域云（`domainBuckets`，null → 「未归域」）。
  4. LLM-Wiki = hub-stats 的 wiki 资产段（wiki_items / wiki_chunks / knowledge_mainline_md / wiki_md_total / mainline_ratio）。
  5. 知识卡片 = `GET /api/reviews/due?limit=20&enrich=1`（title/url/category/excerpt）+ `POST /api/reviews/{type}/{id}/grade`（SM-2）。
  6. 对象总览 = hub-stats + concepts.length + `GET /api/reviews/stats`（total/due）。
- **复习键盘交互（demo 1/2/3 + 空格）**: 卡片视图内 空格翻面、`1`/`2`/`3` → SM-2 评分 **0/3/5**（遗忘/记得/熟练，Anki 语义，`GRADE_KEYS`）；非法键返回 null **不静默给分**；监听用 ref 持最新闭包只挂一次；输入框内不劫持按键。评分成功 → 重拉到期队列 + review stats。
- **执行侧偏离（Rule 12 fail loud，demo 均为本地 mock 或无对应端点）**:
  1. **LLM-Wiki 不做 page-list/reader 双栏**：后端只有 `GET /api/wiki/read`（单文件）+ `/api/wiki/graph`，**无 wiki 页面列表端点** → 改为真实资产统计 + 维护流水线 + 编目/编译入口（不造页面列表假数据）。
  2. **「AI 建议新领域」「添加领域」表单、Agent 路径面板不实现**（无端点）；**Anki TSV 导出不实现**（无导出端点）。
  3. **kb-switcher（多知识库切换）不实现**：单库模型，无切换端点。
  4. 对象总览「采集 Agent 产物」→「去采集资讯」跳 `/`（AgentFeed 连接器在现状是模拟，无真实采集端点）。
  5. 图谱图例 demo「有卡片概念 / 缺口概念」无真实字段 → 改「概念节点 / 关联边（虚线=联邦）」；对象模型 `.map` 保留四层对象 + 供给链（去掉装饰圆环）。
  6. demo 字面色（`#e9eedf` / `#dce2d3` / `#f2f4ec` / `#d6dfc8`）→ `color-mix(--sn-lime/--sn-ink …)` 令牌近似；通用 demo 类名 → `sn-kb-` 前缀。
- **样式**: 新增 `components/knowledge/home/knowledge-home.css`（205 行，`.sn-kb` 作用域）；**令牌守卫检查域扩展**到 `components/knowledge/home/*.css`（`shell-tokens.test.ts` 第三条作用域门随之覆盖）。
- **测试**: `homeModel.test.ts` 7 用例（布局确定性/截断/悬空边/域聚合/评分键映射/标题回落/格式化）+ `KnowledgeHomePage.test.tsx` 7 用例（真实统计六值、图谱节点点击拉详情、四视图切换、空格翻面+按 2 提交 grade=3、空态、失败不崩）。`KnowledgePage.test.tsx` 6 用例（index 用例改写）。
- **F5 双视角独立复核（`reviews/V9-B5-A.md` 保真复算 / `reviews/V9-B5-B.md` 接线与删除行）→ 12 项修复**:
  1. **tsc 实为红（B #1，阻断）**: `KnowledgeHomePage.test.tsx` 的 fetch mock 只声明 1 个参数、用例读 `calls[0][1].body` → TS2493/TS2339；本批中途「tsc exit 0」是写测试前的过时读数，已更正。修：mock 签名补 `init?: RequestInit` + 断言用显式元组窄化。
  2. **`/api/knowledge/concepts` 契约错误（B #2，阻断）**: 真实返回 `slug/title/domain/source_items[]/local_wiki_ref/updated_at/entity_type/…`（`backend/domain/knowledge_models.py:139-180` to_dict），**无 `name` / `item_count`**；`api/knowledge.ts` 的 `KnowledgeConcept` 旧类型是臆造字段，`TaxonomyView` 读 `name/item_count` 会整表空白，测试 fixture 伪造字段假绿。修：类型改为真实契约 + `KnowledgeConceptDetail` 简化为 `& {items?}` + `TaxonomyView` 用 `title`/`source_items.length` + fixture 改真实字段；**联动修复 `WikiItemBrowser`**（同款臆造本地类型，此前一直渲染 `undefined ×undefined`）与 `AiPulseCard` 的 `c.name` 兜底。
  3. **demo 层叠数值回改（A #3/#4/#5/#8，主会话逐条复算）**: `.sn-kb-us` 10.5→**10px**；`.sn-kb-map` padding 22→**24** / margin-bottom 20→**24**；`.sn-kb-map-flow` 补 `margin:25px 0 18px`；补 `.sn-kb-map-note`；`.sn-kb-review-info strong` 13→**15px**；断点改为 demo 实际档位 —— **object-model 仅 @850 降 2 列且 demo @560 仍 2 列（永不 1 列）**、**domain-cloud @560 才 1 列**、pagehead h1 @560→**28px**、map-flow @560 gap 8、review-banner @560 padding 17。
  4. **hub-tab @560 收窄是死声明（A #4）**: demo L43 的 `@media(max-width:560){.hub-tab{font-size:10px;padding:8px 10px}}` 被 L56 后置顶层 `12px/10px 15px` 覆盖 → 生效值恒 12px/10 15；实现此前误加 @600 收窄，已删。
  5. **JSX 语义违规（A #10）**: 主页工作区入口卡 `<button>` 内嵌 `<h3>/<p>`（HTML content model 违规）→ 改 `span` 块级类 `.sn-kb-path-t/-d/-a`。
  6. **复习卡 space 双触发（A #10）**: 卡片若是 `<button>`，聚焦时原生 space→click 与窗口 keydown 双触发（翻两次=无反应）→ 改 `div role="button" tabIndex=0` + 自处理 Enter/Space。
  7. **评分并发双提交（A #10）**: `busy` state 异步，同帧连点可双 POST → `busyRef` 同步锁。
  8. **补顶层复习条（A #1）**: demo hub-tabs 上方的 review-info + 开始复习按钮 → 用真实 `reviews/stats.due`，点击切知识卡片视图。
  9. **补内联搜索框（B 未迁移项）**: `KnowledgeSearchBar` 挂回主页 pagehead（高频入口，避免主页丢失全局检索能力）。
  10. **e2e 旧断言（B）**: `e2e/knowledge-flow.spec.ts` 的「/knowledge 重定向 import」用例改为「index 渲染四视图主页」（该 spec 的 6 模式 MODES 早已在 v0.7.0 陈旧，未顺手清理，登记）。
  11. **gitignore（B #9）**: `/workspace/intel-*.json` → `/workspace/intel*.json`（覆盖 intel_distill_* 等产物）。
  12. **知识卡片混入非知识实体（A #11）**: reviews/due 的 entity_type 含 hotspot 等，卡片标题「知识卡片」暗示知识 → 选择**保留全部到期实体并在卡面标注 entity_type**（诚实暴露真实队列），不静默过滤；如后续需分域，另加过滤器。
- **主会话独立复算的 demo 事实**（用于上面第 3/4 项）: `.kb-stats` @1150 3 列 / @900 3 列 / @600 2 列；`.hub-tab` 生效 = L56 后置块（`flex:none/nowrap/padding 10px 15px/radius 8/12px/#68755f`），L43 @560 为死声明；`.object-model` @850 2 列、@560 仍 2 列；`.domain-cloud` @1150 2 列、@560 1 列；`.map` padding 24 / mb 24；`.map-flow` margin 25 0 18。
- **四门证据（2026-12-03，F5 修复后复跑）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 119 passed (119) / Tests 819 passed (819)**；`npx vite build --logLevel error` exit 0；`generate_meta.py --check` → OK（56/19/93/147/73）。
- **挂账（不阻塞本批）**: ① 评分后 hub-stats 的 `review_due` 不重拉（对象总览与统计格下次进入刷新；到期队列已实时重拉）；② 浏览器像素取证仍受 browser guest 不可用阻塞；③ wiki 页面级浏览待后端补列表端点；④ `e2e/knowledge-flow.spec.ts` 的 6 模式 MODES（briefing/scan/alert/outbox）为 v0.7.0 遗留，待独立清理；⑤ `KnowledgeLayout` 的 KnowledgeActionBar / 知识展示入口仅保留在子路由骨架，主页未重复承载（子路由全部可达，非功能丢失）。
- **关联文件**: `components/KnowledgePage.tsx` · `knowledge/home/KnowledgeHomePage.tsx` / `.test.tsx` · `home/homeModel.ts` / `.test.ts` · `home/GraphView.tsx` · `home/TaxonomyView.tsx` · `home/WikiView.tsx` · `home/CardsView.tsx` · `home/knowledge-home.css` · `api/knowledge.ts`（concepts 契约）· `components/secnews/knowledge/WikiItemBrowser.tsx`（联动）· `routes/index.tsx`（删 index Navigate）· `shell/shell-tokens.test.ts`（检查域）· `components/KnowledgePage.test.tsx` · `e2e/knowledge-flow.spec.ts` · `.gitignore`
## [DEV-0472] V9-B4 前端重构：/work 工作台迁 V9 双 tab（今日简报 / 本周行动）

- **时间**: 2026-12-03
- **类型**: 前端页面重构（批 4/7：V9-B4）；无后端改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: 承接 DEV-0470 六项裁决（NAV4 / 分批增量 / V9 暖纸+lime / 改写亮色 `:root` / V9 左侧栏壳 / 自冲突以 demo 为准），把 `/work`（demo `#page-workbench`）落地。
- **结构（demo 保真）**: `pagehead`（eyebrow `AI OPERATIONS / 02` + h1 `AI 解读.` + 描述 + head-actions）→ `.sn-work-tabs` 双 tab（今日简报 / 本周行动）→ 两个 `.sn-work-view`。今日简报 = context-bar（真实头条）→ 四步 workflow（信号采集/语义理解/知识沉淀/行动建议）→ `workbench-grid`（左 AI 简报正文 / 右 行动清单 + 置信度 + runlog + 分析输入）；本周行动 = 本周行动队列（SLA）→ 能力验证四格 → 最近能力证据（KPI）→ handoff → 行动建议（advice 卡）→ 既有能力区块 10 卡 → 已挡条目。
- **真实 API 接线（零 localStorage mock）**:
  1. 今日简报 = `GET /api/v1/workflow/briefs?limit=7` 的 `body_md`（后端 `workflow_brief_service` 真实生成，`## 摘要/链路漏斗/在途积压/SLA/当日动作` 结构）+ `stats`。
  2. **「运行分析」= `POST /api/v1/workflow/briefs/generate`**（demo 该按钮的真实对应；幂等命中既有返回 `created=false`），前端 `runAnalysis` → 重拉 briefs → 回今日简报 tab；失败 `role=alert` 提示条。
  3. 上下文/分析输入 = `GET /api/hotspots?limit=3`（真实头条 + top3，点击进 `/deep/hotspot/:id`）。
  4. 行动清单 = `GET /api/v1/advice?status=draft&limit=5`（真实建议 + counts）。
  5. 四步状态 = `fetchPipe()` 的 `kl:*` funnel 真实计数（`kl:raw`→采集，`kl:refine+kl:link`→语义，`kl:structure+kl:publish`→沉淀，advice 总数→行动）。
  6. 本周行动 = `GET /api/v1/workflow/slas?limit=8`（真实 SLA 跟踪项）。
  7. 能力验证四格 = hotspots.total / knowledge since 7d total / advice counts.draft / reviews due 条数（全部真实计数）。
  8. 最近能力证据 = `WorkbenchKpiPanel`（`GET /api/v1/workbench/kpi?days=7`）。
- **缺陷修复（本批发现）**: `usePipe()` 在页面组件体取不到心跳 —— `PipeProvider` 在 `SentinelShell` 内部，页面组件体在 Provider 之外（`pipe.tsx:82-89` 注释已写明「pipe 只在壳的子树内可读」），context 默认值 `{pipe:null}` 会让四步恒为 pending。修法 = 页面自拉 `fetchPipe()`（壳心跳仍由 Provider 独立持有），并在测试里以 `/api/kl/pipeline/stats` fixture 锁住 done/active 推导。
- **执行侧偏离（Rule 12 fail loud，demo 均为本地 mock 或无不匹配真实端点）**:
  1. **「沉淀到知识库」按钮不实现**：`POST /api/v1/knowledge/generate` 必填 `case_id/judgment_id/action_id/cve_id` 四元组，与简报语义不匹配；无其它「写一条 wiki」前端可用端点 → 不造按钮（§4 挂账）。
  2. **「成长报告」drawer（本地统计）→ 跳既有 `/report`**；**handoff「直接写一篇解读」→「去行动队列」(`/action`)**（无写作端点）。
  3. **「AI 分析置信度」→「情报确认率」代理指标**：真实后端无置信度字段，`confidenceOf()` 取简报 `stats.funnel.stages[0]` 的 rate + `trunk_span_24h`，无统计时显示「—」（不编造数字）。
  4. **能力验证四格**：demo 为本地 evidence 打分 → 改四个真实计数（今日情报 / 近 7 日知识 / 待确认建议 / 到期复习）。
  5. **runlog**：demo 固定四行文案 → 真实 `sources registered / signals collected / deduplicated / graph linked / queue`，`ok=false` 渲染 ⚠（dead>0 或 queue.error>0）。
  6. **`.action-card/.ability/.stage` 等 demo 通用类名 → 统一 `sn-` 前缀**（避免与既有/未来页面同名冲突）；demo `.work-tabs` 顶部 tab 用 `.sn-work-tab.active{background:var(--sn-inv);color:var(--sn-lime)}` 语义色；demo 字面色（`#e9eedf`/`#f1f2ec`/`#dce2d3` 等）→ `color-mix(--sn-lime/--sn-ink …)` 令牌近似；`.brief-header` 渐变 → 纯色 mix。
  7. demo `#page-workbench` 的 `<div class="pagehead">` 判定为**页面级头部**（非壳层），放在页面组件内而非壳。
- **既有功能保留（不因重排丢失）**: 能力区块 10 卡 / `WorkbenchKpiPanel` / `SuppressedItemsPanel` / 近 7 日增量 —— 全部迁入「本周行动」tab；`nav4_shell.test` 的能力卡断言随之指向 `work/WorkActionTab.tsx`（断言意图不变：三个工具入口必须仍可达）。
- **新增文件**: `components/sentinel/work/workModel.ts`（162 行纯函数：parseBrief / workStages / confidenceOf / runlogLines / adviceDoneRatio / readingMinutes）· `work/WorkBriefTab.tsx`（229 行）· `work/WorkActionTab.tsx`（181 行）· `work/workModel.test.ts`（11 用例）；`WorkbenchPage.tsx` 重写为 182 行（原 133 行导航聚合页）。
- **测试**: `WorkbenchPage.test.tsx` 重写 8 用例（默认 tab 真实简报正文 + 期号 + 四步 done/active + context-bar 头条；运行分析 POST 恰一次且显示不触发生成；切 tab 后 10 卡 + KPI + 已挡 + 四格 + SLA + 增量；行动清单 headline 与 `0 / 1 已确认`；两处空态；接口失败不崩；NAV4 高亮）。`workModel.test.ts` 11 用例锁语义（分节/加粗剥壳、第一个空档 active 且阻断后续、null 全 pending、置信度档位与「—」、runlog ok 判定、完成率、阅读时长）。
- **四门证据（2026-12-03）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 117 passed (117) / Tests 805 passed (805)**，0 失败 0 跳过；`npx vite build --logLevel error` exit 0（仅 browserslist 数据旧提示）；`python3 scripts/generate_meta.py --check` → OK（56/19/93/147/73，7/7 文档一致）。悬空 token 守卫（3 用例）随全量绿。
- **挂账**: ① 「沉淀到知识库」待后端提供简报→wiki 的直接端点后再接；② 浏览器像素取证仍受 browser guest 不可用阻塞（B4 同样只有源码层叠证据）；③ demo 简报的 insight-grid / brief-quote 为 mock 结构，真实 body_md 无对应内容 → 按 markdown 分节渲染（不做假洞察卡）。
- **F5 双视角独立复核（`reviews/V9-B4-A.md` 保真复算 / `reviews/V9-B4-B.md` 接线与删除行）→ 10 项修复**:
  1. **advice counts 真实键（B #1，阻断）**: 后端 `advice_service.py` 的 counts 是 `"{status}:{advice_type}"` 复合键（`count_by_status_type()` 拼装），原实现取 `counts.draft` → 生产「待确认建议」恒 `—`、完成率恒 `0/0`（旧 WorkbenchPage 同病）。新增 `sumAdviceCounts(counts, status)` 前缀聚合；测试 fixture 改真实键 `{'draft:detection':1}`，并在 workModel.test 加回归锁（flat `{draft:5}` 必须不生效）。
  2. **knowledge total 不含 since（B #2，阻断）**: `api/knowledge_items.py` 的 `total = count_items(domain)` 忽略 `since` → 不能声称「近 7 日新增」。口径改为「知识库条目总数」（能力格 + sec-meta 同步），测试断言同步。
  3. **hotspots 默认 7d（B #3，阻断）**: `api/hotspots.py` `time_range` 默认 `7d` → 「今日情报 · 24h 收录」格改为 `fetchIngested24h()`（复用壳同款 24h 口径）；上下文/分析输入仍用 7d top3（工作台需要更宽上下文，注释写明）。
  4. **advice 单条埋点丢失（B #4）**: 原落地页每条 advice 有 `card_click{advice:<id>}` 埋点，重排后丢失 → 新增 `goAction(adviceId?)` 在页面层统一 `trackNav + navigate('/action')`，简报行动清单与行动建议卡都带 id。
  5. **demo 层叠数值回改（A #3/#7/#8 + 新发现，全部主会话复算确认）**: `.sn-pagehead h1` 34→**32px**、`p` 13→**14px**（漏取 demo L55 顶层 refinement）；`.sn-panel` radius 14→**12**；`.sn-panel-title` margin-bottom 12→**18**；`.sn-task-item` flex/gap10/padding 11 13 → **grid 3 列 / gap 13 / padding 16**；`.sn-action-card` padding 20→**22**；`.sn-handoff` gap 12→**8**；`.sn-action-card-head h3` 14→**15px**。
  6. **文案保真（A #11）**: 「能力验证」副标题恢复 demo 原文「用产出物与验证结果记录「我会了」，而不只是「我做过了」。」
  7. **可辩护偏离（A #6 判不成立但按既有规则保留）**: demo `.context-bar small` 9px → 实现 10px，沿用 DEV-0471 已登记的「demo 9px 小字抬到 10px 可读性下限」规则，非新偏离。
  8. **usePipe 自拉的代价（B 补充）**: 页面自拉 `fetchPipe()` 会与壳心跳各拉一次（sources/health + pipeline/stats 各 ×2）——接受：两者职责不同（壳渲染全局心跳、页面要 funnel 四步），且页面组件体在 Provider 外无法读 context。补 `runAnalysis` 成功后重拉 pipe（生成简报后漏斗计数可能变）。SSE 实时刷新未接（工作台为分析视图，登记挂账）。
  9. **gitignore（B #8）**: 补 `/workspace/intel-*.json`（v0.9.0 P1 运行产物）。
  10. **A 新发现 14 条未登记项**: 除上述已改数值外，其余为 demo 字面色/渐变→令牌近似、9px→10px、圆角散值收敛（B3 同款规则），逐项属已登记偏离族，不重复登记。
- **四门证据（2026-12-03，F5 修复后复跑）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 117 passed (117) / Tests 805 passed (805)**；`npx vite build --logLevel error` exit 0；`python3 scripts/generate_meta.py --check` → OK（56/19/93/147/73）。悬空 token 守卫随全量绿。
- **关联文件**: `frontend/src/components/sentinel/WorkbenchPage.tsx` · `WorkbenchPage.test.tsx` · `work/workModel.ts` / `.test.ts` · `work/WorkBriefTab.tsx` · `work/WorkActionTab.tsx` · `components/sentinel/sentinel.css`（V9-B4 段）· `routes/__tests__/nav4_shell.test.tsx`（断言定位迁移）· `.gitignore`
## [DEV-0471] V9-B3 前端重构：资讯雷达页（采集轮询 + 雷达带四块）+ B2 悬空 token 回归修复

- **时间**: 2026-12-03
- **类型**: 前端页面重构（批 3/7：V9-B3）+ 上一批缺陷修复；无后端改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: 承接 DEV-0470 六项裁决（NAV4 / 分批增量 / V9 暖纸+lime / 改写亮色 `:root` / V9 左侧栏壳 / **自冲突以 demo 为准**），把 `/`（data 层，资讯雷达）页面按 demo `page-intel` 落地。
- **交付内容（真实 API 接线，无 localStorage mock）**:
  1. **采集源异常提示条** `FeedSourceAlert()`（新文件 `frontend/src/components/sentinel/feed/FeedRadar.tsx`）— 消费 `usePipe()` 快照的 `dead`/`stale` 源数，异常时才渲染；右侧 ghost 按钮只调 `reload()`（重拉 `/api/pipeline/status`），**不触发采集**。
  2. **雷达带双卡** `FeedRadarOverview()` — 左「核心信号」暗墨卡（`--sn-inv` + LIVE 心跳 + 头条标题 + `.sn-primary-btn` 跳 `/deep/hotspot/:id` + `trackInterest(id,'view')`）；右「今日收录」lime 卡（eyebrow `TODAY'S INTAKE` / 单一 `.sn-radar-num` / `今日新增情报，N 条待判断` / 7 日柱条 / 圆钮跳知识库）。数据源 `/api/secnews/stats` + `/api/digests?limit=100`（`api/knowledge.ts` 新增 `listDigests`）。
  3. **今日闭环进度** `.sn-daily-progress` — 五步 chip（raw / refine / link / structure / publish），计数取 `pipe.funnel`（**数组**，按 `stage` 定位 `kl:*`），缺数据时降级为源/队列派生值。
  4. **监管雷达** `FeedRegRadar()` — `listHotspots({intel_domain:'compliance_regulatory', time_range:'7d', limit:3})` 三卡；点击卡内按钮切 `intelDomain` 筛选并滚到 feed。空态用 `.sn-reg-empty` 虚线卡，不渲染假数据。
  5. **资讯页轮询**（owner 前序裁决「资讯页做轮询」）— `setInterval(ms = max(collectMinutes,1) × 60_000)`，回调只读三件事：`refetch()` + `invalidate('feed:')` + `reloadPipe()`；用 `readRefreshRef` 持最新闭包，effect 仅随 `collectMinutes` 重建，避免每渲染重置定时器。**严格遵守 DEV-0167 自激禁令**：轮询路径绝不出现 `triggerRefresh` / `POST /api/refresh`，采集只在用户显式点「立即采集」时发生。
  6. **渲染门** — 雷达带仅在 `mode !== 'scan'` 渲染：精选模式主列数据源是 `/api/hotspots/picked`，而雷达带取自 24h 语料 feed，混排会让「核心信号」与精选列表自相矛盾。
- **demo 保真修正 4 项**（对照 demo 原文回改）：按钮文案「查看 AI 解读 →」；radar 卡 eyebrow + 单一 `.sn-radar-num`（曾误做双数字）；监管卡 `.slice(0, 3)` 兜底；标题层级 `<h3 class="sn-signal-title">`（曾误用 h1）。
- **生产代码缺陷修正 1 项**：日界判定原用 UTC `toISOString()`，本地 00:00–08:00 会把「今日」算成昨日 → 改 `localDateKey()`（本地 Y-M-D），`test: 'feed:digests-today'` 用例锁定。
- **⚠ B2（commit `8fd5aba`）悬空 token 回归 — 本批最重发现**：
  - **成因**：CSS 自定义属性引用**未定义名** = guaranteed-invalid，消费处 `border:1px solid var(--sn-line)` 触发 invalid-at-computed-value-time → `border-color` 退化为 initial（`currentcolor`），`background` 退化为初值。**jsdom 不求值 CSS 变量**，故 tsc / vitest / vite build / generate_meta 四门全绿也照不出来 —— B2 的 4 道门是假阴性。
  - **取证**：本会话自建「无 fallback 的 `var()` 引用必须有定义」审计器（walk `.css`，收集 `--x:` 定义集 vs `var(--x)` 引用集，`var(--x, fallback)` 视为合法跳过）。首轮 `FILES: 11 / DEFINED: 251 / USED: 166 / **DANGLING: 23**`。
  - **修复范围（`frontend/src/shell/shell.css`）**：转发块 5 项目标名改回 tokens.css 既有令牌 —— `--sn-line→--line`、`--sn-line-strong→--line-strong`、`--sn-mint-dim→--mint-dim`、`--sn-mint-soft→--mint-dim`、`--sn-red-dim→--red-dim`；`--sn-cat-fin→--color-finance`、`--sn-cat-sec→--color-security`（B2 曾写成 `--cat-finance` / `--cat-security`，tokens.css 无此名）。
  - **删除 7 项空壳**（B2 引入且**零消费者**、L1 无对应色）：`--sn-blue-dim` / `--sn-cyan` / `--sn-gold` / `--sn-cat-trend` / `--sn-cat-gov` / `--sn-cat-vuln` / `--sn-cat-enterprise`。
  - **恢复 2 项被 B2 删掉的别名**（消费者仍在）：`--sn-cat-vc→--color-startup`、`--sn-cat-git→--color-github`（`sentinel-graph.css:75/76` 各 1 处消费）。
  - **整块 paper 主题覆盖此前全部 IACVT**：`--paper-accent` / `--paper-ink` / `--paper-accent-line` / `--paper-tag-bg` / `--paper-tag-line` 五个名字 tokens.css **从未定义**（`git show 8fd5aba~1` 对照：shell.css 与 index.css 均无）→ 改转发既有令牌：暖纸红 = paper 主题 `--red`(#BE3426)、反白文字 = `--text-on-color`、透明底/描边 = `color-mix(in srgb,var(--red) 12%|34%,transparent)`。
  - **修复后复跑**：`FILES: 11 / DEFINED: 246 / USED: 148 / **DANGLING: 2**` —— 剩余 2 项为 index.css 历史债（`--layer-color` L182、`--layer-accent` L197，非 B2/B3 引入、不在本批守卫范围，见挂账）。
  - **消费者体量（修复影响面，`.css` 内 `var(--NAME)` 计数）**：`--sn-line` 74 / `--sn-line-strong` 55 / `--sn-accent` 19 / `--sn-mint-dim` 15 / `--sn-red-dim` 5 / `--sn-cat-fin` 5 / `--sn-mint-soft` 3 / `--sn-cat-sec` 1 / `--sn-cat-vc` 1 / `--sn-cat-git` 1。即 B2 回归一次性影响 **>170 处**边框/底色/分类色消费。
- **机械化守卫（防同类漂移复发）**：新增 `frontend/src/shell/shell-tokens.test.ts`（2 用例）——① 检查域非空（路径规则失效时不得静默通过：`allCss > 5` 且 `checked >= 3`）；② 检查域（`shell/*.css` + `components/sentinel/*.css`）内「无 fallback 的 `var(--x)` 引用」必须全部有定义，`expect(dangling).toEqual([])`。定义域为 src 下全部 `.css`。
- **执行侧设计判断 / 偏离（Rule 12 fail loud，不与「以 demo 为准」折中）**：
  1. **`.sn-primary-btn` 白字偏离**：demo 全局 `button{color:inherit}` + `.signal-card{color:white}` → `.signal-bottom .btn` 层叠结果**只有 lime 底 + lime 描边，无 color 覆写** → 白字压 `#c5f04b` 对比度 ~1.6:1（不可读，且该块 `@media` 与后续 refinement 均未改色）。取 demo 同族 `.btn.lime{color:var(--ink)}` 的意图落 `--sn-lime-ink`(#17221d)，对比 ~12:1。**这是对 owner「以 demo 为准」裁决的一处可见性例外**，请 owner 复核。
  2. `.sn-primary-btn` 几何按 demo `.btn` 基础层（`padding 11px 16px` / `border-radius 9px` / `font-size 12px` / `font-weight 650` / `min-height 40px` / `gap 8px`）实现；改前为 `8px 13px / 8px / 11px / 600`。
  3. **demo 字面色 → 既有令牌近似映射**（遵守「V9 令牌为唯一 tokens 源」+ Rule 2/3 不自行扩令牌）：源告警 amber 族 `#fff2dc/#e8cf9f/#805f24` → `--sn-amber-dim` + `color-mix(--sn-amber 40%, --sn-line)`；完成态 green 族 `#edf4e5/#cdddbb/#8ea279` → `--sn-mint-dim` + `color-mix(--sn-mint 38%, --sn-line)`；灰系 `#6f7b66/#88917f/#93a197/#8d9b91` → `--sn-ink-2 / --sn-ink-3`。
  4. demo 暗墨卡/雷达卡的渐变 → **纯色**（`--sn-inv` / `--sn-lime`），装饰圆环用 `color-mix` 描边 + `box-shadow` 环复刻。
  5. demo 圆角为散值（4/5/7/8/9/10/11/12/16）无正典：主卡按 demo **字面 16px**（与 B1 `--radius-lg` 同值但走字面，避免任意值语义漂移），其余几何按 demo 字面值内联。
  6. demo 9px 小字 → 抬到 **10px 下限**（Stage1 可读性 `--text-min`），保留 meta 小字观感但不低于既有可读性门。
- **F5 双视角独立复核（`reviews/V9-B3-A.md` 层叠复算 / `reviews/V9-B3-B.md` 删除行与回归面）→ 4 项修复**：
  1. **`.sn-ghostbtn` / `.sn-primary-btn` 几何误判（A 视角 #6 + N-1，主会话复算证实）**：demo L82 DOM 实为 `<button class="btn small">查看 AI 解读</button>`，生效几何 = `.btn` 基础被 `.btn.small`(L10: `padding 8px 11px` / `font-size 11px`) 与 L55 顶层后置 `.btn.small{min-height:34px}` 覆写；首版误按基础 `.btn`（`11px 16px` / `12px` / `min-height 40px`）。已回改两条规则，注释同步写明 `btn small` 来源与「44 处 vs 25 处」DOM 计数依据。
  2. **白字偏离对比度数值更正**：注释原写「~1.6:1」→ 独立复算 **1.32:1**（`#17221d` = **12.42:1**），A 视角与主会话两次计算一致。
  3. **守卫只判全局定义、判不出跨作用域借用（B 视角 #B2）**：`--sn-bg-panel`（9 处）/ `--sn-sans`（3 处）只定义在 `.settings-shell` 块内，在 `.sentinel` 下依旧 IACVT。修法 = `shell.css` 转发块补齐 `--sn-bg-card`/`--sn-bg-panel`/`--sn-sans`（不动 12 处消费点），并给 `shell-tokens.test.ts` **新增第 3 用例**「`.sentinel` 作用域的 `--sn-*` 必须由 shell 层转发定义」——按来源文件收口，杜绝借名。
  4. **轮询 DEV-0167 红线无测试锁（B 视角 #B1，变异验证）**：`SentinelHomePage.test.tsx` 新增「满一个采集周期 → 只读重拉、0 次 POST /api/refresh，卸载后不再重拉」；**变异测试实证**：把轮询回调插入 `void refresh()` 后该用例唯一变红（1 failed / 32 passed），恢复后 33/33 绿。
  5. `.gitignore` 补 `/_v9shots/` + `workspace/tmp_*`（B 视角 #B3：3.7MB 截图与一次性脚本此前可被误入库）。
  - A 视角其余 9 条成立（壳层六值 232/60/1240/`28px 32px 48px`/14px/20px、无 560 壳层档、`.btn.lime{color:var(--ink)}`、`--signal-bottom .btn` 无 color 覆写 → 白字结论成立、三主题令牌齐备）；B 视角门禁复跑 116 files / 791 tests 与声称逐项一致，`.wb-cards` 未删 / `.sn-radar-num-sm` 全仓不存在（diff 伪影结论成立）。
  - 两份复核均指出的**诚实偏差**：`--sn-cat-fin` 消费者数为 5（DEV_LOG 前文写 1，采信派单序列误差）；审计器 USED 148 vs B 复算 146（差异 = 未跳注释行）。
- **四门证据（2026-12-03 复跑，含本批 shell.css / sentinel.css / 守卫 / 测试改动）**：`npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 116 passed (116) / Tests 793 passed (793)**，0 失败 0 跳过；`npx vite build --logLevel error` exit 0（仅 browserslist 数据 6 个月旧提示，非错误）；`python3 scripts/generate_meta.py --check` → OK（56 jobs / 19 collectors / 93 routers / 147 services / 73 core_routers，7/7 文档数字一致，版本一致）。
- **挂账（不阻塞本批）**：
  1. index.css `--layer-color`(L182) / `--layer-accent`(L197) 两个悬空引用（历史债，非 V9 批次引入）→ 待独立小批清理，或纳入守卫时一并修。
  2. 浏览器像素取证（≤900 侧栏抽屉开合、560 档 topbar 单行、三主题实际观感）仍受内置 browser guest 不可用（`Browser is not ready`）阻塞 → B3 无像素证据，仅有源码层叠复算证据。
  3. `.sn-progress-chip` 等次级几何由 A 视角按 demo 层叠值复核通过（`128px` 等未被判不成立）；`.sn-source-alert` 的 `#fff2dc/#e8cf9f/#805f24` 走令牌近似映射属已登记偏离（§执行侧设计判断 3）。
- **关联文件**: `frontend/src/components/sentinel/feed/FeedRadar.tsx`（新）· `FeedRadar.test.tsx`（新，13 用例）· `frontend/src/shell/shell-tokens.test.ts`（新守卫，3 用例）· `frontend/src/shell/shell.css`（转发块 + paper 覆盖块 + 作用域补转）· `frontend/src/components/sentinel/sentinel.css`（V9-B3 段 + `.sn-primary-btn` / `.sn-ghostbtn`）· `frontend/src/components/sentinel/SentinelHomePage.tsx` / `.test.tsx`（轮询红线锁）· `frontend/src/api/knowledge.ts` · `.gitignore`
## [DEV-0470] V9-B2 前端重构：NAV3 反转为 NAV4 四菜单 + V9 232px 暗色侧栏壳（bandnav 退役）

- **时间**: 2026-12-02
- **类型**: 前端壳层重构（批 2/7：V9-B2）+ 设计裁决落地；无后端改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: owner 指令「参考附件对整个前端进行重构」（附件 `docs/SENTINEL_V9_产品设计PRD_实现版.md` + `docs/sentinel-v9-linked-demo.zip`）+ AskUserQuestion 两批六项裁决。
- **owner 六项裁决（不得折中，Rule 7）**:
  1. **NAV4 四菜单**：`/` 资讯雷达 → `/work` 工作台 → `/knowledge` 知识库 → `/settings` 设置 —— owner **主动否决**工程侧「保持 NAV3」推荐，反转 2026-12-01 R4（DEV-0445）；
  2. **分批增量改造现有 app**（复用现有组件 + 真实 API，每批过四门），不新建平行 app；
  3. **视觉基调 = V9 暖纸 + lime**，V9 令牌为前端唯一 tokens 源；
  4. **令牌落点 = 改写默认亮色 `:root`**（`paper` 保留编辑部暖红、`dark` 保留夜巡）；
  5. **壳形态 = 全量迁移 V9 232px 暗色左侧栏**（+ 60px sticky topbar + 内容 max-width 1240px = demo 桌面**层叠生效**档，见本条「V9-B2 二次更正」）—— 同时**推翻** 2026-09-10「左侧 AppNav 物理删除不得复活」条款；
  6. **PRD/demo 自冲突项以 demo 为准**（lime `#c5f04b`、壳层断点 1150/900/850/560、设置二级 8 项、保留 9–11px meta 小字）。
     **「以 demo 为准」的操作性定义（本条固化）**：= demo 在桌面视口（1440px）下**实际渲染出来的层叠结果**，**不是**文件里最早出现的那组声明。
- **执行侧 3 项设计判断（在已锁框架内，本条显式留痕）**:
  1. **bandnav 独立条退役 → 二级导航渲染在 topbar 之下的 V9 tab 语言条 `.sn-subtabs`（原判断已被 demo 原文证伪并反转，Rule 12 fail loud）**：本条先前记录的「demo 显示二级项渲染在活动一级项下方侧栏内 `.sn-subnav`」**不成立** —— 重解包 `docs/sentinel-v9-linked-demo.zip` 实测 `index.html` L64-73，侧栏只有 4 个 `.navitem`（3 个 `.main-nav` + 设置），**无任何二级项**；demo 的二级导航是页内 `.work-tabs` / `.hub-tabs` / `.settings-nav`。按 owner 裁决 6「以 demo 为准」改判：**侧栏只承载一级 4 入口**，二级域导航进主列 topbar 之下 `.sn-subtabs`；`.bandnav` markup/样式删除，`BANDNAV_DEFS` 重命名 `SUBNAV_DEFS` 复用（四键 3/3/5/2 = 13 条）；连带**功能移除** `readBandnavCollapsed`/`writeBandnavCollapsed` 与用户偏好键 `bandnav-collapsed`（demo 无折叠；旧值不再读写、不做迁移 —— 属可感知行为删除）。
  2. **管道心跳换位置不丢内容**：原 `.pressbar` 通栏 → 侧栏底部 `.sn-system-card`；`PipeBar.tsx` 组件保留，5 项指标（管道状态/源在线/今日收录/管线漏斗/队列）全部不丢，「今日收录」标签→紧邻兄弟值节点的结构契约不变（`AppShell.test.tsx` 已锁）。
  3. **断点策略 additive**：`tailwind.config.js` 用 `screens.extend` 新增 `sn-lg/sn-md/sn-sm = 1150/900/560`，**不覆盖** Tailwind 默认断点 —— 避免存量 233 组件 `lg:`/`md:` 漂移。demo 壳层实测档位（层叠复算）：`1150` = 收窄档（L21 + L57）、`900` = 侧栏转 off-canvas 抽屉档（L57）、`850` = topbar 内边距/面包屑隐藏档（L22，**只在 shell.css 内部使用，不作为 JSX 实用类档位**）、`560` = 内容级紧凑档（demo 该档**无壳层尺寸规则**，仅隐藏 `.notification`）。
- **与既有守卫的硬冲突（同批改写，禁止静默漂移）**: `routes/__tests__/nav4_shell.test.tsx` 原为 NAV3 口径，NAV4 + 侧栏化会命中 5 组断言 —— ①`not.toMatch(/layer: 'knowledge',/)`；②`not.toMatch(/\n  knowledge: \[/)`（BANDNAV_DEFS 四键）；③chips ≤10（新口径 `SUBNAV_DEFS` 四键 3/3/5/2 = 13 条，改为「侧栏一级恒为 4」+「按层显式清单断言」）；④`className="masthead"`/`bandnav`/`pressbar` markup 断言；⑤`max-w-[1580px]` → `max-w-[var(--shell-w)]`（=1240px，单一来源）。全部与代码同批反转，理由记录于此。
- **本批不动**: 路由树（`/action` `/deep` `/report` `/cases` `/judge` 等直达保留）、`menuOf()` 的路径前缀覆盖（`/knowledge` 系列页归属由 work → knowledge）、真实 API 接线（禁止 localStorage mock 顶替）、四态主题轮换意图链。
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§壳形态与一级导航再裁决）· `frontend/src/AGENTS.md`（硬规则 0 重写）· `AGENTS.md` L3 · `CLAUDE.md` L7/L47/L116 · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md` §V9-B2 · `frontend/src/shell/*` · `frontend/src/routes/__tests__/nav4_shell.test.tsx` · `frontend/src/shell/AppShell.test.tsx` · `frontend/tailwind.config.js`
- **验证（四门，二次更正回改后复跑 2026-12-02，命令原文 + 结果）**:
  1. `cd frontend && npx tsc --noEmit` → exit 0，0 错误；
  2. `cd frontend && npx vitest run` → **Test Files 114 passed (114) / Tests 776 passed (776)**，0 失败 0 跳过（基线 768 + 新增 8：`nav4_shell` V9 壳形态 describe、`AppShell` knowledge chips / 一级恒 4 / 窄屏抽屉 / chip 唯一化 / 嵌套 `/action/events` / 子路径回退）；
  3. `cd frontend && npx vite build --logLevel error` → 通过，`du -sh dist` = **1.8M**（与基线同体积）；
  4. `python3 scripts/generate_meta.py --check` → `OK: ARCHITECTURE.md matches code (56 jobs / 19 collectors / 93 routers / 147 services / 73 core_routers)` + AGENTS.md 数字 7/7 + 版本一致性（本批无后端改动，注册数不变）。
- **本批修掉的两个真实缺陷（非测试措辞问题）**:
  1. **壳网格选择器与 DOM 不匹配**：`shell.css` 写 `.sentinel .sn-shell{display:grid;grid-template-columns:…}`（后代），而 DOM 是同一元素 `<div className="sentinel sn-shell">` → 后代永不命中，**侧栏网格布局与 ≤850px off-canvas 降级全部静默失效**。改复合选择器 `.sentinel.sn-shell{}`（基线 / 1150px / 900px 三处），并在 `nav4_shell.test.tsx` 加正向断言锁死复合写法（`.sentinel.sn-shell{display:grid;grid-template-columns:232px`）。
  2. **二级导航父子双亮**：`chipIsCurrent()` 前缀匹配 + `MenuNav` 首个 `find()` 匹配，使 `/knowledge/graph` 同时点亮「知识总览」与「图谱」（`/action/events` 同病），面包屑停在父项。改为**最长（最具体）匹配唯一 current**，未落任何 chip 的子路径（`/knowledge/canvas`）回退点亮父项；新增 3 条行为用例锁定「`.current` 数量 = 1」。
- **守卫测试同步改写（与代码同批）**: `nav4_shell.test.tsx`（NAV4 四菜单/侧栏类名/断点/抽屉/SUBNAV_DEFS 按层 3/3/5/2 显式清单/断点反向锁（正向锁 1150/900/850/560 四档 + 反向锁死值 `236px`/`200px`/`--sn-topbar-h:62px` + `not.toMatch(/max-w-\[(1580|1500)px\]/)`）/埋点）、`AppShell.test.tsx`（sn-subtabs describe 重写，删 A7 折叠偏好用例与 `bandnav-collapsed` 断言）、`PageLayout.test.tsx`（`div.sentinel.sn-shell` + `aside.sn-sidebar` + `section.sn-system-card`，nav 恰 2 条）、`SentinelActionPage/WorkbenchPage.test.tsx`（`.nv.active` → `.navitem.active`）、`SentinelHomePage/SentinelGraphPage.test.tsx`（`PIPELINE LIVE` → `采集管道 / PIPELINE`、`.closest('.nv')` → `.closest('.navitem')`）、`frontend/src/AGENTS.md` 规则 0（修正历史留痕行 `/secnews/knowledge|analyze`→**knowledge** 的文档漂移，新增 chip 唯一化纪律）。
- **V9-B2 二次更正（2026-12-02，权威层叠复算）**: 本条曾有一段「V9-B2 收口更正」把壳数值改成 **236 / 72 / 1500**，理由是「demo 桌面基础档 L9/L10 = 236/72/1500，而 232/60/1240 是 @media(max-width:560px) 手机档」。**该更正方向错误**，本段为最终结论；首轮实现（232/60/1240）本来就正确。
  - **错误根因（取证方法缺陷，不是 reviewer 判断缺陷）**: 首轮 F5 reviewer 判「壳形态与 demo 桌面基础档一致」**不成立**（该结论本身与第二轮 reviewer 一致），但主会话当时用来自写的 python 解析器复核层叠时，**`@media` 花括号栈 pop 逻辑有缺陷** → 行级 media 上下文发生 stale 泄漏，使 demo **L24–L59 全部规则被误挂在 `@media(max-width:560px)` 下**，于是把 L55 当成手机档、把 L9/L10 当成生效值，方向改反。
  - **本轮修复的取证方法**: 重写解析器（递归花括号 + per-level media 栈 + 行内花括号自平衡校验），落盘 `/tmp/v9cascade.py`；复现命令
    `cd /tmp && rm -rf v9x && unzip -o -q /Users/duke/Documents/hotspot/docs/sentinel-v9-linked-demo.zip -d v9x`
    → 解析结果 `style content starts at line 6, length 62353` / `total rules parsed: 846`；按 **W=1440 过滤 media 条件 + 源顺序累加**取生效值，实证 demo L54–L57 均为**顶层（`media=[]`）或各自独立 media 包裹**的 refinement 块。
  - **demo @1440 层叠生效基线（回改目标，非「最早出现的那组声明」）**:

    | 项 | **生效值** | 被顶掉的死声明 |
    |---|---|---|
    | `.sidebar` width / `.app` grid | **232px** | L9/L22 的 `236px`、L21 的 `200px` |
    | `.sidebar` padding | `26px 18px 18px`（@1150 → 左右 12px） | — |
    | `.topbar` height | **60px** | L9 的 `72px`、L22 的 `62px` |
    | `.topbar` padding / gap | `0 38px` / `20px` | @1150 → `0 24px`；@850 → `0 18px` / `gap 12px` |
    | `.content` | **`max-width:1240px` + padding `28px 32px 48px`** | L10 的 `1500px` / `34px 38px 50px`；@1150 → `24px`；@900 → `22px 18px 80px` |
    | `.navitem` font-size | **14px** | L9 的 `13px` |
    | `.navitem.main-nav` | `margin-bottom:5px`（**顶层**，非 media） | — |
    | `.breadcrumb` | `display:flex` 默认可见 | 仅 @850 `display:none` |
    | `.searchbox` | 胶囊 `width:310px` + `background:var(--paper)` + `border-radius:9px` | @1150 → 230px；@850 → `width:auto;flex:1` |
    | 抽屉档 | **≤900px** off-canvas（L57） | L22 @850 同效但更窄 |
    | @560 壳层档 | **不存在**（仅 `.topbar .notification{display:none}`） | — |

  - **据此回改的代码（同批）**: `shell.css`（`--sn-topbar-h:60px`、壳网格 `232px`、`.navitem{font-size:14px}` + 新增顶层 `.navitem.main-nav`、`.sn-crumb` 由「默认隐藏 + ≥851 显示」反转为「默认可见 + @850 隐藏」、`.cmdbar` 胶囊化、响应式重写为 1150/900/850/560 四档并**删除** `@media(min-width:851px)` 块）、`tokens.css:75 --shell-w: 1240px`、`tailwind.config.js`（`sn-md` 850→900）、`sentinel.css:65/257`（硬编码 `1240px` → `var(--shell-w)`，收口单一来源）、`nav4_shell.test.tsx` 正向/反向锁整体重写。
  - **本轮新发现并修掉的测试缺陷**: `--shell-w` 用例的反向锁原写 `\.sentinel \.layout\{[\s\S]*?max-width:1240px` —— `[\s\S]*?` 会**跨规则**吞到文件末尾命中 `sentinel.css` 的 `@media (max-width:1240px)` 断点而误报。改为 `[^}]*` 把范围锁在规则块内。
  - **附带收益**: 新写的顶层 `.navitem.main-nav{margin-bottom:5px}` 修掉 reviewer 指出的「`main-nav` 类渲染但壳层无对应规则」瑕疵（该规则在 demo 属**顶层** refinement，非 @560 档）。
  - **教训固化**: ① `@media` 不提升特异度，同特异度按源顺序后者胜出 —— 「文件里最早出现的声明」不等于生效值；② 不接受 reviewer 数值结论而不复算自己的解析方法（首轮与第二轮 reviewer 都判「236/72/1500 不是生效值」，主会话的 stale-stack 解析器是唯一错源）。
- **V9-B2 三次更正（2026-12-02，F5 第三轮复核后）**: 第三轮无上下文只读 reviewer（视角限定「CSS 层叠数值正确性」）返回**部分成立** —— 第 1 步 demo 取证 **10/10** 与本条生效基线表一致（含 232/60/1240），但指出 2 项「已声明未落地」+ 1 条越界测试锁 + 4 处文档表述瑕疵。逐条自行复算结果如下。
  1. **`.topbar` gap `12px → 20px`（成立，已修）**：`shell.css` 顶层写 `gap:12px`，而自有解析器实证 demo @1440 `.topbar{gap:20px}`（L9 顶层声明，L54–L56 refinement 块**未覆盖** gap；`gap:12px` 只出现在 demo `@850`）→ 属照抄了 media 内的收窄值。修复后 @850 块内 `gap:12px` 由空操作恢复为有效覆盖。
  2. **`.content` padding `28px 32px 48px` 未落地（成立，已修）**：基线表已记录生效值，但代码零命中（`grep -rn "28px 32px 48px" frontend/src` 修复前 0 匹配）。demo `.content` 在本机壳无单一等价元素，padding 由**两个页级容器**承载：sentinel 域页 = `components/sentinel/sentinel.css` 的 `.sentinel .layout`（`24px 32px 64px` → `28px 32px 48px`）；工具页 = `components/PageLayout.tsx` 的 `.tool-main` Tailwind 类（`px-4 sm:px-6 pt-4 pb-16` → `px-4 sm:px-8 pt-7 pb-12` = 32/28/48px）。`.sn-body` 保持无 padding（对应 demo `.content` 外层）。
  3. **本批误删 `.sentinel .tool-main` 排版规则（自查发现，reviewer 未识别，已恢复）**：`git show HEAD:frontend/src/shell/shell.css | grep -n "tool-main"` → HEAD 存在 `46:.sentinel .tool-main{font-family:var(--font-mono);font-size:var(--body-fs,13px);line-height:var(--body-lh,1.65)}`，工作区 0 命中 ⇒ 二次更正重写壳时**误删**，造成工具页丢失等宽字体与 `--body-fs/--body-lh` 复位（可感知排版回归），并使 `tokens.css:497` 注释指向落空。已原样恢复，并在 `nav4_shell.test.tsx` 加正向锁。
  4. **越界断言 :403 改造（成立，已修 + 变异自证）**：`expect(SHELL_CSS).toMatch(/\.sentinel \.sn-sidebar\{[\s\S]*?width:232px;transform:translateX\(-100%\)/)` 中 `[\s\S]*?` 从规则起点起可跨档位吞到后续 `@media`。reviewer 内存变异实验：替换跨度为行 103–321，`900→850` 变异后旧锁**仍匹配 True**（即改档不红）。改为先按 `/@media\(max-width:900px\)\{([\s\S]*?)^\}/m` 切块、再在块内用 `[^}]*` 匹配四条（`.sn-shell{display:block}` / `.sn-sidebar{…width:232px;transform:translateX(-100%)}` / `.sn-sidebar.open{transform:none}` / `.mobile-menu{display:grid}`）+ @850 块内 `not.toMatch(/\.sn-sidebar\.open/)` 反向锁。复跑自证：变异后 @900 含 `.open` = **False**、变异后 @850 反向锁命中 = **True** ⇒ 新锁能捕获档位移动。
  5. **4 处文档「L54–L57 均为 media=[]」表述瑕疵（成立，已改）**：准确事实 = **L54–L56 是后置顶层 refinement 块（`media=[]`）、L57 是独立 `@media(max-width:900px)` 包裹**（抽屉档）。已同步 `frontend/src/shell/shell.css` 头注释、`frontend/src/AGENTS.md` 层叠纪律、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §壳形态、`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md` §V9-B2 四处。
  6. **reviewer 应修 8「shell.css 注释里的 AppShell.tsx 行号应为 L60 而非 L71」不成立**：`grep "AppShell.tsx L" frontend/src` → **0 命中**，shell.css 内不存在该行号引用，属误报，未改动。
  7. **新增工程偏离 P-3（fail loud）**：demo `.content` 的 @1150 `padding:24px` / @900 `padding:22px 18px 80px` 阶梯**未复刻**，本批只落桌面生效档。理由：页级容器 padding 与各页内部栅格耦合，逐页收敛属 V9-B3~B6 范围，本批扩面会越界（Rule 3）。
  8. **仓根 `sentinel-v9.html` 为错源（不删除，仅标注）**：实测 `-rw-r--r-- 192663B / wc -l 2399`，且 `grep -o "236px" | wc -l` = **3**、`grep -o "232px" | wc -l` = **0**、`grep -c "grid-template-columns:236px"` = 1 —— 与 zip 内 demo（222630B / 404 换行、`232px` ×3）**不是同一文件**。该文件已在 `.gitignore:197` 忽略（不入库），但本机仍存在，后续按行取证一律以 `docs/sentinel-v9-linked-demo.zip` 解包结果为准，勿引用仓根该文件。
  9. **F5 P2 遗留两项复验**：① `.sn-subtabs` **确认非 sticky** —— 全仓检索「subtabs + 吸顶/sticky」仅命中「60px **sticky topbar** + 二级导航条 sn-subtabs」（描述 topbar）与「bandnav **吸顶**圆条退役」（历史叙述），无任何把 `.sn-subtabs` 说成吸顶的表述，无需改动；② `shell.css` 的 `.subbar` **确认为本批引入的死选择器并已删除** —— `git grep -n subbar HEAD -- frontend/src` → **0 命中**（HEAD 全仓不存在该类），工作区仅 `shell.css` 两处 paper 主题覆写（`.subbar{border-radius:0}`、`.subbar .mode-btn[aria-pressed]`）+ 一处注释，`frontend/` 全域（排除 node_modules/dist）无任何 `className="subbar"` 消费者；真实第二条吸顶检索条类名为 `controlbar controlbar-search`（[FeedControls.tsx:113](frontend/src/components/sentinel/feed/FeedControls.tsx#L113)），注释已改为该类名。
  10. **四门在 9 处修复后复跑**：`npx tsc --noEmit` exit 0；`npx vitest run` 全量通过（详见本条末「复核后复跑」）；`npx vite build --logLevel error` 通过；`python3 scripts/generate_meta.py --check` OK（本批无后端改动）。
  - **教训固化（新增）**: ③ reviewer 只看了注释悬空、没发现规则被物理删除 —— **文档一致性检查不能替代 diff 检查**，重写样式文件必须 `git diff` 逐条确认删除行；④ 断言「某档位内含/不含某声明」必须先切 `@media` 块再块内匹配，且新锁必须跑变异实验自证能变红。
- **复核后复跑（三次更正 9 处编辑后，命令原文 + 结果）**:
  1. `cd frontend && npx tsc --noEmit` → exit 0，0 错误；
  2. `cd frontend && npx vitest run src/routes/__tests__/nav4_shell.test.tsx src/shell/AppShell.test.tsx src/components/PageLayout.test.tsx` → **3 files / 94 tests passed**；随后全量 `npx vitest run` → **Test Files 114 passed (114) / Tests 776 passed (776)**，0 失败 0 跳过；
  3. `cd frontend && npx vite build --logLevel error >/tmp/v9build.log 2>&1; echo $?` → **BUILD_EXIT=0**，日志内 error/failed 0 行（首跑用 `${PIPESTATUS[0]}` 取值失败 —— zsh 数组 1-indexed 且变量名为 `$pipestatus`，打印为空，已改用无管道写法重取），`du -sh dist` = **1.8M**；
  4. `python3 scripts/generate_meta.py --check` → ARCHITECTURE.md 与 AGENTS.md 数字/版本一致性全 OK。
- **F5 独立复核（本批收口前置）**: 报告 = [`reviews/V9-B2.md`](reviews/V9-B2.md)。三轮复核全记录（第一轮 = 主会话 stale-stack 解析器，唯一错源；第二轮 = 外部 reviewer，带回 236/72/1500 方向；第三轮 = 无上下文只读 reviewer，视角限定「CSS 层叠数值正确性」，结论**部分成立** → 6 项修复 / 1 项登记不修 / 1 项驳斥）。含 demo @1440 层叠基线双解析器互验（`TOTAL RULES: 846` 一致，673/699 生效总数口径差异已显式记录）、`/tmp/v9lock_mut.py` 变异实验表（新锁对档位移动与规则删除两类回归均变红，旧松散锁均捕获不到）、以及 reviewer **漏判**的两项自查（`.tool-main` 物理误删、`.subbar` 死选择器）。复核纪律据此升级：后续批次必须双视角 —— ① 层叠数值第三方复算；② `git diff` 删除行审计。
- **Rule 12 fail loud（本批未做 / 缺口）**:
  0. **`sn-lg/sn-md/sn-sm` 三档 Tailwind screens 消费者为 0** —— 本轮用 Grep 工具（非 shell `grep --include`，后者在 zsh 下因 glob 未加引号而静默失败）确证 `frontend/src/` 内 `sn-(lg|md|sm):` **零匹配**；登记为 V9-B3~B6 预留，非本批生效配置。
  0b. ~~内容宽放宽的下游不一致~~ —— **已随二次更正收口**：`--shell-w` 回到 1240px 后，`sentinel.css:65 .layout` 与 `:257 .endnote` 的硬编码 `1240px` 改为 `var(--shell-w)`，壳宽与内层容器同源，不再各写各的。仍遗留 `pages.css:14 .ed-wrap` 硬编码 1240px —— **有意工程偏离**：编辑部域故意不与壳宽耦合（留待 V9-B5 判定）。
  0c. ~~@560 档 topbar 60px 未复刻~~ —— **已作废**：二次更正后 60px 即桌面生效值（demo 顶层 refinement，非手机档）。工程偏离改为 P-2：demo 靠隐藏 `.notification` 保住 60px 单行，本机壳改为 **@560 隐藏 `.clock` + `.cmdbar` 弹性收缩**，不复刻 demo 的换行行为。
  0d. **`.sidebar.open` 断点上移（P-1）**：demo 只在 `@850` 定义 `.sidebar.open{transform:translateX(0)}`，但抽屉 off-canvas 生效于 `≤900px` → demo 自身在 **851~900px 区间「关得上、开不了」**。本机壳把 `.sn-sidebar.open` 上移到 `@900` 块内，属**修 demo 缺陷**的有意偏离。
  1. **浏览器首屏视觉未验证** —— 内置 browser guest 不可用（`Browser guest is not ready.`），232px 侧栏、60px 单行 topbar、吸顶堆叠与暖纸+lime 观感目前只有 CSS 层叠复算与源码正则断言，**无像素级取证**；V9-B3 首屏开工时补做（需覆盖 ≤900 抽屉开合与 560px 单行表现）。
  2. demo `.userrow`（Sec Commander 身份卡）**不实现**：单机无身份体系、无对应数据源（附件覆盖但项目不适用的项）。
  3. demo `.mobile-bottom`（顶层 `display:none`，**@900 起** `display:flex` 的底部导航）**本批未做**，一级导航可达性改由 topbar 汉堡抽屉 + `.sn-scrim` 遮罩接管；若要底部 tab 形态需 owner 再裁决。
  4. Tailwind 颜色别名（`bg-lime` / `surface-inverse`）**暂缓注册**：grep 证实壳层 tsx 零消费者，按 Rule 2 不做投机配置，首个消费者出现再 additive 注册（`screens` 三项已注册）。
  5. 主题按钮 4 态 vs demo 3 图标：`tb-sun` 在 `light` 与 `system`（jsdom/解析态）下均显示，system 意图属纯装饰偏差，已在 `MenuNav.tsx` 注释说明；四态轮换与 aria-label 链不变。
  6. **可感知行为删除**：`bandnav-collapsed` 用户偏好不再读写、不迁移（旧值残留 localStorage 无副作用）。
  7. **未扩面的硬编码遗留**（留待 V9-B3~B6 按页收敛，本批不动以免越界）：`index.css:65` 孤立「报头 masthead」注释、`index.css:266-277`、`primitives.css:98`、`pages.css:88-108`、`types/index.ts:220-245 categoryColor()`、`index.html:26`、`settings-shell.css` 平行 `--sn-radius-*` 令牌源。
  8. **两附件按 owner 指示不随本批 commit**（`docs/SENTINEL_V9_产品设计PRD_实现版.md` + `docs/sentinel-v9-linked-demo.zip` 保持 untracked）—— 后果显式记录：`frontend/src/AGENTS.md` 硬规则 0、本文 §设计源、`reviews/V9-B2.md` 的复现命令均引用该两路径，**他人 clone 后无法复跑 demo 层叠取证**（脚本在 `/tmp`，附件不在仓）。若要恢复可复现性，需 owner 放行附件入库或改挂 `docs/sentinel-v9/` 子目录。
## [DEV-0469] v0.9.0 工具面开放：AGENT_ENGINE_TOOLS 实名白名单生效（无代码改动）

- **时间**: 2026-12-02
- **类型**: 运行态配置（**无代码改动、无版本 bump**；`backend/version.py` 仍 0.8.12）
- **触发**: owner 指令「请开放 AGENT_ENGINE_TOOLS」。
- **配置（`.env`，gitignored，0600）**: 追加 `AGENT_ENGINE_TOOLS=read,write,edit,find,grep,ls,bash,builtin_fetch`。
  1. **实名依据**：pi SDK `pi-coding-agent/dist/core/tools/` 实测工具为 `bash/edit/find/grep/ls/powershell/read/write`；PI_SCOPE 早期示例写的 `glob` 在 SDK 中不存在，按实名改用 `find`/`ls`（Rule 7 显式记录，已在 PI_SCOPE §1 B3 更正）。
  2. `builtin_fetch` 另受第二道闸约束：`data/agent-engine/agent/tools-registry.json` 已物化 3 个只读端点（`hotspots.list` / `interest.weights` / `knowledge.items`）。
- **验证（复跑命令）**:
  1. 重启后端后 `curl -s http://127.0.0.1:8000/api/agent-engine/status` → `running=true, pid=15690, token_configured=true`；
  2. `log_tail` 引擎启动行实测：`[agent-engine] listening on http://127.0.0.1:3211 (version 0.1.0, …, tools read,write,edit,find,grep,ls,bash,builtin_fetch, fetch endpoints 3)`；
  3. `/api/health` → `status=ok`，调度器 56 jobs。
- **约束不变（B1~B4）**: 路径读写仍限 `AGENT_ENGINE_ALLOWED_PATHS=workspace/,llm-wiki-2.0/`（`backend/` / `agent-engine/` 由 protectedPaths 硬拒）；bash 仍过 `command_guard` 12 键 deny 规则；全工具入 `gateway-audit.jsonl`、写操作前快照入 `tool-snapshots/`；删除该 env 即回零工具。
- **Rule 12 fail loud**:
  1. **未做线上真实写操作取证**：写快照还原证据仍为隔离库演练 B4；首次真实写任务的审计/快照落盘待后续 run 复核。
  2. **未跑 LLM 端到端会话**：工具暴露以引擎自身启动行 + `/status` 为准，未以真实 prompt 触发工具调用（需 provider 联网）。
- **收口判定**: 配置已生效；`.env.example` / `docs/v0.9.0/V0.9.0_PI_SCOPE.md`（B3 + §3）/ 权威 PRD §4 V2 披露 / CHANGELOG 同步。
- **F5 复核（`reviews/B-v0.9.0-tools.md`）**: 无上下文只读 reviewer **5/5 成立**（运行态生效 / 工具实名 / 约束未放宽 / 文档同步 / 无代码与默认值改动），无不成立、无无法判定；真实 prompt 与线上写快照取证与 DEV-0469 自述缺口一致。
## [DEV-0468] v0.9.0 V2 线上闭环：5 条真实 run + 回执 100%（owner 配置 token/allowlist，无代码改动）

- **时间**: 2026-12-02
- **类型**: 运行态验证与数据维护（**无代码改动、无版本 bump**；`backend/version.py` 仍 0.8.12）
- **触发**: owner 指令「请帮我配置 AGENT_ENGINE_TOKEN 和 AGENT_ENGINE_ALLOWED_PATHS」+ AskUserQuestion 选择「驱动 5 条真实 run（推荐）」。
- **配置（`.env`，gitignored，0600；token 值不打印）**:
  1. `AGENT_ENGINE_TOKEN`：64 hex（`openssl rand -hex 32`）；
  2. `AGENT_ENGINE_ALLOWED_PATHS=workspace/,llm-wiki-2.0/` —— 实测物化 `tool-policy.json` `allowedPaths=[workspace,llm-wiki-2.0]`、`rejectedAllowedPaths=[]`；`backend/` / `agent-engine/` 被 `protectedPaths` 硬拒，故 `backend/config/*_skills` 不可授权（skill 读由后端 `skills.py` 注入，不受影响，见 PI_SCOPE §3）；
  3. 重启后端后 `/api/agent-engine/status` = `running=true, token_configured=true`；`/api/agent-engine/health` = `{"status":"ok","version":"0.1.0","sdkVersion":"1.7.0"}`。
- **执行与证据（真库 `backend/hotspot.db`）**:
  1. 经产品 API 链创建 1 条 judgment（`GTYVLOVVJ5PVDH2EEXVQJOETRC`，published）+ 5 个 action（`_insert_planned` → approve → start，`protocol=pi, trigger_source=system`）→ 5 个 queued run；`run_auto_execute_tick` 两轮（batch=3 + 2）全部 `execute_and_settle` 收口。
  2. 5 个 run 全部 `succeeded / outcome=done / executor=pi`：`run_JW6MSCHS6XMQN7WRKE5Z7KBWFK`、`run_64MWKEZ2DGZY52WLW6YPLP7G4F`、`run_IOYR67ULL6VFV6B5BNWN6KKRSN`、`run_LAMDCS27OHU4NTCTPOHICSNS4B`、`run_43PA5MR25ATZUXUS4KT72DCF4J`。
  3. artifact 5/5（`v1_artifacts`，kind=report，`content_ref` 指向 `backend/data/run_artifacts/run_<id>.md`，194 bytes，文件实存）；receipt 5/5（`v1_run_receipts`，`outcome=done, executor=pi`）。
  4. KPI `kpi_service.run_receipt_stats(7)` = `{'window_days':7,'auto_run_7d':5,'pi_executed_7d':5,'runs_7d':5,'with_artifact':5,'with_receipt':5,'receipt_rate':1.0,'queued_over_24h':0}`。
  5. 表行数复核：`v1_case_judgments` 5 / `v1_case_actions` 9 / `v1_runs` 9（succeeded 8 / failed 1）/ `v1_artifacts` 8 / `v1_run_receipts` 5。
- **Rule 12 fail loud（如实披露）**:
  1. **5 条 live run 为只读 plan**：plan 命令为 `python3 -c 'print(...)'`，由 `execution_runner.execute_plan`（sandbox 子进程）执行，stdout 直接成为 artifact 正文 —— 证明的是「queued→claim→执行→artifact→receipt→KPI」闭环，**不是引擎工具面写操作**；写快照还原证据仍为隔离库演练（B4），不以 live 冒充。
  2. `AGENT_ENGINE_TOOLS` 仍默认 `none`：引擎子进程虽 `running=true`，实际工具暴露为零；live 写快照需 owner 显式配置工具白名单（`AGENT_ENGINE_TOOLS` 非 none 且 tools-registry 端点白名单非空）。
  3. token 明文存 `.env`（0600，gitignored）；值未写入任何日志/文档/命令输出。
- **收口判定**: V2 线上退出条件达成（`auto_run_7d=5 ≥ 5`、`receipt_rate=100%`、`queued>24h=0`），与隔离库演练 `drill_v090_v2.py` 25/25 互为印证。
- **F5 复核（`reviews/B-v0.9.0-final.md`）**: 无上下文只读 reviewer 逐项复算 **12/12 成立**（A1~A7 V2 live 证据 / B V1 积压 50/439 / C V3 drill ok / D V4 组件 / E V5 DMG 产物 / F 本批仅文档）；无不成立项、无无法判定项。留意项：V3 转化率随 7 日窗口滑动现为 `79/1248 = 6.33%`（结论不变）。
## [DEV-0467] v0.9.0 运行态核验：V1 真库 sweep + V2/V3 演练复跑（无代码改动）

- **时间**: 2026-12-02
- **类型**: 运行态验证与数据维护（**无代码改动、无版本 bump**；`backend/version.py` 仍 0.8.12）
- **触发**: goal 完成审计 — 复核 V1/V2/V3 退出条件在**真库**的当前值，而非沿用批次收口时的历史快照。
- **执行与证据**:
  1. **V1 draft 积压**：`.venv/bin/python3 -c "from backend.scheduler.jobs.maintenance import _run_intel_backlog_sweep; print(_run_intel_backlog_sweep())"` → `{'scanned':260,'confirmed':0,'archived':0,'archived_overflow':210,'queue_cap':50,'failed':0,'draft_before':260,'draft_remaining':50,'total_intel':439,'backlog_rate':0.1139,...}`；复查 `intel_items` = draft 50 / confirmed 92 / archived 292 / rejected 5 → **50/439 = 11.39% < 30%** ✅
  2. **V1 boost 真生效**：真库 24h confirmed `pool=76`；`_rank_by_interest` stats = `{'boost_applied': 76, 'boost_uniform': 0, 'key_miss': 0}`，`ordering_changed=True` ✅；`advice_service.active_suppression(intel_ref)` 对 `advice_suppressions` 首行返回非 None（回读生效）✅
  3. **V3**：`.venv/bin/python3 scripts/drill_v3.py --json` → `ok: true`（转化率 `79/1139 = 6.9359%` / 周增量 79 且 `source_intel_id` 79 / 溯源 `79/79` / 台账 0 不一致 / adoption 1 条 0 悬空）✅
  4. **V2**：`.venv/bin/python3 scripts/drill_v090_v2.py` → **25/25 PASS**（5 run succeeded / artifact 5/5 / receipt 5/5 / `auto_run_7d>=5` / `receipt_rate=100%` / 无 queued>24h / 幂等）；真库只读基线 `runs_7d=0, auto_run_7d=0, receipts=0`。
- **Rule 12 fail loud**:
  1. **V2 线上退出条件未达成**：真库 0 auto run / 0 receipt；需 owner 重启后端装载 `run_auto_execute_tick` + 提供 `AGENT_ENGINE_TOKEN` + 真实 approved run 自然累积，**不以隔离库演练数字冒充线上达成**。
  2. 本次 sweep 在真库归档 210 条低分 draft（`queue_overflow`，非删除；源 `hotspots` 可复查），draft 队列上限 50 为设计值。
  3. **后端启动事实**：2026-12-02 23:31 已用新代码启动后端（`/api/health` = ok，56 jobs，含 `run_auto_execute_tick` / `intel_backlog_sweep` / `knowledge_intake` / `advice_auto_tick`）；本次 sweep 为直接调用函数，非 job 触发。V2 线上 `auto_run_7d` 仍为 0（无真实 approved run，且缺 `AGENT_ENGINE_TOKEN`）。
- **收口判定**: V1/V3 退出条件真库复核通过；V2 仅剩线上累积（owner 前置）；V4/V5 已收口。
## [DEV-0466] v0.9.0 V5: Mac DMG 分发 — Electron 壳 + 内嵌后端（PyInstaller onedir / 首启引导 / hdiutil）

- **时间**: 2026-12-02
- **类型**: 新增桌面分发层（`desktop/` + 2 个构建脚本）+ 构建依赖登记；**无 backend 业务代码改动、无版本 bump**（`backend/version.py` 仍 0.8.12）
- **关联模块**: desktop:electron（main / preload / setup）· desktop:launcher（PyInstaller 入口）· scripts:build_v5_backend / build_v5_dmg · backend:requirements-dev · docs:权威PRD / CHANGELOG
- **关联文件**: `desktop/main.js`（新增）/ `desktop/preload.js` / `desktop/setup.html` / `desktop/setup.js` / `desktop/launcher.py` / `desktop/package.json` / `desktop/package-lock.json` / `desktop/.gitignore` / `scripts/build_v5_backend.sh` / `scripts/build_v5_dmg.sh` / `backend/requirements-dev.txt` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4 V5 / `docs/CHANGELOG.md`
- **触发**: v0.9.0 goal V5（owner 2026-12-02「启动 Mac DMG 交付形态（Electron 壳 + 内嵌后端）」）+ PRD R14「V5 开工前做打包可行性核验，不可行即回报」。
- **实现要点**:

| # | 内容 | 关键决策 / 偏差（Rule 7 显式记录） |
|---|------|-----------------------------------|
| 壳 | Electron 45.6.0 主进程：首启 `setup.html`（token/proxy，可跳过）→ spawn 内嵌后端 → 健康检查 → 开主窗；菜单含首启配置/数据目录/后端日志；单实例锁；退出 SIGTERM→5s SIGKILL | 数据根 = `app.getPath('userData')`（`~/Library/Application Support/Hotspot`），可用 `HOTSPOT_DESKTOP_DATA_DIR` / `HOTSPOT_DESKTOP_CONFIG` 覆盖（冒烟与运维） |
| 同源 | Electron 内置 http server（127.0.0.1:8790）提供 `frontend/dist`，SPA 深链回退 index；`/api` `/mcp` 反代到后端 127.0.0.1:8791（pipe，含 SSE） | **偏差①**：不改后端加 StaticFiles/CORS（外科手术式），同源反代让前端相对路径零改动 |
| 后端 | `desktop/launcher.py`（uvicorn 单 worker）+ `scripts/build_v5_backend.sh`：PyInstaller 6.22 onedir，`--collect-submodules backend/uvicorn/apscheduler` + **显式 `--add-data`**（migrations / backend/config / 仓库 config / compliance / retention），产物 **285MB** | **偏差②**：onedir 结构为 `backend-dist/hotspot-backend/hotspot-backend`；主进程先探测开发产物、再回落 `resources/backend/...`（`electron .` 在部分启动方式下 `app.isPackaged=true`，不能只靠它分支）；**F5 回改**：`--collect-data backend` 曾把 `hotspot.db`(129M)+`hotspot-warm.db`(113M)+`logs/`(152M) 打进包 → 改显式清单 + 出包泄漏闸（`*.db`/`*.log` 即失败） |
| 数据 | 首次启动：userData 下空 SQLite 自动跑 migration 001-149（实测 2.45MB）；wiki 目录自动建 `items/concepts/digest/sources/schema` | 离线（proxy=off、无 token）首启不崩：采集源失败仅日志；引擎 fail-closed 由 V4 运行态卡红字呈现 |
| DMG | `scripts/build_v5_dmg.sh`：前端 build → 后端冻结 → `electron-builder --mac --dir` → `hdiutil create -format UDZO`，产物 **255MB** | **偏差③**：electron-builder 的 `dmg` target 会拉取外网 dmgbuild-bundle，本机无输出挂起 → 改 `--dir` + macOS 原生 hdiutil（等价产物）；**偏差④**：npm 12 默认拦截 install scripts（Electron 二进制未下载）→ `npm install-scripts approve electron` + `node node_modules/electron/install.js`（`ELECTRON_MIRROR` 国内镜像）；`package.json` 写入 `allowScripts` 固定该批准；**偏差⑤**：`ELECTRON_MIRROR` 在构建脚本默认国内镜像（GitHub releases 在本机 600s 超时），可用 env 覆盖 |

- **验证（门禁，附复跑命令）**:
  1. **冻结后端**: `bash scripts/build_v5_backend.sh` → **285MB**；`_internal/` 含 migrations / backend/config / `config/llm.yaml` / `data/compliance` / `scripts/retention.json`；出包闸确认无 `*.db` / `*.log`。
  2. **打包 .app 冷启动**（空数据目录 `/tmp/v5pkg2`，产物 `desktop/release/mac-arm64/Hotspot.app`）：`/api/health` → `status=ok`（db ok，空库自动迁移）；`http://127.0.0.1:8790/` → 200；`/work` → index.html（SPA 回退）；`/api/agent-engine/status` → `running=false, token_configured=false`；离线采集失败仅写入 `backend.log`，进程不崩。
  3. **DMG**: `desktop/release/Hotspot-0.9.0.dmg` **255MB**；`hdiutil attach -readonly` 挂载成功，含 `Hotspot.app/Contents/Resources/{web,backend}`。
  4. **业务回归**: 本批未改 backend 业务代码；沿用 V4 全量 `pytest 4,956 passed / 5 skipped`、`vitest 768 passed`、`generate_meta --check` OK。
- **Rule 12 fail loud（未验证/未达成，逐项披露）**:
  1. **未签名/未公证**：干净 macOS 双击安装可能被 Gatekeeper 拦截；「干净机双击」出口条件需 owner 在目标机验收，本批只证产物存在与本地冷启动。
  2. **联网全链未验证**：本机离线，「采集→知识 intake→run」需 owner 配置 token/proxy 后在目标机执行。
  3. **token 明文落盘**：`desktop-config.json`（0600）；后续可接 `safeStorage`。
  4. **体积**：DMG 255MB / .app 579MB（后端 285MB 未裁剪）。
  5. **无自动化测试**：Electron 主进程以真实冷启动冒烟取证（静态/健康/反代/深链），未建 Electron 测试框架。
  6. **crawl4ai/playwright 浏览器未打包**：依赖 Chromium 的源报 `FileNotFoundError` 后降级（不崩）；全源采集需构建机装 playwright 浏览器后重打包。
- **F5 复核（`reviews/B-V5.md`）**: A/B/C 成立、D 无法判定（pytest 全量未由 reviewer 重跑）、E 不成立（工作树无关未跟踪产物，不随本批提交）；**不成立 1 = 冻结包夹带开发库/日志**（`--collect-data` 把 129M+113M DB 与 152M logs 打进 `_internal`）→ 已改显式 `--add-data` + 出包泄漏闸，冻结包 729MB→285MB、DMG 344MB→255MB，冷启动复测通过。
- **收口判定**: V5 代码态与本地构建/冷启动已达成；F5 唯一实质问题（数据夹带）已回改并复测；签名与干净机验收归 owner。
## [DEV-0465] v0.9.0 V4: 呈现层 — 静默失败逐条可见 + feedback 死域回收（运行态卡 / summary_mode / migration 148/149）

- **时间**: 2026-12-02
- **类型**: core 内功能（backend:api · backend:services · backend:repository · frontend:settings/feed/knowledge）+ 2 个 migration + 死域删除 + 单测；**无版本 bump**（`backend/version.py` 仍 0.8.12，v0.9.0 未发版）
- **关联模块**: backend:api（agent_engine_api / _registry_extensions）· backend:services（digest_service / hub_stats_service / profile_service）· backend:repository（digest_repo / migrations / retention.json）· backend:extensions · frontend:api（settings/core / knowledge）· frontend:components（settings/RuntimeVisibilityCard / settings/FeatureGatesCard / settings/SettingsPage / secnews/feed/DigestCard / knowledge/KnowledgeHubPage）· frontend:i18n · docs:权威PRD / CHANGELOG / ROUTE_REGISTRY
- **关联文件**: `frontend/src/components/settings/RuntimeVisibilityCard.tsx`（新增）+ `.test.tsx`（新增 5 例） / `frontend/src/components/settings/{SettingsPage,FeatureGatesCard}.tsx`（挂载 + 第 10 键描述） / `frontend/src/components/settings/FeatureGatesCard.test.tsx`（9→10 键） / `frontend/src/api/settings/core.ts`（`AgentEngineStatus` + `getAgentEngineStatus`） / `backend/api/agent_engine_api.py`（`/status` 扩 `gate_enabled` / `pi_executor_enabled`） / `frontend/src/components/secnews/feed/DigestCard.tsx` + `.test.tsx`（新增 5 例） / `frontend/src/api/knowledge.ts`（`Digest.summary_mode`） / `frontend/src/lib/i18n/messages.{zh-CN,en-US}.ts`（各 +3 键） / `backend/services/digest_service.py`（`_summarize_with_llm` → `(md, mode)`） / `backend/repository/digest_repo.py`（`summary_mode` upsert） / `backend/repository/migrations/{148_digests_summary_mode,149_drop_feedback_domain}.sql`（新增） / `backend/services/hub_stats_service.py`（`_wiki_mainline_counts` + 3 键） / `frontend/src/components/knowledge/KnowledgeHubPage.tsx` + `.test.tsx` / `backend/tests/test_hub_stats.py`（+1 例） / 删除 `backend/api/feedback_api.py` · `backend/services/{feedback_service,user_memory_service}.py` · `backend/repository/{feedback_repo,user_memory_repo}.py` · `backend/tests/test_feedback_{api,service,analyzer}.py` / `backend/api/_registry_extensions.py` · `backend/extensions/__init__.py` · `backend/services/profile_service.py`（删 `record_feedback`） · `backend/tests/test_feature_gates.py` · `scripts/retention.json` / `frontend/src/routes/ROUTE_REGISTRY.md`
- **触发**: v0.9.0 goal V4 内核（`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §3.6 判定纪律：降级/未启用必须在界面或 `observability_alerts` 留可读痕迹；只写日志与控制面 API 不算可见）+ §4 V4-1~V4-5。
- **实现要点**:

| # | 内容 | 关键决策 / 偏差（Rule 7 显式记录） |
|---|------|-----------------------------------|
| V4-1 | 三菜单职责复核：`frontend/src/shell/menuOf.ts` 的 `LAYER_DEFS`（资讯/工作台/设置）+ `menuOf()` 归属 + bandnav（data 3 / work 5 / settings 2）已满足职责划分；首页经 `useRealtimeInvalidation`（10s 节流）+ 主列 3s 防抖重拉 | **只读复核，无代码改动**：v0.8.11 R4 已收口 NAV3，本批不重复重构；未新增一级入口/新壳 |
| V4-2 | `/settings` → 通用 → `RuntimeVisibilityCard`：调 `GET /api/agent-engine/status`，展示 `running / token_configured / entry_exists / last_error / pid`；**未运行红字**优先 `last_error`，缺失时按 `token_configured=false` → 「AGENT_ENGINE_TOKEN 未配置（fail-closed 拒绝 spawn）」、`entry_exists=false` → 产物缺失；gate 关闭（路由 404）单独红字「控制面未注册」；同卡并列 `agent_engine` gate 与 `pi_executor_enabled` 并注明「同时为真才实际执行」 | **偏差①**：gate 关闭时控制面路由本身不注册（404），卡片以 404 分支表达「未注册」而非依赖 200 快照；`FeatureGatesCard.GATE_DESCS` 补第 10 键 `agent_engine`（此前 9 键 → 该 gate 在 UI 完全不可见） |
| V4-3 | `summary_mode` 全链路：`_summarize_with_llm` 返回 `(md, mode)`（`llm/no_input/llm_unavailable/llm_failed`）→ migration 148 加列 → `digest_repo.add` upsert → API 原样返回 → `Digest.summary_mode` → `DigestCard` 按 mode 显示具体原因（历史行 null 回退 `feed.digest_no_llm`）；zh/en 各 +3 键 | 空结果（LLM 返回 `""`）归 `llm_failed`，不单列 `llm_empty`（避免枚举膨胀；前端文案覆盖「失败或返回空」） |
| V4-4 | feedback 死域回收：前端零调用 + `feedback_events`/`user_memory` 均 0 行 → 删 `feedback_api/service/repo` + `profile_service.record_feedback`（及 `SIGNAL_LIKE/DISLIKE`）+ 同消费者链的 `user_memory_service/repo` + 3 个测试；migration 149 DROP 两表；`retention.json` 两条台账删除；`test_feature_gates.py` 移除 `/api/feedback/profile` 期望 | **选删除而非前端接线**：V4 是呈现层批次，接线会新增交互面与产品决策；`attention_events` **保留**（`api/knowledge.ts` → AttentionHeatmap 有前端调用）。**偏差②**：`profile_service` 保留（`personal_profile` 仍有 mcp_adapters/secnews_dashboard 读取方 + `profile_decay` job），仅删反馈专属写函数 |
| 静默 #5 | `hub_stats()` 补 `knowledge_mainline_md / wiki_md_total / mainline_ratio`（只读扫 `resolve_wiki_root()/items`，分子 `knowledge_*.md`，分母 `items/*.md`）；`/knowledge/khub` 速览卡上屏「知识主线占比」+ `knowledge_ N / md M` | 实测 `77 / 4,995 = 1.54%`（2026-12-02；V3 intake 上线后主线从 3 篇增至 77 篇）；7 日滚动口径仍以 §4 V3 为准，本卡展示**存量占比**，两者不混用 |
| V4-5 | SSE 端到端复核：`v1_outbox` 693 行；`GET /api/events?last_id=N` 重放（`api/events.py`）；前端 `useSSE`/`useRealtimeInvalidation` + 4 处生产消费（SentinelHomePage / SentinelGraphPage / ActionCommandConsole / v1 hooks）；`test_c11_outbox_and_aggregate.py` 覆盖 | **判断为 v1.0 C11 已交付**，本批只复核不新写；P2 不产生新代码 |

- **验证（门禁，附复跑命令）**:
  1. **前端**: `cd frontend && npx tsc --noEmit` OK；`npx vitest run` → **114 文件 / 768 passed**；`npx vite build --logLevel error` OK。新增 `RuntimeVisibilityCard.test.tsx` 5 例（运行中/ token 缺失无 last_error / last_error 优先 / gate 404 / 运行时 gate 关）；`DigestCard.test.tsx` 5 例（llm 不告警 + 3 mode + null 回退）；`FeatureGatesCard` 10 键；`KnowledgeHubPage` 断言 `1.54%` + `knowledge_ 77 / md 4995`。
  2. **后端定向**: `.venv/bin/python3 -m pytest backend/tests/test_feature_gates.py backend/tests/test_profile_service.py backend/tests/test_agent_engine.py backend/tests/test_digest_narrative_p063.py backend/tests/test_digest_service.py backend/tests/test_repo_write_guard.py -q` → **197 passed**；`test_hub_stats.py` → **4 passed**。
  3. **后端全量**: `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` → **4,956 passed / 5 skipped / 0 failed**（562.48s，二次回归）。首轮全量 4,955 passed / 5 skipped / **1 failed**：`test_db_diet.py::test_retention_json_covers_all_physical_tables` 报 `v1_run_receipts` 未登记（V2 migration 146 遗留）→ 本批在 `scripts/retention.json` 补登记后 `test_db_diet.py` 11 passed，二次全量转绿。
  4. **架构门**: `python3 scripts/generate_meta.py --fix && --check` → OK（jobs 56 / collectors 19 / routers **93** / services **147** / core_routers 73）。
  5. **删除取证**: `sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*) FROM feedback_events; SELECT COUNT(*) FROM user_memory;"` → 0 / 0（删除前）；`grep -rn "feedback_api\|user_memory_service\|user_memory_repo" backend` → 仅 migration/注释。
- **Rule 12 fail loud（跳过/未做项，逐项披露）**:
  1. **迁移落库轨迹（冒烟副作用，如实披露）**：本批用 `TestClient(app)` 做运行态冒烟时，应用启动迁移器把 **147/148/149 应用到本地库**（`schema_version` 现为 `149_drop_feedback_domain`）。注意 `digests` 表实际位于 **WARM 库**（`backend/hotspot-warm.db`，38 行），SQLite 非限定名解析使 `ALTER TABLE digests` 落到 `warm.digests` — 已实测该表 `summary_md/summary_mode/last_read_at` 三列齐备；`feedback_events` / `user_memory` 已从 HOT 主库 DROP（删前各 0 行）。运行中的旧后端进程仍加载旧代码，需 owner 重启以装载本批 API/UI。
  2. **`secnews_dashboard` 的 `get_profile` boost 路径**在 feedback 删除后无写入方（`personal_profile` 实测 0 行 → boost 恒 0，回退基础排序）；行为信号主路径由 `interest_engine`（`/api/interest/*`，17 条 signals）承担，本批不迁移。
  3. **V4-5 未新增端到端测试**：以既有 `test_c11_outbox_and_aggregate.py` + 前端 `useSSE.test.ts` 为证据；真实浏览器断线重连未在本批演练。
  4. **`RuntimeVisibilityCard` 仅在「通用」区**：未在 overview 首屏重复展示，避免双取数；若 owner 要求首屏可见，需另开任务。
- **F5 复核（`reviews/B-V4.md`）**: A/B/C/D/F、V4-1/V4-5、架构数字（93/147/56/146）与 1.54%（实测 77/4995）均**成立**；**不成立 1** = Vitest 文档 767 vs 实测 768（本会话 21:58 为卡片补 1 例测试后未重跑全量所致）→ 已修正 PRD/CHANGELOG/DEV_LOG 为 768；**无法判定 2** = ① 全量 pytest 未由 reviewer 重跑（本批二次全量 `4956 passed / 5 skipped` 输出在案）；② 删除前 0 行因表已 DROP 不可复算（删除前 `SELECT COUNT(*)` 实测 0/0 输出在案）。
- **收口判定**: V4 代码态与门禁全绿；F5 复核唯一不成立项（文档计数）已回改。
## [DEV-0464] v0.9.0 V3: 知识主线调度化 + 四轴收敛 + 死表清理（knowledge_intake job / 候选分页 / migration 147）

- **时间**: 2026-12-02
- **类型**: core 内功能（backend:services · backend:scheduler · backend:repository · backend:api）+ 1 个新 job + migration 147 + 清理/演练/补量脚本 + 单测；**无版本 bump**（`backend/version.py` 仍 0.8.12，v0.9.0 未发版）
- **关联模块**: backend:services（knowledge_intake_service / source_pipeline 注释）· backend:scheduler（maintenance / jobs.__init__ / scheduler / collect）· backend:repository（hotspot_repo / security_repo / migrations）· backend:api（security）· scripts（drill_v3 / cleanup_v3_dead_tables / backfill_intel_extraction / backfill_knowledge_intake / dump_schema / retention.json）· docs:权威PRD / CHANGELOG / SECURITY_KNOWLEDGE_GRAPH · 各 AGENTS.md 锚点
- **关联文件**: `backend/services/knowledge_intake_service.py`（`list_intake_candidates` 分页重写 / `_repair_loose_json` / `_parse_output` 三级解析） / `backend/scheduler/jobs/maintenance.py`（`knowledge_intake_job` + loguru `{}` 占位修正） / `backend/scheduler/jobs/{__init__,collect}.py` + `backend/scheduler/scheduler.py` + `backend/extensions/__init__.py`（删 `v1_signal_intake_tick`） / `backend/services/{v1_signal_bridge,v1_ingest_bridge}.py`（删除） / `backend/repository/migrations/147_drop_dead_tables.sql`（新增） / `backend/api/security.py` + `backend/repository/security_repo.py`（删 taxonomy 读接口） / `backend/repository/hotspot_repo.py`（删 `favorites_snapshot` DELETE） / `scripts/{drill_v3,cleanup_v3_dead_tables,backfill_intel_extraction,backfill_knowledge_intake}.py`（新增） / `scripts/{retention.json,dump_schema.py}` / `backend/tests/test_knowledge_intake_tick.py`（新增 8 例）+ `test_v1_{signal,ingest}_bridge.py`（删除）+ `test_feature_gates.py`（同步） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§2.2/§2.3/§3.3/§4 V3 + V3 任务表） / `docs/SECURITY_KNOWLEDGE_GRAPH.md` / `docs/ARCHITECTURE.md` / `docs/CHANGELOG.md`
- **触发**: v0.9.0 goal K1 内核（`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4 V3）；立项复诊认定「知识周增量恒 0」的结构原因 = intel → knowledge 只有人工端点、无自动推进点。
- **实现要点**:

| # | 内容 | 关键决策 / 偏差（Rule 7 显式记录） |
|---|------|-----------------------------------|
| V3-1 | `knowledge_intake` 挂调度（每 1h，`asyncio.to_thread(run_publish_tick, limit=batch)`，batch 默认 5，`HOTSPOT_KNOWLEDGE_INTAKE_BATCH` 覆盖）；core 无条件注册（同 `intel_extraction` 先例，不依赖 `agent_engine` gate） | **偏差①**：job 只推进「已 confirmed」情报；draft 不自动确认（自动确认在 V1 的 `intel_backlog_sweep`），职责不重叠 |
| V3-2 | 四轴收敛：删 `v1_signal_bridge` / `v1_ingest_bridge` 与 `v1_signal_intake_tick` 注册；`v1_materials` 收窄为 `knowledge_intake` 的 `intel_item` 溯源唯一自动写；`v1_signals`/`v1_subjects` **自动采集桥停写**（存量只读） | **F5 回改（B-V3 判不成立 → 已精确化）**：`commit_intent`（`judgment_service:308` / `POST /api/v1/evidence/commit`）仍可显式写三表，原稿「停写/只读」是过强表述 → 三处文档改为「自动采集桥停写 + 残留显式 commit」；实测桥来源 9,280/9,305 = 99.7%，最后一条桥写入 `2026-12-02T09:22:40Z`。`source_pipeline.py` 保留为独立 pipeline 库（不随桥删除），docstring 改符号锚点 |
| V3-3 | HOT 真死表 6 张 DROP（migration 147）+ WARM 孤儿 2 张（`cleanup_v3_dead_tables.py --apply`，178 行损失已披露）；`security_taxonomy` 读接口同 commit 删除 | 迁移不可回滚（DROP），已在 PRD §2.3 死表清单逐张记原因 |
| V3-4 | `hotspots` 10,387 vs 旧记 14,503 差值归因（无自动删除路径 + 一次性人工清理 + 快照时点差）；§2.2 九对象表补「唯一写入者/唯一消费者/自动化程度」三列（12 行填实）；§2.3 死表处置表回填 | 残余不可归因部分如实保留，不编造解释 |
| V3-5 | 采纳/复用验证落在收敛后对象：`v1_knowledge_adoptions` 1 条，`knowledge_id` 全部可解析 | drill `adoption_on_knowledge` 覆盖 |
| V3-6 | WikiFs 路径统一 `resolve_wiki_root()`（无硬编码写路径）；HTTP 契约 15 端点（intake 4 / query 3 / reuse 4 / write 4，PRD 旧记 7 更正）；发布台账 vs quality gate 一致 | drill `publish_ledger` 覆盖（md 存在 + `published_at` 非空 + `revision≥1`） |
| 缺陷修复 | ① 候选窗口饿死：原单窗口 `limit*3` 全部已沉淀即返回空列表 → `offset` 分页；② job 日志 loguru `%s` 不插值 → `{}`；③ 解析容错：新增 `_repair_loose_json`（直引号/裸控制字符）作第三级兜底 | **偏差②**：`_repair_loose_json` 只覆盖「引号未转义」类，**不覆盖**「花括号不平衡」类（见 fail loud ②） |

- **验证（门禁，附复跑命令）**:
  1. **V3 出口演练**: `.venv/bin/python3 scripts/drill_v3.py --json` → `ok: true`，5 项全 PASS：`conversion_rate_7d` `79/1139 = 6.9359%`（门槛 1%）、`weekly_increment` 近 7 日新增 79 条且其中 `source_intel_id` 非空 79 条 + job 注册、`traceability` 79/79、`publish_ledger` published 76 条 0 不一致、`adoption_on_knowledge` 1 条 0 悬空。（F5 指出原 `weekly_increment` 只 grep 注册字符串 → 已加「intel 沉淀路径条数」判据）
  2. **job 真实产出证据**（非注册声明）：`knowledge_intake: 候选 10 | 生成 9 | 发布 9 | 幂等 0 | 无 kind 跳过 0 | 无效跳过 0 | 失败 1`（`/tmp/v3_publish2.log`，18:53:43）。
  3. **单测**: `.venv/bin/python3 -m pytest backend/tests/test_knowledge_intake_tick.py -q` → **8 passed**（含 `test_candidate_list_pages_past_sunk_window` / `test_parse_output_repairs_unescaped_quotes_and_newlines`）。
  4. **架构门**: `python3 scripts/generate_meta.py --check` → exit 0。
- **Rule 12 fail loud（跳过/未做项，逐项披露）**:
  1. **draft 积压 260/439 ≈ 59.2%**（V1 出口线 30%，超 +29.2%）：单人评审带宽 + 下述模型输出破损；confirmed 未沉淀 = 0，故不阻塞 V3 出口，但须在 V4 呈现层可见。
  2. **1 条情报模型输出结构性破损**：`c135fa5e…` 的 body 含花括号/引号混排，4 轮 × 3 次重试均失败（`ai_failure_archive` 归档后跳过，不造伪成功）；修复后在 char 2464 提前闭合（`Extra data`），说明启发式对「内容里含字面 `}`」无效 —— 本轮**不再扩大容错改造**，按现状披露，人工链路兜底。
  3. **未重跑全量 pytest**：以 drill + 8 例定向 + 架构门取证；全量基线仍为 DEV-0461 的 4,945 passed / 5 skipped。
  4. **线上运行态**：运行中后端仍是旧代码（migration 147 未应用、`knowledge_intake` job 未装载），79 条为离线实跑产出，线上退出条件需 owner 重启后自然累积。
  5. **`AGENT_ENGINE_ALLOWED_PATHS` 首发清单**仍待 owner（承接 DEV-0463）。
  6. **F5 复核（`reviews/B-V3.md`）首轮 5 成立 / 1 不成立 / 1 无法判定**：① 「四轴停写」判不成立（残留 `commit_intent` 写路径）→ 已按事实精确化三处文档表述，不掩盖；② 「周增量由 job 产生」判无法判定（注册与链路可证、来源不可证）→ drill 已加 `source_intel_id` 判据，但「job 实际执行」仍需运行态日志，本条不宣称已证；③ 顺带修正 stale 数字：`hotspots` 10,387→10,448、`v1_signals` 9,276→9,305（DB 动态采集导致，均已标注实测时点）。
- **DEV_LOG 三层结构维护（本批）**: 写入本条后按 `--keep 25` 重新生成索引。
- **收口判定**: V3 代码态/演练态全绿；待 F5 独立复核 `reviews/B-V3.md` 后收口。
