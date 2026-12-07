# DEV_LOG 归档：DEV-0486 ~ DEV-0485

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 23:17 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0486] 采集源异常悬浮告警条删除：管道提示唯一入口 = 侧栏心跳卡

- **时间**: 2026-12-04
- **类型**: 前端信息架构收敛批；无版本 bump
- **触发**: owner 浏览器圈选 `.sn-source-alert`（「采集源异常: N 个源超 2 小时未更新 + 重试」悬浮条），裁决「该告警不再提醒，采集管道已有提示，不需要单独悬浮持续提醒」。
- **内容**:
  1. **组件删除**: `FeedRadar.tsx` 删 `FeedSourceAlert`（含「重试」= pipe.reload 只读重拉入口）；`SentinelHomePage.tsx` 摘 import 与挂载。
  2. **CSS 清理**: sentinel.css 删 `.sn-source-alert` 块 + @600 窄屏换行档；polish.css 删 margin 覆写 + :is() 圆角列表项。`.sn-ghostbtn` 为全站通用按钮类（WorkBriefTab/knowledge home 等 15+ 消费者）**保留**。
  3. **提示去向**: 管道状态持续提示 = 侧栏「系统 / SYSTEM」心跳卡（.sn-system-card，管道状态/源在线/重试计数）；深度处置入口 = 设置→运维 源健康页。`usePipe().reload` 接口未动（pipe.tsx 其他消费者不受影响）。
- **验证**: tsc 0；vitest **114f/798t/0f**（-2 = FeedSourceAlert describe 块两用例）；build 0；e2e **19/19**；三主题探针：sourceAlert=0 / systemCard=true 含「采集管道」/ 闭环 5 chips / 溢出 0 / 单壳 / errs=0（截图 `/tmp/dev0486-home-{light,paper,dark}.png`）。
- **挂账**: 源失联/延迟目前无页内主动提醒（心跳卡为被动查看式）；若 owner 后续要「异常时心跳卡变色/计数高亮」属新设计。
- **关联文件**: `frontend/src/components/sentinel/{SentinelHomePage.tsx,sentinel.css}` · `feed/{FeedRadar.tsx,FeedRadar.test.tsx}` · `styles/sentinel-polish.css`
## [DEV-0485] 命令栏 CommandBar 删除：页内搜索框为唯一搜索入口

- **时间**: 2026-12-04
- **类型**: 前端壳层信息架构收敛批；无版本 bump
- **触发**: owner 浏览器圈选 `.cmdbar`（顶栏命令栏）与 feed 搜索框，裁决「保留第二个搜索框，删除第一个搜索框，并清理相关功能」。
- **内容**:
  1. **组件删除**: `CommandBar.tsx` + `CommandBar.test.tsx` + `api/commands.ts`（runCommand/getCommandHistory 全仓唯一消费者即 CommandBar）进回收站；`MenuNav.tsx` 摘 import 与挂载（topbar 剩 面包屑+主题+时钟）。
  2. **CSS 清理**: shell.css 删 cmdbar/cmd-result 块 + @1150/@850 两条 media 规则 + print 选择器 + 文件头归属注释；polish.css 删 `.cmdbar` 阴影/focus 块 + :is() 列表项。
  3. **关联功能随删**: `/` 聚焦快捷键、自然语言命令执行（查信号/建案/出报告 UI 入口）。**保留**：`proposals:changed` 事件链（生产者=CopilotCards，消费者=ApprovalInbox，与 CommandBar 无关）；`approvalModel.ts` 的 `command: '命令栏'` source 标签（历史提案数据展示）；后端 `/api/commands` 端点不动（同 DEV-0484 口径）。
  4. **文档同步**: `frontend/src/AGENTS.md` 硬规则 0 topbar 结构描述更新（防 spec 漂移）。
- **验证**: tsc 0；vitest **114f/800t/0f**（-5 = CommandBar.test 用例）；build 0；e2e **19/19**；三主题探针：cmdbar=0 / topbarH=60px / 面包屑可见 / feedSearch=1 / 溢出 0 / 单壳 / errs=0（截图 `/tmp/dev0485-home-{light,paper,dark}.png`）。
- **挂账**: 后端 `/api/commands`（execute/history 端点 + command_service）零前端消费者，是否退役待 owner 裁决。
- **关联文件**: `frontend/src/shell/{MenuNav.tsx,shell.css}` · `styles/sentinel-polish.css` · `types/index.ts`(注释) · `frontend/src/AGENTS.md` · 删除 `CommandBar.{tsx,test.tsx}` `api/commands.ts`
