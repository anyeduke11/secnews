

> **本文件只保留最近 18 条 DEV 记录（上限 50 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0452_DEV-0452.md`](docs/devlog/archive-DEV-0452_DEV-0452.md)。
> 条目数超过 50 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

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
## [DEV-0463] v0.9.0 V2: 引擎边界 B1~B4 放开 + 自动执行闭环（toolguard / deny 规则集 / 回执表 migration 146 / run_auto_execute_tick）

- **时间**: 2026-12-02
- **类型**: core 内功能（backend:agent_engine · backend:services · backend:repository · backend:scheduler）+ 引擎侧新增守卫（agent-engine:src）+ 1 个新 job + migration 146 + 单测/演练脚本；**无版本 bump**（`backend/version.py` 仍 0.8.12，v0.9.0 未发版）
- **关联模块**: backend:agent_engine · backend:services（command_guard / execution_runner / intel_service / kpi_service）· backend:repository（run_repo / run_receipt_repo / migrations）· backend:scheduler（jobs / scheduler / extensions）· agent-engine:src（toolguard）· scripts（drill_v090_v2）· docs:权威PRD / PI_SCOPE / CHANGELOG
- **关联文件**: `agent-engine/src/toolguard.ts`（新增，493 行）+ `agent-engine/tests/toolguard.test.ts`（29 例） / `backend/agent_engine/{agentdir,config,client,supervisor}.py`（`write_tool_policy` / allowlist / 默认 `none`） / `backend/services/command_guard.py`（`deny_reason_argv` / `deny_reason_command` / `validate_command_exec` / `validate_command_exec_string` / `exec_deny_policy_payload`） / `backend/repository/migrations/146_v2_run_receipts.sql` + `backend/repository/run_receipt_repo.py`（新增） / `backend/repository/run_repo.py`（`list_queued_with_approved_plan`） / `backend/services/kpi_service.py`（`run_receipt_stats`） / `backend/services/execution_runner/runner.py`（`ExecutionResult.missing`） / `backend/services/intel_service.py`（接 `sessions`/`skills`） / `backend/config/__init__.py`（`pi_executor_enabled=True`） / `backend/scheduler/jobs/maintenance.py`（`_run_auto_execute_tick` / `run_auto_execute_tick_job`）+ `backend/scheduler/jobs/__init__.py` + `backend/scheduler/scheduler.py` + `backend/extensions/__init__.py` / `scripts/drill_v090_v2.py`（新增） / `backend/tests/{test_agent_engine_v2_boundary,test_run_auto_execute,test_v2_run_receipts}.py`（新增） / `docs/v0.9.0/V0.9.0_PI_SCOPE.md`（§1 B2 偏差 + §2/§3/§4 状态） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§4 V2 行 + V2 任务表 + §6 数字） / `docs/CHANGELOG.md`
- **触发**: owner「对于前期裁决限制进行全部放开……连安全闸一起放开（引擎获得写/执行能力）」+ v0.9.0 goal K2 内核（`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §4 V2）。唯一实现与验收依据 = `docs/v0.9.0/V0.9.0_PI_SCOPE.md` §1 **B1 目录 allowlist / B2 复用 `command_guard` 黑名单 / B3 env 显式白名单 / B4 全工具审计 + 写快照**。
- **实现要点**:

| # | 内容 | 关键决策 / 偏差（Rule 7 显式记录） |
|---|------|-----------------------------------|
| B1 | 目录 allowlist：`AGENT_ENGINE_ALLOWED_PATHS` 默认**空**（fail-closed）；`agentdir.write_tool_policy(cfg)` 物化 **`tool-policy.json`**（`repoRoot`/`allowedPaths`/`protectedPaths`=[backend, agent-engine]/`sessionsDir`/`auditLog`/`snapshotsDir`/`snapshotMaxBytes`=2MB/`commandDeny`）；cwd 下发到引擎子进程；`toolguard.ts::judgePath` 做 `realpath` 归属判定 | **偏差①**：`tool-policy.json` 为新增策略载体，**不替代**既有 `tools-registry.json`（后者职责 = `builtin_fetch` 端点白名单，两者并存）；**偏差②**：`protectedPaths` 硬拒 backend/agent-engine，属 B1 收紧而非放开 |
| B2 | `command_guard.py` 新增 deny 规则集：`deny_reason_argv` / `deny_reason_command` / `validate_command_exec` / `validate_command_exec_string` / `exec_deny_policy_payload()`（12 键，经 `tool-policy.json` 的 `commandDeny` 下发引擎） | **偏差③**：PI_SCOPE §1 B2 原称「复用 command_guard 黑名单」，实测该文件**只有 argv[0] 白名单、无黑名单** → 新增 deny 规则集；**不改** `validate_command_argv` 的三方既有消费语义；docstring 与 PI_SCOPE §1 B2 均指向 DEV-0463 |
| B3 | `AGENT_ENGINE_TOOLS` env 显式白名单，默认 **`"none"`** → 零工具暴露；`supervisor._env` 默认 `none`；删 env 即回滚 | 与 `tools-registry.json` 的关系：前者控「暴露哪些工具」，后者控「builtin_fetch 能访问哪些端点」 |
| B4 | 全工具审计落 JSONL（**不含输出正文**）+ write/edit **变更前全文快照**入 `tool-snapshots/`（after 摘要进审计 JSONL）；`createToolGuard` 经 `tool_call`（执行前阻断）/ `tool_result`（观测）钩子 | 快照超 `snapshotMaxBytes` **跳过落盘**并审计标注 `snapshotSkipped`（非截断、不静默）；drill 验证快照可还原 `ORIGINAL` 且审计行无正文 |
| 双闸 | `pi_executor_enabled` 默认 **`True`**（原默认关）+ gate `agent_engine` 默认开 → 消除「gate 开、执行体关」语义相反 | 运行态仍受 `AGENT_ENGINE_TOKEN` fail-closed 约束（无 token 不 spawn） |
| job | `run_auto_execute_tick`（600s，`maintenance.py:550` 同步体 / L612 async 包装）：只取 `status='queued'` 且 `$.status='approved'`，逐条 claim(executor='pi')→start→`execution_runner.execute_and_settle(run_id, envelope, workspace="workspace/runs/{run_id}")`；异常 `_settle_abandoned_run` 判 failed；已在 `extensions.EXTENSION_JOBS["agent_engine"]` 登记并注册调度器 | jobs 54 → **55** |
| 回执 | migration **146 `v1_run_receipts`** + `run_receipt_repo.py`；`ExecutionResult.missing: list[str]`（"run"/"artifact"/"receipt"）；`kpi_service.run_receipt_stats(days=7)` 纯 SQL 聚合（`auto_run_7d` 口径 = `trigger_source != 'user'`；`receipt_rate = with_receipt / runs_7d`） | **偏差④**：V2-6 原计划给 `v1_runs` 补列，实测已有 `plan_json/plan_hash/executor` 满足可查性 → **改落独立回执表** `v1_run_receipts`，不补列 |
| 接线 | `intel_service.py` 接 `sessions.py` 命名会话（`client.use_session(f"intel:{anchor}", "intel", skill=domain)`）+ `skills.py::load_skill`，此前二者零生产调用方 | — |

- **验证（门禁，附复跑命令）**:
  1. **红线演练（隔离库）**: `.venv/bin/python3 scripts/drill_v090_v2.py` → **`=== 25/25 PASS ===`**：B1 allowlist=workspace/docs + protected=backend/agent-engine；`commandDeny` 12 键与 `exec_deny_policy_payload()` **逐键相等**；`judgePath` 7 用例 `bad=[]`（含 `../` 与符号链接逃逸，理由含「逃逸」）；双侧 8 拒 3 放（`漏=[]` / `误杀=[]`）；B4 审计行无输出正文 + 快照还原 `ORIGINAL`；B3 默认 `none` / 显式放开；5 run 全 `succeeded`（executor 全 `pi`、artifact 5/5、receipt 5/5）；`auto_run_7d [5]`、`receipt_rate [1.0]`、`queued>24h [0]`；第 3 轮 tick `{'attempted': 0, 'done': 0, 'failed': 0, 'skipped': 0}`（幂等）。
  2. **后端定向**: `test_v2_run_receipts.py` **8 passed**；`test_run_auto_execute + test_agent_engine_v2_boundary + test_agent_engine + test_agent_engine_b1 + test_execution_runner + test_intel_service + test_pusher_chain_e2e` 联跑 **184 passed**。
  3. **引擎侧**: `cd agent-engine && npx vitest run` → **78 passed / 6 files**（toolguard 29 / config 9 / runtimeResume 5 / persistence 7 / builtins 11 / server 17）。
  4. **架构门**: `.venv/bin/python3 scripts/generate_meta.py --check` → **exit 0**，`{"jobs":55,"collectors":19,"routers":94,"services":151,"core_routers":73}`；migration SQL 文件数 `143`（001-146 缺号 066-069 = 142 个编号；另有 046 的 up/down 双文件 +1 = 143）。
