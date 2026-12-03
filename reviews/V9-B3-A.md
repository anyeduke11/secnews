# V9-B3 独立复核 · 视角 A（demo 层叠数值第三方复算）

- 复核日期：2026-12-03　复核者：独立只读 reviewer A（无实现侧上下文）
- 被审批次：Sentinel V9 重构第 3 批（资讯雷达页 `/`）
- 被审文件：`frontend/src/components/sentinel/sentinel.css`（L397-514 V9-B3 段、L457 `.sn-primary-btn`）、`frontend/src/components/sentinel/feed/FeedRadar.tsx`、`frontend/src/shell/shell.css`、`frontend/src/tokens/tokens.css`
- 事实源：`docs/sentinel-v9-linked-demo.zip` → `/tmp/v9x/index.html`（404 行，唯一 `<style>` = 文件 L6-L60，CSS 体在 L7-L59）
- 取证工具：**自写**解析器 `/tmp/v9b3A/cascade.py` + 查询器 `/tmp/v9b3A/q.py` + 令牌审计 `/tmp/v9b3A/tokens_audit.py`、`/tmp/v9b3A/dangling.py` + 对比度 `/tmp/v9b3A/contrast.py`（未复用 `/tmp/v9_cascade.mjs` / `/tmp/v9_dangling.mjs`）
- 口径：owner 裁决「以 demo 为准」= **demo 在 1440px 桌面视口下实际渲染的层叠生效值**

结论汇总：**成立 9 条 / 不成立 1 条（第 6 条）/ 无法判定 0 条**，另附 8 项新发现差异（见末节）。

---

## 解析器自检

复现：`cd /tmp/v9b3A && /Users/duke/Documents/hotspot/.venv/bin/python3 cascade.py 1440`

```
TOTAL RULES (selector-expanded): 874
ACTIVE @1440 : 696
INACTIVE (media not matching 1440): 178
BLOCKS: 848 | non-rule at-blocks: 2 (@keyframes)
pseudo-element rules: 12
@media coverage:
   696 rules | active=True  | (top level)
    56 rules | active=False | (max-width:560px)
    54 rules | active=False | (max-width:850px)
    25 rules | active=False | (max-width:600px)
    23 rules | active=False | (max-width:1150px)
    14 rules | active=False | (max-width:900px)
     3 rules | active=False | (min-width:1500px)
     3 rules | active=False | (prefers-reduced-motion:reduce)
```

实现要点：花括号深度扫描 + per-level `@media` 栈（`@media(...)` 紧贴无空格的写法已适配）、选择器组逗号拆分、`!important`、特异度 (a,b,c)（伪元素计入 c、`:not/:is/:has` 取内部、`:where` 计 0）、属性级"后写胜出"、**并额外用 lxml + cssselect 把 demo 真实 DOM 解析出来做逐元素匹配**（不是按行 grep），因此档位归属来自"元素是否真被该选择器命中"。

结构一致性核验：`awk 'NR>=6 && NR<=60' index.html | tr -cd '{' | wc -c` = **877**，`}` = 877；解析器得 848 个规则/keyframes 块 + 27 个 `@media` 包裹 + 2 个 keyframes 内层步进 = **877**，无漏块、无花括号失衡。

关键结论前置：**在 1440px 下没有任何 `@media` 命中**（最大档 1150 与 min-width:1500 均不成立），故"桌面层叠生效值"完全由**顶层源顺序 + 特异度**决定 —— 后置 refinement 块（L54 `:root` / L55 / L56 / L59）确实顶掉基础档（L7-L12 等）同名属性。

手工抽查（三条 + 一条 media）：

| # | 解析器输出 | 原文核对（`awk 'NR==N' index.html`） | 判定 |
|---|---|---|---|
| 1 | L8 `button {font:inherit; color:inherit}` spec(0,0,1) | L8 含 `button,input,select,textarea{font:inherit;color:inherit}` | 一致 |
| 2 | L12 `.signal-bottom .btn {background:var(--lime); border-color:var(--lime)}` spec(0,2,0) | L12 含同名片段，且**无 color** | 一致 |
| 3 | L55 `.sidebar{width:232px}` 顶掉 L9 `.sidebar{width:236px}` | L9 `...position:fixed;inset:0 auto 0 0;width:236px...`；L55 行首段 `.sidebar{width:232px}.app{grid-template-columns:232px minmax(0,1fr)}...` | 一致 |
| 4 | L22 内 `.signal-card{min-height:215px}` INACTIVE `(max-width:850px)` | L22 行首 = `@media(max-width:850px){.app{display:block}...` | 一致 |

