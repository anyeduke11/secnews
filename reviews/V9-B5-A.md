# V9-B5 复核 A — demo 保真 + 层叠数值第三方复算

> 身份：独立只读 reviewer（视角 A）。未采信 `DEV_LOG.md` DEV-0473 / `docs/CHANGELOG.md` V9-B5 段。
> 依据：`/tmp/v9x/index.html`（demo 原文）+ 仓库源码 + 自写解析器 `/tmp/v9b5A/cascade.py`。
> 被审：`frontend/src/components/knowledge/home/{knowledge-home.css,KnowledgeHomePage.tsx,GraphView.tsx,TaxonomyView.tsx,WikiView.tsx,CardsView.tsx,homeModel.ts}` + `components/KnowledgePage.tsx`。

## 解析器自检

- 方法：花括号深度切块 + per-level media 栈 + 特异度 (id,class,element) 排序；非按行 grep。
- **TOTAL rules = 846**；**ACTIVE @1440 = 673**（inactive 173 = max-width 媒体 + `prefers-reduced-motion`，min-width:1500 亦不计入）。
- 复现：`cd /tmp/v9b5A && python3 cascade.py`（首两行输出 `TOTAL rules: 846` / `media blocks: 7`）。
- 手工抽查 1：`.kb-stats` 原文 `…}.kb-stats{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin-bottom:17px}` → 解析器 @1440 输出同值。
- 手工抽查 2：`.hub-tab` 原文先有 `padding:9px 13px;font-size:11px`（order 548），后有 L55/L56 后置顶层块 `.work-tab,.hub-tab{flex:none;white-space:nowrap;padding:10px 15px;border-radius:8px;border:1px solid var(--line);background:var(--paper);font-size:12px;color:#68755f}`（order 689）→ 解析器取后者（12px / 10px 15px），与源顺序一致。

---

## 逐条结论

### 1. demo `#page-knowledge` DOM 顺序 — **不成立**

demo 原文（`/tmp/v9x/index.html` L96–L104）实际顺序：

`pagehead → #kbStats(.kb-stats) → #kbSwitcher(.kb-switcher) → .unified-status → .hub-tabs → .review-info(<strong>今天有…</strong><small>…</small>) + button(开始复习) → #hub-graph → #hub-cards → #hub-taxonomy → #hub-wiki → .panel(AI 关联发现)`

关键取证：
- **review banner 位置**：`review-info` + 「开始复习」按钮位于 `.hub-tabs` 之后、`#hub-graph` 之前，**不在任何 hub-view 内**。demo 的 HTML 有缺失/多余 `</div>`：`#hub-graph` 被一个多余 `</div>` 提前闭合，`#hub-taxonomy/#hub-wiki/AI 关联发现` 实际嵌套进 `#hub-cards`（HTMLParser 深度：hub-graph=0, hub-cards=0, hub-taxonomy=1, hub-wiki=1, 末 panel=1）。且 `.review-info` 无基础样式（只有 `.review-banner .review-info{flex:1}`），顶层那条渲染为**无样式文本**；`#hub-cards` 内的 `.review-banner` 只有 icon、缺 review-info。
- 实现 JSX（`KnowledgeHomePage.tsx` L96–176）：`pagehead → error? → .sn-kb-stats → .sn-kb-unified → .sn-kb-tabs → 单视图(graph|taxonomy|wiki|cards) → 工作区入口 sechead → KnowledgeTabs → 两条 path`。

差异及影响：
- **缺 `.kb-switcher`（知识库切换器）**：demo 在 stats 与 unified 之间，实现全目录无 `switcher` 关键词（`grep -rn "kb-switcher\|switcher" .../knowledge/home` 无输出）。
- **缺顶层 review 条**：默认 graph/taxonomy/wiki 视图看不到「今天有 N 张… / 开始复习」CTA；实现只在 cards 视图且 `cards.length>0` 时渲染 `.sn-kb-review-banner`。`开始复习` 仅作为底部 path 文案（L169）。
- 底部：demo 为 `AI 关联发现` panel，实现改为 `工作区入口 + KnowledgeTabs`（任务要求保留既有入口，但源码注释未登记这一替换）。

### 2. `.kb-stats` — **成立**

- 1440 生效：`grid / repeat(6,1fr) / gap 8px / margin-bottom 17px`。
- 媒体栈：`@1150 = repeat(3,1fr)`、`@900 = repeat(3,1fr)`、`@600 = repeat(2,1fr)`；无 `@560` 规则（560 仍 2 列）。
- 实现 `knowledge-home.css` L27 完全一致；L193(@1150)=3、L200(@900)=3（冗余 no-op，语义同值）、L209(@600)=2。结论成立。

