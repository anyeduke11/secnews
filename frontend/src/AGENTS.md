# frontend/src — Agent Context

> **就近作用域**:此文件仅承载 `frontend/src/` 子树进入时即时需要的约束。
> 跨项目路由、设计技能选择、根级命令见根 `AGENTS.md`。
> 不要在本文件重复项目级 Dev / Test 指令 — 只写"此目录有而根级没有"的近邻规则。

## 子树身份

React 18 + TypeScript + Vite 5 + Tailwind 3 SPA(后端固定 127.0.0.1:8000,
前端 dev 端口 `8898`,严格端口,启动命令见根 AGENTS.md)。

| 子目录 | 角色 | 互斥命名 |
|--------|------|----------|
| `components/` | 业务组件,PascalCase,与同名 `.test.tsx` 并排放置 | 严禁 `*.component.tsx`、kebab-case、camelCase 组件名 |
| `components/action/`、`components/data/` | 按领域分子目录,组件仍 PascalCase | 子目录内禁止再嵌 `components/` 子目录 |
| `hooks/` | 自定义 hook,`useXxx.ts` | 禁止 `useXxx.tsx`、禁止 PascalCase |
| `routes/` | 路由表 + 页面级容器组件 | 页面组件命名为 `XxxPage.tsx`,与业务组件同目录风格但带 `Page` 后缀 |
| `lib/` | 纯函数工具、与 React 无关的客户端工具 | 禁止放置 JSX、禁止依赖 `react` 包 |
| `contexts/` | React Context Provider | 仅放 `XxxContext.tsx` + `useXxx.ts` 一对 |
| `config/` | 静态配置常量 | 禁止存放组件、禁止导出 React 元素 |
| `types/` | 全局 TS 类型声明 | 禁止运行时导出(纯 `type` / `interface`) |
| `test/` | 跨组件测试夹具、setup、mock | 单组件测试必须 colocated 在 `components/` 下 |

## 就近 Owner / 测试入口

- **Owner 模块**: `frontend/src/components/` 是最大改动源,改完必须跑:
  ```bash
  cd frontend
  npx tsc --noEmit                       # 类型检查
  npx vitest run <ComponentName>         # 单组件回归
  npx vitest run                         # 全量回归
  ```
- **Hook 改动**: 仅 `npx tsc --noEmit` + 该 hook 的 colocated test(若有)。
- **路由改动**: 必须 `npx vite build --logLevel error`(类型 + 产物打包),
  dev 服务器(`npm run dev`)不会热重载 `tailwind.config.js`,改 token 后需重启。
- **全链路验收**: `npx tsc --noEmit && npx vitest run && npx vite build --logLevel error`(根 AGENTS.md 已列)。

## 进入此目录的硬约束

