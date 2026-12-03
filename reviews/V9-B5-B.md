# V9-B5 复核（视角 B：删除行审计 + 真实接线 + 测试有效性 + 门禁）

> 只读复核。变异测试在 `/tmp/v9b5B/frontend` 副本进行，仓库源码未改。结论只凭仓库原文与实跑输出。

## 逐条结论

### 1. 路由行为审计

**a) `/knowledge` / `/knowledge/` / `/knowledge?x` 渲染** — **成立**
- `KnowledgePage.tsx:27-29` `isKnowledgeIndex` 判定 `'/knowledge'` 与 `'/knowledge/'`；`pathname` 不含 query/hash，故带 query 命中。
- 副本探针实测（MemoryRouter）三态均渲染 `<h1>知识库</h1>` 主页，且 `/knowledge/` 的 `location.pathname` 确为 `'/knowledge/'`（3/3 passed）。
- 父路由无 index child 时，`/knowledge` 精确匹配父 element、`<Outlet/>` 为 null，不报错。

**b) 子路由可达性与 KnowledgeLayout** — **成立（但 library/graph/khub 不属于 KnowledgeLayout）**
逐行（`frontend/src/routes/index.tsx`）：
- `/knowledge` 父路由：L126
- `import` L129 / `process` L130 / `compile` L131 / `compound` L132 / `imported` L133 / `v1` L135 / `deep-read/:id` L138 / `review` L139 / `heatmap` L140 —— 均为 `KnowledgePage` 子路由，非 index 时 `KnowledgePage.tsx:52` 返回 `KnowledgeLayout`（含 Outlet），可达。
- `/knowledge/graph` L143、`/knowledge/khub` L147、`/knowledge/library` L148 是 **PageLayout 下的同级独立路由**，直接渲染 `SentinelGraphPage` / `KnowledgeHubPage` / `KnowledgeLibraryPage`，**从不经过 KnowledgeLayout**（组件内也无 KnowledgeLayout），与本批改动无关，行为未变。

**c) 删除 index Navigate 后的旧行为消费点** — **不成立（存在残留期待旧行为的测试）**
- `frontend/e2e/knowledge-flow.spec.ts:9` 注释与 `:54-57` 用例仍断言 `/knowledge` 重定向到 `/knowledge/import`（`toHaveURL(/\/knowledge\/import/)`）。静态确认：该 e2e 已与现行为相反，运行即红（Playwright 未在本次执行，未接入 CI，见 §8）。
- `frontend/src/components/KnowledgePage.test.tsx:54` 的 `renderAt` 辅助仍保留 `<Route index element={<Navigate to="import" replace />} />`，但仅用于子路由场景、不会被触发；不造成失败，但属误导性残留。
- `frontend/src/App.test.tsx:85` 仅断言 `/knowledge` 出现 fallback 或内容，仍通过。
- `frontend/src/routes/ROUTE_REGISTRY.md:34` 写「`/knowledge` (+9 子路由) 知识库主页」未提旧重定向，与新行为不冲突，但未描述 V9 四视图主页。
- 生产代码中无任何逻辑依赖「index→import」跳转（grep 仅命中上述测试/文档）。影响面：仅 e2e 用例需同步。

### 2. 功能不丢审计 — **不成立（index 层有遗漏）**

`KnowledgeHomePage.tsx` 保留：
- 4 领域卡：`KnowledgeTabs`（L164，且含复习/知识目录 v1 快捷模式）
- 两条主路径（复习 SM-2 / 深读）：L166-176
- 领域计数徽标：仅传 `process: stats.wiki_items`（L164），其余 3 个领域无计数（原 `KnowledgePage` 从 health 只算 process，同样只有 1 个，非本批新丢）

**未迁到主页（相对 `KnowledgeLayout`）**：
| 项 | 原位置 | 主页现状 |
|---|---|---|
| 返回按钮 | `KnowledgeLayout.tsx:47-58` | 无 |
| 内联全局搜索框 | `KnowledgeLayout.tsx:76-78`（`KnowledgeSearchBar`） | 无；仅「联邦检索」按钮跳 `/search`（L104） |
| `KnowledgeActionBar`（6 执行按钮，含写日报、转 Case） | `KnowledgeLayout.tsx:129` | 无 |
| 知识展示入口（5 源聚合 → `/knowledge/imported`） | `KnowledgeLayout.tsx:132-166` | 无 |