已知解析器局限（不影响本批断言）：`border`（简写）与 `border-color`（长写）按不同属性名分别取胜者，真实 CSS 中长写仅覆盖简写的颜色分量 —— 本报告在涉及处（第 3/4 条）已手工合成最终值；`:focus-visible` 等 cssselect 不支持的伪类共 2 条规则被标 UNTRANSLATABLE 跳过，均为 outline 焦点环，不参与本批断言。

---

## 逐条结论

### 1. demo 全局表单重置 —— **成立**

demo 证据（`/tmp/v9x/index.html` L8，四条独立规则、同层顶层）：

```
button,input,select,textarea{font:inherit;color:inherit}
button{cursor:pointer}
button,a,input,select,textarea{-webkit-tap-highlight-color:transparent}
button{border:0;background:none}
```

复算生效值（对任意 `<button>`）：`font:inherit` / `color:inherit` / `border:0` / `background:none` / `cursor:pointer`，均 spec(0,0,1)、全部 ACTIVE@1440。另有 L8 `a{color:inherit;text-decoration:none}`。
→ 断言"是 `font:inherit; color:inherit`；且存在 `button{border:0;background:none}`"**成立**，这是第 3 条白字结论的前提（button 不自带 color，一切取决于继承或更高特异度覆写）。
复现：`cd /tmp/v9b3A && .venv/bin/python3 q.py grep-sel textarea`

### 2. demo `.signal-card` 生效背景/文字色 —— **成立**

demo 证据 L12（ord 73）：

```
.signal-card{background:var(--dark);border-radius:var(--radius);padding:25px 27px;color:white;
             position:relative;overflow:hidden;min-height:226px;display:flex;flex-direction:column;justify-content:space-between}
```

层叠复算（`q.py cascade ".signal-card"`，1 个 DOM 元素命中，2 条应用规则）：
- `background = var(--dark)`，L12，无更高/更晚活动覆写 → 面值 L7 `:root{--dark:#17221d}`（L54 后置 `:root` 未重定义 `--dark`）→ **#17221d**
- `color = white` → **#ffffff**
- 仅 L22/L23 的 `.signal-card{min-height/padding}` 存在，均在 `@media(max-width:850|560)` 内，@1440 不活动

实现对照 `sentinel.css:431-435`：`background:var(--sn-inv);color:var(--sn-inv-ink)`；`shell.css:61,63` 转发 `--sn-inv:var(--surface-inverse)` / `--sn-inv-ink:var(--ink-on-inverse)`；`tokens.css:346,348`（亮色）= `#17221d` / `#f5f4ef`。
→ **成立**（底面与 demo 逐位相同 #17221d）。附差异：文字色 demo 为纯白 #ffffff，实现为 #f5f4ef（差 1 档灰白，对比度 14.86:1 vs 16.37:1，不影响可读性）→ 记入末节 N-7。

### 3. demo `.signal-bottom .btn` @1440 最终生效声明集 —— **成立（关键条：确无 color 覆写）**

demo 证据：L12（ord 82）`.signal-bottom .btn{background:var(--lime);border-color:var(--lime)}` —— **该块只有 background 与 border-color 两条声明，无 color**。

对该 DOM 元素（`index.html` L82：`<div class="signal-bottom"><button class="btn small" onclick="openArticle(0)">查看 AI 解读 …</button>`）做逐元素层叠，10 条应用规则，胜者：

```
background    = var(--lime)          <- L12 .signal-bottom .btn   spec(0,2,0)
border-color  = var(--lime)          <- L12 .signal-bottom .btn   spec(0,2,0)
color         = inherit              <- L8  button                spec(0,0,1)   ★无更具体 color
font-size     = 11px                 <- L10 .btn.small            spec(0,2,0)
padding       = 8px 11px             <- L10 .btn.small            spec(0,2,0)
min-height    = 34px                 <- L55 .btn.small            spec(0,2,0)
border        = 1px solid var(--line)<- L10 .btn  → 颜色分量被 L12 border-color 覆盖 ⇒ 实际 1px solid var(--lime)
display/align-items/gap/…            <- L10 .btn（inline-flex / center / 8px / nowrap / fw650 / radius 9px / transition .18s）
```

