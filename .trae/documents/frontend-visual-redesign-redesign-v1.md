# Hotspot 前端全站视觉重做 · 实施计划（采纳 redesign-v1）

## Context

owner 指令：基于 web-app-development 插件（uicraft）对前端全面重构——统一设计体系、light/dark 双主题+跟随系统+无闪烁、模块化分层、交互优化、保留业务功能与接口契约、双主题验证。评估发现：

- 分层架构（B0-B6）与 token 单一源已就位；真实缺口 = **无跟随系统态 + 首屏闪色**（index.html 无内联主题脚本，dark 用户首帧按 light 渲染）+ **69 处硬编码色值/28 文件** + 各域样式实现混合。
- 仓库已有成型新视觉语言提案 **`design/redesign-v1/DESIGN.md`**（哨兵编辑部 × 安全终端；三态 token 契约；组件词汇表 demo 全实现且浏览器实测 0 JS 错误；§5 自带 R-1~R-4 落地路线）。
- owner 已裁决「彻底视觉重做」路线；本计划 = 将 redesign-v1 全站落地到 frontend/src，并补齐主题 system 态。**四菜单壳结构与 API 契约不动**（nav4 守卫锁类名/路由，视觉属性可改）。

**已核验的关键约束**（探索修正，非假设）：
1. `tokens.css` L57-68 已有 redesign-v1 别名块，demo token 值与仓内三态逐字一致 → R1 是补别名映射，不改值
2. `shared/editorial/Stamp.tsx` 已存在（含测试）→ 印章组件化降级为核对+扩量
3. `nav4_shell.test.tsx` L342-354 锁 `.masthead/.bandnav/.pressbar` 类名与 `.sentinel .masthead{` 选择器；L217-219 锁 `cycleTheme`/`tb-paper` 字面量 → demo 类名不可搬，只移植样式值；MenuNav 改造须保留这些字面量
4. jsdom 无 `matchMedia` → `test/setup.ts` 需补 mock

## 批次（每批独立 commit + 门禁 `npx tsc --noEmit && npx vitest run && npx vite build --logLevel error`；单步 >100 行拆步且每步 tsc）

| 批 | 内容 | 关键文件 | 验收 |
|---|---|---|---|
| **R0** 主题 system 态+防闪 | `ThemeMode='light'\|'dark'\|'paper'\|'system'` + `ResolvedTheme`；index.html `<head>` 首行内联 IIFE（localStorage→resolve→set data-theme，先于 CSS/React）；matchMedia 监听+cleanup；`THEME_CYCLE` 四态轮换；设置页 system chip | `frontend/index.html` · `contexts/ThemeContext.tsx` · `shell/MenuNav.tsx`（保留 `tb-paper`/`theme==='paper'` 字面量） · `components/settings/GeneralSettings.tsx` · `test/setup.ts`（matchMedia mock） · `shell/AppShell.test.tsx`（轮换断言改 4 态） · 新增 `contexts/ThemeContext.test.ts` | 首屏无闪实测 + 4 态轮换测试绿 |
| **R1** token 别名层收口 | tokens.css 补 demo 短名别名（纯 `var()` 转发，零新色值）；tailwind.config.js 色板指向变量 | `tokens/tokens.css` · `tailwind.config.js`（index.css @import 序不动） | 三主题走查不变形 |
| **R2** 壳+primitives 词汇表 | sentinel.css/shell.css 按 demo §2-4 精化属性值（字号/间距/hairline/44px 行密度）；primitives 的 StatusBadge/DataTable/EmptyState 对齐 demo `.badge/.tbl/.empty4` 四态；PANEL_SHELL 补 `--card` 背景别名 | `components/sentinel/sentinel.css` · `shell/shell.css` · `primitives/*.tsx`+colocated test · `v1/panels/panelShell.ts` | nav4/AppShell 守卫绿 |
| **R3** 四菜单主页面 | `/` FeedCard（sev 色条）· `/action` console/prop · `/cases/:id` case-tabs · `/settings` settings-shell.css；本域硬编码色随批清偿 | `components/sentinel/SentinelHomePage*` · `SentinelActionPage*` · `components/v1/CaseDetailPage.tsx` · `components/settings/**` | 各页 colocated test |
| **R4** 工具页族+secnews/editorial | PageLayout 下 20+ 工具页按 §3 词汇替换（maint/quality/report/history/tags/extract/search/reader/knowledge 子页/secnews 6 视图）；editorial pages.css 对齐；本域硬编码清偿 | `routes/lazy-imports.ts` 指向的全部页面（逐页小步） | 全量 vitest |
| **R5** 散页清偿+终验 | 硬编码色值 grep 清零（`types/index.ts` CATEGORIES 数据色走 `// token-exception` 白名单）；Stamp 扩量替换散落占位；双主题×视口矩阵实测；tag 回滚点 | 全域 | F5 复核 `reviews/B-visual-R5.md` |