0. **V9 壳纪律 (2026-12-02 owner 裁决 V9-B2: NAV3 反转为 **NAV4 四菜单 + V9 左侧栏壳**, 最高优先)** — 唯一壳 = `shell/AppShell.tsx` 的 `.sentinel.sn-shell`: **232px 暗色左侧栏** (`aside.sn-sidebar`: brandmark / 一级导航 4 项 / `系统 / SYSTEM` 分组 / 底部系统心跳卡 —— **侧栏内无任何二级项**, demo `index.html` L64-73 实测只有 4 个 `.navitem`) + **60px sticky topbar** (`sn-topbar`: 面包屑 + 主题 + 时钟; **DEV-0485 owner 裁决: CommandBar 命令栏已删除**, 搜索唯一入口 = 页内资讯搜索框) + **topbar 之下的二级导航条** (`sn-subtabs`, V9 tab 语言) + **内容列 max-width 1240px**。设计源 = `docs/SENTINEL_V9_产品设计PRD_实现版.md` + `docs/sentinel-v9-linked-demo.zip`; **PRD 与 demo 自冲突项一律以 demo 为准** (owner 裁决)。数值口径 = demo **桌面层叠生效值** (1440px 视口): `.sidebar{width:232px}` / `.topbar{height:60px}` / `.content{max-width:1240px}` / `.navitem{font-size:14px}` / `.navitem.main-nav{margin-bottom:5px}`。
   - **层叠纪律 (V9-B2 两轮返工换来的教训, 勿再犯)**: `@media` **不提升特异度**, 同特异度按源顺序后者胜出 → demo `index.html` **L54–L56 是后置顶层 refinement 块** (`media=[]`)、**L57 是独立 `@media` 包裹** (抽屉档), 顶掉 L8/L9/L10 基础档与 L21/L22 media 内同名属性。**「以 demo 为准」= 渲染出来的层叠结果, 不是文件里最早出现的那组声明**; 236px / 72px / 1500px 是被顶掉的**死声明**。取证必须用花括号深度 + per-level media 栈解析 (复现脚本见 DEV-0470), **禁止按行 grep** —— demo 样式整行 minified, 一条 `@media` 压缩行内含多规则, 按行读必然错判档位。
   - **四菜单** (`menuOf.ts` `LAYER_DEFS`, 顺序即渲染顺序): `/` 资讯雷达 → `/work` 工作台 → `/knowledge` 知识库 → `/settings` 设置。**一级入口恒为 4, 第 5 个需 owner 裁决**;
   - **本裁决推翻了 2026-12-01 R4 的 NAV3 收口** (owner 主动否决工程侧「保持 NAV3」建议), 也**推翻了 2026-09-10「左侧 AppNav 物理删除不得复活」条款** — 侧栏即壳的唯一一级导航, 但**不得**再出现第二套导航 (顶栏 tab / 页内主导航 / tab state 充当导航 仍禁止);
   - **bandnav 吸顶圆条退役 → 二级导航渲染在 topbar 之下的 V9 tab 语言条 `.sn-subtabs`** (原「并入侧栏 `.sn-subnav`」的工程判断被 demo 原文**证伪后反转**, Rule 12 fail loud, 见 DEV-0470 判断 1): `.bandnav` markup/样式删除, `BANDNAV_DEFS` 重命名为 `SUBNAV_DEFS` 复用 (四键 3/3/5/3 = 14 条, 2026-12-06 DEV-0508 C-1 将系统观测挂回 settings 后由 13→14; 按层显式清单断言取代原「≤10 chip」上限); 连带**功能移除** `readBandnavCollapsed`/`writeBandnavCollapsed` 与用户偏好键 `bandnav-collapsed` (demo 无折叠; 旧值不再读写、不做迁移 — fail loud 记录于 DEV-0470);
   - **管道心跳换位置不丢内容**: 原 `.pressbar` 通栏 → 侧栏底部 `.sn-system-card`, `PipeBar.tsx` 组件保留, **5 项指标 (管道状态/源在线/今日收录/管线漏斗/队列) 全部不丢**, 「今日收录」标签→紧邻兄弟值节点的结构契约不变;
   - **只并导航层, 不动路由树** (继承 R4): `/action` `/deep` `/report` `/tags` `/search` `/cases` `/judge` 等旧路径全部保留直达, `SentinelLayer` 的 `action` 为 `work` 兼容别名 (`normalizeLayer()` 归一), 工具页归属仍由 `menuOf(pathname)` 派生; `/knowledge` 系列页 (`/deep` `/reviews` `/reader` `/tags` `/extract` `/search` `/knowledge/*`) 归属改为 **knowledge 层**;
   - 新能力**只能以四菜单区块**进入 (区块组件 + 真实 API + `allowed_actions` 守卫); 附件未覆盖的功能挂既有节点扩展 (CaseQueuePanel / ExecOverviewPanel / KnowledgeTabs / PageLayout 工具页);
   - **真实后端接线不可替换**: demo 仅作视觉语言 + IA 参考, 禁止用 localStorage mock 顶替 `/api/*`;
   - **视觉基调**: V9 暖纸 + lime (`#c5f04b`), 令牌唯一源 = `tokens/tokens.css` (V9-B1 已改写默认亮色 `:root`; `paper` 保留编辑部暖红、`dark` 保留夜巡); 壳层消费必须经 `shell/shell.css` 的 `.sentinel{--sn-*}` 转发层, 不得在组件内硬编码色值;
   - **断点策略**: `tailwind.config.js` 用 `screens.extend` 新增 `sn-lg/sn-md/sn-sm = 1150/900/560`, **不覆盖 Tailwind 默认断点** (存量 233 组件的 `lg:`/`md:` 不得漂移); 保留 9–11px meta 小字。demo 壳层生效档 (层叠复算): `1150` 收窄档 / `900` 侧栏转 off-canvas 抽屉档 / `850` topbar 内边距 + 面包屑隐藏档 (仅 shell.css 内部使用, 不作 JSX 实用类) / `560` 内容级紧凑档 (该档**无壳层尺寸规则**, 仅隐藏 `.notification`);
   - 新路由必须登记 `routes/ROUTE_REGISTRY.md` 并带重定向兼容; ~~SK 能力包 `/skill-store`~~ **已退役 (2026-11-19 四域整体删除)**, 知识管理在 `/knowledge` KnowledgeTabs;
   - **历史留痕** (不再作为口径): `SentinelMoreMenu` + `UTILITY_GROUPS` 已物理删除; `SecNewsShell` 6 视图挂 `PageLayout`, 归属 `/secnews/knowledge|analyze`→**knowledge**、`/secnews/observability`→settings、其余→data; `/maint` `/knowledge/canvas` 已落账;
   - **chip current 唯一化**: `SUBNAV_DEFS` 存在父子嵌套路径 (`/knowledge` ⊂ `/knowledge/graph`、`/action` ⊂ `/action/events`), `chipIsCurrent()` 是前缀匹配, `MenuNav` 必须取**最长匹配**渲染唯一 `.sn-subtab.current` 与面包屑, 未落任何 chip 的子路径 (`/knowledge/canvas`) 回退点亮父项 — 不得用 `find()` 首个匹配 (会父子双亮);
   - `shell/shell.css` 元素级重置 (`:where(.sentinel) a/button`) 必须保持 (0,0,1) 特异度且 border 不用简写 — 壳包住了 Tailwind 工具页, 写高一级就会剥掉按钮背景/边框;
   - 守卫测试 `routes/__tests__/nav4_shell.test.tsx` (文件名保留历史名, **2026-12-02 V9-B2 起内容回到 NAV4 口径 + 侧栏选择器**; 取代 `v085_route_shell.test.tsx`) 锁定上述口径, 违反即 CI 红; 运行时行为由 `shell/AppShell.test.tsx` 覆盖。
