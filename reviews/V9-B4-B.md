# V9-B4 独立复核（视角 B：删除行审计 / 真实接线 / 测试有效性 / 门禁）

- 复核对象：`frontend/src/components/sentinel/WorkbenchPage.tsx` 重写 + `sentinel/work/` 新增 + 测试与样式改动
- 方式：只读复核仓库原文 + `git diff` + 变异测试（副本 `/tmp/v9b4B/`，仓库未改）
- 结论口径：`成立` / `不成立（附复现）` / `无法判定（附缺口）`

---

## 逐条结论

### 1. 删除行全量审计

**1a) CAPABILITY_CARDS 10 项** — **成立（10/10 无缺漏）**

新旧逐项对照，id/title/desc/to 完全一致，迁至 `frontend/src/components/sentinel/work/WorkActionTab.tsx:40-49`：

| id | to | 新位置 |
|---|---|---|
| knowledge | /knowledge | WorkActionTab.tsx:40 |
| graph | /knowledge/graph | :41 |
| search | /search | :42 |
| action | /action | :43 |
| overview | /action/overview | :44 |
| console | /action/console | :45 |
| events | /action/events | :46 |
| report | /report | :47 |
| quality | /quality | :48 |
| analytics | /secnews/analytics | :49 |

渲染与 `trackNav('card_click', {target: 'work_card:<id>'})` 一并保留（`:57-60`、`:169-176`）。

**1b) 其余被删内容的承接位置与等效性**

| 旧实现（git diff 删除侧） | 新承接 | 判定 |
|---|---|---|
| `近 7 日新增知识 N 条`（sec-meta） | `WorkActionTab.tsx:165-167`（文本保留） | 渲染成立；**数据口径不成立**，见 §2 |
| `待确认建议 N`（计数） | `WorkbenchPage.tsx:115` 能力格 + `:112-117` | 渲染成立；**数值不成立**，见 §2 |
| advice 摘要列表（`.wb-advice`，type/title/match_score → /action） | `WorkBriefTab.tsx:169-184`（行动清单）+ `WorkActionTab.tsx:133-159`（行动建议卡，额外展示 body.items 步骤） | 成立（功能等价且增强） |
| `.wb-card` 结构/CSS | `WorkActionTab.tsx:169-176` + `sentinel.css:371-395` | 成立 |
| `.wb-advice` CSS | 无消费者（全仓 grep 仅剩 CSS 定义） | **承接为空**：`sentinel.css:382-394` 成孤儿（Rule 3 自清） |
| advice 点击埋点 `trackNav('card_click',{target:'advice:<id>', meta:{advice_type}})` | 今日简报「去处理」为裸 `navigate('/action')`（`WorkBriefTab.tsx:180`） | **无承接**（埋点回退，非用户可见） |
| `loading` 态（建议加载中） | 仅 `briefLoading`（简报），advice 无 loading | **降级**：首帧即渲染「暂无待确认建议」再被数据替换（闪空态） |

**1c) 被删且无承接的功能** — **不成立（存在）**：advice 单条点击埋点丢失（上表最后两行），属 Analytics 功能回退，不阻断业务展示；`.wb-advice` 死 CSS 与 advice 无 loading 属同批遗留。

### 2. 真实接线复算

