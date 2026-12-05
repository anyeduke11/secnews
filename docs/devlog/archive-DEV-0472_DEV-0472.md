# DEV_LOG 归档：DEV-0472 ~ DEV-0472

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-05 15:50 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0472] V9-B4 前端重构：/work 工作台迁 V9 双 tab（今日简报 / 本周行动）

- **时间**: 2026-12-03
- **类型**: 前端页面重构（批 4/7：V9-B4）；无后端改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: 承接 DEV-0470 六项裁决（NAV4 / 分批增量 / V9 暖纸+lime / 改写亮色 `:root` / V9 左侧栏壳 / 自冲突以 demo 为准），把 `/work`（demo `#page-workbench`）落地。
- **结构（demo 保真）**: `pagehead`（eyebrow `AI OPERATIONS / 02` + h1 `AI 解读.` + 描述 + head-actions）→ `.sn-work-tabs` 双 tab（今日简报 / 本周行动）→ 两个 `.sn-work-view`。今日简报 = context-bar（真实头条）→ 四步 workflow（信号采集/语义理解/知识沉淀/行动建议）→ `workbench-grid`（左 AI 简报正文 / 右 行动清单 + 置信度 + runlog + 分析输入）；本周行动 = 本周行动队列（SLA）→ 能力验证四格 → 最近能力证据（KPI）→ handoff → 行动建议（advice 卡）→ 既有能力区块 10 卡 → 已挡条目。
- **真实 API 接线（零 localStorage mock）**:
  1. 今日简报 = `GET /api/v1/workflow/briefs?limit=7` 的 `body_md`（后端 `workflow_brief_service` 真实生成，`## 摘要/链路漏斗/在途积压/SLA/当日动作` 结构）+ `stats`。
  2. **「运行分析」= `POST /api/v1/workflow/briefs/generate`**（demo 该按钮的真实对应；幂等命中既有返回 `created=false`），前端 `runAnalysis` → 重拉 briefs → 回今日简报 tab；失败 `role=alert` 提示条。
  3. 上下文/分析输入 = `GET /api/hotspots?limit=3`（真实头条 + top3，点击进 `/deep/hotspot/:id`）。
  4. 行动清单 = `GET /api/v1/advice?status=draft&limit=5`（真实建议 + counts）。
  5. 四步状态 = `fetchPipe()` 的 `kl:*` funnel 真实计数（`kl:raw`→采集，`kl:refine+kl:link`→语义，`kl:structure+kl:publish`→沉淀，advice 总数→行动）。
  6. 本周行动 = `GET /api/v1/workflow/slas?limit=8`（真实 SLA 跟踪项）。
  7. 能力验证四格 = hotspots.total / knowledge since 7d total / advice counts.draft / reviews due 条数（全部真实计数）。
  8. 最近能力证据 = `WorkbenchKpiPanel`（`GET /api/v1/workbench/kpi?days=7`）。
