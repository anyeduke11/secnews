# V9-B6 复核（视角 A：demo 保真 + 层叠数值第三方复算）

- 日期：2026-12-03
- 被审实现：`frontend/src/components/settings/SettingsPage.tsx` / `sections.tsx` / `settings-shell.css`（L384-433）/ `SettingsDashboard.types.ts`
- 依据：`docs/sentinel-v9-linked-demo.zip` → `/tmp/v9x/index.html`（原文件随便读，未采用 DEV-0474 / CHANGELOG V9-B6 的结论）
- 口径：1440px 视口下的**层叠生效值**（demo L54-L56 为后置顶层 refinement，L57 为独立 `@media` 包裹）

## 解析器自检

自写解析器 `/tmp/v9b6A/parse.py`：先剥 `/* */`，再按花括号深度递归解析 `<style>`（demo L6-L60），per-level media 栈记录上下文，按「同特异度后声明胜出」求 1440px 生效值。未复用 `/tmp/v9_cascade.mjs` 等既有脚本。

自检（用 AGENTS.md 已知生效值反证解析器）：

```
$ cd /tmp/v9b6A && python3 -c "import parse; ..."
.sidebar width => ('232px', (649, ()))
.content max-width => ('1240px', (652, ()))
.navitem font-size => ('14px', (653, ()))
settings-grid grid-template-columns => ('210px minmax(0,1fr)', (168, ()))
settings-nav button font-size => ('13px', (656, ()))
pagehead h1 font-size => ('32px', (657, ()))
rules 846
```

232 / 1240 / 14px 三项与 AGENTS.md 记录的壳层生效值一致，说明 media 栈与源顺序处理正确。**注意 `.settings-nav button` 生效 font-size = 13px**（L17 基础档 12px 被 L56 refinement 的规则 #656 顶掉），这与实现注释里写的 12px 不同。

## 逐条结论

### 1. demo `#page-settings` DOM 顺序 + 8 项标签/顺序 —— **成立**

demo 原文（`/tmp/v9x/index.html`，`id="page-settings"` 起）：

```
<div class="pagehead">…CONTROL CENTER / 05…<h1>设置<span …>.</span></h1><p>配置你的情报源与分析引擎，打造专属安全雷达。</p>…<span class="demo-tag">CONFIGURATION</span></div>
<div class="settings-grid"><aside class="settings-nav" id="settingsNav">
  <button class="active" data-setting="profile">…个人画像</button>
  <button data-setting="knowledge">…知识管理</button>
  <button data-setting="sources">…情报源管理</button>
  <button data-setting="ai">…AI 分析引擎</button>
  <button data-setting="polling">…轮询策略</button>
  <button data-setting="notify">…通知与输出</button>
  <button data-setting="tasks">…定时任务</button>
  <button data-setting="data">…数据与隐私</button>
</aside><div class="settings-content"><div class="settings-nav-mobile">…select…</div><div class="setting-page" data-page="profile">…</div>…
```

- DOM 顺序 = pagehead → settings-grid(aside + settings-content) ✓ 与实现一致（`SettingsPage.tsx` L116-167，nav 在内容前）。
- 8 项标签与顺序逐项对照 `sections.tsx` L56-106：个人画像 / 知识管理 / 情报源管理 / AI 分析引擎 / 轮询策略 / 通知与输出 / 定时任务 / 数据与隐私，**8/8 逐字一致且相对顺序不变**。
- 实现把「总览」置首（L50-54），不改变 8 项相对顺序。`sections.tsx` L4-7 注释已显式登记该偏离 → 判定为**已登记偏离，不是顺序错误**（默认落点差异另见 §10）。

### 2. `.settings-grid` —— **不成立（收列断点偏离）**

demo 生效值：

```
[168] .settings-grid  display:grid; grid-template-columns:210px minmax(0,1fr); gap:24px
[259] @media(max-width:850px) .settings-grid  grid-template-columns:1fr
```

实现 `settings-shell.css` L402 `.sn-set-grid{grid-template-columns:210px minmax(0,1fr);gap:24px;align-items:start}` —— 1440 列定义与 gap **成立**（额外 `align-items:start` 是 demo 没有的）。
但收 1 列断点：demo 是 **850px**，实现 L423-424 是 **1150px**（早 300px）。复现：