| 调用 | 结论 | 证据 |
|---|---|---|
| `GET /api/v1/workflow/briefs?limit=7` | **成立** | `backend/api/workflow_api.py:91-94`（limit Query le=50）；行字段 `id/brief_date/period_no/body_md/stats/status/source/created_at` 见 `repository/workflow_brief_repo.py:26-42`（`stats_json`→`stats`） |
| `POST /api/v1/workflow/briefs/generate` | **成立** | `workflow_api.py:105-111`；`api/workflow.ts:169-171` 用 POST，body `{brief_date: undefined}` 后端 `Body(default={})` 接受 |
| `GET /api/hotspots?limit=3` | **不成立（参数/语义）** | 端点存在，但未传 `time_range`，后端默认 `"7d"`（`backend/api/hotspots.py:43`）；前端能力格标「今日情报 · 24h 收录」（`WorkbenchPage.tsx:113`）→ 7 天数据冒充 24h |
| `GET /api/v1/advice?status=draft&limit=5`（items） | **成立** | `advice_api.py:32-50`；`items[].body.items / match_score / advice_type / intel_ref / status` 与 `api/advice.ts:24-45` 一致 |
| 同上（counts） | **不成立（字段名）** | 后端 counts 键为 `"status:advice_type"`：`services/advice_service.py:535-538`，且后端测试锁定 `result["counts"]["draft:protection"]`（`backend/tests/test_advice_service.py:260`）；前端取 `adviceCounts?.draft`（`WorkbenchPage.tsx:115`）与 `counts.confirmed/counts.draft`（`work/workModel.ts:158-159`）→ 生产恒 `undefined` |
| `GET /api/v1/workflow/slas?limit=8` | **成立** | `workflow_api.py:65-76`；行字段 `title/sla_type/due_at/status` 见 `repository/workflow_sla_repo.py:31-34` |
| `GET /api/knowledge/items?limit=1&since=…`（total） | **不成立（语义）** | 端点接受 `since`（`backend/api/knowledge_items.py:27`），但 `total = count_items(domain=domain)`（同文件 `:39`），`count_items` 无 since 入参（`repository/knowledge_repo.py:188-193`）→ 返回全量条目数；前端注释亦写明「total 为 domain 维度全量计数」（`api/knowledge.ts:51`） |
| `GET /api/reviews/due?limit=50`（items） | **成立** | `backend/api/reviews.py:102-108` → `_list_due` 返回 `{items, count}`（`:46`）；前端只用 `items.length`，>50 时计数被截断（响应已有 `count` 未用） |
| `GET /api/v1/workbench/kpi` | **成立** | `backend/api/workbench_kpi_api.py:18,22`（prefix `/api/v1/workbench` + `/kpi`）；`WorkbenchKpiPanel` 消费同路径 |
| `fetchPipe()`：`/api/sources/health` + `/api/kl/pipeline/stats` | **成立** | `shell/pipe.tsx:47-75`；`PipeSnapshot.funnel/queue` 字段（`shell/types.ts:23-26`）与 `kl_pipeline_api.py:115` 一致 |

### 3. `usePipe()` 缺陷主张核实

- 「页面组件体在 PipeProvider 之外」— **成立**：`AppShell.tsx:59-69` 把 `children` 包进 `PipeProvider`，页面函数体本身在 Provider 之前执行，`pipe.tsx:82-89` 注释亦自述该限制。
- 「因此必须页面自拉」— **不成立**：`children` 的**渲染**发生在 Provider 子树内，同仓已有子组件直接消费先例——`feed/FeedRadar.tsx:53,89`、`SentinelHomeAux.tsx:15` 均 `usePipe()` 成功。正确最小改法是 `WorkBriefTab` 内 `usePipe()`，而非页面自拉。
- **双请求实测（成立）**：在 `/tmp/v9b4B` 副本写探针测试渲染 `WorkbenchPage`，计数结果：
  `PROBE {"sourcesHealth":2,"pipelineStats":2,"hotspots":2,"briefs":1,"total":12}`（`/api/sources/health` ×2、`/api/kl/pipeline/stats` ×2）。
- 附加退化：页面自拉快照不参与 `PipeProvider` 的 `reload` / `mountedReload`（`pipe.tsx:92-104`），SSE 事件只会刷新壳心跳，**四步工作流状态不会随 SSE 刷新**；子组件 `usePipe()` 则天然跟随。
- 结论：自拉「能工作」但冗余且有状态陈旧问题 → 建议改回子组件消费（不阻断数据正确性）。

### 4. 测试有效性变异（副本 `/tmp/v9b4B/frontend`）

基线：`npx vitest run src/components/sentinel/WorkbenchPage.test.tsx src/components/sentinel/work/workModel.test.ts` → `2 passed / 19 tests passed`。

| 变异 | 操作（副本内） | 结果 |
|---|---|---|
| M1 | `WorkbenchPage.tsx` 注释掉 `await generateWorkflowBrief();` | **变红**（`Tests 1 failed | 7 passed`，失败用例=「运行分析」） |
| M2 | `workModel.ts` `workStages` 末尾改成 `defs.map(d => ({...d, state:'done'}))` | **变红**（`4 failed | 15 passed`：workStages 3 例 + 页面默认 tab 1 例） |
| M3 | `adviceDoneRatio` 的 `pct` 固定为 0 | workModel 用例变红（1 failed）；**页面 8 例全绿** → 「0 / 1 已确认」不覆盖 pct，属空断言面 |
| M4 | 删 `WorkActionTab.tsx` 的 `<SuppressedItemsPanel />` | **变红**（`Tests 1 failed | 7 passed`，失败用例=「切到本周行动」） |

副本恢复方式：每轮用 `rsync` 从仓库覆盖被变异文件；仓库工作区未被写入。

### 5. 测试断言质量（Rule 9）

**`WorkbenchPage.test.tsx`（8 例）**

