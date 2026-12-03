# V9-B4 独立复核（视角 A：demo 保真 + 层叠数值第三方复算）

- reviewer 约束：未采信 `DEV_LOG.md` DEV-0472 / `docs/CHANGELOG.md` V9-B4 段；仅依据 demo 原文、仓库源码、自写解析器复算。
- demo 来源：`docs/sentinel-v9-linked-demo.zip` → `/tmp/v9x/index.html`（404 行，`<style>` 在 html:6–60，CSS 整行 minified）。
- 被审实现：`frontend/src/components/sentinel/sentinel.css`（V9-B4 段 html:523–715）、`WorkbenchPage.tsx`、`work/WorkBriefTab.tsx`、`work/WorkActionTab.tsx`、`work/workModel.ts`。
- 自写工具（不复用实现者脚本）：`/tmp/v9b4A/cssparse.py`（层叠计算）、`/tmp/v9b4A/ruletext.py`（带源码行号的规则原文）。

## 解析器自检

解析方法：按花括号深度扫描，维护 `@media` 栈；按 1440 视口判定 media 是否命中；按 (importance, specificity, source-order) 决定胜出；按选择器复合段 + 祖先链做匹配（`@media` 不提升特异度，同特异度按源顺序后者胜出）。

计数（以「单个选择器」为 1 条规则计）：

```
TOTAL(expanded) 874
ACTIVE@1440 699
```

（若把逗号选择器组按组计：TOTAL=846 / ACTIVE@1440=673。）

手工抽查 2 条自检：

1. `.workflow` 三处声明：`repeat(4,1fr)`（html:15，基础档）、`1fr 1fr`（html:22 `@max-width:850`）、`1fr`（html:23 `@max-width:560`）。1440 只命中基础档 → **4 列**。✅
2. `.pagehead h1` 四处 `font-size`：`34px`（html:10，order 54）、`29px`（html:22 `@850`，order 245）、`32px`（html:55 **顶层后置 refinement**，order 658）、`28px`（html:57 `@600`，order 787）。1440 命中 base(34) 与 32，32 的 order 更高 → **32px**（非 34）。✅ 该结果与 `ruletext.py` 原文一致：

```bash
cd /tmp/v9b4A && python3 ruletext.py '.pagehead'
# [html:10] .pagehead h1 { font-size:34px; ... }
# [html:55] .pagehead h1 { font-size:32px; }
# [html:55] .pagehead p  { font-size:14px; }
```

复现命令：

```bash
cd /tmp/v9b4A && python3 parse.py         # 组计数 846 / @1440 673
cd /tmp/v9b4A && python3 ruletext.py '.workflow' '.pagehead'
```

## 逐条结论

### 1. demo 工作台结构顺序 — 成立

demo `#page-workbench`（html:89–94）DOM 顺序：

- 89 `<section id="page-workbench">`
- 90 `.pagehead`（eyebrow / h1 / p / head-actions）
- 91 `.work-tabs`（两个 `.work-tab`：`brief active`、`actions`）→ `.work-view.active#work-brief`
  - `.context-bar`（html:91）
  - `.workflow#workflow` 四个 `.stage`（html:91）
  - `.workbench-grid`（html:92–93）：`article.panel`（`.brief-header`→`.brief-body`→`.brief-footer`）+ `aside`（`.panel`(行动清单/`.task-list`/`.confidence`/`.runlog`) + `.panel`(分析输入)）
- 94 `.work-view#work-actions`：`.panel`(本周行动) → `section.next-actions#abilityEvidence`(能力验证 head + `.ability-grid` + `.panel` 最近能力证据) → `.handoff` → `section.next-actions#actionSuggestions`(行动建议 head + `.mini-progress` + `.action-grid` + footer)

实现顺序：