`color:inherit` 沿 DOM 链解析：`.signal-card{color:white}`（L12）→ **按钮文字 = 纯白 #ffffff，压在 var(--lime)=#c5f04b 上**。
→ 「该块只有 lime 底 + lime 描边而没有 color 覆写」这一条 **成立**，且白字后果已由继承链证实（对比度见第 10 条）。
复现：`cd /tmp/v9b3A && .venv/bin/python3 q.py cascade ".signal-bottom .btn"`

### 4. demo `.btn` 基础层生效几何 —— **成立（含一处归因补正）**

demo 证据 L10（ord 64，顶层）+ L55（ord 676，后置 refinement 顶层）：

```
L10 .btn{padding:11px 16px;border-radius:9px;font-weight:650;font-size:12px;display:inline-flex;
         align-items:center;justify-content:center;gap:8px;transition:.18s;
         border:1px solid var(--line);background:var(--paper);white-space:nowrap}
L55 .btn{min-height:40px}
```

探针复算（合成 `<button class="btn">`，`q.py probe "button btn" body`）胜者 = padding 11px 16px / radius 9px / font-size 12px / font-weight 650 / **min-height 40px** / display inline-flex / align-items center / justify-content center / gap 8px / transition .18s / white-space nowrap / border 1px solid var(--line) / background var(--paper)（`--paper` L54 后置值 = #fdfcf8）。
→ **成立**。补正两点：
1. `min-height:40px` **不来自 L10 基础档**，基础档 `.btn` 无 min-height，它正是 L55 后置块补的（`transition:.18s` 为 demo 原样简写）。
2. 该断言描述的是"裸 `.btn`"；demo 资讯页两个实际按钮都带 `.small`（见第 3/6 条），故 `.btn` 基础几何 ≠ 资讯雷达页的渲染值 → 记入末节 N-1。
实现对照 `sentinel.css:457-462`：与基础 `.btn` 逐项一致，另缺 `justify-content:center`（inline-flex 内单行文本影响可忽略），`transition` 改为 `filter .18s ease`。

### 5. demo 是否存在 `.btn.lime` 及其 color —— **成立**

demo 证据 L10（ord 67，顶层，spec(0,2,0)）：

```
.btn.lime{background:var(--lime);border-color:var(--lime);color:var(--ink)}
```

同族旁证：L34 `.review-banner .btn{background:var(--lime);border-color:var(--lime);color:var(--ink)}`、L42 `.feed-hero .btn{…;color:var(--ink);flex:none}` —— 即 **demo 在需要"lime 底"的其他位置都显式写了 `color:var(--ink)`，唯独 L12 `.signal-bottom .btn` 漏写**（demo 自身不一致，反证第 3 条）。
→ 「`.btn.lime{color:var(--ink)}`」**成立**。面值补正：demo 生效 `--ink` = **L54 后置 `:root` 的 #16201b**（L7 基础档 #17201c 已被顶掉），而实现取 **#17221d**（= demo `--dark`，非 `--ink`）→ 记入末节 N-2；两者压 #c5f04b 分别为 12.69:1 / 12.42:1，均 AAA，无功能差异。

### 6. demo `.btn.small` vs 实现 `.sn-ghostbtn` 的对应关系 —— **不成立**

demo `.btn.small` 生效集（L10 ord 68 + L55 ord 677，探针 `q.py probe "button btn small" body`）：

| 属性 | demo `.btn.small` 生效值 | 实现 `.sn-ghostbtn`（`sentinel.css:408-412`） | 差异 |
|---|---|---|---|
| padding | `8px 11px`（L10） | `5px 10px` | 不一致 |
| font-size | `11px`（L10） | `10.5px` | 不一致 |
| min-height | `34px`（L55） | 未声明 | 缺失 |
| border-radius | `9px`（L10 `.btn`） | `7px` | 不一致 |
| border | `1px solid var(--line)`（demo 生效 --line #e0e2d7） | `1px solid var(--sn-line-strong)`（#c9cdbf） | 加深一档 |
| background | `var(--paper)`（#fdfcf8） | `transparent` | 不一致 |
| color | `inherit`（L8 button） | `var(--sn-ink-2)`（#4a544d） | 不同来源 |