```
$ cd /tmp/v9b6A && python3 parse.py '.settings-grid' 850
[168] APPLY … grid-template-columns:210px minmax(0,1fr)
[259] APPLY ('@media(max-width:850px)',) .settings-grid  grid-template-columns:1fr
```

demo 在 900-851px 仍是 210px + 内容两栏；实现在该区间已单栏。属断点数值偏离。

### 3. `.settings-nav` / `.settings-nav button` —— **不成立（字号/色值/对齐/多余元素）**

demo 生效值（`python3 parse.py '.settings-nav' 1440`）：

```
.settings-nav{display:flex;flex-direction:column;gap:5px}
.settings-nav button{text-align:left;padding:12px 14px;border-radius:8px;color:#798174;font-size:12px;display:flex;gap:10px;align-items:center}
/* refinement 覆盖 */ .settings-nav button{font-size:13px}
.settings-nav button.active{background:var(--paper);border:1px solid var(--line);color:var(--ink);font-weight:700}
.settings-nav .icon{width:16px}
```

实现 `.sn-set-navitem`（L404-409）对照：

| 项 | demo 生效 | 实现 | 判定 |
|---|---|---|---|
| nav display/gap | flex / column / 5px | flex / column / 5px（L403） | ✓ |
| 按钮 display/gap | flex / 10px | flex / 10px | ✓ |
| align-items | **center** | **flex-start**（L405） | ✗（为容纳 desc 行改的） |
| text-align / padding / radius | left / 12px 14px / 8px | left / 12px 14px / 8px | ✓ |
| 按钮 font-size | **13px**（#656 覆盖 12px） | **12px**（L417 label） | ✗ |
| 非激活 color | #798174 | var(--sn-ink-2)=#4a544d | ✗（明显偏深） |
| active bg | var(--paper)=#fdfcf8 | var(--sn-bg-card)=#fdfcf8（L412） | ✓ |
| active border/color/weight | 1px solid var(--line) / var(--ink) / 700 | 同（L411-413） | ✓ |

额外：实现每项多一行 `desc`（L150-153）→ 导航由 demo 单行变双行，`align-items:center→flex-start` 即为其配套；另加 `position:sticky;top:78px`（L403，demo 无）。判定：**desc 行属增强，但已改变导航节奏与字号，不是保真实现**。

### 4. `.settings-content` / `.settings-section` —— **不成立（未复刻 section 容器）**

demo 生效值：

```
.settings-content{min-width:0}
.settings-section{background:var(--paper);border:1px solid var(--line);border-radius:13px;padding:25px 27px;margin-bottom:16px}
.settings-section h3{margin:0 0 5px;font-size:16px}
.settings-section>p{margin:0 0 22px;font-size:11px;color:var(--muted);line-height:1.7}
```

实现：`.sn-set-content{min-width:0}`（L422）✓；但内容区 18 张卡沿用 `.st-card`（L206-211）——`border-radius:8px` / `padding:14px 16px` / `h3:13px` / 卡内 gap 12px，且卡间用 `space-y-2`=8px（`SettingsPage.tsx` L60/70/78/90/99）。与 demo 的 13px 圆角 / 25px 27px 内距 / 16px h3 / 16px 卡间距差异明确。

判定：工程上复用 `st-*` 避免 18 张卡重排**可理解**，但这是**视觉节奏上的实质偏离**，不能记为「demo 保真」；代码内也未见把它登记为偏离（`SettingsPage.tsx` L7 只说明「复用既有真实面板，零新造 API」）。

### 5. `.toggle-row` / `.switch` / `.switch.on` / `.switch i` —— **成立（存在等价原子），但几何/色值不保真**

demo 生效值：

```
.toggle-row{display:flex;align-items:center;justify-content:space-between;padding:14px 0;border-bottom:1px solid var(--line)}
.toggle-row strong{font-size:12px;display:block;margin-bottom:4px}
.toggle-row small{font-size:10px;color:var(--muted)}
.switch{width:36px;height:21px;border-radius:20px;background:#d6dad0;padding:3px;transition:.2s;flex:none}
.switch i{width:15px;height:15px;background:white;display:block;border-radius:50%;box-shadow:0 1px 3px #0002}
.switch.on{background:var(--green)}  .switch.on i{transform:translateX(15px)}
```

