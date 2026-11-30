# DEV_LOG 归档：DEV-0408 ~ DEV-0407

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-11-30 14:17 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0408] feat(fe): redesign-v1 可见视觉落地 — 壳层构图 + 页面族词汇对齐 demo（UI 重构"未生效"根因修复）
- **时间**: 2026-11-19
- **类型**: 视觉实施批（承接 B7 R-1/R-2 的"契约层"成果，把 demo 的构图词汇真正移植为生产可见样式）
- **问题描述**: owner 重启后反馈「UI 并没有发生变化」。**第一性原理归因**：B0–B9 各批契约均明写/机检「视觉零变化」（B1 token 仅归一、B2 不做页面重写、B3 仅改取数入口、B9 甚至逐字节验证像素零变化），R-2 只补了 `.badge` 一族且仅 `/sync` 可见；`design/redesign-v1` demo 的**构图词汇**（56px 报头 / sans 22px 页面头 / pill 版面条 / 44px 表格行 / sans 按钮 / 纵向印务块）从未移植进生产 → **结构重构成功 ≠ 界面变样**。附加事实：`frontend/dist` 曾落后于 `src`。
- **关联文件**:
  - `frontend/src/shell/shell.css`: 报头 `.masthead` → sticky 56px 定高 + `var(--sn-bg-panel)` + sans 15px（demo `.sn-mast`）；`.mh-title` 21px / `.mh-sub` 大写 .14em；四菜单 `.nv-main` serif 16px 700 → **sans 15px 600**、`.nv-sub` mono 9px 大写；版面条 `.bandnav` sticky top **56px** + `.bn-chip` 改 **999px pill**（border + `--accent-soft` 底 current 态，去下划线伪元素）；印务条 `.pressbar` `min-height:40px` + `var(--sn-bg-panel)` + `.pipe-block` 改**纵向 column + 左 border + min-width 120px**、`.pipe-k` 9.5px 大写、`.pipe-v` 12.5px（demo `.sn-press/.pipe-block`）
  - `frontend/src/components/shared/editorial/pages.css`: `.ed-h1` serif `clamp(24,2.6vw,32)` 900 → **sans 22px 800**（paper 主题回衬线）；`.ed-head` `3px double` → **`2px solid`** + padding 12/margin 20（**保持块级**，不引入 demo 两栏 flex，避免破坏 PageHeader 纵向多段结构）；`.ed-sechead` serif 16px+底边 → **sans 13px 700 + `::after` 弹性分隔线**（`.ed-note` `order:2` 靠右，9 处使用结构一致已核验）；`.ed-card` padding 16px 20px；`.ed-table` th **uppercase** 10.5px/.1em + td **44px** 行高；`.ed-btn` mono 11.5px → **sans 600 12.5px** + 卡片底、`.primary` dark 文字 `#06231a`；`.ed-wrap` padding 24/24/40
  - `frontend/src/components/sentinel/sentinel.css`: 快讯栏头 `.flash-head h2` serif 17px → **sans 13px 700** + 分隔线 2px→1px；`.flash-title` 500 → **700**（demo `.sec-title` / `.feed-title`）。不推翻既有 grid 快讯实现（Rule 3/11）
- `frontend/src/primitives/StatusBadge.tsx` + `primitives/primitives.css`: 原语补 `blink` / `className` / `style` / `aria-label` / `data-testid`，前置圆点由行内 Tailwind 类改 **`.badge-dot`（可选 `is-blink`）**；`frontend/src/components/settings/`（30 文件）+ `settings-shell.css`: 设置域自建 `st-chip` 四态徽章 **76 站点** 收敛到本原语（ok→ok / warn→warn / bad→risk / mute→neutral），`.st-chip` 样式块物理删除
  - `frontend/src/index.css` + 资讯/知识/feed/review 组件: 删除 `.editorial-badge`（无消费者），分类标签统一到 `.tag` 词汇（redesign-v1 §3）
- **门禁**: `tsc --noEmit` exit 0 · **111 文件 / 791 tests 全通过** · `vite build` exit 0 · `dist/index.html` 刷新至 19:26（修掉 dist 落后 src）
- **产物核验**: shell chunk 含 `top:56px` / `min-height:40px`；pages chunk 含 `font-weight:800;font-size:22px` / `height:44px` / `text-transform:uppercase` / `ed-sechead:after`；sentinel chunk 含新栏头与 700 标题
- **生效方式**: owner 访问 **8898 vite dev server**（后端 8000 独立，不托管 dist）→ CSS HMR 刷新即见；若走 preview/dist 则已同步
- **未做（显式声明）**: G7 全量（18 文件自写 `<table>` / 108 文件自写四态 / 7 处域内标签）仍留待分域分批；未做浏览器逐像素走查（本轮以产物静态核验 + 单测为准）；资讯流卡片版式保留生产 grid，未替换为 demo `.feed-card`
## [DEV-0407] refactor(fe): 前端重构 V1 B9 — 遗留项收口批（设置域合并 + 页头原子 + 视觉机检）
- **时间**: 2026-11-19
- **类型**: 遗留项收口批（承接 §19.7 遗留清单 + B8 复核发现的 R-2 剩余面）。三子批：**a** 设置域子模块 11 → 5 合并（回收 Rollup 共享 chunk）/ **b** 新增 L1 原子 `ToolPageHeader` + 6 页工具页头收敛 / **c** 视觉回归机检工具入仓（补齐仓库无视觉基线的空缺）
- **批次性质**: 机械搬移 + 参数化收敛，**DOM 与类名逐字保留**（§20.4 像素级证据：6 路由整页截图 B8 对照构建 vs B9 **逐字节完全一致**）
- **a 设置域子模块 11 → 5（按业务域合并）**:
  - `core`（系统总览/模式/能力门禁 + 同步）197 · `ops`（运维/历史批次 + 自动入管 + Skill registry）200 · `security`（密钥保险箱 + 代理）201 · `intelligence`（兴趣画像/内容偏好 + MCP + 模型）257 · `knowledge`（SOUL/联邦）34 —— 全部 ≤300
  - **零丢失三重校验（机械比对）**：导出函数 **82 → 82**（函数名全集 `diff` 一致）+ 导出 `interface`/`type` 全集一致 + **端点 URL 全集 53 个一致**（防搬运丢端点）
  - barrel `export *` 转发 → **126 处消费方 import 路径不变**；`nav4_shell` 的 `SETTINGS_MODULES` 清单同步为 5 个模块名（5 条断言逐条保留，61 tests 全通过）
  - **返工记录**: 首版合并脚本漏剥源模块自带 import 导致重复导入，已修正后重跑（上表为修正后产物）