demo 内该位置的真实元素是 `<div class="source-alert"><span>…</span><button class="btn small">重试</button></div>`（`index.html` L82/L114），生效集（`q.py cascade ".source-alert .btn"`）= 上表 demo 列，容器侧 L56 `.source-alert{…}` + L56 `.source-alert .btn{margin-left:auto}`（实现 `sentinel.css:407` 对齐 ✓）。
补充否证：全 demo 检索 `padding:5px 10px` / `5px 10px` **零命中**（`grep -o "5px 10px" index.html | wc -l` = 0）；`10.5` **出现 2 次且都在同一行 JS 图标 path 坐标**（`grep -n "10.5"` → L137 `search:'<circle cx="10.5" cy="10.5" r="6.5"/>'`），无任何 CSS 声明使用 10.5px 字号。demo 中 radius 7px 的按钮族是 `.task-type button{padding:8px 10px;font-size:10px}` / `.applicability button{padding:8px 11px;font-size:11px}`，与实现值也不吻合。
→ 「`.sn-ghostbtn` 对应 `.btn.small`」**不成立**（映射关系不成立；实现值系自拟）。

### 7. 壳层几何六值与档位归因 —— **成立（gap 一项归因需修正）**

复算（探针 + 逐元素层叠，全部 @1440 顶层，无 media 命中）：

| 项 | 基础档（被顶掉） | 后置顶层块 | **生效值** | 实现落点 |
|---|---|---|---|---|
| 侧栏宽度 | L9 `.sidebar{…width:236px…}` | **L55** `.sidebar{width:232px}` | **232px** | `shell.css:102` grid 列 `232px`；`:328` 抽屉 `width:232px` ✓ |
| topbar 高度 | L9 `.topbar{height:72px;…}` | **L55** `.topbar{height:60px}` | **60px** | `shell.css:69` `--sn-topbar-h:60px` → `:163` `height:var(--sn-topbar-h)` ✓ |
| 内容列宽 | L10 `.content{max-width:1500px;…}` | **L55** `.content{max-width:1240px;padding:28px 32px 48px}` | **1240px** | `tokens.css:75` `--shell-w:1240px` → `sentinel.css:65` / `PageLayout.tsx:24` ✓ |
| 内容 padding | L10 `34px 38px 50px` | **L55** `28px 32px 48px` | **28px 32px 48px** | `sentinel.css:66`；`PageLayout.tsx:24` `sm:px-8 pt-7 pb-12` = 32/28/48 ✓ |
| 一级导航字号 | L9 `.navitem{…font-size:13px…}` | **L55** `.navitem{font-size:14px}` | **14px** | `shell.css:143` ✓ |
| topbar gap | **L9** `.topbar{…gap:20px…}` | 无后置覆写（L55 仅改 height） | **20px** | `shell.css:162` `gap:20px` ✓ |

`q.py grep-sel "topbar"` 全量核验：L9 / L55 之外只有 L21(@1150 `padding:0 24px`)、L22(@850 `height:62px;gap:12px`)、L23(@560 `.notification`)、L57(@900 `.task-fab`) —— @1440 全部不活动。
→ 六个**数值**全部 **成立**；"基础档 236/72/1500/34-38-50/13 是被顶掉的死声明"**成立**（同特异度 (0,1,0)，源顺序 L55>L9/L10 胜出）。唯一归因偏差：**topbar gap 20px 来自基础档 L9，不是后置 refinement 块**；实现侧 `shell.css:162` 的行内注释已写"demo L9 顶层 gap:20px"，与此一致，故不判为实现错误。

### 8. 560px 壳层档是否存在 / 900px 抽屉档 —— **成立（附 demo 自身冗余说明）**

- `@media(max-width:560px)`（demo L23）内共 **56** 条规则，其中涉壳者仅 2 条：`.drawer-content{padding:22px}`（这是文章抽屉面板，非壳层侧栏）与 `.topbar .notification{display:none}`（壳层子件隐藏，非尺寸/布局档位）。**无** `.sidebar` / `.main` / `.app` / `.content` 规则 → 「demo 不存在 560px 壳层（抽屉/布局）档」**成立**。
- 抽屉档复算：`@media(max-width:900px)`（L57）含 `.sidebar{width:232px;transform:translateX(-100%)}`、`.main{width:100%}`、`.content{padding:22px 18px 80px}`、`.mobile-bottom{display:flex;position:fixed;…}` → **900 为生效抽屉档，成立**。
- 需知悉（不影响判定）：L22 `@media(max-width:850px)` 亦有一条更早的抽屉声明（`.sidebar{transform:translateX(-100%);transition:.3s;width:236px}` / `.sidebar.open{transform:translateX(0)}` / `.main{width:100%}`），与 900 档重复且宽度值不一致（236 vs 232），属 demo 自身冗余/不一致；实现只保留 900 档并恒用 232px（`shell.css:324-331`）为正确取一。
复现：`q.py grep-sel "" | grep "(max-width:560px)"` / `… | grep "(max-width:900px)"`