- **缺陷修复（本批发现）**: `usePipe()` 在页面组件体取不到心跳 —— `PipeProvider` 在 `SentinelShell` 内部，页面组件体在 Provider 之外（`pipe.tsx:82-89` 注释已写明「pipe 只在壳的子树内可读」），context 默认值 `{pipe:null}` 会让四步恒为 pending。修法 = 页面自拉 `fetchPipe()`（壳心跳仍由 Provider 独立持有），并在测试里以 `/api/kl/pipeline/stats` fixture 锁住 done/active 推导。
- **执行侧偏离（Rule 12 fail loud，demo 均为本地 mock 或无不匹配真实端点）**:
  1. **「沉淀到知识库」按钮不实现**：`POST /api/v1/knowledge/generate` 必填 `case_id/judgment_id/action_id/cve_id` 四元组，与简报语义不匹配；无其它「写一条 wiki」前端可用端点 → 不造按钮（§4 挂账）。
  2. **「成长报告」drawer（本地统计）→ 跳既有 `/report`**；**handoff「直接写一篇解读」→「去行动队列」(`/action`)**（无写作端点）。
  3. **「AI 分析置信度」→「情报确认率」代理指标**：真实后端无置信度字段，`confidenceOf()` 取简报 `stats.funnel.stages[0]` 的 rate + `trunk_span_24h`，无统计时显示「—」（不编造数字）。
  4. **能力验证四格**：demo 为本地 evidence 打分 → 改四个真实计数（今日情报 / 近 7 日知识 / 待确认建议 / 到期复习）。
  5. **runlog**：demo 固定四行文案 → 真实 `sources registered / signals collected / deduplicated / graph linked / queue`，`ok=false` 渲染 ⚠（dead>0 或 queue.error>0）。
  6. **`.action-card/.ability/.stage` 等 demo 通用类名 → 统一 `sn-` 前缀**（避免与既有/未来页面同名冲突）；demo `.work-tabs` 顶部 tab 用 `.sn-work-tab.active{background:var(--sn-inv);color:var(--sn-lime)}` 语义色；demo 字面色（`#e9eedf`/`#f1f2ec`/`#dce2d3` 等）→ `color-mix(--sn-lime/--sn-ink …)` 令牌近似；`.brief-header` 渐变 → 纯色 mix。
  7. demo `#page-workbench` 的 `<div class="pagehead">` 判定为**页面级头部**（非壳层），放在页面组件内而非壳。