- **线上运行态（fail loud，如实记录）**: 段 6 只读基线 `{"runs_7d": 0, "auto_run_7d": 0, "receipts": "unavailable (migration 146 pending: 需重启后端 init_db)"}` —— **运行中后端仍是旧代码**，migration 146 未应用、`run_auto_execute_tick` 未装载；V2 线上退出条件需 owner 重启后端后自然累积，**不以演练数字冒充线上达成**。
- **DEV_LOG 三层结构维护（本批）**: 写入 DEV-0463 后主文件达 **26 条 / 129,444 B**（超 25 条与 120KB 双阈值），`md5 -q ~/.ai-usage/scripts/split_devlog.py` = `de4a65b74f913f462232a30e14753ce6`（与 `AGENTS.md` 登记一致）→ 运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 25` → 主文件 **23 条 / 119KB**，新归档 `docs/devlog/archive-DEV-0440_DEV-0438.md`（3 条），`DEV_LOG_INDEX.md` 重生成 **329 条（主 23 + 归档 306）**，`AGENTS.md` 台账行同步（归档 17 文件）。复跑：`grep -c '^## \[DEV-' DEV_LOG.md` → `23`；`ls docs/devlog/ | wc -l` → `17`。
- **Rule 12 fail loud（跳过/未做项，逐项披露）**:
  1. **引擎真写/快照的 LLM 工具调用链未在线取证** —— `.env` / `backend/.env` 均无 `AGENT_ENGINE_TOKEN`，引擎子进程无法 spawn；本轮以**直驱 `agent-engine/dist/toolguard.js`** + 引擎 78 单测 + drill 25 项覆盖接缝替代，未走真实模型触发路径。
  2. **未重跑全量 pytest** —— 本批以定向 184 passed + 8 passed 组合取证；全量基线仍为 DEV-0461 的 **4,945 passed / 5 skipped**。若 reviewer 要求全量背书，此为可指认缺口。
  3. **`AGENT_ENGINE_ALLOWED_PATHS` 首发目录清单待 owner 确认** —— 演练使用隔离值 `workspace/,docs/`，生产未配置默认空 → fail-closed；不代表生产选择。
  4. **`test_feature_gates.py` 与其它文件联跑失败**（cve_sync_to_security / mp2_extract / kl_pipeline_heartbeat），单独跑通过 → 既有跨文件顺序/隔离干扰，与本批改动无关，不在本批修。
  5. 已知门禁口径：`run_receipt_rate` 分母为窗口内全部 run（含 user 触发），非仅自动执行；口径已写入 `kpi_service.run_receipt_stats` docstring 与 PRD §4 V2 行。
- **收口判定**: V2 代码态/测试态/演练态全绿；待 F5 独立复核 `reviews/B-V2.md` 后收口。
- **F5 复核处置（`reviews/B-V2.md`）**: 声明 1~10/11-num/11-rule7/12 **成立**；唯一**不成立=11-snap**（旧「前后摘要/超限截断」→ 实为 `.before` 全文 + after 摘要入审计 + 超限跳过标 `snapshotSkipped`）。判**可收口（有条件）＝只修文档**：已回改 PI_SCOPE/PRD/CHANGELOG/CLAUDE/migration(143·001-146·046 双文件·146)/drill 基线(`!= 'user'`)/本条 B4 与迁移说明。**复跑** drill `25/25`+meta exit 0。**遗留**：无 token 在线取证(`无法判定`)/线上 146 待 owner 重启/建议 `loadToolPolicy` 缺 `commandDeny` 键改告警。
## [DEV-0462] v0.9.0 V1 收口: F5 复核 `reviews/B-V1.md` 12 条逐条回改（口径/锚点/时点/测试/忽略项）

- **时间**: 2026-12-02
- **类型**: non-core 文档回改为主 + 1 处代码注释 + 2 例单测；**无业务逻辑改动、无 migration**（V1 代码态不变，仅按 F5 门修正台账与取证口径）
- **关联模块**: docs:权威PRD · docs:CHANGELOG · DEV_LOG · backend:services（注释）· backend:tests · 仓根 .gitignore
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§3.6 #1/#2/#3/#4 + §4 V1 行 + 附录 B `hotspots`/`intel_items` 行） / `DEV_LOG.md`（DEV-0461 条目就地修正 8 处 + 本条） / `docs/CHANGELOG.md`（v0.9.0 V1 段 4 处 + Known gaps） / `backend/services/advice_service.py`（`active_suppression` docstring 写侧前提改符号锚点） / `backend/tests/test_advice_auto_tick.py`（+2 例 env 断言） / `.gitignore`（+3 条本地产出） / `reviews/B-V1.md`（首次入仓） / `AGENTS.md`（DEV_LOG 台账行同步：25 条 / 116KB、索引 328 条、归档 16 个文件） / `DEV_LOG_INDEX.md` + `docs/devlog/archive-DEV-0437_DEV-0437.md`（脚本重生成，非手改）
- **触发**: V1 两笔 commit（`3778641` 代码 / `3ab0022` 文档）后，无上下文只读 reviewer 出 `reviews/B-V1.md`（388 行）判 **暂不可收口**，列 12 条。收口最小动作（复核原文）＝「修 #1~#6 + 补 #7/#8 时点标注，**无需重新全量取证**；V1-5 金标集消融仍按 PRD L417『代码未达』留在 V1 出口条件内，不得因本次收口而视为达成」。
- **12 条逐条处置**:

| # | 级别 | 复核要点 | 处置 | 复跑证据 |
|---|------|----------|------|----------|
| 1 | 高 | `advice_suppressions` 数字不可复现且句内自相矛盾（126/17 vs 快照 126/13） | 三处（DEV-0461 验证段 / CHANGELOG / PRD §3.6 #2）统一为**双口径**：修复前一致性快照 `126 行 / 13 distinct / blocking_now=13 / stale_expired=0`（旧记 17 系不可复现，按快照复算更正）；修复后活库 `145 行 / 20 distinct / reverted=0`（测点 2026-12-02 06:32 +0800） | `sqlite3 -readonly /tmp/hotspot-pre-v1-20261202-0544.db "select count(*),count(distinct intel_ref) from advice_suppressions;"` → `126\|13`；`sqlite3 -readonly backend/hotspot.db "select count(*),count(distinct intel_ref),sum(reverted) from advice_suppressions;"` → `145\|20\|0`（复核时点该值为 144，活库随旧进程继续落库抖动） |
| 2 | 高 | sweep 三步语义与代码相反（文档写「超龄低置信自动确认」，代码 (a) 是 `conf ≥ θ` **无年龄条件**） | DEV-0461 要点 4 / CHANGELOG L10 / PRD §3.6 #3 三处按代码 docstring 重写：(a) `confidence ≥ θ`（`HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 默认 0.6，钳位 [0,1]）即自动确认，无年龄条件 (b) `created_at` 超 `HOTSPOT_INTEL_BACKLOG_AGE_DAYS`（默认 7，`≤0` 钳为 1）**且** conf < θ → `archived` (c) draft > `HOTSPOT_INTEL_DRAFT_QUEUE_CAP`（默认 50，`≤0` 关闭该步）溢出降级 | `sed -n '208,230p' backend/scheduler/jobs/maintenance.py`（docstring 自身即此口径）；行为断言新增 `test_intel_auto_confirm_conf_default_and_clamp_range` |
| 3 | 中 | env 名不存在：`HOTSPOT_INTEL_DRAFT_AGE_DAYS` | DEV-0461 已改正为 `HOTSPOT_INTEL_BACKLOG_AGE_DAYS`（本条与 #2 同处一并修） | `git grep -n "HOTSPOT_INTEL_DRAFT_AGE_DAYS"` → 全仓 0 命中（本批复跑确认） |
| 4 | 中 | 行号锚点错：写侧前提 `L450` 实 `L486`（复核时点）；`INTEL_DOMAIN_BOOST_BRIDGE L85-` 实 `L96` | DEV-0461 两处锚点改正；`advice_service.py` 内 `active_suppression` docstring 同错（原写「见 L450」）→ **改为符号锚点**「见 `generate_for_intel` 内 `_record_suppression` 调用点」，不再依赖行号。**行号漂移实证**：本批把该 docstring 的写侧前提行由 1 行改 2 行后，`if not created and len(blocked) == len(profiles) and blocked:` 已从复核时点的 **L486 → L487**，即「以数字行号作长期锚点」在本批内就已失效，故 DEV_LOG L51（DEV-0461 要点 3）与 PRD §3.6 全部改为符号锚点 + 一次性「DEV-0462 复跑 = L487」快照 | `git grep -n "advice_service.py:450\|L85-" -- DEV_LOG.md docs/CHANGELOG.md docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md backend/services/advice_service.py` → 0 命中（本批 06:45 复跑）；`grep -n "len(blocked) == len(profiles)" backend/services/advice_service.py` → `299`（docstring）与 `487`（代码判定） |
| 5 | 中 | `boost_uniform` 括注与代码不符（写成「命中但乘子=1」，代码是 `len(items) - applied`） | DEV-0461 要点 2 括注改为代码 docstring 口径：「乘子按 1.0 计数的条数 = `len(items) - boost_applied`，**含未入桥项**，与 `key_miss` 非互斥」 | `sed -n '406,410p' backend/scheduler/jobs/maintenance.py` |
| 6 | 中 | `pool=14 / boost_applied=14` 未标测点、当前不可复现 | DEV-0461 / CHANGELOG / PRD §3.6 #1 / §4 V1 行四处加**测点**（05:44 +0800 sweep 前 pool=14）＋「`_recent_confirmed_intel()` 为滚动 24h 窗口」＋滚动现值（06:30 pool=45）＋只读复跑命令 | 本批 06:41 +0800 复跑：`2026-12-02 06:41:06 … 45 {'boost_applied': 45, 'boost_uniform': 0, 'key_miss': 0} True`（exit 0） |
| 7 | 中 | PRD §3.6 #1 的 `8,855 other / 1,467 四域` 不可复现（两数之和 > 任一可测总行数） | **复核所指文本不可定位**（Rule 7 显式记录，不折中、不为其编造解释）：该组数字在 HEAD 与当前工作树的 PRD/DEV_LOG/CHANGELOG 中均不存在，仅出现在 `reviews/B-V1.md` 自身。按复核意图改为「以当前 SQL 复写 + 标测点」：PRD 附录 B `hotspots` 行加 06:32 +0800 复测 `10,286`（`other 8,941 / security_tech 709 / threat_intel 532 / vulnerability 72 / compliance_regulatory 32`，四域和 1,345，8,941+1,345=10,286 自洽）；`other` 占比由 93.6%（立项测点）降至 **86.9%** | `git show HEAD:docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md \| grep -c '8,855'` → `0`（DEV_LOG/CHANGELOG 同 0）；`git grep -n "8,855\|1,467" -- '*.md' \| grep -v reviews/` → 0 命中；`sqlite3 -readonly backend/hotspot.db "select intel_domain,count(*) from hotspots group by 1;"` |
| 8 | 中 | 附录 B `intel_items 155 / draft 129（83%）` 与 §3.6/§4 的 `192 / 50 / 26.04%` 并存无时点 | 附录 B 该行改为**双时点**：立项基线（2026-12-02 05:00 sweep 前）155/129 → sweep 后 192/50 = 26.04% → 旧进程未注册新 job 时 06:32 复测 202/58 = **28.7%**；并随附复跑 SQL | `sqlite3 -readonly backend/hotspot.db "select status,count(*) from intel_items group by 1;"` → `archived 82 / confirmed 57 / draft 58 / rejected 5`（本批 06:41 复跑同值） |
| 9 | 低 | 运行期表述用现在时夸大生效范围 | DEV-0461 副收益句与 PRD §3.6 #2 ✅ 段统一加「**代码态**」限定 + 「运行态待后端重启生效」；PRD §3.6 #3 加**运行期漂移（fail loud）**段：`26.04% → 26.7% → 28.7%` 持续上升，**重启后端是 V1 运行期前置** | 复核期间 `advice_suppressions` 135→144 行（本批再增至 145），新增行全为 `no_relevant_profile` → 旧进程仍在重复落库，佐证重启未发生 |
| 10 | 低 | 两个 env 在 `backend/tests/` 零引用；`AGE_DAYS ≤ 0` 钳为 1（非关闭）未写入文档 | `backend/tests/test_advice_auto_tick.py` 新增 2 例：`test_intel_backlog_age_days_default_and_clamp_floor`（默认 7 / `30` 原样 / `0` 与 `-5` 钳为 **1** / 脏值回落 7）、`test_intel_auto_confirm_conf_default_and_clamp_range`（默认 0.6 / `1.5`→1.0 / `-0.2`→0.0 / 脏值回落 0.6）；DEV-0461 要点 4 与 CHANGELOG 已写明 (b) 的 `≤0` 语义与 (c) **不同** | `.venv/bin/python3 -m pytest backend/tests/test_advice_auto_tick.py -q -p no:randomly` → **23 passed**（本批前 21） |
| 11 | 低 | 本批代码位移使 PRD §3.6 既有**修复前**锚点整体失效 | §3.6 #1/#2/#3/#4 四行统一策略：旧行号显式限定为「**修复前锚点（DEV-0461 前）**」＋同处给出符号级现行定位（`_rank_by_interest` = `maintenance.py:351`、`INTEL_DOMAIN_BOOST_BRIDGE` = `interest_engine_service.py:96`、`get_intel_domain_boost_map()` = 同文件 L384；`advice_service.py` `def _record_suppression` L243 / `def active_suppression` L282 / 生成前回读 L368 / 写侧 L393、L488；`advice_api.py` `@router.get("/suppressions")` L128 / `@router.post("/suppressions/{suppress_id}/revert")` L144）；#4 行的 `advice_service.py:334-351` 一并改符号锚点（`MATCH_THRESHOLD` L50 / `def match_score` L85 / `if score < MATCH_THRESHOLD` L413） | `grep -n "^INTEL_DOMAIN_BOOST_BRIDGE\|^def get_intel_domain_boost_map" backend/services/interest_engine_service.py`；`grep -n "def active_suppression\|def match_score\|MATCH_THRESHOLD = " backend/services/advice_service.py` |
| 12 | 低 | `_inspect_sentinel/`、`docs/sentinel-v9/`、`sentinel-v9.html` 未入 `.gitignore` | `.gitignore` 末尾新增 3 条（标注为 v0.9.0 立项期本地探索产物，权威口径已入 PRD） | `git status --porcelain` → 三项不再出现（`git check-ignore -v sentinel-v9.html docs/sentinel-v9 _inspect_sentinel`） |