实现有等价原子 `.st-switch`（L121-135，32×18、radius 999、bg `--sn-line`、thumb 14px、on `--sn-mint`/left16），并被 `FeatureGatesCard.tsx` L101、`MCPSettingsCard.tsx` L195、`quality/QualityRulesPanel.tsx` L120、`quality/CustomRulesPanel.tsx` L164 消费（`role="switch" aria-checked`），即 demo 的开关交互**已被既有面板覆盖**。但 `.toggle-row` 行式布局未实现，且几何/色值与 demo 不等价（32×18 vs 36×21、thumb 14 vs 15、`--sn-line` vs `#d6dad0`、`--sn-mint` vs `--green`）——记为保真缺口，不是交互缺口。

### 6. `.settings-nav-mobile` —— **不成立（方案不同），判为可接受替代**

demo：默认 `display:none`（规则 #201），`@media(max-width:850px)` 时 `.settings-nav{display:none}` + `.settings-nav-mobile{display:block}` 并给出 `select{width:100%;padding:12px;…}`。即 **≤850 用下拉 select 替换整列导航**。

实现：无 select；`@media(max-width:1150px)` 把 `.sn-set-nav` 变横向滚动条（L425-428），导航项保留。

判定：导航能力未丢，属**可接受替代**；但断点 1150 ≠ demo 850，交互形态（横滚 vs 下拉）也不同，不能称保真。

### 7. 响应式全景 —— **不成立（覆盖不全 + 断点错位）**

demo：
- `@850`：`.pagehead h1{29px}`、`.pagehead{align-items:flex-start}`、`.settings-grid{1fr}`、`.settings-nav{display:none}`、`.settings-nav-mobile{display:block}`、`.head-actions .btn.secondary{display:none}`
- `@600`（后置 media）：`.pagehead{display:block}`、`.head-actions{margin-top:15px;flex-wrap:wrap}`、`.pagehead h1{28px}`

实现：`@1150` 做 grid 1fr + nav 横滚 + h1 29px（L423-429）；`@600` 只做 h1 28px（L431-433）。

缺口：`display:block`、`.head-actions` 的 `margin-top:15px`、≤850 的 select 全部缺失；且把 850 档整体提前到 1150。复现：

```
$ cd /tmp/v9b6A && python3 parse.py pagehead 600
[784] APPLY ('@media(max-width:600px)',) .pagehead  display:block
[786] APPLY ('@media(max-width:600px)',) .pagehead h1  font-size:28px
```

### 8. 文案保真 —— **成立**

逐字核对（demo → 实现 `SettingsPage.tsx`）：

- `CONTROL CENTER / 05` → L118 ✓
- `设置` + `.` → L119 ✓
- `配置你的情报源与分析引擎，打造专属安全雷达。` → L120 ✓
- `CONFIGURATION` → L123 ✓
- 8 个导航标签 → `sections.tsx` L57/64/71/78/86/91/97/103 ✓（见 §1）

（注意：文案保真成立，但句号点颜色不保真 —— demo `var(--orange)`=#f26b3a，实现 `var(--sn-lime)`=#c5f04b，见「新发现 N2」；head-actions 还多了「就绪」徽章与「返回」按钮。）

### 9. JSX 缺陷 —— **不成立（存在 3 处问题）**

全文 `SettingsPage.tsx` L42-170 检查：

1. **死类名（功能性缺陷）**：L163 `sn-set-content-mixed` 在 CSS 中无对应规则。CSS 只定义了 `.settings-shell .set-content-mixed`（L376）与 `.set-content`（L375），改名时漏改 CSS → `layout:'mixed'`（profile/knowledge/sources/ai）**完全失效**，这些区段退回单列。复现：

```
$ grep -n "set-content-mixed" frontend/src/components/settings/settings-shell.css frontend/src/components/settings/SettingsPage.tsx
settings-shell.css:376:.settings-shell .set-content-mixed{
SettingsPage.tsx:163: `<div className={`sn-set-content${active?.layout === 'mixed' ? ' sn-set-content-mixed' : ''}`}>`
```