- **既有功能保留（不因重排丢失）**: 能力区块 10 卡 / `WorkbenchKpiPanel` / `SuppressedItemsPanel` / 近 7 日增量 —— 全部迁入「本周行动」tab；`nav4_shell.test` 的能力卡断言随之指向 `work/WorkActionTab.tsx`（断言意图不变：三个工具入口必须仍可达）。
- **新增文件**: `components/sentinel/work/workModel.ts`（162 行纯函数：parseBrief / workStages / confidenceOf / runlogLines / adviceDoneRatio / readingMinutes）· `work/WorkBriefTab.tsx`（229 行）· `work/WorkActionTab.tsx`（181 行）· `work/workModel.test.ts`（11 用例）；`WorkbenchPage.tsx` 重写为 182 行（原 133 行导航聚合页）。
- **测试**: `WorkbenchPage.test.tsx` 重写 8 用例（默认 tab 真实简报正文 + 期号 + 四步 done/active + context-bar 头条；运行分析 POST 恰一次且显示不触发生成；切 tab 后 10 卡 + KPI + 已挡 + 四格 + SLA + 增量；行动清单 headline 与 `0 / 1 已确认`；两处空态；接口失败不崩；NAV4 高亮）。`workModel.test.ts` 11 用例锁语义（分节/加粗剥壳、第一个空档 active 且阻断后续、null 全 pending、置信度档位与「—」、runlog ok 判定、完成率、阅读时长）。
- **四门证据（2026-12-03）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 117 passed (117) / Tests 805 passed (805)**，0 失败 0 跳过；`npx vite build --logLevel error` exit 0（仅 browserslist 数据旧提示）；`python3 scripts/generate_meta.py --check` → OK（56/19/93/147/73，7/7 文档一致）。悬空 token 守卫（3 用例）随全量绿。
- **挂账**: ① 「沉淀到知识库」待后端提供简报→wiki 的直接端点后再接；② 浏览器像素取证仍受 browser guest 不可用阻塞（B4 同样只有源码层叠证据）；③ demo 简报的 insight-grid / brief-quote 为 mock 结构，真实 body_md 无对应内容 → 按 markdown 分节渲染（不做假洞察卡）。
- **F5 双视角独立复核（`reviews/V9-B4-A.md` 保真复算 / `reviews/V9-B4-B.md` 接线与删除行）→ 10 项修复**:
  1. **advice counts 真实键（B #1，阻断）**: 后端 `advice_service.py` 的 counts 是 `"{status}:{advice_type}"` 复合键（`count_by_status_type()` 拼装），原实现取 `counts.draft` → 生产「待确认建议」恒 `—`、完成率恒 `0/0`（旧 WorkbenchPage 同病）。新增 `sumAdviceCounts(counts, status)` 前缀聚合；测试 fixture 改真实键 `{'draft:detection':1}`，并在 workModel.test 加回归锁（flat `{draft:5}` 必须不生效）。
  2. **knowledge total 不含 since（B #2，阻断）**: `api/knowledge_items.py` 的 `total = count_items(domain)` 忽略 `since` → 不能声称「近 7 日新增」。口径改为「知识库条目总数」（能力格 + sec-meta 同步），测试断言同步。
  3. **hotspots 默认 7d（B #3，阻断）**: `api/hotspots.py` `time_range` 默认 `7d` → 「今日情报 · 24h 收录」格改为 `fetchIngested24h()`（复用壳同款 24h 口径）；上下文/分析输入仍用 7d top3（工作台需要更宽上下文，注释写明）。
  4. **advice 单条埋点丢失（B #4）**: 原落地页每条 advice 有 `card_click{advice:<id>}` 埋点，重排后丢失 → 新增 `goAction(adviceId?)` 在页面层统一 `trackNav + navigate('/action')`，简报行动清单与行动建议卡都带 id。
  5. **demo 层叠数值回改（A #3/#7/#8 + 新发现，全部主会话复算确认）**: `.sn-pagehead h1` 34→**32px**、`p` 13→**14px**（漏取 demo L55 顶层 refinement）；`.sn-panel` radius 14→**12**；`.sn-panel-title` margin-bottom 12→**18**；`.sn-task-item` flex/gap10/padding 11 13 → **grid 3 列 / gap 13 / padding 16**；`.sn-action-card` padding 20→**22**；`.sn-handoff` gap 12→**8**；`.sn-action-card-head h3` 14→**15px**。
  6. **文案保真（A #11）**: 「能力验证」副标题恢复 demo 原文「用产出物与验证结果记录「我会了」，而不只是「我做过了」。」
  7. **可辩护偏离（A #6 判不成立但按既有规则保留）**: demo `.context-bar small` 9px → 实现 10px，沿用 DEV-0471 已登记的「demo 9px 小字抬到 10px 可读性下限」规则，非新偏离。
  8. **usePipe 自拉的代价（B 补充）**: 页面自拉 `fetchPipe()` 会与壳心跳各拉一次（sources/health + pipeline/stats 各 ×2）——接受：两者职责不同（壳渲染全局心跳、页面要 funnel 四步），且页面组件体在 Provider 外无法读 context。补 `runAnalysis` 成功后重拉 pipe（生成简报后漏斗计数可能变）。SSE 实时刷新未接（工作台为分析视图，登记挂账）。
  9. **gitignore（B #8）**: 补 `/workspace/intel-*.json`（v0.9.0 P1 运行产物）。
  10. **A 新发现 14 条未登记项**: 除上述已改数值外，其余为 demo 字面色/渐变→令牌近似、9px→10px、圆角散值收敛（B3 同款规则），逐项属已登记偏离族，不重复登记。
- **四门证据（2026-12-03，F5 修复后复跑）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 117 passed (117) / Tests 805 passed (805)**；`npx vite build --logLevel error` exit 0；`python3 scripts/generate_meta.py --check` → OK（56/19/93/147/73）。悬空 token 守卫随全量绿。
- **关联文件**: `frontend/src/components/sentinel/WorkbenchPage.tsx` · `WorkbenchPage.test.tsx` · `work/workModel.ts` / `.test.ts` · `work/WorkBriefTab.tsx` · `work/WorkActionTab.tsx` · `components/sentinel/sentinel.css`（V9-B4 段）· `routes/__tests__/nav4_shell.test.tsx`（断言定位迁移）· `.gitignore`