影响：这些能力**未被删除**——进入任一子路由（如 `/knowledge/import`）仍渲染 `KnowledgeLayout`，可再次触达；但 `/knowledge` 首页层不再提供它们。因此「功能不丢」的表述在 index 层不成立（属入口收敛，非能力删除）。是否算「回归」取决于设计意图（见 §无法判定）。

### 3. 真实接线复算 — **不成立（concepts 字段不符）**

| 端点 | 后端证据 | 结论 |
|---|---|---|
| `GET /api/knowledge/hub-stats` | `backend/api/knowledge_api.py:32-39`；`hub_stats_service.py:114-130` 字段全匹配 | 成立 |
| `GET /api/knowledge/graph` | `knowledge_concepts.py:41-53`；`graph_builder.py:45-50,99` nodes{id,label,domain,count,wiki,type} / edges{source,target,weight,type} | 成立 |
| `GET /api/knowledge/concepts` | `knowledge_concepts.py:18-22` 返回 `KnowledgeConcept.to_dict()`（`knowledge_models.py:171-182`）：只有 `slug/title/domain/source_items/local_wiki_ref/...`，**无 `name`、无 `item_count`** | **不成立** |
| `GET /api/knowledge/concepts/{slug}` | `knowledge_concepts.py:25-38` 追加 `items[{id,title,domain}]`，`local_wiki_ref` 在 to_dict 中 | 成立 |
| `GET /api/reviews/due?limit=20&enrich=1` | `reviews.py:102-108` + `review_enrich.py:19,73-97`（title/url/category/excerpt） | 成立 |
| `POST /api/reviews/{type}/{id}/grade` | `reviews.py:111-114`，body `{grade}` | 成立 |
| `GET /api/reviews/stats` | `reviews.py:133-136` + `review_service.py:198-205`（total/due/avg_easiness） | 成立 |
| `GET /api/knowledge/health` | `knowledge_ops.py:98-119` | 成立 |

**缺陷**：`TaxonomyView.tsx:19` 按 `item_count` 排序、`:52` 渲染 `c.name`、`:54` 渲染 `c.item_count`，真实接口字段是 `title` 与 `source_items[]` → 概念表「概念」列与「条目数」列为空/NaN 排序。`KnowledgeHomePage.test.tsx:46-47` 的 fixture 伪造了 `name/item_count`，因此测试假绿。仓库内 `AiPulseCard.tsx:13-15` 已明文标注该契约差异，佐证后端确无 `name/item_count`。

### 4. 评分键映射正确性 — **成立**
- 前端 `homeModel.ts:79` `{1:0,2:3,3:5}`；`KnowledgeHomePage.test` 断言按 `2` 提交 `"grade":3`。
- 后端接受 0-5：`reviews.py:33` `Field(..., ge=0, le=5)`；`review_service.py:71` `0 <= grade <= 5`；`sm2_schedule` `grade<3` → `interval=1, repetitions=0`（`review_service.py:41-44`）。遗忘=0 合法，不产生负间隔。

### 5. 测试有效性变异 — **M1~M4 全部变红（成立）**

副本基线：`/tmp/v9b5B/frontend` → 3 files / 20 tests passed。

| 变异 | 结果 | 失败用例 |
|---|---|---|
| M1 `ringLayout` 返回空 Map | **红**（6 failed） | homeModel ringLayout×2 + visibleEdges + KnowledgeHomePage×3 |
| M2 `gradeFromKey` 恒返回 3 | **红**（1 failed） | homeModel「1/2/3→SM-2, 其它 null」 |
| M3 CardsView 空格翻面 no-op | **红**（1 failed） | KnowledgeHomePage「空格翻面显示 excerpt + 按 2 提交 grade=3」 |
| M4 删除 `isKnowledgeIndex` 分支 | **红**（1 failed） | KnowledgePage「index 渲染四视图主页」 |

注：M2 下 KnowledgeHomePage 的卡片测试仍绿（它只按 `2`→3），说明页面级评分测试本身抓不住恒 3 回归，只有纯函数测试能抓住。