### 3. `.unified-status` — **不成立**

| 项 | demo 生效 | 实现 |
|---|---|---|
| display/align/gap/wrap | flex / center / 14px / wrap | 同（L37） |
| background | `#e9eedf` | `color-mix(--sn-lime 16%, --sn-bg-card)` ≈ **#f4fadc** |
| border | `1px solid #d6dfc8` | `color-mix(--sn-lime 34%, --sn-line)` ≈ **#d7e7a7** |
| radius / padding / mb | 10 / 12px 15px / 17px | 同 |
| `.us-stat` 字号/色 | **10px**（@560 → 9px），color #647657 | **10.5px 固定**，无 @560；color 走 `--sn-ink-2` (#4a544d) |
| `small` / `strong` | 9px mb4 / **11px** | 10px mb4 / **13.5px** |

替代关系：`#e9eedf ≈ mix(lime,card,16%)`、`#d6dfc8 ≈ mix(lime,line,34%)`（自算 RGB：bg (244,250,220) vs (233,238,223)；border (215,231,167) vs (214,223,200)）。CSS 头 L5–L6 已声明色值走令牌属**已登记近似**；但 `.us-stat` 10.5 vs 10、`strong` 13.5 vs 11、缺 @560 收窄**未登记**。

复现：`python3 /tmp/v9b5A/cascade.py '.unified-status' '.us-stat'`（后者需用 `.unified-status .us-stat`）。实际：`{'font-size':'10px','color':'#647657'}` @1440；@560 `{'font-size':'9px'}`。

### 4. `.hub-tabs` / `.hub-tab`（含 L56 覆写与 @560）— **不成立**

demo 生效：
- `.hub-tabs`：base(order 547) `flex / gap6 / flex-wrap:wrap / margin:0 0 18px`；**后置顶层块(order 688)** `display:flex;gap:6px;overflow-x:auto;flex-wrap:nowrap;padding-bottom:4px;margin-bottom:18px` → 最终 `flex-wrap:nowrap + overflow-x:auto + pb4`。
- `.hub-tab`：base(order 548) `padding:9px 13px;font-size:11px;color:#75806b`；**后置顶层块(order 689)** `flex:none;white-space:nowrap;padding:10px 15px;border-radius:8px;border:1px solid var(--line);background:var(--paper);font-size:12px;color:#68755f`。
- **`@media(max-width:560px)` 的 `.hub-tab{font-size:10px;padding:8px 10px}`（order 607）是死声明**：同特异度 (0,1,0)、order 689 后置胜出 → **任何宽度下生效值都是 12px / 10px 15px**。
- active：`background:var(--ink);color:var(--lime);border-color:var(--ink)`（无 font-weight）。

实现：L48 与 1440 生效值一致；L54 active 三件套一致（额外 `font-weight:600`，demo 无）。**但 L207–211 在 `@media(max-width:600px)` 写 `.sn-kb-tab{font-size:10px;padding:8px 10px}`** —— 既照抄了死声明，又把断点从 560 挪到 600。

复现：`python3 /tmp/v9b5A/cascade.py '.hub-tab'` → @560 输出 `font-size:12px, padding:10px 15px`。

### 5. `.map` 系列 — **不成立**

| 选择器 | demo 生效 | 实现 (L63–84) | 判定 |
|---|---|---|---|
| `.map` | bg `var(--dark)`, color `#e8eee8`, radius14, **padding24**, **mb24**, position:relative, overflow:hidden | `--sn-inv`/`--sn-inv-ink`, radius14, **padding22**, **mb20**, 无 position/overflow | 偏差 |
| `.map-head` | flex/space-between/center（无 gap/wrap） | 加 gap10 + wrap | 附加 |
| `.map-head h3` | 15px | 15px | ✓ |
| `.map-head span` | 10px #92a195 | 10px inv-ink-2 | 近似 |
| `.object-model` | 4 列 / gap8 / margin 18px 0 | 同 | ✓（响应式见 §8） |
| `.object-model div` | #ffffff09 / #ffffff15 / radius8 / padding12 / 10px / #9aac9d | inv-ink 5%·12% / radius8 / 12 / 10 | 近似 |
| `.map-flow` | gap11 + **margin:25px 0 18px** + wrap + z-index | gap11 + wrap，**无 margin** | 偏差 |
| `.map-node` | padding 12 15 / 11px / min-width 125 | 同 | ✓ |
| `.map-note` | 10px #8c9d90（demo 有整段“.map-note”文案） | **完全未实现**（CSS 无 `.sn-kb-map-note`，JSX 无该节点） | 缺失 |