1. **不要新增未被设计技能路由过的视觉改动** — UI/样式任务必须先按根 AGENTS.md
   `Selection Precedence` 选中唯一主技能(`design-taste-frontend` 为默认,
   现有改造走 `redesign-existing-projects`)再开工。
2. **Tailwind 优先,行内 style 仅允许 dynamic 计算值** — 颜色/间距/字号必须
   走 Tailwind 类或 CSS 变量,严禁 `style={{ color: '#...' }}` 硬编码。
3. **测试 colocated,不要集中到 `test/`** — `components/Foo.tsx` 的测试必须是
   `components/Foo.test.tsx`,集中在 `test/` 的只允许跨组件夹具。
4. **新组件先查现有命名空间** — 若 `components/data/` 已有同类组件,
   必须复用或扩展,禁止平行新增 `components2/` 或 `components-v2/`。
5. **不要反向 import backend 代码** — 前端只通过 `127.0.0.1:8000` 调 API,
   严禁 `import backend.*`。

## §6.2 产品与技术原则 (v0.9.0 B-7 落地)

> 全文与论证见 `docs/audit/FULLSITE_AUDIT_2026-12-05.md` §6.2; 本节为该层硬约束速查, 改动违反即视为回归。

**产品五原则**: P1 诚实状态优先于更多功能 (错误 ≠ 空态, 降级声明原因, `ok:true` 必有结果) · P2 一个概念一个名字一个口径 (跨页数字走统计口径注册表, 同屏不出现两个「今日」) · P3 以对象做导航 (一级菜单挂情报/知识/行动/回执, 每路由至少一持久入口) · P4 自动化每一环留人工闸与审计面 (确认/发布/执行默认有闸, 状态可见可数) · P5 先全文、后摘要、再知识 (内容完整性分级是 AI 链路前置)。

**技术六原则**: T1 规则写成守卫测试, 不写在文档里 · T2 调度与请求循环隔离 (`to_thread` / 逐 job 超时 / 失败落账 + 启动对账) · T3 出站统一出口 + 引擎降权 + 默认鉴权 · T4 数据模型以 URL 为主键 (去重入库, 保留策略声明即执行且可观测) · T5 CI 是唯一验收环境 (测试零出网含子进程, e2e 用临时数据根) · T6 指令文件单一源 (`AGENTS.md` ≤40 行核心 + 历史外移, `CLAUDE.md` 由其生成, 数字纳入 `generate_meta` 门禁)。

## 命名约定互斥速查

| 类别 | 唯一合法形态 | 禁止形态 |
|------|-------------|----------|
| 组件文件 | `PascalCase.tsx` | `camelCase.tsx`、`kebab-case.tsx`、`PascalCase.component.tsx` |
| 组件测试 | `PascalCase.test.tsx`(与源并排) | `PascalCase.spec.tsx`、`test/PascalCase.tsx` |
| Hook 文件 | `useXxx.ts` | `UseXxx.ts`、`useXxx.tsx`、`xxxHook.ts` |
| 类型文件 | `types/<domain>.ts` 内 `export type/interface` | `types/<domain>.tsx`(无 JSX 必要) |
| Context | `XxxContext.tsx` + `useXxx.ts` 一对 | `XxxProvider.tsx`(Provider 内联在 Context 中) |