- `WorkbenchPage.tsx:123` `.sn-pagehead` → `:139` `.sn-work-tabs`（`:146`/`:153` 两 tab）→ `:156`/`:169` 条件渲染两个 tab。
- `WorkBriefTab.tsx:63` `.sn-context-bar` → `:86` `.sn-workflow` → `:99` `.sn-workbench-grid`（`:101` article header/body/footer；`:161` aside panel + panel 分析输入）。
- `WorkActionTab.tsx:65` 本周行动 panel → `:89` `section.sn-next-actions`(能力验证 `:92` head + `:97` ability-grid + `:107` 最近能力证据 panel) → `:116` `.sn-handoff` → `:122` `section.sn-next-actions`(行动建议 `:125` head + `:128` mini-progress + `:136` action-grid)。

逐段顺序与 demo 一致。**附注**：`WorkActionTab.tsx:163–178` 在行动建议之后**额外追加**了 demo 没有的 `CAPABILITY / 能力区块` 导航卡（`wb-cards`）与 `SuppressedItemsPanel`（源码注释 `:162` 说明为「既有功能保留不丢」）；该追加位于 demo 顺序之后，不改变上述断言顺序，但属结构扩展。

结论：`成立`（附结构扩展说明）。

### 2. `.work-tabs` / `.work-tab` 生效值（1440） — 成立

demo 原文（html:56）：

- `.work-tabs{display:flex;gap:6px;overflow-x:auto;flex-wrap:nowrap;padding-bottom:4px;margin-bottom:18px}`（无 border-radius）
- `.work-tab{flex:none;white-space:nowrap;padding:10px 15px;border-radius:8px;border:1px solid var(--line);background:var(--paper);font-size:12px;color:#68755f}`
- `.work-tab.active{background:var(--ink);color:var(--lime);border-color:var(--ink)}`

实现 `sentinel.css:536–542`：

- `.sn-work-tabs{display:flex;gap:6px;overflow-x:auto;flex-wrap:nowrap;padding-bottom:4px;margin-bottom:18px}` ✅
- `.sn-work-tab{padding:10px 15px;border-radius:8px;border:1px solid var(--sn-line);background:var(--sn-bg-card);font-size:12px;color:var(--sn-ink-2);...}` ✅
- `.sn-work-tab.active{background:var(--sn-inv);color:var(--sn-lime);border-color:var(--sn-inv);font-weight:600}`：bg/color/border-color 语义一致；`font-weight:600` 为新增（demo 无显式字重）。