`map-note` 文案「每个知识点保留来源…」被整段删除，`GraphView.tsx` 头注释只登记了图例语义替换，未登记 map-note 省略。

### 6. `.graph-layout` / canvas / legend / panel — **成立**（附 ≤1px 偏差）

- `.graph-layout`：`minmax(0,1fr) 280px / gap15` → 实现 L87 一致；`@1150 → 1fr` 一致（L191）。
- `.graph-canvas`：`paper / line / radius13 / overflow:auto / min-height520 / relative` → L88–91 一致。
- `.graph-canvas svg`：`width100% / min-width720 / height520` → L92 一致。
- `.graph-legend`：flex/gap12/wrap/9px/#77846c/padding 10 14/border-top → L93–96 除 **font-size 9.5 vs 9** 外一致；`.legend-dot` demo **9×9**，实现 **8×8**（L97）。
- `.graph-panel`：paper/line/radius13/padding19/sticky top78 → L100–103 一致；h3 16px 一致；`@1150 position:static` 一致（L192）。

### 7. review-banner / toolbar / section-title / domain-cloud / taxonomy-table / wiki-* — **不成立**（部分委外登记）

已做：
- `.review-banner`：几何全对（L143–147）；**缺 `@560 padding:17px + flex-wrap:wrap`**（demo order 475 有效）。
- `.knowledge-toolbar`：`flex/space-between/center/gap15/mb20/wrap` 与 L157 一致。内部 `.filter` demo 为 `padding:8px 13px;border-radius:7px;font-size:12px`，实现 L159 为 `padding:4px 10px;border-radius:999px;font-size:11px`（未登记）；`.filters` demo 有 `margin-bottom:18px`，实现 `.sn-kb-filters` 无。
- `.section-title`：容器 flex/gap12/mb15 与 `.sn-kb-sechead` L57 一致；h2 17px、span 11px 一致；**`.line` 分隔条未实现**（demo `<div class="line">` flex:1 1px）。
- `.domain-cloud`：3 列/gap11/mb18 与 L110 一致。
- `.taxonomy-table`：`th` 10px/#f2f4ec/padding 9 14、`td` padding 11 14/border-top 与 L119–127 基本一致（实现额外给 table 加 bg/border/radius12）。

未做：
- **`.kb-switcher` 完全缺失**（demo 3 列/gap12/mb18；@1150 2 列、@560 1 列）——源码无任何注释登记。
- `.domain-tile`（demo：paper 底、radius11、padding16、desc、`X 个知识节点` + 「进入领域」按钮）被替换为 `.sn-kb-domain`（lime 10% 底、radius10、padding 14 15、无 desc/CTA）——`TaxonomyView.tsx` 头注释只登记“领域聚合”，未登记 tile 内容替换。
- `.taxonomy-table` 语义：demo 每个领域一个 `section.taxonomy-domain`（可折叠，4 列 主题/掌握度/复习/操作），实现为**扁平 3 列 概念/slug/条目数**——未登记。
- `.wiki-workspace`（230px + 1fr）、`.wiki-grid`（2 列/gap13，@850→1 列）**未实现**——`WikiView.tsx` 头注释已登记理由（后端无 wiki 页面列表端点，改资产总览），属**已登记偏离**。
- `.anki-banner` 未实现（Anki TSV 导出缺失）——`CardsView.tsx` 头注释已登记。
- `AI 建议新领域/添加领域/Agent 路径` 未实现——`TaxonomyView.tsx` 头注释已登记。

### 8. 响应式全景 — **不成立**

demo 知识页各块的实际改动（层叠解析结果）：