2. **行内静态样式**：L114 `style={{ minHeight: 'calc(100dvh - 1.5rem)' }}` 是静态值，违反 `frontend/src/AGENTS.md` 硬规则 2「行内 style 仅允许 dynamic 计算值」。

3. **文案与 demo 冲突**：L157-159 `sn-set-navfoot` 输出「{label} · {SECTIONS.length} 个区段」= **9 个区段**，demo 只有 8 项，且该脚注 demo 不存在。

合格项：`key={s.key}` 齐全（L142）；无 button 嵌套；`<nav aria-label="设置分类">`（L137）；`aria-current={isActive?'page':undefined}`（L147）；`<p>` 置于 `<nav>` 内合法。

### 10. 9 项 vs 8 项 —— **成立（可接受保留）**

- 一级导航仍恒为 4：`shell/menuOf.ts` L24-29 `LAYER_DEFS` = 资讯雷达 / 工作台 / 知识库 / 设置，未变。设置页内部导航**不属于一级菜单**，不适用「一级入口恒为 4」硬规则。
- 删除「总览」会丢 `SettingsDashboard`（健康检查/版本/快速跳转）真实功能，`SettingsDashboard.types.ts` L51-59 的 `QUICK_JUMPS` 也已对齐新 key。
- 结论：**可接受的既有功能保留**，不应删；但需注意两点偏离：① demo 默认 active 是 `profile`（首个按钮带 `class="active"`），实现默认 `resolveSection(null)→overview`（`sections.tsx` L119-120）；② §9-3 的「9 个区段」脚注与 demo 8 项自相矛盾。

## 新发现的未登记问题

| # | 问题 | 证据 | 严重度 |
|---|---|---|---|
| N1 | `sn-set-content-mixed` 死类名 → `layout:'mixed'` 失效（4 个区段单列） | `settings-shell.css` L375-382 vs `SettingsPage.tsx` L163 | **高**（功能回归） |
| N2 | 标题句号点用 lime，demo 是 orange | demo `<span style="color:var(--orange)">.</span>`；`settings-shell.css` L395 `var(--sn-lime)` | 中（视觉） |
| N3 | `.sn-set-nav` 增加 `position:sticky;top:78px`（demo 无）；而壳层 `.sn-subtabs` 非 sticky（`shell.css` L231），滚动时会在 topbar(60px) 与 78px 之间露 18px 缝 | `settings-shell.css` L403 | 中 |
| N4 | 页头数值偏离：`margin-bottom` 24 vs demo 28；eyebrow 10px/.12em vs demo 11px/.16em；`demo-tag` 9.5px 虚线框 vs demo 10px 实线 `#d4d9cd` r5；head-actions gap 8 vs 9 | `settings-shell.css` L391-400 vs demo `.pagehead`/`.eyebrow`/`.demo-tag`/`.head-actions` | 低-中 |
| N5 | 新增 demo 没有的元素：「就绪」StatusBadge、「返回」按钮、`sn-set-navfoot` 脚注 | `SettingsPage.tsx` L124-131/L157-159 | 低（但脚注数字与 demo 冲突） |
| N6 | 路由台账未同步：`routes/ROUTE_REGISTRY.md` L65 仍写 `/settings` = **6 配置分区**（overview/general/models/collection/network/ops），与现 9 项 IA 不符 | `ROUTE_REGISTRY.md` L65 | 中（spec 漂移，违反单一权威纪律） |
| N7 | 默认落点：demo active=profile，实现默认=overview（总览置首的连带结果） | demo `settingsNav` 首个 button `class="active"`；`sections.tsx` L119-120 | 低（登记偏离的副作用，未单列） |
| N8 | 测试名「V9 八项 IA」但断言 9 项（命名与实际不符，非阻断） | `SettingsPage.test.tsx` L40 vs L58-61 | 低 |

## 汇总

- **成立 4**：1、5、8、10（第 5 条按「存在等价原子」判成立，几何/色值不保真已单列）
- **不成立 6**：2、3、4、6、7、9（第 6 条另判「可接受替代」）
- **无法判定 0**