### 9. 令牌面值与三主题定义存在性（`frontend/src/tokens/tokens.css`）—— **成立（面值口径 = 亮色主题；定义存在性全主题通过）**

块划分（脚本 `tokens_audit.py`）：`L21 :root`（基础/别名）· `L113 :root[data-theme="dark"]` · `L236 :root`（**亮色默认**，后置块）· `L371 :root[data-theme="paper"]` · `L478 :root`（别名）· `L499+ :root`（排版）。亮色令牌在 dark 之后声明，但 dark 块特异度 (0,2,0) > (0,1,0)，覆写关系正确。

面值三条（**亮色主题下成立；dark / paper 为有意覆写，非悬空**）：

| 令牌 | dark | light | paper | 断言值 |
|---|---|---|---|---|
| `--lime` | L215 `#c5f04b` ✓ | L351 `#c5f04b` ✓ | L456 `#E8C46A` | #c5f04b |
| `--lime-ink` | L217 `#0a1628` | L353 `#17221d` ✓ | L458 `#241f1b` | #17221d |
| `--color-success` | L159 `#00e5a0` | L298 `#2f7a55` ✓ | L405 `#2E6B4F` | #2f7a55 |

三主题均有定义（逐条行号，全部 ✓ 无缺失）：

| 令牌 | dark | light | paper |
|---|---|---|---|
| `--line` | L125 `rgba(148,180,220,.14)` | L249 `#e0e2d7`（= demo L54） | L420 `#E4DED2` |
| `--line-strong` | L126 `rgba(148,180,220,.30)` | L250 `#c9cdbf`（= demo L54） | L421 `#cfc6b4` |
| `--mint-dim` | L141 | L275 | L395 |
| `--red-dim` | L143 | L277 | L397 |
| `--bg-warning` | L196 | L336 | L443 |
| `--color-info` | L162 | L301 | L408 |
| `--color-finance` | L167 | L306 | L413 |
| `--color-security` | L166 | L305 | L412 |
| `--color-startup` | L168 | L307 | L414 |
| `--color-github` | L171 | L310 | L417 |
| `--cat-*`（8 个） | — | — | — |

`--cat-sec/ai/fin/startup/bid/general/github/tech` 定义在**基础 `:root` L93-100**（`--cat-sec: var(--color-security)` 等），基础块对三主题同时生效、且 `var()` 在使用点按主题解析 → 三主题均可用，**无悬空**（若按"必须逐主题各写一次"的严格口径计，则 `--cat-*` 与 `--text-on-lime`(仅 L354) 为单点定义，但均为设计意图，不构成 IACVT）。

悬空机械核验（`dangling.py`，范围 = `sentinel.css` L390-515 + `shell.css` L25-80 内**无 fallback 的 `var()`**，共 44 个名字，两层链路 `--sn-* → tokens.css → 三主题`）：**TOTAL PROBLEMS: 0**。
→ **成立**。

### 10. 可读性反算（WCAG 2.x，自算）—— **成立（实现注释中的 1.6:1 数字不成立）**

`/Users/duke/Documents/hotspot/.venv/bin/python3 /tmp/v9b3A/contrast.py`：

```
#ffffff on #c5f04b = 1.32:1   [FAIL]   demo .signal-bottom .btn 实际渲染（白继承自 .signal-card）
#17221d on #c5f04b = 12.42:1  [AAA]    实现 .sn-primary-btn（--sn-lime-ink）
#16201b on #c5f04b = 12.69:1  [AAA]    demo .btn.lime 生效 --ink（L54 后置值）
#0a1628 on #c5f04b = 13.76:1  [AAA]    dark 主题 lime-ink
#241f1b on #E8C46A =  9.74:1  [AAA]    paper 主题 lime-ink
#1c281f on #c5f04b = 11.61:1  [AAA]    demo .navitem.active 同族做法
lum(#c5f04b)=0.7470  lum(#ffffff)=1.0000  lum(#17221d)=0.0141
```

→ 白字压 lime 严重不可读（1.32:1，远低于 4.5:1 正文门与 3:1 大字门），改墨字 12.42:1 → **成立**；但 `sentinel.css:455` 注释写「白压 #c5f04b ~1.6:1」**数值不成立**（正确值 1.32:1）→ 记入末节 N-6。

---

## 新发现的未登记问题

