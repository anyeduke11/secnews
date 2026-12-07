# DEV_LOG 归档：DEV-0484 ~ DEV-0484

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 22:13 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0484] 历史资讯类型清理：阅读模式四档退役，保留今日闭环进度

- **时间**: 2026-12-04
- **类型**: 前端信息架构收敛批；无版本 bump
- **触发**: owner 浏览器圈选 `.modes`（全量/精选/深度/告警）与 `.sn-daily-progress`（发现/解读/沉淀/行动/输出）两块，裁决「两个逻辑存在重复，保留第二个思路，历史的资讯类型进行清理」；AskUserQuestion 确认深度 = **整块清理**（UI + mode 状态 + 三个专属视图与取数），告警浏览入口「**转成 AI 判断的执行动作**」。
- **内容**:
  1. **四档退役**: `feedModel.ts` 删 `ReadMode`；`FeedControls.tsx` FeedModeBar 删 `.modes` 组（controlbar 只剩筛选入口，`.feed-mode-actions` 自带 margin-left:auto 布局不塌）；`AppShell.tsx` 删 `mode` prop 与 `data-mode` 属性。
  2. **视图删除**: `FeedStream.tsx` 删 `FeedPicked`（精选, /api/hotspots/picked）/ `FeedDeep`（深度, 前端长文过滤）/ FeedQueue alert 分支；`SentinelHomePage.tsx` 删 mode state / pickedQuery / deepItems / `mode !== 'scan'` 条件（雷达带与一句话摘要常驻）；资讯流恒为全量语义。
  3. **告警 → AI 判断执行链**: 前端删 `NewsAlertList.tsx` + 测试（进回收站）；后端链**本就自动**（`scheduler/jobs/collect.py` 每轮采集 → `news_alert_service.run_news_alert_review` 词表筛 + pi 复核 → alert_events）；未读数经 `getNewsAlertUnread` 保留，展示于闭环「行动」chip 与雷达卡「N 条待判断」；SSE NEWS_ALERT 刷新链路不变。
  4. **API 消费面清理**: `api/secnews.ts` 删 getNewsAlerts/markAlertRead/markAllAlertsRead/resolveAlert/ALERT_RULE_LABELS/NewsAlertEvent/getPickedItems/PickedItem（全仓唯一消费者即被删组件，fail-loud 核查后移除）；后端端点不动，仅前端不再消费。
  5. **CSS 清理**: sentinel.css 删 `.modes`/`.mode-btn`/`.alert-unread-badge`/`.abtn`/na-* 告警列表块/`.pick-score`/data-mode 四态差异；shell.css 删 data-mode/data-rm 规则 + heat-detail/heat-metric 孤儿（无 JSX 消费者）+ paper 主题对应覆写 3 条。
- **验证（独立复跑）**: tsc exit 0；vitest **115 files / 805 passed / 0 failed**（816→805 = 删 NewsAlertList.test 4 用例 + SentinelHomePage 模式用例 7 个，骨架用例改为负向断言「全量按钮不存在 + 筛选入口存在」）；vite build exit 0；Playwright e2e **19/19**（data-layer.spec「频道条与检索条」用例改锁筛选入口）；三主题首页探针：modeBtns=0 / dataMode=null / progress=5 chips / docOverflowX=0 / shells=1 / errs=0（截图 `/tmp/dev0484-home-{light,paper,dark}.png`）。
- **挂账**: ① 后端 `/api/hotspots/picked` 与 `/api/alerts/v2` 列表/处置端点零前端消费者（后端不动，是否退役待 owner 裁决）；② 闭环 chip 目前只读，若需「点击行动步 → 告警处置界面」需新设计（owner 已裁决告警走 AI 链，暂不做）。（原挂账「feedModel.test 残留 fixture」写作时未核实，复跑 grep 证伪已删 — fail loud 留痕。）
- **关联文件**: `frontend/src/components/sentinel/{SentinelHomePage.tsx,SentinelHomePage.test.tsx,sentinel.css}` · `feed/{feedModel.ts,FeedControls.tsx,FeedStream.tsx}` · `frontend/src/shell/{AppShell.tsx,shell.css}` · `frontend/src/api/secnews.ts` · `frontend/e2e/data-layer.spec.ts` · 删除 `NewsAlertList.{tsx,test.tsx}`