## 主题技术方案（R0 核心）

- **意图/解析分离**：localStorage 存意图（含 `'system'`）；`data-theme` attribute **只写 resolved 值**（light/dark/paper）→ CSS 三态块零改动
- **解析**：`resolve(mode, mq) = mode==='system' ? (mq.matches?'dark':'light') : mode`；intent==='system' 时挂 `change` 监听，cleanup 移除；jsdom 下 `typeof mq?.addEventListener==='function'` 守卫
- **防闪时序**：内联 IIFE 先于 CSS 解析与 React 挂载写 attribute；React 首帧 `useState(getInitialTheme)` 复用同一 resolve → attribute 值一致无二次改写；`theme-changed` 事件桥保留
- **EChart 联动**：`useThemeColors.ts` MutationObserver 监听 data-theme → system 态媒体切换自动生效，零改动

## 风险登记

| 风险 | 缓解 |
|---|---|
| `AppShell.test.tsx` L209-231 三态轮换断言 R0 必红 | R0 同 commit 改断言为 4 态 |
| nav4 L217-221 要求 SHELL_TSX 保留 `cycleTheme/tb-paper/theme==='paper'` 字面量；L435 断言部分视图**不得**含 "SentinelShell" 字样 | 字面量入保留清单；改页面前先跑 `npx vitest run nav4_shell` |
| sentinel.css 新增高特异度选择器剥掉 Tailwind 工具页样式 | 新选择器 ≤ `.sentinel .x` (0,0,2)；border longhand；每批 grep `!important`/简写 border |
| 迁移期回滚 | 旧 token 名不删（别名并存）；每批一 commit `git revert` 即回；R5 后打 tag |
| Vite 静默丢 @import | 不新建全局 css，复用现有 6 个 css 文件 |

## 验证

- 每批：`tsc --noEmit` + `vitest run` + `vite build` 全绿；涉及注册代码变更跑 `generate_meta --check`
- R5 终验矩阵：12 富视图+4 菜单壳+3 档案页 × 5 主题态（light/dark/paper/system→OS light/system→OS dark，含实时切换） × 3 视口（1440/1024/390）；检查：无水平滚动、`.num` 对齐、状态徽章带文字、对比度 ≥4.5:1、reduced-motion、强刷无闪色
- 后端/接口零改动：`git diff 起点..HEAD -- backend/ frontend/src/api/ frontend/src/hooks/useQuery*` 为空

## F5 独立复核（终批派无上下文 reviewer，5 主张）

1. `data-theme` 全站只落 light/dark/paper 三值（system 不落 attribute）
2. nav4/AppShell 测试断言条目数不减少（壳结构未被顺手改动）
3. `grep -rEn "#[0-9a-fA-F]{3,8}" frontend/src/components --include="*.tsx"` = 0 或每处有 token-exception 白名单
4. tokens.css 无新增字面色值（别名全 `var()` 转发；三态 hex 与 demo style.css 逐值一致）
5. API/数据层 diff 为空

## 预算与断点

repo-wide 级任务（Rule 6：15k/任务 · 100k/会话）。R0-R1 一批一会话，R3-R4 逐页小步；每批收尾即 checkpoint（done/verified/next 写 DEV_LOG），跨会话以本文件为交接锚。