- **附加就地修正（复核外的自查）**: DEV-0461 退出判据①② 行有一处重复句（「`_recent_confirmed_intel()` 是滚动窗口」写了两遍）与复跑命令内多余的 `InterestEngineService as I`（未使用，影响命令可读性），已一并清理为与 PRD §3.6 #1 同一条复跑命令。
- **DEV_LOG 三层结构维护（本批）**: 写入 DEV-0462 后主文件达 **26 条 / 123,565 B**（超 `--keep 25` 与 120KB 双阈值），运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 25`（指纹先校验 `md5 -q` = `de4a65b74f913f462232a30e14753ce6`，与 `AGENTS.md` 登记一致）→ 主文件 **25 条 / 116KB**，`DEV-0437` 归档至 `docs/devlog/archive-DEV-0437_DEV-0437.md`，`DEV_LOG_INDEX.md` 同步为 **328 条（主 25 + 归档 303）**。复跑：`grep -c '^## \[DEV-' DEV_LOG.md` → `25`；`ls docs/devlog/ | wc -l` → `16`。
- **门禁（本批实测）**: `.venv/bin/python3 -m pytest backend/tests/ -k "intel or advice or interest" -q --tb=short -p no:randomly` → **200 passed / 4752 deselected（35.29s，exit 0）**；`python3 scripts/generate_meta.py --check` → **exit 0**，`{"jobs":54,"collectors":19,"routers":94,"services":151,"core_routers":73}`（本批未动注册代码）；`.venv/bin/ruff check backend/tests/test_advice_auto_tick.py backend/services/advice_service.py backend/scheduler/jobs/maintenance.py` → All checks passed。
- **Rule 12 fail loud（跳过/未做项，逐项披露）**:
  1. **未重跑全量 pytest** —— 依复核明示「无需重新全量取证」，本批改动为文档 + 注释 + 2 例纯函数断言（`_intel_backlog_age_days` / `_intel_auto_confirm_conf` 无 DB 依赖）；全量基线仍为 DEV-0461 的 **4,945 passed / 5 skipped**（`/tmp/pytest-full-v1.log`）。若 reviewer 认为注释改动也需全量背书，此为可指认缺口。
  2. **V1 出口条件未全部达成**：V1-5 金标集 n≥30 消融脚本**仍未落地**（与 AC-13 同源），本批**不**因 F5 收口而视为达成；PRD §4 V1 行仍标 ❌ 留在出口条件内。
  3. **运行态仍为旧进程**（PID 99517）：`intel_backlog_sweep` 已注册于代码态但调度器未装载，draft 积压率因此仍在上升（26.04%→28.7%）；`kill` 类命令在本代理禁用清单内，重启归 owner。
  4. **未做（超本批范围，登记后续）**：PRD §3.6 #5 与 §6.2 前端数值仍未逐条复跑；`ruff check backend/` 全量 246 项既有债未顺手修；`/api/health` 缺 `components.exec` 归 V2/V4。
  5. `docs/CHANGELOG.md` Known gaps 中 `86.9%` 与 `93.6%` 为**不同测点**（06:32 复测 / 立项基线 `docs/v0.8.10/STATUS_REPORT_2026-11-29.md#L87`），已标来源而非改写原值。
- **收口判定**: F5 12 条处置完毕（#7 以「复核引用文本不可定位 + 按意图复写」结，#1~#12 无遗留未修项），V1 代码态与文档态一致，**V1 批次按 F5 门收口**；运行期生效与金标集消融作为两条明示遗留项继续挂在 PRD §4 V1 行。
## [DEV-0461] v0.9.0 V1: K3 学习回路真生效（boost 桥 / suppression 回读 / draft 有界队列 + 背压）

- **时间**: 2026-12-02
- **类型**: core 内功能修复（backend 调度 + 服务层）+ 新增 job 1 个 + 单测；**无 migration**
- **关联模块**: backend:scheduler/jobs · backend:services · backend:repository（只读复用）· docs:权威PRD
- **关联文件**: `backend/services/interest_engine_service.py`（`INTEL_DOMAIN_BOOST_BRIDGE` L96-、`get_intel_domain_boost_map()` L384） / `backend/scheduler/jobs/maintenance.py`（`_rank_by_interest` L351、`_run_intel_backlog_sweep` L208、`intel_backlog_sweep_job` L303、`_INTEL_DRAFT_QUEUE_CAP_DEFAULT` L181、`intel_extraction_job` 背压块） / `backend/services/advice_service.py`（`_active_profile_ids` / `active_suppression` L282、生成前回读调用点） / `backend/services/intel_service.py`（`archive()`） / `backend/scheduler/scheduler.py`（job 注册） / `backend/scheduler/jobs/__init__.py`（import + `__all__`） / `backend/tests/test_advice_auto_tick.py` / `backend/tests/test_advice_suppression.py`（`TestSuppressionReadback`） / `backend/tests/test_feature_gates.py`（jobs 53→54） / `docs/ARCHITECTURE.md`（generate_meta --fix） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（§3.6 #1/#2/#3 + §4 V1 行 + V1 详细任务状态列） / `docs/CHANGELOG.md`
- **动机（PRD §3.6 三断点）**: `PRACTICE_DOMAINS`（10 实践域）∩ `IntelDomain`（4 真实域）= `set()` → advice 排序节点 boost 恒 1.0 空转；`advice_suppressions` 生成路径不回读 → 学习闭环未合上；`intel_items` draft 立项时点 129/155=83% 无降级机制。
- **实现要点**:
  1. **V1-1 桥而非改轴**（owner 裁决「新增 intel_domain 维度查表，不改全局键轴」）：`INTEL_DOMAIN_BOOST_BRIDGE` 一对多映射（值为 `PRACTICE_DOMAINS` 中文名，复跑：`.venv/bin/python3 -c "from backend.services.interest_engine_service import INTEL_DOMAIN_BOOST_BRIDGE as b; print(b)"`）`compliance_regulatory→(合规管理,数据安全)` / `security_tech→(防御运营,应用安全,密码应用,AI安全,数据安全)` / `vulnerability→(漏洞挖掘,渗透攻防)` / `threat_intel→(威胁狩猎,应急响应)`；`other` **刻意不入表**（不参与加权，走 base 分并计 `key_miss`）。聚合口径 = **mean**：`max` 会让负反馈永不生效，`min` 会因单域误伤整条情报。
  2. **V1-2 三计数**：`_rank_by_interest(items, *, stats=None)` 不改写入参，产出 `boost_applied`（乘子≠1 实际生效的条数）/ `boost_uniform`（乘子按 1.0 计数的条数 = `len(items) - boost_applied`，**含未入桥项**，与 `key_miss` 非互斥）/ `key_miss`（未入桥的条数），并计入 advice tick 返回值与日志。兴趣引擎抛异常 → 退回上游「最近优先」原序，链路不停摆（R2 可见降级）。
  3. **V1-3 回读 + 画像集覆盖过期**：`active_suppression(intel_ref, *, repo, profile_repo)` 为**唯一判定口**（服务层与 advice tick 共用）；仅 `decision='no_relevant_profile'` 且 `reverted=0` 参与阻断；`no_profile` 属环境态不永久封禁。**本批新发现并修复的设计缺陷**：若只按 `intel_ref` 阻断，「先挡 13 条、后配新画像」会让这些情报永久静默 —— 正是本版本要消灭的静默失败类型。故增加覆盖判定 `current ⊆ judged` 才继续阻断（成立前提 = 写侧 `advice_service.py::generate_for_intel` 内 `if not created and len(blocked) == len(profiles) and blocked:` 判定（DEV-0462 复跑 = L487）保证 `candidate_profiles` 是判定时全量 active 画像集）。回读/画像读取失败一律 **fail-open**（不阻断生成），与写侧 fail-soft 对称。
  4. **V1-4 有界评审队列 + 创建侧背压**：job `intel_backlog_sweep`（`IntervalTrigger(hours=6)`）三步 = (a) `confidence ≥ θ`（`HOTSPOT_INTEL_AUTO_CONFIRM_CONF`，默认 0.6，钳位 [0,1]）**即自动确认，无年龄条件**；(b) `created_at` 超 `HOTSPOT_INTEL_BACKLOG_AGE_DAYS`（默认 7，`≤0` **钳为 1** 而非关闭）且 conf < θ 降级 `archived`；(c) draft 数 > `HOTSPOT_INTEL_DRAFT_QUEUE_CAP`（默认 50，`≤0` 关闭该步，脏值回落默认）时按「低置信优先、同级取最旧」溢出降级。`intel_extraction_job` 投料前统计 draft 条数，超限 WARN 并本轮跳过。**引入 (c) 的实测理由**：161 条 draft 全部产自 2026-12-01 单日批量（age<7d 零命中），θ=0.6 仅能确认 29 条 → 132/192=68.8% 不收敛；单靠 TTL 达不到 <30% 判据。
  5. **降级态选 `archived` 而非新增 `stale`**：`IntelItemStatus` 四态已含 `ARCHIVED` 且 `intel_items.status` 无 SQL CHECK → 零 migration。`intel_service.archive()` 与 `reject()` 三点刻意差异：不记 dislike 负反馈、不联动 `dismiss_for_intel`、不计人工驳回（否则系统学习被"我没来得及看"污染）。
- **验证（真库取证，改动前已 `.backup` 一致性快照 `/tmp/hotspot-pre-v1-20261202-0544.db` 131,661,824 B）**:
  - 退出判据①②：`_recent_confirmed_intel(24)` → pool=14；`get_intel_domain_boost_map()` → `{compliance_regulatory:1.0628, security_tech:1.0025, vulnerability:0.9073, threat_intel:1.06}`；`boost_stats={boost_applied:14, boost_uniform:0, key_miss:0}`；将 `get_intel_domain_boost_map` 置空后 `ablated_stats={boost_applied:0, boost_uniform:14}` 且 `ordering_changed=True`。**测点**：以上为 2026-12-02 05:44 sweep **前**、滚动 24h 确认池口径；`_recent_confirmed_intel()` 是**滚动窗口**（非静态集合），sweep 新确认 29 条后复跑现值 **pool=45 / boost_applied=45 / boost_uniform=0 / key_miss=0 / ordering_changed=True**（2026-12-02 06:30 +0800 测点，随确认量增长）。复跑（只读）：`.venv/bin/python3 -c "from backend.scheduler.jobs import maintenance as m; s={}; p=m._recent_confirmed_intel(24); r=m._rank_by_interest(p, stats=s); print(len(p), s, r[:5]!=p[:5])"`
  - 退出判据③：实跑 `_run_intel_backlog_sweep()` → `scanned=161 confirmed=29 archived=0 archived_overflow=82 queue_cap=50 failed=0 draft 161→50 total_intel=192 backlog_rate=0.2604 threshold=0.6 age_days=7 truncated=False`；SQL 独立复核 `select status,count(*) from intel_items group by 1` → `archived 82 / confirmed 55 / draft 50 / rejected 5`。
  - 阻断回读复核（**快照口径** = `/tmp/hotspot-pre-v1-20261202-0544.db`）：`advice_suppressions` 126 行 / **13** distinct `intel_ref`（全部 `no_relevant_profile` + `judged_by='ai'`，其中 13 refs 现为 confirmed）→ 修复后 `active_profiles=1 / suppress_refs=13 / blocking_now=13 / stale_expired=0`。副收益：修复前每 tick 对 13 条重复走 AI 语义判定并重复落库（126/13≈每条 10 轮），**代码态**已于 LLM 之前剔除（运行态待后端重启生效）。**活库测点 2026-12-02 06:28 +0800**：145 行 / 20 distinct / `sum(reverted)=0` / `stale_expired=0` —— 旧进程仍在重复落库，佐证「必须重启」。复跑：`sqlite3 -readonly /tmp/hotspot-pre-v1-20261202-0544.db "select count(*),count(distinct intel_ref) from advice_suppressions;"` 与同命令换 `backend/hotspot.db`。
  - 单测：`backend/tests/test_advice_suppression.py` + `test_advice_auto_tick.py` → 37 passed；定向 `-k "intel or advice or interest or scheduler or job or meta or suppress or workbench"` → 391 passed / 4559 deselected。全量 pytest 结果见下方「门禁」行（Rule 12 披露）。
