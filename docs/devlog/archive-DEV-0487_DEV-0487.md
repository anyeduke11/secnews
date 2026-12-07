# DEV_LOG 归档：DEV-0487 ~ DEV-0487

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 23:46 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0487] 顶栏工具组单行化：筛选+检索收编入壳 topbar

- **时间**: 2026-12-04
- **类型**: 前端壳层信息架构收敛批；无版本 bump
- **触发**: owner 浏览器圈选 header.sn-topbar + 两条 .controlbar，裁决「排列在同一行，进行结构性调整，要求逻辑清晰，适合多种尺度页面自动适应」。
- **内容**:
  1. **壳层插槽**: `AppShell.tsx` 新增 `toolbar?: ReactNode` prop → `MenuNav.tsx` 渲染于面包屑与 meta 之间。
  2. **FeedControls 合并**: `FeedModeBar` + `FeedSearchBar` 合并为单一 `FeedToolbar`（.sn-toolbar 容器），SentinelHomePage 经 `toolbar={}` 注入；原两条 sticky `.controlbar` 物理删除。
  3. **自适应断点**: `shell.css` @1150 起 topbar 自动两行（min-height 保住吸顶观感，工具组整行 order:3 换到第二行）；`sentinel.css` @1500 隐藏 scope 计数（与侧栏心跳卡「今日收录」重复）；@640 搜索框整行占位；工具组内 flex-wrap + 子项 nowrap 保证极窄屏不切文字。
  4. **CSS 清理**: sentinel.css 删 `.controlbar` 基础块 + 主题覆写 + @1080/@820 窄屏控制条档 + `.controlbar.controlbar-search` 双类容器；shell.css 删 paper 的 `.controlbar` 覆写；polish.css 删 controlbar gutter 覆写 + @640 的 controlbar-search row-gap。
  5. **测试契约**: SentinelHomePage.test「两条 controlbar sticky 偏移」→「工具组单行化」；nav4_shell.test paper 块改负向守卫 `.controlbar` 不得复活。
- **验证**: tsc 0；vitest **114f/798t/0f**（MaintPage 单跑 11/11 通过，全量跑偶发 flaky 属并行竞争非本批引入）；build 0；e2e **19/19**；多尺度探针（6 档宽度 × 3 主题）：≥1150 单行 60px / ≤1150 自动两行 / 全档 docOverflowX=0 / 单壳 / errs=0（截图 `/tmp/dev0487-w{1440,1280,1100,850,640,390}.png` + `dev0487-theme-{light,paper,dark}.png`）。
- **挂账**: 无。
- **关联文件**: `frontend/src/shell/{AppShell.tsx,MenuNav.tsx,shell.css}` · `components/sentinel/{SentinelHomePage.tsx,SentinelHomePage.test.tsx,sentinel.css}` · `feed/FeedControls.tsx` · `styles/sentinel-polish.css` · `routes/__tests__/nav4_shell.test.tsx`