### 6. 测试断言质量（Rule 9）
- **强**：`KnowledgeHomePage.test` 统计 6 格断言精确数组 `['42','180','9','2','3','17']`；Wiki 16.00%；空态；失败降级。
- **弱/误导**：
  1. `KnowledgeHomePage.test.tsx:44-48` concepts fixture 用 `name/item_count`，与真实契约不符 → 掩盖 §3 缺陷（最严重）。
  2. `KnowledgeHomePage.test.tsx:142` 仅按 `'2'`（映射 3）；未覆盖 `'1'`→0 / `'3'`→5，故恒 3 变异在页面层不红。
  3. `homeModel.test.ts:83-92` `cardTitle` 未测「纯空白 title 回落 entity_id」；`formatDue` 未测非法日期回落原文。
  4. `KnowledgePage.test.tsx:99-115` 主页用例依赖默认空 mock，不校验任何真实数据；仅靠 h1/tab 存在性（M4 仍能抓住）。
- `KnowledgePage.test.tsx:117-131` onBack 用例只断言不抛、未调用，未验证返回行为本身（可接受但弱）。

### 7. 行数约束
`frontend/src/AGENTS.md` **无「单文件 ≤300 行」硬规则**（全文检索无命中；≤300 只出现在历史审计/重构文档口径）。按该口径逐文件：

| 文件 | 行数 |
|---|---|
| home/CardsView.tsx | 139 |
| home/GraphView.tsx | 157 |
| home/TaxonomyView.tsx | 64 |
| home/WikiView.tsx | 63 |
| home/KnowledgeHomePage.tsx | 181 |
| home/homeModel.ts | 102 |
| home/homeModel.test.ts | 100 |
| home/KnowledgeHomePage.test.tsx | 166 |
| home/knowledge-home.css | 211 |
| KnowledgePage.tsx | 53 |
| routes/index.tsx | 195 |
| shell-tokens.test.ts | 106 |
| KnowledgePage.test.tsx | 132 |

全部 ≤300（最大 211 CSS / 181 TSX），与「新增组件 ≤181 行」自述一致。

### 8. 门禁复跑 — **不完全一致（tsc 失败）**
- `npx vitest run` → **Test Files 119 passed / Tests 819 passed**，与自述一致。
- `npx vite build --logLevel error` → exit 0。
- `python3 scripts/generate_meta.py --check` → OK（56/19/93/147/73）。
- `npx tsc --noEmit` → **exit 2，2 个错误**：
  ```
  src/components/knowledge/home/KnowledgeHomePage.test.tsx(146,31): error TS2493: Tuple type '[input: URL | RequestInfo]' of length '1' has no element at index '1'.
  src/components/knowledge/home/KnowledgeHomePage.test.tsx(146,35): error TS2339: Property 'body' does not exist on type 'never'.
  ```
  根因：`makeFetch` 的 mock 回调只声明 1 个参数，`grades[0][1]?.body` 取不存在的第二参数。**CI `frontend` job 显式执行 `npx tsc --noEmit` 并计数 error（`.github/workflows/ci.yml:179-190`）→ 本批会使 CI 红。** 该结果与 `DEV_LOG.md` 自述「tsc exit 0」矛盾（本复核不采信其结论，仅记录矛盾）。

### 9. git 卫生
`git status --short`：
```
 M DEV_LOG.md
 M DEV_LOG_INDEX.md
 M docs/CHANGELOG.md
 M frontend/src/components/KnowledgePage.test.tsx
 M frontend/src/components/KnowledgePage.tsx
 M frontend/src/routes/index.tsx
 M frontend/src/shell/shell-tokens.test.ts
?? docs/SENTINEL_V9_产品设计PRD_实现版.md
?? docs/devlog/archive-DEV-0460_DEV-0460.md
?? docs/sentinel-v9-linked-demo.zip
?? frontend/src/components/knowledge/home/
?? workspace/intel_distill_transformer_2026-12-03.json   # 复核运行期间出现 (初始 status 无此行)
```
- 应进提交：`home/` 新源码、`DEV_LOG*`、`CHANGELOG`、`archive-DEV-0460_*.md`（devlog 拆分产物）。
- **`workspace/intel_distill_transformer_2026-12-03.json`**：运行时产出的 workspace 文件，未被忽略（`.gitignore` 只覆盖 `/workspace/*/` 目录与 `workspace/tmp_*`、`workspace/intel-*.json`，下划线命名不命中）——不应进提交。
- **不应进提交**：`docs/SENTINEL_V9_产品设计PRD_实现版.md`、`docs/sentinel-v9-linked-demo.zip`。`git check-ignore` 对二者**无输出 = 未被忽略**；`.gitignore` 只覆盖 `sentinel-v9.html`、`/docs/sentinel-v9/`、`/_v9shots/`、`/workspace/*/`（L196-206），**未覆盖这两个具体路径**。
- `_v9shots/`、`workspace/` 产物未出现在 status，已被忽略，符合约定。

