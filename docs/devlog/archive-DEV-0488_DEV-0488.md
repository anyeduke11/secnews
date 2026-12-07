# DEV_LOG 归档：DEV-0488 ~ DEV-0488

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 00:16 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0488] scope 计数迁入闭环行「05 输出」右侧

- **时间**: 2026-12-04
- **类型**: 前端信息架构微调批；无版本 bump
- **触发**: owner 截图标注裁决 — 顶栏「今日收录 X 篇 · 第 1/2 页 · 收藏 ≤9」（位置 1）移入闭环进度行「05 输出」chip 右侧（位置 2）。
- **内容**:
  1. `FeedToolbar` 删 scope span 与 6 个相关 props（scopeLabel/total/page/totalPages/favoriteCount/loadingPage）→ 顶栏只剩 搜索/时间窗/导入/筛选。
  2. `FeedRadarOverview` 新增可选 `scope` prop，`.sn-daily-progress` 行内 5 chip 后渲染 `.feed-scope`（margin-left:auto 右靠、flex:none 不随 chip 收缩、随行为横向滚动）。
  3. CSS: sentinel.css 删 @1500 隐藏档（迁出顶栏后不再与心跳卡抢位）+ `.feed-scope` 基规则改闭环行口径；polish.css 删 @640 `width:100%` 整行规则。
- **验证**: tsc 0；vitest **114f/798t/0f**；build 0；e2e **19/19**；多尺度探针（1440/1100/850/640/390）：inProgress=true / afterChip05=true / scopeVisible=true / topbarScope=false / 溢出 0 / errs=0（截图 `/tmp/dev0488-w*.png`）。
- **挂账**: 侧栏心跳卡「今日收录」与本 scope 数字仍并存（口径不同：心跳=24h 全量, scope=当前筛选窗），如需去重再裁决。
- **关联文件**: `frontend/src/components/sentinel/{SentinelHomePage.tsx,sentinel.css}` · `feed/{FeedControls.tsx,FeedRadar.tsx}` · `styles/sentinel-polish.css`