按"demo 生效值 ≠ 实现值"列出，均附证据；是否已在 DEV-0471 登记由 owner 判定（本复核未读取该条目作为证据）。

- **N-1（影响"以 demo 为准"口径的一致性）**：`sentinel.css:453-456` 注释称 demo `.signal-bottom .btn` = `.btn` 基础几何（padding 11px 16px / 12px / min-height 40px）。实测该 DOM 元素带 `class="btn small"`，生效值为 `padding:8px 11px` / `font-size:11px` / `min-height:34px`（`q.py cascade ".signal-bottom .btn"`）。实现 `.sn-primary-btn`（`:457-459`）按基础几何落值 → 与该条"渲染生效值"口径不符，且注释本身是错误陈述。
- **N-2（令牌面值替换）**：`tokens.css:353` `--lime-ink:#17221d` 对应 demo `--dark`，而 demo `.btn.lime` 的 color 走 `var(--ink)` = **L54 后置生效值 #16201b**。差异对可读性无影响（12.42 vs 12.69），但"面值等价"这一说法需在文档里限定为"近似"。
- **N-3（源告警文字色）**：demo L56 `.source-alert{background:#fff2dc;border:1px solid #e8cf9f;color:#805f24}` 为**琥珀底 + 琥珀褐字**（自身对比 5.30:1）；实现 `sentinel.css:403-405` 用 `--sn-amber-dim` / `color-mix(--sn-amber 40%,--sn-line)` / `color:var(--sn-ink)` → 几何逐字对齐，文字色由"琥珀褐"改为正文墨色，属主观近似，未见 demo 侧依据。
- **N-4（radar 标签/数字自拟）**：demo L12 `.radar-label{font-size:11px;color:#455334}`（无字重、无字距），实现 `sentinel.css:475` 加 `font-weight:650;letter-spacing:.02em` 并用 `color-mix(--sn-lime-ink 72%, --sn-lime)`；demo `.radar-num`（L12）无 `font-family`，实现 `:476` 加 `font-family:var(--sn-num)`（JetBrains Mono）。demo `.radar-bars i{background:#263b26}` → 实现 `:478` `var(--sn-lime-ink)`。均为自拟映射值。
- **N-5（缺失声明）**：demo L12 `.radar-link{…;z-index:1}` 有 `z-index:1`，实现 `sentinel.css:479-483` `.sn-radar-link` 未写 z-index（父卡 `:after` 装饰环绝对定位，存在层叠暴露风险）。
- **N-6（注释数值错误）**：`sentinel.css:455`「白压 #c5f04b ~1.6:1」应为 **1.32:1**（见第 10 条复现）。方向不变，量级失真。
- **N-7（反白文字非纯白）**：demo `.signal-card{color:white}`，实现经 `--sn-inv-ink` = #f5f4ef（`tokens.css:348`）。视觉近同，但按"层叠生效值"口径属替换。
- **N-8（demo 侧栏装饰环参数被改）**：demo L12 `.signal-card:after{width:380px;height:380px;right:-100px;top:-160px;box-shadow:0 0 0 45px #ffffff03,0 0 0 90px #ffffff03}`；实现 `sentinel.css:436-440` 为 310/310/-130/-110 + `color-mix` 32px 单层。装饰件几何不一致（demo 原值可直接照搬）。

无其它未登记项：本批范围内无悬空令牌（第 9 条机械核验 0 问题）、`.sn-*/tokens` 三主题定义齐备。

---

## 附：复现命令

```bash
cd /Users/duke/Documents/hotspot && unzip -o -q docs/sentinel-v9-linked-demo.zip -d /tmp/v9x
cd /tmp/v9b3A && /Users/duke/Documents/hotspot/.venv/bin/python3 cascade.py 1440        # 解析器自检
P=/Users/duke/Documents/hotspot/.venv/bin/python3
$P q.py cascade ".signal-bottom .btn"      # 断言 3 / N-1
$P q.py cascade ".source-alert .btn"       # 断言 6
$P q.py cascade ".signal-card"             # 断言 2
$P q.py probe "button btn" body            # 断言 4
$P q.py probe "button btn small" body      # 断言 4/6
$P q.py grep-sel "btn.lime" ; $P q.py grep-sel ":root"   # 断言 5 / 7 / 9
$P q.py grep-sel "" | grep "(max-width:560px)"           # 断言 8
$P tokens_audit.py ; $P dangling.py ; $P contrast.py     # 断言 9 / 10
```