- **测试证据强度调整（如实披露）**: 删除 `test_advice_auto_tick.py` 中以 mock 替换 `active_suppression` 的 `test_generate_for_intel_returns_empty_when_suppressed`（证据弱：断言的是 mock 而非真实判定），改为在 `test_advice_suppression.py::TestSuppressionReadback` 用真仓储 + `_FakeAI.calls` 计数断言「命中阻断 → `created==[]` 且 `ai.calls==0`（配额真实省下）」与「新增画像后 `len(created)==6`（2 画像 × 3 类）且 `ai.calls==2`」。
- **门禁**: `python3 scripts/generate_meta.py --check` → OK `{"jobs":54,"collectors":19,"routers":94,"services":151,"core_routers":73}`（新增 1 job，AGENTS.md 数字 7/7、版本一致性 OK）；`.venv/bin/ruff check <6 touched files>` All checks passed；**全量 pytest `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` → 4,945 passed / 5 skipped / 0 failed（829.58s，exit 0）**（上一基线 4,929，本批 +16 用例）。**Rule 12 跳过项逐项披露（复跑：`.venv/bin/python3 -m pytest <下列 5 文件> -q -rs`）**：① ② ③ ④ `backend/tests/test_import.py` 4 例 —— `reason: legacy backend/cache_data.json not found`（历史导入路径已废弃，环境性）；⑤ `backend/tests/test_c03_startup_health.py:79` —— `reason: 后端 8000 不可达 / /api/health 无 components.exec 字段, 跳过断言（实际返回 keys=['db','disk','scheduler_running','version']）`——**此例不是环境噪音**：暴露 `/api/health` 缺执行引擎分量，已登记为 V2/V4 输入。
- **遗留（不在本批范围，fail loud）**: ① V1-5 金标集 n≥30 消融脚本**未落地**（与 AC-13 同源），本批以「真库 14 条池消融 + 单测翻转对」替代排序变化证据，不声称金标集完成；② `intel_domain` 分类器 `other` 占比 93.6%，误标率高 → 桥收益被上游分类质量封顶，归 V3；③ `boost_applied` 未持久化到观测表，界面可见性归 V4；④ `generate-batch` API 的 `failed` 计数会包含被阻断条目（语义歧义），待 V4 一并处置；⑤ **运行中后端 PID 99517 为旧代码，调度器尚未注册 `intel_backlog_sweep`，需重启生效**（作业注册已有静态与测试证据：`test_feature_gates.py::test_registered_job_count_matches_scheduler` 断言 `add_job` 调用数 == 54、`test_core_jobs_never_gated` 断言 `intel_backlog_sweep` 属 core 永不门控；`kill` 类命令在本代理禁用清单内，故运行期生效由 owner 重启完成，本批不擅自中断其会话）；⑥ 全量 skip 复核顺带发现 **`GET /api/health` 无 `components.exec` 分量**（`test_c03_startup_health.py` 因此跳过）—— 与 V4「引擎降级上屏」和 V2「`pi_executor_enabled` 语义对齐」直接相关，已登记为 V2/V4 输入。
- **PRD 更正**: §4 V1 行旧引「owner 裁决见 `V0.9.0_PI_SCOPE.md` §3」**有误** —— 该节内容为 allowlist 目录清单，与 boost 键轴无关；已就地更正为「owner 2026-12-02 会话内裁决」并指向本条。
## [DEV-0460] v0.9.0 立项: 权威 PRD 全面改写（三内核 / V1~V5 分期 / 事实基线复跑 / 九章版物理拆分归档）

- **时间**: 2026-12-02
- **类型**: 单一权威 PRD 重大变更（non-core 文档域）+ 归档拆分 + 门禁；**业务代码零改动**
- **关联模块**: docs:权威PRD · docs:archived · docs:audit · reviews
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（改写） / `docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md`（新，物理拆分产物） / `docs/audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md`（新，裁决依据） / `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-02.md`（新，AGENTS.md 要求的对齐留痕） / `reviews/A-2026-12-02-断言复核.md`（新，5/5 成立） / `DEV_LOG.md` / `DEV_LOG_INDEX.md` / `docs/devlog/archive-DEV-0434_DEV-0430.md`（拆分新归档） / `AGENTS.md`（DEV_LOG 计数声明同步）
- **裁决依据**: 2026-12-02 deep-audit 五框架第一性原理复诊（HEAD `a634596` / 分支 `feat/v0.9.0-agent-native`）；owner 已裁决「全部放开前期裁决限制、重构整个系统、一切以安全资讯 AI Agent 开发为方向」。**结论：原 PRD 作为方向叙述成立、作为可执行契约不成立**（事实基线失真 3 个数量级 + 飞轮仅第一环自动闭合 + 双本体未收敛）。
- **改写要点（11 处结构性 Edit）**:
  1. **状态头**: 日期 2026-12-02 / 状态 **v0.9.0 立项** / 真相源改为「每个事实性数字必须随附一条复跑命令」。
  2. **撤销 blanket 免责**: 原「行数未经复证不能当生产事实」删除线作废，§2.2/§2.3/§3.1/§3.6 全部以 `sqlite3 -readonly backend/hotspot.db` 复跑取证。
  3. **§3.1 双本体复诊**: 判定 **未收敛且比 09-14 更严重**（`v1_materials` 6→9,208 / `v1_signals` 5→9,200 / `v1_evidence_receipts` —→18,632 自动写，而主线 `v1_knowledge` 仅 6）；新增**四轴收敛裁决表**（供给 `hotspots` / 工作 `intel_items` / 经验 `v1_knowledge` / 真源 `llm-wiki-2.0/*.md`；三表降为只读投影或停写）+ 硬指标「九对象表每行三列非空，做不到 V3 不得收口」。
  4. **新增 §3.6**: 学习回路四断点（boost 轴错配恒 1.0 / `advice_suppressions` 只写不读 / draft 积压 129·83% / 相关性门实为词面压线 3/3 `match_score=0.5000`）+ **静默失败清单 5 条** + 判定纪律「只写日志不算可见」。
  5. **§4 整章改写**: F0~F5 **作废**（三条理由：研究/执行闭环混序、退出条件建在应降级的 `v1_signals` 本体上、执行器默认只读与全放开裁决冲突）→ **V1~V5** 每行给可数退出条件（V1 `boost_applied>0`+消融致排序变化+draft 积压率<30%；V2 `auto_run_7d≥5`+`run_receipt_rate=100%`+无 queued>24h；V3 转化率≥1%+周增量由 job 产生+溯源率 100%+九对象三列无空）。
  6. **详细任务三表**: F0 任务块 → V2-1~V2-8（B1~B4 落地、`pi_executor_enabled` 语义对齐、migration 146+）/ V3-1~V3-6（intake 挂调度、四轴收敛、死表处置、差值归因）/ V4-1~V4-5；保留「原 F 期来源」列做映射；**已移除任务**说明（F0-1 已有证据不重开、F0-2 非承重）。
  7. **§5.1 P1-0** 改为「已由 V2 取代」+ **Rule 7 冲突显式记录**：「workspace 外写 = 不做」被 B1 推翻，其余三条继续有效。
  8. **§7 风险**: R2 改写 + 新增 R10~R14（boost 恒 1.0 已发生 / gate 开执行体关无人报警 / 双本体稀释 KPI / 全放开与历史安全条款冲突 / DMG 内嵌后端分发面）。
  9. **附录 B 全表重写**为代码规模 + 库内事实两张表，`event_types` 旧记 5 作废改 **11**，附 ±10 行采集漂移提示。
  10. **§6.1 架构数字对齐当前权威口径**: routers 92→**94** / core_routers 71→**73** / services 146→**151** / jobs 52→**53** / Tests 4,7xx→**4,928 passed + 5 skipped**；collectors 19 / gates 10 / MCP 21 / 迁移 142 不变。**§6.2 前端如实标注为 2026-11-19 未复跑快照，禁止作验收基线**。
  11. **物理拆分（P2-2）**: PRD 803 行 → **620 行**，尾部叠加的 v0.8.6 九章版（181 行）移入 `docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md`（`status: archived` frontmatter + `# 已废止` 横幅双满足 AGENTS.md 与本仓归档惯例）→ 「唯一权威 PRD」字面恢复成立；拆分用 `python3` 按 1-indexed 行界切分并 `assert lines[622].startswith("# v0.8.6")` + `assert not out.exists()` 双保护，非手工搬运。