| 断点 | demo 生效 | 实现 | 判定 |
|---|---|---|---|
| @1150 | graph-layout 1 列、graph-panel static、kb-stats 3、kb-switcher 2、domain-cloud 2、cards 2 | graph-layout 1 ✓、panel static ✓、stats 3 ✓、domain-cloud 2 ✓；**object-model 2（demo 仍 4）** | 偏（object-model 过早） |
| @900 | 仅 kb-stats 3（同 1150）、wiki-workspace 1（未实现块） | 另加 pagehead h1 **29**、paths 1、domain-cloud **1**、object-model **1** | 错 |
| @850 | pagehead h1 29（**被 L55 后置 32 顶掉 = 死声明**）、pagehead align flex-start、head-actions secondary 隐藏、object-model 2、cards 2、wiki-grid 1 | 无对应 | 漏 |
| @600 | pagehead block、head-actions margin-top15+wrap、**h1 28**、kb-stats 2、taxonomy 第 3 列隐藏、wiki-reader 18 | 仅 kb-stats 2、tab 10/8 10 | 漏 |
| @560 | pagehead block、map-flow gap8、map-node `calc(50%-12px)`+flex1、map-arrow none、object-model **2**、us-stat 9、domain-cloud **1**、kb-switcher 1、cards 1、review-banner padding17+wrap、hub-tab 10/8 10（**死**） | 仅 tab（且 @600） | 漏 |

结论：实现覆盖了 kb-stats / graph-layout / domain-cloud(1150) 三处；**漏** @560 的 map-flow/map-node/map-arrow、review-banner、us-stat、domain-cloud(560)、@600 的 pagehead/h1 28/taxonomy 列隐藏；**过度**在 @1150 把 object-model 收 2、@900 收 1（demo 到 560 都保持 2），@900 把 domain-cloud 收 1（demo 到 560 才 1）。且 @900 的 h1 29 抄的是被后置块顶掉的死声明（demo 生效 32→@600 才 28）。

复现：`python3 /tmp/v9b5A/cascade.py '.object-model' '.domain-cloud' '.pagehead h1'`。

### 9. 文案保真 — **成立**（逐条原样；附 2 处非文案偏差）

逐条核对（demo 原文 ⊂ 实现）：`KNOWLEDGE GRAPH / 03` ✓、`知识库` ✓、`不是收藏夹，而是会生长、能关联、可复习的个人安全知识体系。` ✓、`AI 体系化` ✓、`联邦检索` ✓、`新建知识库` ✓、`当前知识对象模型` ✓、`个人安全知识库` ✓、四 tab（`知识图谱/知识体系/LLM-Wiki/知识卡片`）✓、`今天有 N 张知识卡等待复习` ✓（模板）、`间隔重复 + 主动回忆，让资讯真正变成长久记忆。` **逐字符相等**（24 字，已用 Python 比较 `EQUAL True`）、`点击卡片翻面` ✓（但后半句改写为「· 空格翻面 · 1 遗忘 / 2 记得 / 3 熟练」）、`1 遗忘 / 2 记得 / 3 熟练` ✓（demo 无此键盘语义，属实现新增）、`领域体系` ✓、`LLM-Wiki` ✓、`维护工作流` ✓。

非文案偏差（需记录）：
- 标题句点色：demo `color:var(--orange)` → 实现 `--sn-lime`（视觉，未在源码注释登记）。
- `N` 语义：demo `dueCards().length`（全量到期），实现 `cards.length`（`listDueReviews(20)` 上限 + 仅 cards 视图）→ 到期 >20 时少报。

改写且未在源码注释登记：`领域体系` 副标题「树形领域 · 标签锚定 · AI 建议」→「树形领域 · 概念锚定 · 真实计数」；`LLM-Wiki` 副标题「与当前知识库绑定 · Raw → Wiki → Schema」→「与知识库绑定 · 真实资产统计」；Wiki 维护说明段整段改写。

### 10. JSX 缺陷 — **不成立**（CardsView 键盘效应本身无泄漏）

CardsView 键盘：`latest = useRef({card, grade})` 每次渲染更新，`useEffect(..., [])` 只挂一次并在卸载时移除 → **无 stale closure、无重复挂载**，该子项成立。但仍有以下缺陷：

1. **非法 HTML 嵌套**：`KnowledgeHomePage.tsx` L166–175 两个 `.sn-kb-path` 是 `<button>` 内含 `<h3>`/`<p>`（button 只允许 phrasing content）。demo 的 `.kb-card` 同样以 button 内嵌 div，但实现新代码不应复制该缺陷。
2. **评分双提交竞态**：`busy` 是 state，被 `grade` 闭包捕获；`latest.current` 仅在渲染后更新。快速连按两次 `1/2/3`（或双击评分按钮）可在 `setBusy(true)` 重渲染前进入两次 `submitReviewGrade` → 重复评分。`disabled={busy}` 同样要等重渲染才生效。
3. **SVG 键盘**：`GraphView.tsx` L96 `onKeyDown` 处理 Space 但未 `preventDefault()` → 页面滚动。
4. **ARIA tab 模式不完整**：`role=tablist/tab` + `aria-selected`，但无 `aria-controls`/`id`/`role=tabpanel`/roving tabIndex；面板也不隐藏非激活 tab（实现用条件渲染，可接受）。
5. **静态行内样式**：`KnowledgeHomePage.tsx` L160 `style={{ marginTop: 30 }}` 违反 `frontend/src/AGENTS.md` 硬规则 2（行内 style 仅允许 dynamic 计算值）。
6. `<table>` 空态：`TaxonomyView.tsx` L57–59 `<tr><td colSpan={3} className="sn-kb-empty">` 结构合法；但 `.sn-kb-empty` 是段落级样式（margin/padding），套在 td 上语义混用（低危）。

