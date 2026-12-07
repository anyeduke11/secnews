# DEV_LOG 归档：DEV-0474 ~ DEV-0473

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 01:27 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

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