- **验证（强证据优先）**: `grep -n "^# v0.8.6" docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` → **零命中**（拆分完成）；`grep -n "未经本轮复证"` → 命中 1 处 = 我自己新写的 L15 作废声明中对旧口径的**引述**，非残留免责条款（如实披露，Rule 12）；`sqlite3 -readonly` 逐表复跑行数与附录 B 一致；boost 交集复跑 `set(PRACTICE_DOMAINS)&{4域}` → `set()` 成立。
- **门禁**: `python3 scripts/generate_meta.py --check` exit 0（`{"jobs":53,"collectors":19,"routers":94,"services":151,"core_routers":73}` + 数字一致性 7/7 + 版本一致性）· `python3 scripts/harness_analyze.py --check` errors=0 / warnings=5（waived）· `.venv/bin/ruff check backend/` All checks passed。**纯文档改动未触碰代码，故未重跑 pytest/vitest**（沿用 v0.8.12 B4 终态）。
- **DEV_LOG 三层结构维护**: 本批开工前 `DEV_LOG.md` = 118,957 B / 30 条，贴近 120KB 上限 → 跑 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 25`，主文件保留 **25 条 / 102,276 B**，归档 5 条 → 新文件 `docs/devlog/archive-DEV-0434_DEV-0430.md`。
- **待 owner 确认（唯一未决项）**: `AGENT_ENGINE_ALLOWED_PATHS` 首发目录清单（提议 `workspace/` + `llm-wiki-2.0/` + `backend/config/*_skills/`；`docs/` 二期；`backend/` 源码树不放）。
- **F5 复核处置（`reviews/B-PRD-2026-12-02.md`，无上下文只读 reviewer）**: 五断言结论 = P1 成立 / P2 成立但范围须收窄 / **P3 不成立** / P4 成立但措辞与结构须修正 / P5 成立但须加限定语。据此回改 PRD 11 处：
  1. **P3 必改（事实错误）**：原「`advice_suppressions` 只写不读、消费点仅 `advice_api.py`」被反证 —— `backend/services/workbench_kpi_service.py:96-98` 有裸 SQL SELECT，`suppressed_ai` 参与 **K1 分子与 K5**，经 `backend/api/workbench_kpi_api.py:30-31` 暴露；另有 `backend/services/advice_service.py:647,649` `revert_suppression` 回转写。措辞统一收窄为「**生成路径只 INSERT 不回读 → 不参与下一轮排序/判定**」，消除与 K1 口径的自相矛盾（L68/L98/L112/L188/§3.6 #2/L417/§7 R10 共 7 处）。
  2. **P2 收窄**：boost 空转**仅限 advice 排序节点**；`get_boost_map()` 另有 feed（`backend/api/hotspots.py:79`）/ digest（`digest_service.py:206-236`）/ pick（`pick_service.py:60-66`）三处 `practice_domain` 键轴正常 → 新增 §3.6 **#1b** 行明示「K3 不可整体判死」，并补 `compliance` ≠ `compliance_regulatory` 键名陷阱。
  3. **P4 措辞**：引擎降级**非「无任何信号」** —— `backend/main.py:143-149` 启动 log、`backend/api/agent_engine_api.py:64-66` status 透出 `last_error/token_configured`、L89-92 手动 start 带 detail；真实缺口 = 前端无 UI 入口。判定纪律同步改为「只写日志与控制面 API 不算可见（须界面可达）」。
  4. **P4 结构**：`pi_executor_enabled`（`execution_runner` 子系统）与 `agent_engine` gate（引擎控制面）**非同一执行体的相反语义**，§3.6 #2 与 R11 改写；并新增 **§3.6 附列 finding** —— `execution_runner` 在 api/services/scheduler 三域实测零生产调用者（仅 tests + `scripts/drill_v089_c5.py`/`c6.py`），属**未接线死代码**，V2 须显式决定接线或绕开（附复跑 grep 命令）。
  5. **P5 限定**：`legacy_promote_due_job`（`backend/scheduler/scheduler.py:592`，经 `scripts/legacy_migrate_v1.py:692` 写 `v1_knowledge`）已注册 → 在 L66/L181 补「实测库内 0 行 legacy 态、该 job 未产生实际写入，结论不变」。
  6. 数字对齐：`advice_suppressions` 30 → **39**、`v1_knowledge` 行数改标「复核复跑数」；§0 状态头与附录 A 复核登记新增 B-PRD 条目（4 成立含收窄 / 1 不成立）。
- **复核后门禁复跑**: `python3 scripts/generate_meta.py --check` exit 0（`{"jobs":53,"collectors":19,"routers":94,"services":151,"core_routers":73}` + 数字一致性 7/7 + 版本一致性）。
- **下一步**: 创建 v0.9.0 Goal 正式启动开发（V1 实现批另开会话，DEV-0461 起号）。
## [DEV-0459] v0.8.12 收口增强①②③: 版本真源对齐 / KPI 代理口径注记 / 路由断言约定固化

- **时间**: 2026-12-01
- **类型**: 治理增强（non-core：版本真源 + 文档台账 + 1 面板文案 + 1 AGENTS 约定 + 1 测试类）
- **关联模块**: backend.version · docs.changelog · docs.progress · frontend.components.sentinel.advice · backend.api.agents
- **关联文件**: `backend/version.py` · `frontend/package.json` · `docs/CHANGELOG.md` · `PROGRESS.md` · `AGENTS.md` · `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx` · `backend/api/AGENTS.md` · `backend/tests/test_advice_api.py`
- **明细**:
  - **① 版本真源与台账脱钩修复**: `APP_VERSION` 0.8.10 → **0.8.12**（owner 裁决「直接 bump」），
    `version.py` docstring 按既有模板补 **v0.8.11**（引擎活化三件 / gate `agent_engine` 默认开 R1
    覆盖 D5=a / NAV4→NAV3 R4 / B2~B5）与 **v0.8.12**（KPI 面板 / `advice_suppressions` migration 145 /
    降 ai_fail / θ 周抽检）两段版本族说明；`frontend/package.json` 同步 0.8.12。
    `docs/CHANGELOG.md` 补 `[0.8.12]` / `[0.8.11]` 两节（原顶部只有 `[Unreleased]` + v0.8.10 P6）；
    `PROGRESS.md` 活跃段头从停在 2026-11-17 v0.8.9 刷到 2026-12-01 v0.8.12（含 G1 即日启动、
    全部改动未 commit、v0.9.0 重构裁决、v0.8.9 tag 待 2026-12-14 满窗）。
  - **② KPI 面板目标文案与生产量纲错配收敛**: `METRICS` 中 K3 / K4 目标串加 **「代理口径」** 标注
    （生产 `match_score` 为画像词面确定性分、K4 无独立人工动作台账）—— 原先表头只显示
    `目标 ≥0.70 / ≤0.10 次/条` 的验收阈值，与 tooltip 里的后端 notes 免责声明并存，
    G1 试点期 owner 易把代理值当真实达标度。
  - **③ `_IncludedRouter` 假阴性坑固化 + 断言推广**: `backend/api/AGENTS.md` 新增**硬约束 8** ——
    路由可达性断言必须走 `app.openapi()["paths"]`，**严禁** `{r.path for r in app.routes}`
    （本版本 `include_router` 生成 `_IncludedRouter` 节点无 `.path`，实测 97 routes 仅 8 个
    distinct path → 假阴性），并给出裸 `FastAPI()` 用例不证明生产装配的模板；
    同型断言从 `test_workbench_kpi_api.py` 推广到 `test_advice_api.py::TestRealAppRegistration`
    （`/api/v1/advice` + `/generate` + `/{advice_id}/adopt` + `/suppressions` 四端点 + 方法断言）。
- **门禁盲区修复（fail loud）**: `generate_meta.py` 的 `check_agents_version()` 正则要求
  `当前状态 (YYYY-MM-DD, vX.Y.Z)` **右括号紧邻版本号**，而根 `AGENTS.md` L3 实际写成
  `v0.8.10 · annotated tag ...)` → **不匹配即 `return []` 静默通过**，版本一致性校验长期失效。
  本次把 tag/release 留痕移出括号（改 `〔发布留痕：…〕`）使门禁**复活**，实证：
  正则现捕获 `0.8.12` 且与 `version.py` 一致 → `--check` 三行 OK。
- **验证**:
  - `.venv/bin/python3 -m pytest backend/tests/test_advice_api.py test_workbench_kpi_api.py
    test_agent_engine_b1.py -q` → **45 passed**（含新增生产装配断言；首轮该断言以
    `/api/v1/advice/adopt` 误判失败 → 核实真实路径为 `/{advice_id}/adopt` 后改正，
    证明该断言确有鉴别力）；`ruff check` → All checks passed。
  - `scripts/generate_meta.py --check` → exit 0（数字 94/53/151/73 + AGENTS 7/7 + **版本一致性复活**）。
  - `cd frontend && npx tsc --noEmit` → exit 0。
- **遗留**: `AGENTS.md` / `CLAUDE.md` / `PROJECT.md` / `README.md` / `docs/ARCHITECTURE.md`
  正文仍有多处「v0.8.10 主线」叙述（非头部声明，门禁不覆盖），随 v0.9.0 重构治理批统一改写。

- **落盘**: 还原点 commit **781ccd7**（main，工作树 0 脏文件，5 门禁全 Passed）；
  重构分支 **feat/v0.9.0-agent-native** 已从该点切出。拆四批提交**不成立**——pre-commit 的
  `generate_meta --check` 会 stash 未暂存改动，使文档批与代码批的数字/版本门禁互相失明
  （实测假失配 routers 94 vs 92、AGENTS v0.8.12 vs version 0.8.10），故合为单次基线提交。
  另: `gitleaks` 拦下 `generic-api-key` **误报**（同一条 `from backend.api import ...` 里并列两个
  以 `_api` 结尾的模块名，被正则当作 key=value），`gitleaks stdin` 复现证明拆行即不复现，
  未建 allowlist、未 `--no-verify`。
- **下一步 (v0.9.0 / owner 2026-12-01 裁决)**: ①写 `docs/v0.9.0/` 版本族计划 +
  治理改写（`frontend/src/AGENTS.md` 硬规则 0 解禁、权威 PRD 同步、
  `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-01.md` 留痕、DEV-0460 起号）；
  ②pi 二次开发四件（工具面放开 read/write/edit/bash —— **owner 已裁决连安全闸一并放开**，
  建议仍限 workspace 根 + 全量审计，作用域边界待 owner 确认 / R2 降级可见 API 字段 + 前端标识 /
  sessions+skills 接生产链路（现零调用方）/ P1-0 执行器接 `v1_runs` 需 migration 146+）；
  ③三页职责重构（资讯＝轮询 / 工作台＝知识+行动聚焦 / 设置＝功能设置+能力补齐）；
  ④Mac DMG（Electron 壳 + 内嵌后端，签名/公证凭据不入仓）。
## [DEV-0458] v0.8.12 B4: 观测与打磨收尾 (KPI 面板 K1~K5 / 降 knowledge:ai_fail / θ 周抽检口径)

- **时间**: 2026-12-01
- **类型**: 批次实现（core：1 service + 1 router + 1 core_router + 1 留档模块；non-core：面板组件 + API 客户端 + colocated 测试；docs：RUNBOOK / ARCHITECTURE / CLAUDE）+ F5 复核收口
- **关联模块**: backend.services.workbench_kpi · backend.api.workbench_kpi · backend.services.ai_failure_archive · frontend.components.sentinel.advice · docs.runbook
- **关联文件**: `backend/services/workbench_kpi_service.py` (新) · `backend/services/ai_failure_archive.py` (新) · `backend/api/workbench_kpi_api.py` (新) · `backend/api/_registry_extensions.py` (include_router) · `backend/core/routers.py` (白名单) · `backend/services/knowledge_intake_service.py` (重试+契约+留档) · `backend/tests/test_workbench_kpi_api.py` (新, 6) · `backend/tests/test_workbench_pilot_retry.py` (新, 6) · `frontend/src/api/workbenchKpi.ts` (新) · `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx` (新) + colocated test (4) · `frontend/src/components/sentinel/WorkbenchPage.tsx` (挂载) · `docs/RUNBOOK.md` §θ 抽检 (新段) · `docs/ARCHITECTURE.md` (数字+NAV3 对账) · `CLAUDE.md` (repo 数) · `reviews/B-v0.8.12-B4.md` (F5)
- **明细**:
  - **B4.1 KPI 面板 (FR-P1-02 / AC-15)**: 只读聚合 `get_daily_kpi(days≤90)` — 分母基座 = 当日有
    `advice_drafts.created_at` 或 `advice_suppressions.created_at` 痕迹的 distinct `intel_ref`;
    K1 = (建建议且已回填 case_id) ∪ (`decision=no_relevant_profile` 且 `judged_by=ai`) ÷ 参与条目;
    K2 = 有建议条目 ÷ 参与条目; K3 双口径 (`overall` 分母=参与条目 / `with_advice` 分母=有建议条目,
    面板主列) — **每条目取建议行最高 match_score 后求均值**; K4 代理 = 当日 `updated_at` 落窗且
    `≠created_at` 且非 `intel_rejected` 自动联动的状态变迁行数 ÷ 参与条目 (**分子/分母不同池**);
    K5 = decision 与 reason_summary 均非空的阻断行 ÷ 当日阻断行, 0 行 → `null` (从 0% 起算, 不伪装 0)。
    `GET /api/v1/workbench/kpi?days=7` 每格带 value+分子/分母+细分, **口径 notes 由后端下发、
    前端 tooltip 原样透传** (禁前端自造解释文案); 零图表库、零新路由/菜单/壳 (NAV3 硬规则 0)。
  - **B4.2 降 knowledge:ai_fail (FR-P1-03 / AC-13)**: ①prompt 更严输出契约 (首字符 `{`、末字符 `}`、
    禁代码围栏与前后解释、顶层键固定 + 类型约束); ②`_MAX_ATTEMPTS = 3` (1 + 最多 2 次重试, pi 串行
    无 sleep), `_parse_output` 两级鲁棒 (ai_hub 容错 → 截取首个平衡 `{...}` 再解析); ③重试耗尽仍失败
    → 新模块 `ai_failure_archive` 落 `workspace/ai-failures/ai-failures-YYYY-MM-DD.jsonl`
    (字段白名单 ts/stage/ref/input_sha256(16)/input_head(200)/raw(2KB)/error(500), **无自动保留策略**,
    写失败仅 warning 不影响主链, env `HOTSPOT_AI_FAILURE_ARCHIVE_DIR` 隔离)。打点判据
    `detail="ok" if out else "ai_fail"` 未改; advice 侧 2 次尝试口径未回退。
  - **B4.3 θ=0.6 试点周抽检 (OQ-04 校准依据)**: `docs/RUNBOOK.md` 新增「θ 自动确认周抽检」段 —
    θ 现状与代码真值 (`_INTEL_AUTO_CONFIRM_DEFAULT=0.6` / env 覆盖 / clamp[0,1] / 判定 `conf >= θ`)、
    正向抽检与反向抽检 SQL、每周 10 条记录表列定义、误判判据 (AC-03/S2/S1/S6)、回转与告警动作、
    只读铁律。**回滚底线纠正**: `θ=1.0` 为「≈停自动确认」**非绝对全停** (confidence 恰为 1.0 仍会确认)。
  - **F5 复核与文档对账收口**: 复核 `reviews/B-v0.8.12-B4.md` (两轮: 首轮输出未落盘已丢失, 第二轮
    reviewer 换视角重跑并复验修复)。修 reviewer findings — NOTES 三处口径漂移 (K3 条目级 max /
    K4 不同池 / 孤儿键 `k1_suppressed` 并入 `k1` 使 tooltip 可达)、RUNBOOK 97 条快照化、留档 docstring
    补齐; **数字口径对账**: `docs/ARCHITECTURE.md:7/:31` 旧值 92/52/146/71 → AST 实测 **routers 94 /
    jobs 53 / services 151 / core_routers 73**, `repository/ 48`→53 且 `CLAUDE.md` 46→53;
    **门禁盲区**记录: `generate_meta.py --check` 的 `_ARCH_NUM_PATTERNS` 只核对五类槽位, 覆盖不到
    叙述行与 ASCII 图行 → 这类文档行须人工同步 (已在 L7 注记)。顺带闭合 DEV-0448 遗留: ARCHITECTURE
    的「SentinelShell 四菜单」两行改 NAV3 三菜单 + `/knowledge` `/action` 路由直达注记。
  - **口径对账纠正 (记录)**: ai_fail 基线「8 次」为**全矩阵**口径 (full 4 + no_advice 2 + no_action 2,
    每配置 n=30; B4 短跑 5 配置产物各 ai_fail=0), 出处 `V0.8.12_PRD.md:155` (RQ-11) 与
    `V0.8.12_ABLATION_REPORT.md:61` — 此前引用的 `V0.8.12_DEV_PLAN.md:46` 实际不含该数字。
- **验证**:
  - 后端全量 `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` → **4,928 passed / 5 skipped,
    0 failed** (首轮 585.83s)；**补强后复跑 → 4,929 passed / 5 skipped, 0 failed** (528.72s;
    +1 = `TestRealAppRegistration` 生产装配断言，见「收口补强」)。**+1 例归因**: 基线 4,915 系 B2 时点数, B3.1 新增
    `test_dismiss_with_reason_persists_trace` (+1) 后 B3 仅跑定向未跑全量, 4,915+1+12(B4)=4,928 自洽。
  - 定向 `test_workbench_kpi_api.py + test_workbench_pilot_retry.py` → **12 passed**（补强后 **13 passed**）;
    `ruff check backend/` → All checks passed; `generate_meta.py --check` → exit 0 (数字 + AGENTS 7/7)。
  - 前端 `npx tsc --noEmit` → exit 0; 全量 `npx vitest run` → **112 files / 758 passed**
    (较 DEV-0457 的 753 +5, 其中 B4.1 colocated 4 例, 余 1 例未逐文件归因 — 0 失败不影响结论);
    `npx vite build` → **exit 0** (仅既有 browserslist / chunk>500kB 告警)。
- **收口补强 (owner 拍板同批执行)**:
  - **测试隔离加固**: 新增 `TestRealAppRegistration::test_route_reachable_in_production_app` — 断言
    `backend.main.app.openapi()["paths"]` 含 `/api/v1/workbench/kpi` 且方法为 `get`, 闭合「裸
    `FastAPI()` 用例不证明生产装配可达」缺口。踩坑实录: 本仓 FastAPI 版本 `include_router` 生成
    **`_IncludedRouter` 节点 (实测 90 个, 无 `.path` 属性)**, 以 `{r.path for r in app.routes}` 取路径
    会**假阴性** (实测 97 routes / 仅 8 个 distinct path), 首版补强用例因此误判「未注册」→ 断言必须走
    openapi 契约面。首轮 review 所称「conftest 留档 env 在 try 内 setdefault」经 `git diff` 核实
    **不成立** (实为 `backend/tests/conftest.py:80` 模块级强制赋值), 已按 fail loud 在 review §6-① 更正。
  - **E2E 浏览器走查 (PASS)**: `scripts/restart_backend.sh` 重启 8000 (旧进程早于 router 落地, curl 返
    `E_NOT_FOUND`) 后走查 `http://localhost:8898/work` — 面板唯一 `<table>` 7 列齐; 2026-12-01 行
    `K1 100.0% 1/1 · K2 0.0% 0/1 · K3 — · K4 0.00/条 0/1 · K5 100.0% 3/3 · 判定条目 1` 与后端
    `GET /api/v1/workbench/kpi` 实测**逐格一致**; 空样本日 (11-30) 五列渲染 `—` 非伪装 0.0%;
    表头/单元格 `[title]` 透传后端 NOTES 6 段原文 (含 K4 不同池警示); console **0 条 error**
    (仅 React Router v7 future-flag 提示 2 条, 既有无关)。
  - **G1 内部试点即日启动** (owner 单机 1 周、只观察不采纳; KPI 面板 + θ 周抽检为观察工具):
    就绪性实证 `/api/health` → scheduler.ok=True、53 jobs 含 `advice_auto_tick`;
    `GET /api/v1/advice/suppressions?date=2026-12-01` → 今日 3 条真实阻断
    (`decision=no_relevant_profile` + `reason_summary` 非空 + `candidate_profiles` 有值)。
- **遗留 (如实)**: ①全批未 commit (owner 禁 git), B4 新文件多为未跟踪态, 「干净检出 + CI」不可验证;
  ②AC-13 正式 n=30 消融 **owner 裁决暂缓**, 并入 G1 试点期观察 (本批以定向单测 + 短跑零 ai_fail 留档);
  ③θ 周抽检记录表只给口径未建实体表, 由 owner 按 RUNBOOK 手工落;
  ④K3/K4 为代理口径 (词面分 / 无动作台账), 面板目标文案与生产量纲并存, G1 试点期观察是否改文案;
  ⑤E2E 只验桌面宽度, 窄屏 (≤768px) 面板横向溢出待 G1 期实机复看。
## [DEV-0457] v0.8.12 B3: 前端 /work 收口 (派生状态四态 / 「已挡条目」区 / 采纳并立项单按钮)

- **时间**: 2026-12-01
- **类型**: 批次实现（前端 non-core：组件 + API 客户端 + colocated 测试，零后端 / 零 gate / 零路由树 / 零一级菜单）
- **关联模块**: frontend.components.sentinel · frontend.api
- **关联文件**: `frontend/src/api/advice.ts` (新增 adoptAdvice / listSuppressions / revertSuppression + AdoptAdviceResponse / AdviceSuppression 等类型; buildQuery 放宽 boolean) · `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx` (派生四态 + adopt 按钮 + 驳回理由引导) · `frontend/src/components/sentinel/advice/SuppressedItemsPanel.tsx` (新组件) · `frontend/src/components/sentinel/WorkbenchPage.tsx` (挂载已挡区块) · 三个 colocated 测试 (`AdviceQueuePanel.test.tsx` 重写 / `SuppressedItemsPanel.test.tsx` 新建 / `WorkbenchPage.test.tsx` 补 suppressions mock + 区块挂载断言)
- **明细**:
  - **T1 派生状态四态 (AC-08 / R-08)**: `deriveAdviceState(d)` (export, 供测试直断) 按 PRD §6.3
    定义表渲染: draft→「待你审」/ confirmed±case_id→「已采纳，可立项」或「已立项 CASE-xxxx」/
    dismissed→「已驳回（可重新生成）」。**已立项判定只用 `case_id IS NOT NULL`, 不看 status**
    (escalate 只回填 case_id 不改 status 的后端事实)。回归用例编码 WHY: confirmed+case_id 行
    必须显示「已立项」且不得出现「待审/可立项」、不再有立项按钮。原「草稿/已确认/已忽略」
    status 直显与「已升格 Case」文案全部替换。
  - **T2 「已挡条目」区 (AC-06)**: 新组件 `SuppressedItemsPanel` 放既有 `sentinel/advice/` 域,
    消费 `GET /api/v1/advice/suppressions` 按日查看 (date 输入, 缺省今天); 每条显示 intel_ref /
    decision 中文文案 (no_relevant_profile=画像均判无关 · no_profile=未配置画像 · other=其他) /
    judged_by (ai=AI · literal_fallback=字面兜底) / 候选画像数 / 判定时点 / reason_summary;
    单条「我不同意」→ `POST …/suppressions/{id}/revert`, 成功后**行标「已回转」保留不消失**
    (审计留行, 按钮置 disabled)。空态「今日无阻断」/ 非今日「{date} 无阻断记录」; 错误态
    role=alert 提示条不白屏。挂载 = WorkbenchPage (/work) 尾部能力区块, NAV3 硬规则 0 合规
    (零新路由/零新菜单/零新壳; nav4_shell 守卫测试绿)。
  - **T3 采纳并立项 (AC-09) + 驳回理由引导 (AC-07 入口)**: draft 行单按钮「采纳并立项」调
    `adoptAdvice`; 响应 `ok:true` → 行转「已立项 CASE-xxx」+ 提示, `ok:false && retry:true` →
    提示「已采纳，立项失败可重试：{error}」且行保持 confirmed 露出「立项」重试按钮 (不静默吞
    中间态)。confirmed+case_id 行无动作按钮 (已立项)。驳回按钮改为两段式: 点击展开理由输入
    (placeholder 引导, 不强校验, PRD §6.3「可选但强引导」) →「确认驳回」调 dismiss。
  - **已知边界**: 后端 `POST /{id}/dismiss` 无 reason 参数 (B2 契约只读不改), 驳回理由当前仅
    UI 引导、不持久化、不回灌 — 记入遗留, 理由落库需后端补参 (B4/下版)。
- **验证** (三门实跑末行):
  - `npx tsc --noEmit` → **exit 0**。
  - `npx vitest run src/components` → **Test Files 79 passed (79) / Tests 471 passed (471)**
    (改前基线 78 files / 461 tests, +1 文件 +10 例, 0 失败)。全量 `npx vitest run` →
    **111 files / 753 tests passed** (NAV3 壳守卫无回归)。
  - `npx vite build --logLevel error` → **exit 0** (browserslist 6 个月旧提示为既有 warning)。
  - **命令偏离如实**: DEV_PLAN 3.1 验收命令带 `-q`, vitest 2.1.9 不支持该 flag (CLI 解析报错),
    按无 `-q` 等价执行。
- **跳过项 (如实)**: DEV_PLAN 3.4 E2E 浏览器走查 (TRAE-browseruse 8898/8001) 未做 — 由父任务
  另行执行; F5 独立复核 `reviews/B-v0.8.12-B3.md` 未派发 — 批次收口由父任务组织。
- **未触碰**: `backend/` 全部 (契约只读) · `routes/index.tsx` · SentinelShell/bandnav ·
  feature_gates · 任何 git 操作 (无 commit/push)。
- **B3.1 收口补记（同日，F5 前置自查发现 AC-07 半接线）**: 前端收集驳回理由但 `dismissAdvice` 不传、后端 `POST /{id}/dismiss` 无 reason 参数 → 理由静默丢弃（既有测试只断言 POST 不断言 body，弱断言放过）。最小闭合五处：`advice_repo.dismiss_manual`（留痕 body_json `dismiss_reason='manual'+dismiss_note`，同联动模式不加列，WHERE 守卫防覆盖历史行）· `advice_service.dismiss(reason=None)` · `advice_api` dismiss 端点 `Body(None, embed=True)`（文件仍 147 行 ≤150）· 前端 `dismissAdvice(id, reason?)` + 面板传参 · 测试双向强化（后端 `test_dismiss_with_reason_persists_trace` 断言留痕与无理由旧行为；前端断言 **请求体含理由**——编码 WHY）。验证：后端定向 **36 passed** + ruff 绿 + meta exit 0；前端 tsc OK + vitest **471 passed**（与 B3 基线持平，强化不加数）+ build OK。原「未触碰 backend」声明作废，本条为唯一后端增量。
- **F5 复核（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B3.md` — 7 项全部**成立**（四态判定用 case_id/NAV3 无违规/AC-09 强断言/B3.1 双向留痕/实跑 91+36 passed/tsc+build 绿/红线零触、backend 43 脏文件全部可归因、DEV 数字一致）。低危 2 条记录性（理由文本消费属后续校准；真实库 145 待重启）。流程偏离同 B2（Explore reviewer 仅回证据摘录，实跑由主 agent 补验，已在复核文件披露）。**B3 收口，M2 里程碑达成。**
- **E2E 走查（DEV_PLAN 3.4，2026-12-01 15:45 补）**: owner 批准重启 8000（单实例闸自动收割旧进程组 32524，日志实证）→ migration 145 落真实库（sqlite_master 确认表存在）+ 新端点生效。浏览器实测：①`/work` — NAV3 壳 + 10 能力区块 + ADVICE 摘要空态（真实 draft=0 正确）+ **「已挡条目」区渲染**（空态文案「今日无阻断」，`GET /api/v1/advice/suppressions` 200）；②`/action` AdviceQueuePanel **真实数据四态** — 2 行「已采纳，可立项」（confirmed 无 case_id，露出立项+驳回按钮）+ 1 行「已立项 DG2U5ZY4…」（case_id 判定，无立项按钮）**AC-08 实证**；③驳回两段式 — 点驳回展开理由输入（placeholder 引导文案在）→ 取消后输入消失、状态未变（无写操作）；④console 唯一 error 为**既有** `JudgingQueuePanel.tsx` svg `stroke-linejoin` DOM 属性警告（非本批组件，记已知问题）。未点真 adopt/立项（G1 gate=只观察不采纳）；「已挡」区非空态待 tick 自然积累（vitest mock 已覆盖）。**注意**：当前 8000 后端由本会话后台命令托管（tabjxqhyiy），会话结束可能随之退出，建议 owner 用自有方式常驻重启。
- **遗留**:
  1. ~~E2E 走查未做~~ **已完成（上记 E2E 段）**；真实库 145 已落、四态/已挡区/驳回两段式实测通过。
  2. ~~驳回理由不持久化~~ **已闭合（B3.1 上记）**；AC-07 完整回灌（理由文本→兴趣权重语义）仍属 `_rank_by_interest` 既有状态信号消费，理由文本仅留痕待后续校准消费。
  3. ~~`DEV_LOG_INDEX.md` 的 DEV-0457 行待手工补写~~ 已补（323 条 / 主文件 28 条口径同步）。

---
## [DEV-0456] v0.8.12 B2: 联动与决策动作 (FR-P0-08 驳回联动 / FR-P1-01 adopt / FR-P0-03 阻断回转与按日查询)

- **时间**: 2026-12-01
- **类型**: 批次实现（API 端点 + service 薄层 + 测试，零前端 / 零 gate / 不触 ai_hub / 不改注册代码）
- **关联模块**: backend.services · backend.api · backend.tests
- **关联文件**: `backend/services/advice_service.py` (list_suppressions + 既有 dismiss_for_intel/adopt/revert_suppression 已落地 B1 工作树) · `backend/api/advice_api.py` (新增 3 端点: POST /{id}/adopt · GET /suppressions · POST /suppressions/{id}/revert) · `backend/tests/test_advice_service.py` (reject 联动 2 + adopt 4) · `backend/tests/test_advice_suppression.py` (service 回转/按日查询 2) · `backend/tests/test_advice_api.py` (端点级 4)
- **明细**:
  - **T1 FR-P0-08 情报驳回联动**: 服务层已就绪 (B1 工作树) — `intel_service.reject()`
    try/except 调用 `advice_service.dismiss_for_intel(item_id)`，联动失败 fail-soft 不回滚
    情报驳回本身；`AdviceRepository.dismiss_open_by_intel` 把 `intel_ref` 指向该情报且
    `status != 'dismissed'` 的建议全部转 dismissed，留痕写 `body_json.dismiss_reason =
    "intel_rejected"` / `dismiss_note`，已 dismissed 行不改写其理由链路 (PRD §5.4 边界卡
    要求不改写历史)。OQ-02 已闭合：存量=0，无需回填脚本。
  - **T2 FR-P1-01 (D1 升 P0) 采纳并立项**: `advice_service.adopt(id, case_service=...)`
    已就绪 (B1 工作树) — draft → confirm → escalate；escalate 失败保留 confirmed 并返回
    `{ok: False, phase: "escalate", retry: True, error: ..., advice: ...}` (AC-09 反例防线：
    不得出现「已采纳但无 Case 且无提示」被静默吞掉)；重复 adopt 幂等复用既有 Case (E-13)。
    本次新增 API 端点 `POST /api/v1/advice/{id}/adopt` 透传组合语义 (响应体保留 ok/phase/retry
    供 B3 前端重试提示消费)。单步 confirm/escalate 端点保留兼容不删。
  - **T3 FR-P0-03 阻断回转 + 按日查询**: `advice_service.revert_suppression(id)` 已就绪
    (B1 工作树) — 置 reverted=1 不删行 (审计链保留)；新增 `advice_service.list_suppressions(
    date_str=None, include_reverted=True, limit=200)` 按日查「已挡条目」(B3 前端消费)，
    缺省日期 = 今天 UTC，非法日期格式 → InvalidParamException (不静默回退今天，防前端
    拿错数据归档)。API 端点: `POST /api/v1/advice/suppressions/{id}/revert` + `GET
    /api/v1/advice/suppressions?date=YYYY-MM-DD&include_reverted=true|false`。
    tick 逻辑 (`_run_advice_tick`) 不读 advice_suppressions 表，回转条目下轮 tick 自然
    重新进判定队列 (无需额外接线)。
  - **T4 测试**: 新增 12 例 (test_advice_service +6 / test_advice_suppression +2 /
    test_advice_api +4)：reject 联动 (draft/confirmed 转 dismissed + 留痕 + 已 dismissed
    不改写 + 幂等 + 无建议不报错 + fail-soft)；adopt (成功 / escalate 失败保留 confirmed
    + retry / 重复幂等 / dismissed 409)；service 回转 (置位留行 / 按日过滤 / 非法日期 400)；
    端点 (adopt 200+ok / escalate 失败 200+retry / 未知 advice 404 / suppressions GET+revert
    + 非法日期 400 + 不存在 404)。
  - **未触碰**: `backend/api/__init__.py` (未改 include_router，仅加端点) ·
    `backend/services/ai_hub/` · `backend/repository/migrations/` · feature_gates ·
    前端 · 单步 confirm/dismiss/escalate 端点。
- **验证**:
  - 定向 pytest (任务指定 7 文件) **63 passed**；DEV_PLAN B2 三条验收 `-k` 命令分别
    **3 / 17 / 16 passed**（reject and advice / adopt or escalate / suppress）。
  - gates 全闭矩阵 `HOTSPOT_FEATURE_GATES='{"extensions": {"agent_engine": false}}'`
    跑 `-k "advice or intel"` **106 passed**。
  - `ruff check backend/` **All checks passed** (ruff --fix 自动整理 advice_service.py
    import 块为 ruff 规范形态)。
  - `scripts/generate_meta.py --check` **exit 0** (未改注册代码，数字无漂移：53 jobs /
    19 collectors / 93 routers / 149 services / 72 core_routers)。
  - **全量回归 `4915 passed, 5 skipped, 1 warning in 703.76s`**（基线 4902+5skip；
    +13 = 本批 12 例 + B1 F5 处置后补的 `test_relevance_exception_records_literal_fallback`
    未计入 4902 快照；**0 新增失败**；两次独立跑末行一致）。
  - openapi 路由冒烟：`/api/v1/advice/suppressions` · `/api/v1/advice/suppressions/{id}/revert`
    · `/api/v1/advice/{id}/adopt` 三新端点在 `backend.main:app` schema 可见。
- **F5 复核与处置（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B2.md` — 7 项全部**成立**（联动 fail-soft/双守卫/留痕不加列、adopt 先 confirm 后 escalate/失败保留 confirmed+retry/幂等/409、suppressions 端点无路由遮蔽且 tick 不读表无拦截、测试强断言、数字复算一致、红线零触、文档一致）。主 agent 补验：定向四文件 **35 passed**、gates 全闭 **106 passed**（与声称逐值一致）、ruff/meta 绿、`ai_hub` diff 空、feature_gates.toml diff 确认为 v0.8.11 R1 遗留非本批。低危 2 条记录性（真实库 145 待重启落表；工作树跨批归因）。**流程偏离如实**：reviewer 两轮按 Explore 输出格式仅回证据摘录未出判定表，结论由 reviewer 证据 + 主 agent 实跑合成，已在复核文件顶部披露。**B2 收口，M1 里程碑（B1+B2 后端面）达成。**
- **遗留**:
  1. ~~F5 独立复核未派发~~ 已完成（见上）。
  2. B3 前端 (「已挡条目」区 + 「采纳并立项」按钮) 未触碰，本批只交付后端 API 面。
  3. 按批次硬约束**未做任何 git 操作** (无 commit / push / checkout)。
  4. `DEV_LOG_INDEX.md` 的 DEV-0456 行待手工补写 (脚本判定 27 条 / ≤120KB 未越线不重建索引)。

---
## [DEV-0455] v0.8.12 B1: advice_suppressions 阻断可审计 (migration 145) + harness K1/K3 口径修正（含 F5 处置）

- **F5 复核与处置（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B1.md` — 九项复算六项通过；问题 5 条，**4 修复 + 1 记录性**：①judged_by 误标（pilot 相关性判定异常被记 `ai`）→ pilot 三成因显式区分（异常上抛 → `literal_fallback` + reason「判定异常」文案），补回归用例 `test_relevance_exception_records_literal_fallback`；②harness K1 混同三成因 → `_item_decision` 新增 `config_or_error` 桶 + detail 标记（`no_active_profile`/`judge_error`），旧 n=30 无标记维持启发式并加 `metric_notes.k1_caveat`；③K2 分母改「参与判定条目」+ 显式字段；④gates 全闭矩阵补跑（`HOTSPOT_FEATURE_GATES agent_engine=false` 三文件 → **68 passed**）；⑤工作树跨批不可归因 = 禁 commit 硬约束必然结果，提请收口批处理。处置后定向 **32 passed** + ruff All checks passed + harness 分类 6/6 + 基线回放逐格一致（full K1=1.0/decisions 18+12/K2=0.6）。**处置后结论：成立，B1 收口。**

- **时间**: 2026-12-01
- **类型**: 批次实现（口径修正 + 数据面，零前端 / 零 gate / 不触 ai_hub）
- **关联模块**: backend.repository · backend.services · scripts · docs.v0.8.12
- **关联文件**: `backend/repository/migrations/145_advice_suppressions.sql` · `backend/repository/advice_suppress_repo.py` · `backend/services/advice_service.py` · `backend/tests/test_advice_suppression.py` · `scripts/ablation_workbench.py` · `scripts/retention.json` · `docs/v0.8.12/V0.8.12_ABLATION_REPORT.md` · `docs/v0.8.12/ablation_results/ablation_summary_smoke_b1.json` · `CLAUDE.md` · `docs/ARCHITECTURE.md` · `AGENTS.md` · `DEV_LOG_INDEX.md`
- **明细**:
  - **T1 migration 145 `advice_suppressions`**（OQ-03 拍板新建专表，不复用 audit_log：需
    `judged_by` / `reverted` 专属列）：`id / intel_ref NOT NULL / candidate_profiles（画像 id 的
    JSON 数组文本）/ decision CHECK IN ('no_relevant_profile','no_profile','other') /
    reason_summary / judged_by CHECK IN ('ai','literal_fallback') / reverted DEFAULT 0 /
    created_at NOT NULL` + 索引 `idx_suppress_intel(intel_ref, created_at)`、
    `idx_suppress_date(created_at)`。**表内无 prompt / 原文列**（敏感信息不落库，沿用既有脱敏纪律）。
  - **T2 `advice_suppress_repo.py`**（写法对齐 nav_repo：走 `db.get_connection()` 单点、写方法
    自 commit、可注入 conn）：`record()` / `list_by_date(date_str, include_reverted, limit)`
    （UTC 日区间 `[day, day+1)` 命中 created_at 索引）/ `list_by_intel()` /
    `mark_reverted(id)`（置 1 **不删行** = 回转锚点 + 审计留痕）/ `get()` + `row_to_dict()` 归一。
  - **T3 服务写点（FR-P0-03）**：`advice_service` 增模块级 `_record_suppression()`
    （try/except + `logger.warning`，**fail-soft 不炸主链**）与 `generate_for_intel(...,
    suppress_repo=)` 注入参。三个写点：① 无 active 画像 → `no_profile` +
    `judged_by=literal_fallback`（判定来自确定性代码而非 LLM）；② 候选画像**全部**被判无关且
    零产出 → `no_relevant_profile`，`judged_by` 按 `relevance_caller` 是否 None 取
    `ai` / `literal_fallback`（判定抛异常按 PRD §7 E-03 记 `literal_fallback`）；③ 有建议产出
    或仅 `ai_fail`（生成失败 ≠ 判无关）的条目**不写**阻断记录，防「已挡」区被污染。
    **未触碰 `backend/services/ai_hub/`、未新增 feature gate、未改 `advice_drafts` 现有列语义**。
  - **T4 测试 `test_advice_suppression.py`（10 例）**：repo 写读回环 / 按日分窗 / 回转留行 /
    CHECK 越界拒写（decision、judged_by 各一）+ 服务三写点接线（ai · literal_fallback ·
    no_profile）+ 两条负向锚点（有建议不记、ai_fail 不记）+ fail-soft（monkeypatch
    `advice_service.AdviceSuppressRepository` 抛 RuntimeError，主链仍产出 3 条建议且无画像路径不抛）。
  - **T5 harness 口径修正（AC-15）**：新增 `_item_decision()`（按 stage detail 判
    `case / suppressed（advice 真实执行且 profiles=0）/ open / fail`）；per-config 输出
    **K1 `decision_completion_rate` =（产出 Case ∪ AI 明确判无相关）÷ 参与条目** + `decisions{}`
    分解、**K3 双口径 `advice_match_overall` / `advice_match_with_advice`（含 `_n`）**、
    `advice_coverage` / `action_coverage`；`full_chain_success_rate` 保留但带
    `full_chain_success_rate_deprecated: true`（主表改用 K1）；summary 级
    `accuracy_by_knowledge`（AC-15 knowledge 有/无分组）+ `metric_notes` 口径自述；
    新增 `--tag`（冒烟后缀，避免覆盖 n=30 基线）；**修 `_worker` schema 落后**：隔离副本先
    `init_db()` 再跑链路（首轮冒烟实测生产库副本无 145 → 阻断记录 fail-soft 告警 2 次、
    主链未断，据此定位）。
  - **T6 台账与文档同步**：`scripts/retention.json` 登记 `advice_suppressions`
    （temp=HOT · source=event · recovery=evidence · action=keep · retention_days=null，
    理由＝阻断记录即审计证据与 prompt 校准样本、不自动删，量级 ≤3 条/日 tick）——
    `test_db_diet.py::test_retention_json_covers_all_physical_tables`（M4 双向差集门）要求逐表登记；
    消融报告 §2 口径说明补「口径已落进 harness」、§8 P0 行标已落地；
    CLAUDE.md / ARCHITECTURE.md / 权威 PRD §6.1 迁移数 **139→142 文件（编号至 145）**，
    一并补记 144 = nav_events（v0.8.11 B3 遗留的文档漂移）；根 AGENTS.md「DEV_LOG 三层结构」
    数字同步（26 条 / 90KB · 索引 321 条 · 归档 13 文件）。
  - **开工前置**：DEV_LOG 120.7KB 贴上限 → 运行 `split_devlog.py --keep 25` 拆分
    （31→25 条，新归档 `docs/devlog/archive-DEV-0429_DEV-0424.md`，索引重建 320 条）。
- **验证**:
  - 定向 **53 passed**（test_advice_suppression 10 + test_pusher_chain_e2e +
    test_advice_auto_tick + test_advice_service + test_db_diet + test_telemetry_window）。
  - `ruff check backend/` 与 `ruff check scripts/ablation_workbench.py` 均 All checks passed。
  - `generate_meta.py --fix` 无数字变化（新增 repo 不计入 services）→ `--check` **exit 0**
    （53 jobs / 19 collectors / 93 routers / 149 services / 72 core_routers；7/7 文档数字一致；
    版本一致）。
  - **全量回归 `4902 passed, 5 skipped, 1 warning in 560.35s (0:09:20)`**（基线 4892+5skip；
    +10 = 本批新测试；**0 新增失败**；首轮曾 1 failed = 新表未登记 retention 台账，
    补登记后复跑全量绿）。
  - 冒烟 `python3 scripts/ablation_workbench.py --configs full --limit 3 --tag smoke_b1`
    **exit 0**，真实 pi 通道 **13 次 LLM 调用**（预算 ≤20 内），K1=1.0（3/3 = 1 case +
    2 suppressed）、K3 整体 0.7143 / 有建议 0.6667、accuracy 0.7143 →
    `docs/v0.8.12/ablation_results/ablation_summary_smoke_b1.json` + `ablation_full_smoke_b1.json`
    （n=30 基线文件未被覆盖）。
  - **离线回放既有 n=30 逐条 JSON 重算**与新指标实现逐格一致：full K1=1.0(30/30) ·
    no_extraction 1.0(30/30) · no_knowledge 0.9333(28/30) · no_action 0.4(12/30) ·
    no_advice 0.0；K3 0.3700/0.6167 · 0.3417/0.5395 · 0.2967/0.6357 · 0.3783/0.6306 ·
    0.0000/n/a（报告 §2 表无需改数）。
  - 生产库**副本** + `init_db()`：迁移至 145 → repo `record/list_by_intel/mark_reverted`
    回环通过（生产库本身未动）；`--configs full --limit 0 --tag initcheck --out /tmp/...`
    走真实 harness 路径复验（隔离断言 + init_db + 画像 seed 全过，**0 次 pi 调用**）。
- **遗留**:
  1. **F5 独立复核未派发**（`reviews/B-v0.8.12-B1.md` 为批次收口前置，须无上下文只读 reviewer）。
  2. 生产库 `backend/hotspot.db` 的 145 待应用重启由 `init_db()` 自动落；`advice_suppressions`
     查询/回转端点与 /work「已挡条目」展示属 B2/B3，本批只交付数据面。
  3. 冒烟首轮（13 次调用）跑在 `_worker` init_db 修复前，该轮 `advice_suppressions` 写入未生效
     （fail-soft 告警，K1/K3 数值不受影响）；补跑真实冒烟约再耗 9 次 → 越出 ≤20 预算，
     故改用离线副本验证 schema + 写点，未伪报「端到端已跑」。
  4. 冒烟文件名按 `--tag` 约定落 `ablation_summary_smoke_b1.json`（非任务书示例的
     `smoke_b1.json`），为不覆盖 n=30 基线。
  5. `DEV_LOG_INDEX.md` 的 DEV-0455 行系手工补写（脚本判定 26 条 / ≤120KB 未越线不重建索引）。
  6. 按批次硬约束**未做任何 git 操作**（无 commit / push / checkout）。

---
## [DEV-0454] docs(v0.8.12): V0.8.12_DEV_PLAN.md — 开发计划（B1~B4 批次 / M1~M5 里程碑）

- **时间**: 2026-12-01
- **类型**: 计划文档（零代码改动）
- **关联文件**: `docs/v0.8.12/V0.8.12_DEV_PLAN.md`
- **明细**: 基于 PRD v1.2（OQ 全闭合）制定 — B1 口径修正+suppressions 表(migration 145)+判定写点；B2 驳回联动/adopt 采纳并立项/阻断回转端点；B3 /work 前端收口（派生状态 AC-08 + 已挡区 + 单按钮，NAV3 硬规则 0）；B4 KPI 面板/降 ai_fail/θ 抽检机制。里程碑 M1~M5 对齐 PRD §12 Gate（G1 试点验 K1≥90%+K5=100%，G2 验驳回率≤50%+K3≥0.65）；每任务附可直接执行的验收命令与改动边界；每批一 session + F5 复核 + Rule 6 交接点；风险 DP-1~4（migration 撞号实取最大号+1、escalate 幂等保护、已挡区数据量、G1 反馈样本分层）
- **验证**: 纯文档；split_devlog 预跑（30 条 ≤ keep 50，体积 119.5KB→本条后约 120.3KB，越 120KB 时按仓规拆分——脚本按条数判定不触发，需人工留意）
- **遗留**: 计划待 owner 确认后开工 B1；DEV_LOG 体积已贴上限，下批开工首步即拆分
## [DEV-0453] docs(v0.8.12 PRD): v1.1→v1.2 — §13 OQ-01~05 全部闭合（owner 拍板 + 事实取证）

- **时间**: 2026-12-01
- **类型**: 文档（PRD 未决问题闭合；零代码改动）
- **关联文件**: `docs/v0.8.12/V0.8.12_PRD.md`
- **明细**: ①OQ-01/D1 **拍板合并「采纳并立项」**→ FR-P1-01 升 P0、RQ-09 入 MoSCoW Must、K4 目标 ≤1 次/条定稿、§5.4 补其改动边界卡；②OQ-03 **拍板新建 `advice_suppressions`**（migration 145，含双索引），不复用 `audit_log`（通用表 13k 行混用、JSON 字段查询语义差）；③OQ-04 **维持 θ=0.6**——生产库取证：`intel_items` 67 条 confidence 双峰分布（<0.3=27 / 0.3–0.59=8 / 0.6–0.79=14 / ≥0.8=18），中间带仅 12%，0.6 处自然分界；④OQ-02 **事实闭合**：「依据 rejected 情报且非 dismissed 的建议」实测 **0 条**，无存量回填，仅 FR-P0-08 增量联动；⑤OQ-05 **事实闭合**：`pi --help` 全量核对无 batch/并发模式（session=续聊），RQ-12 E=3 维持留 P2，§4.2 敏感性分支删除。§0.5/§0.2/§12 G0 同步（G0 决策前置解除，直接开工）。
- **验证**: 纯文档；取证命令 = sqlite3 只读 URI 模式查 `backend/hotspot.db` + `/opt/homebrew/bin/pi --help`；PRD grep 校验 §13 五行全为闭合态、版本号 v1.2、变更日志两行
- **遗留（如实）**: PRD 状态「评审中·OQ 全闭合，待确认定稿」——定稿需 owner 一句话；主权威 PRD 回写仍待裁决；未 commit（批次硬约束）。