### 11. 四视图真实数据映射 — **不成立**

- **Graph**：`/api/knowledge/graph` 节点 + `ringLayout` 环形（最多 26 节点），点击取 concept 详情。与 demo「concept 图 + 右侧关联」语义相符；图例「有卡片/缺口」→「概念/关联边」已在头注释登记。**合理**。
- **Taxonomy**：`domainBuckets(nodes)` 直接按 `node.domain` 聚合，无 domain 的节点归「未归域」。demo 是固定 4 个安全领域 + 可折叠掌握度表；实现可能出现「未归域」桶与扁平 3 列表，语义从“人工领域树”漂移为“图谱节点字段聚合”，未登记。**不合理处**。
- **Wiki**：hub-stats 真实资产（编目条目/chunks/主线占比/统计时间）+ 维护管线。demo 是 wiki 页面列表 + reader + wiki 卡片；实现因无列表端点降级为资产总览，已在头注释登记。**合理（已登记）**。
- **Cards**：`/api/reviews/due?enrich=1` 返回 `entity_type ∈ {hotspot, knowledge_item}`（`backend/services/review_enrich.py` L67–70）。实现不过滤类型 → **知识卡片 tab 会混入资讯（hotspot）复习项**，与 demo「知识卡片」语义不符；且 `knowledge_item` 无 excerpt 列（同文件 L61），翻面答案恒为“暂无摘要”。未登记。**不合理处**。

复现：`sed -n '66,70p' backend/services/review_enrich.py` → `_RESOLVERS = {"hotspot": ..., "knowledge_item": ...}`。

---

## 新发现的未登记问题

1. **`.hub-tab` @560 收缩是死声明，实现却照抄**：demo 后置顶层块 `.work-tab,.hub-tab{…font-size:12px;padding:10px 15px}`（order 689）压过 earlier `@media(max-width:560px)`（order 607）；实现 `knowledge-home.css` L207–210 在 `@600` 写 10px/8 10。这是本批最典型的“层叠生效值”误读，且注释 L208 明确写着“demo @560 收窄”。
2. **`.pagehead h1` @850 的 29px 是死声明**：L55 后置 `.pagehead h1{font-size:32px}`（order 658）压过 `@850` 的 29px（order 245）；实现 L201 在 `@900` 用 29px，且全文件无 demo @600 生效的 28px。
3. **`.object-model` 断点错档**：demo 4 列 → @850 起 2 列并保持到 560；实现 L194 @1150 就 2 列、L204 @900 就 1 列（demo 永不 1 列）。
4. **`.domain-cloud` 提前收 1 列**：demo @560 才 1 列；实现 L203 @900 即 1 列。
5. **缺 `.kb-switcher` 整块**（demo stats 与 unified 之间，3/2/1 列三档），源码无登记。
6. **顶层 review 条缺失**：demo 在 tabs 与 hub-view 之间有 `review-info + 开始复习`（虽因缺样式/多余 `</div>` 而渲染异常）；实现只在 cards 视图渲染 banner，其他 tab 无复习入口。
7. **`.sn-kb-stat` 几何偏差**：demo `padding:12px;radius:9px;small 9px + display:block + mb5;b 18px`；实现 `padding:12px 14px;radius:10px;small 10px 无 block/mb;strong 20px`（L28–34）。
8. **`.sn-kb-eyebrow` 偏差**：demo `.eyebrow{font-size:11px;letter-spacing:.16em;text-transform:uppercase;font-weight:700}`；实现 `10px / .12em / 无 uppercase`（L13）。
9. **CardsView 双提交竞态**（见 §10.2）。
10. **Cards tab 混入 hotspot 复习项**（见 §11.Cards）。
11. **非法 button 嵌 h3/p + 静态行内 style**（见 §10.1 / §10.5）。