| 用例 | 问题 |
|---|---|
| `切到本周行动…`（:166） | `cards.length >= 8`——10 卡删 2 仍绿（实测 M4 只靠 SuppressedPanel 的 `data-testid` 抓到）；只查 3 个 href，7 个 to 无断言 |
| `行动清单渲染真实 advice headline 与确认进度`（:189） | `counts: {draft:1, confirmed:0}`（:82）与后端真实形状 `"draft:<type>"` 不符 → 断言 `0 / 1 已确认` 锁定的是**生产不可能出现**的状态；业务逻辑变了（后端改口径）也不会失败，属于"以 mock 反推契约"的 Rule 9 反例 |
| `能力验证四格…`（:179-182） | 只断言 `42`（fixture 特定值），不锁「since 7d」语义；真实后端返回的是全量 total，测试无法暴露 |
| `接口失败 → 页面不崩`（:211） | 仅断言 `wb-card >= 8`，未断言 `role=alert`/简报空态，失败路径的可见行为无锁 |
| 其余 4 例（默认 tab / 运行分析 / 两空态 / NAV4 高亮） | 断言有效，尤其「运行分析」锁 POST 次数（M1 已证） |

**`work/workModel.test.ts`（11 例）** — 整体有效：分节+剥壳、第一个空档语义、null 全 pending、置信度档位与「—」、runlog ok、完成率、阅读时长；`readingMinutes` 复述 300 常量但属业务参数，可接受。缺：`pct` 未在页面层暴露断言（M3）。

### 6. 行数约束

- `frontend/src/AGENTS.md` **没有**「单文件 ≤300 行」规则（逐字检索无命中）；唯一行数硬约束在同仓 `backend/api/AGENTS.md`（路由 ≤150 行）。docs 中出现的 ≤300 是历史重构批（DEV-0395/0400）的任务口径，非当前约束。
- 实测行数：`WorkbenchPage.tsx 182` / `work/WorkActionTab.tsx 181` / `work/WorkBriefTab.tsx 229` / `work/workModel.ts 162` / `work/workModel.test.ts 117` / `WorkbenchPage.test.tsx 224` / `sentinel.css 715`。均无违规。

### 7. 门禁复跑（2026-12-03）

| 命令 | 实测 | 与声称 |
|---|---|---|
| `cd frontend && npx vitest run` | `Test Files 117 passed (117)` / `Tests 805 passed (805)`，0 fail 0 skip | **一致** |
| `npx tsc --noEmit` | exit 0 | 一致 |
| `npx vite build --logLevel error` | exit 0（仅 browserslist 6 个月旧提示） | 一致 |
| `python3 scripts/generate_meta.py --check` | `OK`（jobs 56 / collectors 19 / routers 93 / services 147 / core 73），AGENTS 7/7、版本一致 | 一致 |

### 8. git 卫生

`git status --short` 全量：

- 修改（应入）：`DEV_LOG.md`、`DEV_LOG_INDEX.md`、`docs/CHANGELOG.md`、`WorkbenchPage.tsx/.test.tsx`、`sentinel.css`、`routes/__tests__/nav4_shell.test.tsx`
- 新增（应入）：`frontend/src/components/sentinel/work/`（4 文件）、`docs/devlog/archive-DEV-0458_DEV-0458.md`（split 脚本 12:13 产物，头部有来源说明）
- **不应入本次提交**：`docs/SENTINEL_V9_产品设计PRD_实现版.md`（16K）、`docs/sentinel-v9-linked-demo.zip`（69K）、`workspace/intel-20261202T1108Z.json`（664B）
- `.gitignore` 覆盖情况：已覆盖 `/_v9shots/`（:203）、`workspace/tmp_*`（:204）、`/workspace/*/`（:189）；**未覆盖** zip、设计 PRD md、`workspace/` 根级 json
- 临时脚本误落仓：无

### 9. 断链检查

| to | 路由 | 结论 |
|---|---|---|
| `/knowledge` | `routes/index.tsx:126` | 存在 |
| `/knowledge/graph` | `:142` | 存在 |
| `/search` | `:185` | 存在 |
| `/action` | `:91`（嵌套 index → ActionQueueView `:92`） | 存在 |
| `/action/overview` | `:93`（嵌套） | 存在 |
| `/action/console` | `:94`（嵌套） | 存在 |
| `/action/events` | `:160` | 存在 |
| `/report` | `:118` | 存在 |
| `/quality` | `:156` | 存在 |
| `/secnews/analytics` | `:175` | 存在 |

**断链数 = 0。**

---

## 必须修复

按严重度排序：