- **b 新增 L1 原子 `primitives/ToolPageHeader.tsx`（77 行 + 7 用例）**:
  - 两体例：**compact**（`/tags` `/search` `/extract` 紧凑头 = 2px 下边线 + 右对齐 ghost 返回钮 + `text-sm` 标题 + 等宽前缀 TAG/FIND/EXT）/ **bar**（skills 三页横条头 = 左侧 bordered 返回钮 + `text-lg` 标题 + 尾部计数/徽标槽）
  - **收敛前的重复面实测**：三页紧凑头经 `diff` 实测**除前缀与标题外逐字相同**；skills 三页容器与返回钮逐字同构
  - 随收敛清理三页失效的 `Icon` import（`<Icon` 残留 = 0）；原子内部依赖仅 `react` + 同目录 `./Icon`（满足 B1「无业务依赖 + 每原子 ≥1 测试」）
- **c 视觉回归机检工具入仓（`frontend/perf/visual_regress.mjs`）**:
  - 逐路由截图（1440×900 fullPage）+ 导出页头 `outerHTML`；后端不在时 API 一律回放 `{}`，页面走空态/错误态（页头仍渲染 = 改动面）
  - **非确定性处置（实测）**：首次比对时同一构建两次截图**就不一致**（壳层 `.clock` + 呼吸动画）→ 工具内注入 `.clock/.pulse { visibility: hidden }` 与 `animation/transition: none`，复测**同构建两次截图逐字节一致**（确定性成立）
  - **证据**：B8 对照构建（独立 worktree 复现 `e0931ae`）vs B9 并行 preview，6 路由（`/tags` `/search` `/extract` `/skill-store` `/skill-store/new` `/skill-store/:id`）整页截图与页头 DOM **均逐字节完全一致** → 像素级零变化
- **门禁**: `tsc --noEmit` exit 0 · **111 文件 / 791 tests 全通过**（+1 文件 +7 用例）· `vite build` exit 0 · `generate_meta.py --check` OK（56/19/99/155 · core_routers 67 · AGENTS 7/7）
- **覆盖率**: **58.73 / 77.50 / 60.41 / 58.73**（Stmts/Branch/Funcs/Lines）vs B8 **58.67 / 77.42 / 60.43 / 58.67** → Δ +0.06 / +0.08 / −0.02 / +0.06 pp，四项仍全部高于阈值（57.05 / 76.39 / 57.42）
- **体积（观测项，口径 A）**: 首屏 JS **88,413 → 88,404 B（−9 B，累计 −4,594 B / −4.94%）**，首屏 CSS 12,754 B 零增长；全量 565,046 → **565,011 B / 81 → 80 chunk**
  - **chunk 归因**: settings 共享 chunk **5 → 3**（`overview`+`sync`→`core` 541 · `ops`+`intake`+`skillRegistry`→`ops` 707 · `secrets`+`proxy`→`security` 546）；新增 `ToolPageHeader` 共享 chunk 633 B，抵掉 6 页各自内联的页头码 → 净 **−1 chunk / −35 B**
- **LCP（R4 唯一判定指标）**: `lcp_ab.mjs --runs=3` × 2 会话 —— with_fonts 中位 **120 / 132** ms、no_fonts 中位 **124 / 120** ms（基线 252 ms，目标 ≤ 201.6 ms）→ **达标**（较基线降 48%–53%）
- **新登记缺口（勘察 R-2 剩余面时发现，DESIGN.md §5 R-2 真实范围远未完成）**: **G7**（R-2 词汇表替换未完成：18 个文件自写 `<table>` · 108 个文件自写四态 · 7 处域内标签）+ **G8**（6 件孤儿原语 `AsyncState`/`DataTable`/`Inspector`/`Panel`/`SplitPane`/`Toolbar` 生产消费者 = 0）→ 盘点与分批处置建议见验证报告 §20.6，**本批不硬改**（`Inspector` 假设右侧抽屉 vs 域内中心模态，替换等于重设计）
- **未做（显式声明）**: ① 人工视觉走查仍留白给 owner（机检只覆盖 6 个改动页，非全站）；② R-2 剩余面按 §20.6 建议分域分批推进；③ `ToolPageHeader` 的长名截断用 `truncate` prop 表达（参数化，非第三种版式）；④ 未做移动端/弱网口径
- **留痕**: 契约 §6 批次表 + 进度表 B9 行；验证报告 §20.1–§20.7 + §4 缺口表新增 G7 / G8 + §1 批次总览新增 B9 行；CHANGELOG B9 小节
