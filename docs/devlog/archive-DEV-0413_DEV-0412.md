# DEV_LOG 归档：DEV-0413 ~ DEV-0412

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-11-30 22:06 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0413] refactor(fe): 前端重构 V1 B12 — G7 第二批（settings 域 4 表 → DataTable）
- **时间**: 2026-11-21
- **类型**: 缺口推进批（§22 第一批续；原计划 5 处，密钥域删除已带走 quality/SecretsPanelTable → 实际 4 处；DataTable 消费者 2 → 6 组件）
- **原语能力扩展**: `DataTable` 新增 `rowClassName` prop（字面量/按行函数）—— SourceSettings 失效源明细需要 dead 行 is-warn 告警类；colocated test +2 用例
- **改动面**: ① `DatabaseMaintenanceStatus` Top 10 表（2 列，表名 mono / 行数 numeric）② `MCPSettingsCard` 工具清单（3 列，[...read, ...write] 合并 rows 保序，类型/状态列 render StatusBadge）③ `SourceSettings` 失效源明细（3 列，rowClassName 函数形态 + ellipsis + 闭包 resetSource 按钮，aria-label → caption）④ `ProxySettingsParts` 探测表（5 列，直连/经代理动态色）
- **测试口径变更（Rule 9）**: `MCPSettingsCard.test` 「13 个 tool 用 st-table 渲染」→「用 DataTable 渲染」——querySelector('table.st-table') → 'table'，断言语义（13 行 tbody tr）不变（DataTable 保留 table DOM 骨架；同 B10 st-chip → data-tone 先例）
- **门禁**: `tsc` 0 · 99 文件 / **678 tests 全通过**（+2 = rowClassName 用例）· `vite build` 0 · `generate_meta --check` OK（48/19/88/138）
- **体积（观测项）**: 首屏 JS 86,674 B（+21 图序位移）；全量 503,469 B / 63 chunk（+527 / +1，settings 域 DataTable 实体化分块；DataTable 特征 chunk 2 → 3）
- **未做（显式声明）**: 数据表族余 9 文件（下一批建议 secnews 域 3 表）；四态族 78 文件；孤儿原语 4 件；本批非视觉零变化批（4 表统一到 DataTable 规格）
- **留痕**: 台账 §23 + §21.5 + §4 G7 + §1 批次表 B12 行；DEV-0413；CHANGELOG B12 小节
## [DEV-0412] refactor(fe): 前端重构 V1 B11 — G7/G8 首批接入（数据表族 + 空态四态族，secnews/pipeline 域）
- **时间**: 2026-11-21
- **类型**: 缺口推进批（台账 §20.6/§21.5 处置建议执行：按域分批，首批 = secnews/pipeline 域 3 组件）
- **改动面**:
  - `TokenLedger.tsx`: 手写三态（「加载中...」文本 / 「暂无消耗记录」边框盒）→ **`AsyncState`** 三态；5 列手写台账表 → **`DataTable`** 列驱动（4 数字列 `numeric: true`）
  - `QueueCard.tsx`: 4 列死信表 → **`DataTable`**（truncate + title 移入 cell render）；队列状态点阵与「errors 为空不渲染死信区」逻辑逐字保留
  - `PipelineView.tsx`: loading 文本 → **`AsyncState`** 骨架（skeletonRows=5）；error 红字（**无重试入口**）→ error 态 + `onRetry={fetchStats}`
- **行为变更（显式登记）**: ① TokenLedger 失败不再伪装成空态（原 catch 静默清空 → 用户误读为无数据；现显式 error + 重试）② PipelineView error 态获得重试入口 ③ 表格视觉统一到 DataTable 规格（10px mono 紧凑行 → 12px / 40px 行高 / 粘性表头）—— 本批**非视觉零变化批**，变化即词汇统一的目的
- **不适格判定（防口径虚高）**: `DatabaseMaintenanceDuplicates` 的两个 `<tbody>`-only 键值列表无表头，强套 DataTable 会凭空加 thead 改 DOM 语义 → 判不适格保持自写，数据表族口径 15 → 13
- **原语脱孤机械证据**: 构建产物扫描 `aria-busy`（AsyncState）出现于 4 chunk、`rowKey`（DataTable）出现于 2 chunk —— 两原语进入真实构建图不再被 tree-shake；G8 由 6 件孤儿 → **4 件**
- **视觉留档**: `/secnews/pipeline` preview + 真实后端代理截图（Token 台账 empty 态按原语规格渲染 / QueueCard 空死信保留 / 无回归）；`perf/visual_regress.mjs` 加 `VISUAL_REGRESS_EXECUTABLE` env 覆盖（本机 Playwright 1234 版残缺，改用 1243 完整版）
- **门禁**: `tsc` 0 · 99 文件 / 676 tests 全通过 · `vite build` 0 · `generate_meta --check` OK（48/19/88/138）；覆盖率 64.71 / 77.65 / 63.38 / 64.71（持平）
- **体积（观测项）**: 首屏 JS 86,653 B 持平（pipeline 为懒加载路由）；全量 501,960 → 502,942 B（+982，原语实体化）/ chunk 62 持平
- **未做（显式声明）**: 数据表族余 13 文件（下一批建议 settings 域 5 处）；四态族余 78 文件；孤儿原语余 4 件（Panel/Toolbar 可顺路落地，Inspector/SplitPane 退役待裁决）
- **留痕**: 台账 §22 + §21.5 更新 + §4 G7/G8 改判（G8 6→4 件）+ §1 批次表 B11 行；CHANGELOG B11 小节