1. **[高｜数据错误] advice `counts` 键口径不匹配**
   - 位置：`frontend/src/components/sentinel/WorkbenchPage.tsx:115`、`frontend/src/components/sentinel/work/workModel.ts:158-159`、`work/WorkActionTab.tsx:55`
   - 后端契约：`backend/services/advice_service.py:535-538` 产出 `{"draft:protection": n, ...}`，`backend/tests/test_advice_service.py:260` 亦锁定该形状
   - 症状：生产环境「待确认建议」恒显示 `—`，行动建议完成率恒 `0 / 0 已确认`、`0% 完成`
   - 测试掩盖：`WorkbenchPage.test.tsx:82,197` fixture 使用 `{draft:1,...}` 假形状

2. **[中｜数据错误] 「近 7 日新增知识」取的是全量条目数**
   - 位置：`WorkbenchPage.tsx:76,89,114`、`work/WorkActionTab.tsx:165-167`
   - 后端：`backend/api/knowledge_items.py:39` → `count_items(domain=domain)`，`repository/knowledge_repo.py:188-193` 无 since 参数
   - 症状：标签声称 7 日增量，实际约 4k+ 全量；能力格进度条按全量百分比渲染

3. **[中｜语义错误] 「今日情报 / 24h 收录」实为 7 天窗口**
   - 位置：`WorkbenchPage.tsx:74`（`listHotspots({limit:3})` 未传 time_range）、`:113` 标签
   - 后端默认：`backend/api/hotspots.py:43` `time_range="7d"`
   - 建议：传 `time_range:'24h'`（壳的 `fetchIngested24h` 已是 24h 口径，可对齐）

4. **[低｜功能回退] advice 单条点击埋点无承接**
   - 旧：`trackNav('card_click', {target:'advice:<id>', meta:{advice_type}})`（diff 删除行）
   - 新：`work/WorkBriefTab.tsx:180` 裸 `onGoAction()`；`work/WorkActionTab.tsx:154` 记为 `work_card:action`
   - 后果：按建议类型/建议 id 的点击分析链路断掉；如需保留 spec §7 口径需补回

---

## 建议但不阻断

1. **`fetchPipe()` 自拉冗余（含双请求与状态陈旧）**：改由 `WorkBriefTab` 内 `usePipe()` 消费（先例 `feed/FeedRadar.tsx:53,89`）。实测 `/api/sources/health` ×2、`/api/kl/pipeline/stats` ×2；且页面快照不随 SSE `reload` 刷新。
2. **`.wb-advice*` 死 CSS**：`sentinel.css:382-394` 已无消费者；`.wb-empty`（:381）同样无消费者（新代码用 `sn-brief-empty`）。按 Rule 3 清理自家残留。
3. **advice 无 loading 态**：首帧闪「暂无待确认建议」，建议补 `adviceLoading` 或沿用骨架。
4. **到期复习计数上限 50**：`WorkbenchPage.tsx:90` 用 `items.length`，`/api/reviews/due` 响应其实带 `count`（`reviews.py:46`），>50 时会低报。
5. **测试弱断言收紧**：`WorkbenchPage.test.tsx:173` 改 `toBe(10)`；fixture counts 改为真实 `"draft:protection"` 形状并断言聚合；对 pct 增加页面级断言。
6. **静态行内样式**：`WorkActionTab.tsx:65,107,163`、`WorkBriefTab.tsx:101,147,204` 的 `marginTop/marginBottom/padding/display/gap` 为静态值，与 `frontend/src/AGENTS.md` 硬规则 2「行内 style 仅允许 dynamic 计算值」不符（存量风格，非本批独有）。
7. **git 忽略**：把 `docs/sentinel-v9-linked-demo.zip`、`docs/SENTINEL_V9_产品设计PRD_实现版.md`、`workspace/*.json` 加入 `.gitignore`（或明确声明设计源入仓）。

---

## 我无法判定的缺口

1. **无浏览器像素/真实后端联调**：本环境只有 jsdom 与源码层证据，无法验证 V9 视觉在真机上的层叠效果，也无法跑一次真实 `GET /api/v1/advice` 观察 counts（结论基于源码与后端单测，可信度高但非端到端）。
2. **`M3` 的页面断言归属**：页面测试未覆盖 pct 是事实；但它是否「应当」覆盖 pct（pct 仅在本周行动 tab 展示）取决于验收口径，属产品判断，我按「无断言 = 变绿」记录。
3. **埋点丢失的严重度**：旧 `advice:<id>` 埋点是否属 spec §7 必保口径，未在本次可读范围内找到明确验收条款，故按低严重度挂账。