令牌替代：`#68755f`→`--sn-ink-2`(#4a544d)，`--paper`→`--sn-bg-card`(#fdfcf8)，`--ink`→`--sn-inv`(#17221d)；属已登记令牌化（`sentinel.css:524–527`），可接受。

结论：`成立`（`font-weight:600` 为 demo 外新增，不影响所列生效值）。

### 3. `.pagehead` 生效值 — 不成立

demo `.pagehead`（html:10）：`display:flex;justify-content:space-between;align-items:flex-end;gap:20px;margin-bottom:28px`。实现 `.sn-pagehead`（`sentinel.css:529`）逐项一致（另加 `flex-wrap:wrap`）。

demo `h1`（层叠生效）：html:10 `font-size:34px;letter-spacing:-.045em;margin:7px 0 9px;font-weight:760`，**被 html:55 顶层 refinement 覆盖为 `font-size:32px`**。→ 1440 生效 **32px**。
demo `p`：html:10 `color:var(--muted);margin:0;font-size:13px;line-height:1.6`，**被 html:55 覆盖为 `font-size:14px`**。→ 1440 生效 **14px**。

实现（`sentinel.css:530–531`）：

- `h1{font-size:34px;letter-spacing:-.045em;margin:7px 0 9px;font-weight:760;line-height:1.15}` → **font-size 34px，应为 32px**。
- `p{...font-size:13px;line-height:1.6}` → **p font-size 13px，应为 14px**。

复现：

```bash
cd /tmp/v9b4A && python3 ruletext.py '.pagehead'
# [html:55] .pagehead h1 { font-size:32px; }   [html:55] .pagehead p { font-size:14px; }
```

结论：`不成立`（h1 34≠32、p 13≠14；均为漏取 html:55 顶层 refinement 的生效值）。其余 display/justify/align/gap/margin/letter-spacing/margin 一致。

### 4. `.workflow` / `.stage` — 成立

demo（html:15）：`.workflow{display:grid;grid-template-columns:repeat(4,1fr);gap:0;background:var(--paper);border:1px solid var(--line);border-radius:14px;overflow:hidden;margin-bottom:22px}`；`.stage{padding:21px 22px;border-right:1px solid var(--line);position:relative;transition:.25s}`；`.stage:after{content:"→";position:absolute;right:-8px;top:36px;background:var(--paper);z-index:2;color:#a3aa9e;font-size:13px}`；`.stage:last-child{border-right:0}`；`.stage.active{background:var(--lime2)}`；`.stage-num{font-size:10px;color:#92998c;letter-spacing:.08em}`；`.stage-title{font-weight:700;font-size:14px;margin:12px 0 6px;display:flex;align-items:center;gap:8px}`。

实现（`sentinel.css:573–592`）：grid 4 列 / gap 0 / bg `--sn-bg-card` / border / radius 14 / overflow hidden / margin-bottom 22；stage padding 21 22、border-right、position relative；`:after` 同几何（色 token 化）；`.sn-stage.active` 用 `color-mix(lime 30%,card)` 替代 `--lime2`(#e8f9b7)；stage-num 10/.08em；stage-title 700/14/12 0 6/flex/gap8 —— 均一致。

偏差：`.sn-stage` 未写 `transition:.25s`（demo 有；不属断言列举项）；`.sn-stage-count`（`sentinel.css:588`）为 demo 外新增计数徽章。

结论：`成立`。

### 5. `.workbench-grid` / brief 区块 / insight-grid — 成立（附注）

demo：`.workbench-grid{grid-template-columns:minmax(0,1.45fr) minmax(300px,1fr);gap:20px}`（html:15）；`.brief-header{padding:26px 28px 20px;border-bottom:1px solid var(--line);background:linear-gradient(135deg,#fbfaf6,#f0f4e7)}`；`.brief-header h2{font-size:25px;line-height:1.35;letter-spacing:-.035em;margin:12px 0}`；`.brief-body{padding:23px 28px}`；`.brief-footer{padding:16px 28px;border-top:1px solid var(--line);display:flex;justify-content:space-between;align-items:center}`。

实现：`.sn-workbench-grid`（`:594`）、`.sn-brief-header`（`:596`）、`h2`（`:600`）、`.sn-brief-body`（`:602`）、`.sn-brief-footer`（`:611`）逐项一致；brief-header 的线性渐变被替换为 `color-mix(lime 8%,card)` 平涂（已登记令牌化，`:526–527`），footer 另加 `gap:10px;flex-wrap:wrap`。

附注 1（insight-grid）：demo 定义 `.insight-grid{grid 1fr 1fr;gap:10px;margin-bottom:24px}` 与 `.insight{...}`（html:15），实现**未实现** insight-grid/insight。实现正文改由真实 `body_md` 解析（`WorkBriefTab.tsx:120–142` + `workModel.parseBrief`）。demo 的 SIGNAL 01–04 属固定 mock 结构，真实简报无此固定四卡 → 判为「mock 结构不做」的**合理偏离**，但 `WorkBriefTab.tsx` 文件头注释未显式登记该偏离（归入新发现问题）。
附注 2：`.brief-body p` demo 基础 12px 被 html:55 覆盖为 **13px**；实现 `:606` 仍 12px（断言未点名 p 字号，但属同类漏取，见新发现问题）。

结论：`成立`（断言所列 grid/header/body/footer 值一致；insight 属合理但未登记的偏离）。

### 6. `.context-bar` — 不成立（`.context-info small` 字号不符）

demo（html:30）：`.context-bar{display:flex;align-items:center;gap:12px;background:#e9eedf;border:1px solid #d7dfca;border-radius:11px;padding:14px 17px;margin-bottom:18px}`；`.context-bar .context-icon{width:34px;height:34px;background:var(--dark);color:var(--lime);border-radius:9px;display:grid;place-items:center;flex:none}`；`.context-bar small{font-size:9px;color:#7f8d70;display:block;margin-bottom:4px}`。

实现（`sentinel.css:558–569`）：`.sn-context-bar` display/align/gap/radius/padding/margin 全一致，bg/border 用 `color-mix(lime 16%/34%)` 近似 `#e9eedf`/`#d7dfca`（视觉近似合理，符合「不要求逐字节相等」）；`.sn-context-icon` 全一致；`.sn-context-info small` **`font-size:10px`**（demo **9px**）不符。

补充：`.sn-context-info strong` 实现 13.5px（`:570`），demo `.context-bar strong` 12px（html:30）——同类偏差，见新发现问题。

结论：`不成立`（`small` 9→10px 不符；其余几何与配色近似成立）。

### 7. `.task-item` / `.confidence` / `.runlog` — 不成立（task-item 几何不符）

demo（html:38）：`.task-item{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:13px;align-items:center;border:1px solid var(--line);border-radius:11px;padding:16px;background:var(--paper)}`。

实现（`sentinel.css:618–621`）：`display:flex;align-items:center;gap:10px;border:1px solid var(--sn-line);border-radius:11px;padding:11px 13px;background:var(--sn-bg)` → **grid→flex、gap 13→10、padding 16→11px 13px、bg paper→page bg**，几何不符。

demo `.confidence`（html:15）：`margin-top:18px;padding:15px;background:var(--dark);color:#e8eee8;border-radius:10px`。实现（`:633`）：`margin-top:16px`（demo 18）、padding 15、bg `--sn-inv`、color `--sn-inv-ink`、radius 10 → 背景/圆角/字色一致，margin-top 差 2px。
demo `.runlog`（html:15）：`margin-top:15px;font-size:10px;line-height:2;color:#8a9385;font-family:Consolas,monospace`。实现（`:639`）：全部一致（font-family→`--sn-mono`）。

结论：`不成立`（task-item 三处几何不符；confidence/runlog 基本成立）。

### 8. `.next-actions` / ability / action / handoff / mini-progress — 不成立（action-card、handoff 几何不符）

demo：`.next-actions{margin-top:28px}`；`.next-actions-head{display:flex;justify-content:space-between;align-items:center;gap:15px;margin-bottom:16px}`；`.ability-grid{grid-template-columns:repeat(4,1fr);gap:10px}`；`.ability{padding:15px;background:#f0f3e9;border-radius:10px}`；`.action-grid{grid-template-columns:repeat(2,1fr);gap:15px}`；`.action-card{background:var(--paper);border:1px solid var(--line);border-radius:13px;padding:22px}`；`.handoff{display:flex;gap:8px;align-items:center;justify-content:space-between;background:var(--lime2);border:1px solid #d5e5b1;padding:14px 17px;border-radius:10px;margin:18px 0;font-size:11px;color:#53663e}`；`.next-actions-head .mini-progress{display:flex;align-items:center;gap:9px;font-size:10px;color:var(--muted)}`。

实现：`next-actions`(28)/head(一致+wrap)/`ability-grid`(4×10)/`ability`(15/radius10,bg color-mix≈#f0f3e9)/`action-grid`(2×15)/`mini-progress`(一致) 均一致。偏差：
- `.sn-action-card`（`:680–683`）**padding:20px**（demo **22px**）。
- `.sn-handoff`（`:671–676`）**gap:12px**（demo **8px**），bg/border 用 color-mix 近似（合理），color 用 `--sn-ink-2`。
- `.sn-action-card-head h3` 实现 14px（`:686`），demo 15px（html:26）——见新发现。

结论：`不成立`（action-card padding 22→20、handoff gap 8→12）。

### 9. 响应式 — 成立（覆盖同语义；断点差异如下）

demo 断点（由 `ruletext.py` 复核）：

| 元素 | demo 基础 | ≤1150 | ≤850 | ≤560 |
|---|---|---|---|---|
| `.workbench-grid` | 2 列 | **1 列** | — | — |
| `.workflow` | 4 列 | — | **2 列**（`1fr 1fr`） | **1 列** |
| `.ability-grid` | 4 列 | **2 列** | **2 列** | — |
| `.action-grid` | 2 列 | — | **1 列** | — |
| `.context-bar` | — | — | wrap | — |
| `.pagehead` | flex | — | h1 29 / align-start | display:block（另 html:57 ≤600 display:block + h1 28） |
| `.task-item` | 3 列 | — | **2 列** | — |

实现断点（`sentinel.css:696–715`）：

| 元素 | 实现 ≤1150 | 实现 ≤850 | 实现 ≤600 |
|---|---|---|---|
| `.sn-workbench-grid` | 1 列 ✅ | — | — |
| `.sn-workflow` | **2 列**（demo 在 ≤850） | **1 列**（demo 在 ≤560） | — |
| `.sn-ability-grid` | 2 列 ✅ | — | 2 列（冗余） |
| `.sn-action-grid` | — | 1 列 ✅ | — |
| `.sn-pagehead h1` | — | 29 ✅ | — |

语义（2→1 列塌缩、ability 2 列）均有覆盖；**差异**：`.sn-workflow` 提前到 ≤1150 变 2 列、≤850 变 1 列（demo 分别 ≤850/≤560）；`.sn-task-item` 未写 ≤850 的 2 列收窄（demo 有）。任务允许断点数字差异，故判成立并报告差异。

结论：`成立`（差异如上）。

### 10. JSX 结构缺陷 — 成立（无阻断性缺陷；1 项潜在风险）

- `groupLines`（`WorkBriefTab.tsx:36–48`）确将连续 `- ` 行合并为 `{list:true}` 组，非列表行各成 `{list:false}` 单行；渲染处 `:126–130` 列表→`<ul><li>`、非列表→`<p>`，**不存在 `<li>` 裸挂 `<section>`**。✅
- `<ul>` 与 `<p>` 在同一 `map` 内用索引 `key={i}`，同层级下互斥渲染，key 唯一。✅
- `<section key={block.title}>`（`:124`）以标题作 key：若后端 `body_md` 出现两个同名 `## ` 分节 → React 重复 key 告警（潜在风险，非必然）。
- 无嵌套 `<button>`；`<li>` 均包在 `<ul class="sn-task-list">`（`WorkBriefTab.tsx:170`、`WorkActionTab.tsx:73`）；`<article>` 包按钮合法。
- `role="tablist"`（`WorkbenchPage.tsx:139`）内的 `role="tab"` 未配 `aria-controls`/`tabpanel` id（可访问性小瑕疵，非语义错误）。
- 条件渲染：`brief && parsed`（`:120`）时 `parseBrief` 恒返回对象，正文区块总有落点，无空 section。

结论：`成立`（无阻断性 HTML 语义/React 反模式；仅 `block.title` 重复 key 潜在风险 + tab 可访问性小瑕疵）。

### 11. 文案保真 — 不成立（关键文案均在，但多处改写/缺失未登记）

断言点名的关键文案对照：

| demo 文案 | 位置 | 实现 | 结论 |
|---|---|---|---|
| `AI OPERATIONS / 02` | html:90 | `WorkbenchPage.tsx:125` 原样 | ✅ |
| `AI 解读` | html:90 | `:126` 原样 | ✅ |
| `从发现信号到掌握能力…` | html:90 | `:127` 原样（全句一致） | ✅ |
| `今日简报` / `本周行动` | html:91 | `:146`/`:153` 原样 | ✅ |
| `能力验证` | html:94 | `WorkActionTab.tsx:92` 原样 | ✅ |
| `用产出物与验证结果记录「我会了」` | html:94 | `:93` 改为「用真实产出记录「我会了」…」 | ❌ 改写 |
| `下一步：把理解变成能力。` | html:94 | `:117` 原样（含后半句） | ✅ |
| `行动建议` | html:94 | `:125` 原样 | ✅ |
| `基于当前信号与个人知识缺口生成，可随时调整。` | html:94 | `:126` 原样 | ✅ |

其余被改写/未实现且**源码注释未登记**的 demo 文案：

| demo 文案/元素 | 实现 | 登记状态 |
|---|---|---|
| 页头 `PIPELINE DEMO` 标签 | 未实现 | 未登记 |
| `.brief-footer` 按钮 `存入知识库` | 仅保留 `复制`（`WorkBriefTab.tsx:148–155`） | 未登记（头注释仅登记页头「沉淀到知识库」） |
| `查看成长报告` | `查看报告`（`WorkActionTab.tsx:95`） | 未登记 |
| handoff 按钮 `直接写一篇解读` | `去行动队列`（`:118`） | 未登记 |
| `最近的能力证据` 副标 `本地保存 · 可导出` | `KPI 日粒度 · 近 7 日`（`:110`） | 未登记 |
| 行动建议 footer `完成行动后，知识掌握度与本周成长进度将同步更新。` + `重新生成建议` 按钮 | 整体未实现 | 未登记 |
| `生成本周周报` 按钮 | 替换为 `{n} 项跟踪中` 文本（`:68`） | 未登记 |
| `AI 分析置信度` / `中 · 2 源交叉` | 改为 `情报确认率`（`WorkBriefTab.tsx:187`） | 已登记（`WorkbenchPage.tsx:18`） |
| `0 / 4 已完成` | `{done}/{total} 已确认`（`:165`） | 未登记（属真实数据改写） |
| 简报正文/标签/模型行等 mock 内容 | 真实 API 简报（多处） | 文件头注释概括登记「数据全部真实接线」 |

结论：`不成立`——断言点名的 9 条关键文案中 8 条原样保留，但 `用产出物…` 被改写；且另有 6 处 demo 文案/按钮被改写或缺失未在源码注释登记（见上表）。

## 新发现的未登记问题

1. `.pagehead h1` 字号漏取 html:55 顶层 refinement：实现 34px（`sentinel.css:530`），生效值应 32px。
2. `.pagehead p` 字号漏取 html:55：实现 13px（`:531`），生效值应 14px。
3. `.brief-body p` 字号漏取 html:55：实现 12px（`:606`），生效值应 13px；`.action-card p` 亦被 html:55 覆盖为 13px，实现未设 p 字号（继承 body 15px 之外的样式，需按同样口径核对）。
4. `.sn-panel` 圆角 14px（`:544`）vs demo `.panel` 12px（html:13）；`.sn-panel-title` margin-bottom 12px（`:545`）vs demo 18px（html:13）。
5. `.sn-context-info strong` 13.5px（`:570`）vs demo 12px（html:30）。
6. `.sn-head-actions` gap 8px（`:533`）vs demo `.head-actions` gap 9px（html:10）。
7. `.sn-confidence` margin-top 16px（`:633`）vs demo 18px（html:15）。
8. `.sn-action-card` padding 20px（`:682`）vs demo 22px；`.sn-action-card-head h3` 14px（`:686`）vs demo 15px。
9. `.sn-handoff` gap 12px（`:675`）vs demo 8px（html:30）。
10. `.sn-task-item` 用 flex/gap10/padding11 13/bg `--sn-bg`（`:618–621`）vs demo grid 3 列/gap13/padding16/bg `--paper`（html:38）。
11. `.sn-stage` 缺 `transition:.25s`（html:15 有）；`.sn-work-tab.active` 新增 `font-weight:600`（demo 无）。
12. `.insight-grid`/`.insight` 未实现（判合理偏离，但 `WorkBriefTab.tsx` 文件头注释未登记）。
13. 文案登记缺口：`PIPELINE DEMO` 标签、`存入知识库`、`查看成长报告→查看报告`、`直接写一篇解读→去行动队列`、`本地保存·可导出` 改写、行动建议 footer + `重新生成建议` 缺失、`生成本周周报`、`0/4 已完成→N/总 已确认` 均未在源码注释登记。
14. `.sn-work-tabs` 已用 `role="tablist"`/`role="tab"`，但未配 `aria-controls` / `tabpanel`，可访问性小瑕疵。

（第 1–3 项影响 demo 桌面生效值保真，建议优先修；第 4–11 项为像素级几何差异，按 owner「层叠生效值」口径应逐项确认是否接受。）