### 10. 断链检查 — **成立（0 断链）**
主页/子视图 navigate 目标与路由注册（`routes/index.tsx`）：
- `/knowledge/compile` → L131 ✓（KnowledgeHomePage:103、WikiView:34）
- `/search` → L186 ✓（KnowledgeHomePage:104）
- `/knowledge/import` → L129 ✓（KnowledgeHomePage:105、CardsView:77）
- `/knowledge/library` → L148 ✓（KnowledgeHomePage:171、CardsView:77、TaxonomyView:28）
- `/knowledge/review` → L139 ✓（KnowledgeHomePage:166）
- `/` → L87 ✓（KnowledgeHomePage:131）
- KnowledgeTabs 4 领域：`/knowledge/import` L129、`/process` L130、`/compile` L131、`/compound` L132 ✓
断链数 = 0。

## 必须修复（阻断项，按严重度）

1. **[阻断 · CI 红] tsc 2 个类型错误** — `frontend/src/components/knowledge/home/KnowledgeHomePage.test.tsx:146`（`grades[0][1]?.body`，mock 签名只有 1 参）。
   最小复现：`cd frontend && npx tsc --noEmit; echo $?` → `2`。
   修复方向：mock 回调声明 `(_input: RequestInfo | URL, init?: RequestInit)`，或断言处改用 `(grades[0][1] as RequestInit | undefined)?.body`。

2. **[阻断 · 数据错误] `/api/knowledge/concepts` 字段不匹配** — `frontend/src/components/knowledge/home/TaxonomyView.tsx:19,52,54` 读 `c.item_count`/`c.name`；真实接口只给 `title`/`source_items`（`backend/domain/knowledge_models.py:171-182`）。概念表「概念」「条目数」列为空、排序 NaN。
   修复方向：前端改用 `c.title` 与 `(c.source_items?.length ?? 0)`（或后端补 `name/item_count`），并同步把 `KnowledgeHomePage.test.tsx:44-48` fixture 改成真实契约（否则修了代码仍假绿）。

## 建议但不阻断

- **e2e 漂移**：`frontend/e2e/knowledge-flow.spec.ts:9,54-57` 仍断言 `/knowledge → /knowledge/import`，运行必红（不在 CI）。应改为断言主页四视图。
- **首页功能收敛需登记**：`KnowledgeActionBar`/知识展示入口/内联搜索框/返回按钮未迁到 index（子路由仍在）。若为设计有意收敛，建议在 DEV_LOG 明确登记为「index 层入口变更」而非「功能不丢」。
- **多余请求**：`KnowledgePage.tsx:36-49` 在 index 分支仍发起 `GET /api/knowledge/health`（主页不使用 `counts`），可跳过以减少一次请求。
- **`api/knowledge.ts:69-73` `KnowledgeConcept` 类型系统性错误**：`name/item_count` 与真实契约不符（`AiPulseCard.tsx:13-15` 已记录）。建议单独收敛类型，避免后续继续复制同款 bug。
- **`gitignore`**：`docs/SENTINEL_V9_产品设计PRD_实现版.md`、`docs/sentinel-v9-linked-demo.zip` 未忽略；按约定应排除——补 `.gitignore` 或明确纳入版本管理二选一。`workspace/intel_distill_*.json` 也未命中现有 `workspace/intel-*.json`（连字符 vs 下划线），建议扩为 `workspace/intel*`。
- `shell-tokens.test.ts` 扩展检查域到 `knowledge/home/*.css` 合理（测试全绿）。

## 我无法判定的缺口

- **设计意图**：`KnowledgeActionBar`/知识展示入口/内联搜索/返回按钮未上 index 是否属于 V9 主页有意取舍——无 owner 可采信的设计裁决文本（本复核不得采信 DEV_LOG/CHANGELOG 结论），只能确认「index 层未保留、子路由仍可触达」这一事实。
- **e2e 实跑**：Playwright 需起前后端服务，本次仅静态判定其断言与现行为相反，未执行。
- **`/api/knowledge/graph` 联邦边**：`graph_builder` 的 `federation_service.merge_graph` 追加的 `federated` 边未逐字段展开核验（前端类型允许 `federated`，基础 `related` 边已核验）。
