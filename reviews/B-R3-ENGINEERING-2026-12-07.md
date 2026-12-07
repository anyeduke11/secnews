# B-R3 工程治理（D-1 ~ D-6）独立复核 — 2026-12-07

- **复核日期**：2026-12-07（Asia/Shanghai）
- **复核范围**：v0.9.0 R3 批次「工程治理」D-1（CI 门加固）/ D-2（前端数据层）/ D-3（async-sqlite 收口）/ D-4（架构守卫与数字门禁）/ D-5（弹层原语与确认闸）/ D-6（config 单轨 + i18n + 脚本 dry-run 门）
- **方法声明**：只读复核 + 自行复算。仅执行 `pytest`（定向 6 文件）/ `generate_meta.py --check` / `grep` / `git show HEAD:<file>` / `npx tsc --noEmit` / `playwright --list` / 在 `/tmp` 构造合成包验证守卫有效性。复核者未修改、未删除任何仓库文件，未执行 git 写操作。
- **视角约束**：只给一个视角 —— 「DEV_LOG/计划声称」vs「仓库实际」，不评价设计优劣。
- **快照口径（重要）**：`DEV_LOG.md` 在复核期间被实施方进程实时改写（mtime 2026-12-07 07:03:27 / 92624 B / `git diff --stat` = 267 insertions、336 deletions）。本复核所有「声称」列**以 07:03 快照的 DEV-0510/0512/0513/0514/0515/0516 条目文本为准**；早先读到的、此后已被改写的文本另列为发现 F-2。
- **明确未执行项**（按委托方指令）：`pytest backend/tests/` 全量（实施方另一进程正在跑）、`vitest run` 全量（实施方已报 845 passed/117 files）、GitHub Actions 实跑。凡依赖这三者的数字，本复核一律记 `无法判定`。
- **结论口径**：只用 `成立` / `不成立（附复现命令 + 实际输出）` / `无法判定（附缺口）`。

---

## 一、逐项复核

| 批次项 | 声称（DEV_LOG 07:03 快照摘录） | 证据（文件:行 / 命令 + 输出摘录） | 结论 |
|---|---|---|---|
| **D-1 · 6 job timeout** | backend 30 / core-only 15 / frontend 20 / weekly 30 / agent-engine 15 / e2e-smoke 30 | `.venv/bin/python3 -c "yaml"` 解析 `.github/workflows/ci.yml`：jobs = backend / backend-core-only / frontend / weekly / agent-engine / e2e-smoke，**6/6 均带 `timeout-minutes`**，值与声称逐一对应（ci.yml L23=30、L117=15、L147=20、L235=30、L315=15、L348=30） | **成立** |
| **D-1 · 顶层 concurrency** | 工作流级 cancel-in-progress | [ci.yml:L15-17](file:///Users/duke/Documents/hotspot/.github/workflows/ci.yml#L15-17)：`group: ${{ github.workflow }}-${{ github.ref }}` + `cancel-in-progress: true` | **成立** |
| **D-1 · gitleaks HEAD 树 + 双约束豁免** | `detect --no-git` 扫 HEAD 树；2 处误报按「路径+内容双约束」豁免 | ci.yml L29 step、L36 `GITLEAKS_CONFIG: .gitleaks.toml`、L41 `gitleaks detect --no-git --redact`；`.gitleaks.toml` = `[extend] useDefault = true` + **3 条 allowlist**（`reviews/B-P1-REPAIR-2026-12-04-R3.md`、`backend/services/content_pref_advisor.py`、`backend/tests/test_alert_channels.py`），均带 `path` + `regex` 双约束 | **不成立**（口径部分）。命令/配置均实装，但豁免条数 = **3**，非声称的「2 处」。复现：`grep -c '^\[\[allowlist\]\]' .gitleaks.toml` → 3；`grep -n 'path = ' .gitleaks.toml` → 3 条。影响限于文档计数，不影响 CI 行为。 |
| **D-1 · 覆盖率门** | 后端 `--cov-fail-under=88`（实测 TOTAL 89%）；前端 lines/statements 57.05 / functions 57.42 / branches 76.39 | ci.yml L80 `--cov=backend --cov-report=term --cov-fail-under=88`；[vite.config.ts:L46-49](file:///Users/duke/Documents/hotspot/frontend/vite.config.ts#L46-49) `thresholds: { lines: 57.05, statements: 57.05, functions: 57.42, branches: 76.39 }`；ci.yml L223 `npx vitest run --coverage` | **成立（门配置）**／**无法判定（实际数值）** —— 88/89%、57.05% 等实测值需跑全量，本复核按委托未跑。 |
| **D-1 · e2e 密闭化** | CI 分支独立后端 8123 + 临时 DB + 禁调度器 | [playwright.config.ts:L26](file:///Users/duke/Documents/hotspot/frontend/playwright.config.ts#L26) `const ci = !!(process.env.CI \|\| process.env.GITHUB_ACTIONS)`；L32 `HOTSPOT_DB_PATH=$(tmpdir)/hotspot-e2e-ci.db`、L35 `HOTSPOT_BACKEND_URL=http://127.0.0.1:8123`、L37 `HOTSPOT_DISABLE_SCHEDULER=1`、L38 `port: 8123`；本地分支 L42 复用 8898/8000 | **成立** |
| **D-1 · @smoke 9 用例** | smoke.spec 7 + p1-repair 2；深读 2 用例标 `@local` | ci.yml L386 `--grep @smoke`、L394-395 `grepInvert: '@local'`；`npx playwright test --grep @smoke --list` → **9 tests / 2 files**（smoke.spec.ts 7 + p1-repair 2） | **成立** |
| **D-1 · CI 实跑全绿** | 「CI 仿真实跑三跑 9 passed (8.0s)」，并自declare「GitHub Actions 无法本地实跑，首跑结果待 push 后回填」 | 无 workflow run 记录可查（本地无 `gh run list` 权限/未 push） | **无法判定（缺口：Actions 首跑日志未回填，实施方已在 DEV-0510 自行声明该缺口）** |
| **D-2 · useQuery 竞态强化** | `gen` 序号 + `AbortController`；过期结果丢弃；AbortError 静默；`invalidate` 强制 interrupt；`dropEntry` | [useQuery.ts:L59-61](file:///Users/duke/Documents/hotspot/frontend/src/hooks/useQuery.ts#L59-61)（`gen` / `controller`）、L106 `const gen = entry.gen`、L128-130 `entry.gen += 1` + `controller?.abort()` + 新 controller、L139-147 `if (entry.gen !== gen) return` + `AbortError` 静默、L152-153 `invalidate` → `load(entry, true)`、L158-162 `dropEntry` | **成立** |
| **D-2 · usePoll 可见性门控 9 位点** | 8 组件 + useSSE | [usePoll.ts:L24-25](file:///Users/duke/Documents/hotspot/frontend/src/hooks/usePoll.ts#L24-25) `isPollable()`；L53-60 `visibilitychange` 挂表/起表；L63-67 `null\|0` 暂停。消费方实测 8 文件（SentinelHomePage / PipelineView / ActiveAlertsBanner / MenuNav / KnowledgeImport / LearningPanel / ObservabilityDashboard / TaskMonitor）+ `useSSE` 的 hidden 挂起重连 = **9 位点** | **成立** |
| **D-2 · ErrorBoundary 下沉布局级** | 双布局路由级包裹，key=pathname | [PageLayout.tsx:L3](file:///Users/duke/Documents/hotspot/frontend/src/components/PageLayout.tsx#L3) `import { ErrorBoundary } from '../primitives/ErrorBoundary'`；L31 与 L51 两处 `<ErrorBoundary key={pathname} …>`（注释 L12 标 D-2/DEV-0515） | **成立** |
| **D-2 · 页大小下调 + 虚拟化** | PAGE_SIZE 100→50 且选项加 50；ReviewManageView 200→50；`.flash-item` content-visibility | [useHotspotData.ts:L7](file:///Users/duke/Documents/hotspot/frontend/src/hooks/useHotspotData.ts#L7) `const PAGE_SIZE = 50`、L9 `PAGE_SIZE_OPTIONS = [50, 100, 200]`、L75 `useState(50)`（`git diff` 含 `+ const [pageSize, setPageSize] = useState(50)`）；[ReviewManageView.tsx:L42](file:///Users/duke/Documents/hotspot/frontend/src/components/sentinel/review/ReviewManageView.tsx#L42) `listReviewCards<{…}>(50)`；[sentinel-polish.css:L503-504](file:///Users/duke/Documents/hotspot/frontend/src/styles/sentinel-polish.css#L503-504) `content-visibility: auto` + `contain-intrinsic-size: auto 120px`；ExecOverviewPanel.tsx L35 `recent: { limit: 8 }` | **成立** |
| **D-2 · 乱序守卫 4 位点** | KnowledgeSearchBar / UnifiedSearchPage / HistoryPage / ContentDraftList | `grep -n "seq"`：[KnowledgeSearchBar.tsx:L34-57](file:///Users/duke/Documents/hotspot/frontend/src/components/KnowledgeSearchBar.tsx#L34-57)（`seqRef` + 3 处 `seq !== seqRef.current` 丢弃）、UnifiedSearchPage.tsx L66-112 同型；HistoryPage 6 处 `epoch`、ContentDraftList 8 处 `Seq` | **成立** |
| **D-2 · tsc 零错** | `tsc --noEmit` exit 0 | `npx --prefix frontend tsc -p frontend/tsconfig.json --noEmit` → 仅 npm notice，**TSC_EXIT=0** | **成立** |
| **D-2 · vitest 844 passed / 117 files + 覆盖率 72.77%** | 见声称 | 按委托未跑全量 vitest（新写 `usePoll.test` 10 用例 + `useQuery.test` +4 竞态用例的存在已由文件确认，但通过数/覆盖率未独立复算） | **无法判定（缺口：全量 vitest 与 coverage 汇总未复跑）** |
| **D-3 · async 体内同步 sqlite 目标 0** | 初始 101 处 → 0；守卫入仓 | `python3 -m pytest backend/tests/test_async_sqlite_guard.py -q` → **1 passed**；该守卫唯一断言 [test_async_sqlite_guard.py:L168-173](file:///Users/duke/Documents/hotspot/backend/tests/test_async_sqlite_guard.py#L168-173) 打印 `collect_violations()` 结果。**有效性反证**：在 `/tmp` 造合成包（`repository/foo_repo.py` 暴露 `get_connection()` + 模块级 `get_all()`；`svc_bad.py` 在 `async def` 内直调；`svc_ok.py` 走 `asyncio.to_thread`）→ `collect_violations(d)` 返回 `[('svc_bad.py', 4, 'h', 'get_all')]`，`svc_ok.py` 不报 → 守卫**能抓真违例且不误伤豁免路径**；真实仓库返回 **0 条** | **成立** |
| **D-3 · 修法 B 点名位点（to_thread）** | main / quality_hook / quality.jobs / 4 service / scheduler 2 模块 | 逐文件存在性 + 计数复算：main.py=4、collectors/quality_hook.py=7、quality/jobs.py=1、services/observability_alert_service.py=2、outbox_dispatcher.py=3、intel_domain_service.py=2、collection_pipeline.py=12、scheduler/jobs/maintenance.py=30、scheduler/jobs/knowledge.py=12 → **9/9 存在且含 `asyncio.to_thread`** | **成立** |
| **D-3 · 修法 A 点名 api 模块** | 点名 knowledge_ops / knowledge_items / knowledge_concepts / knowledge_classify_api / digests / knowledge_plans / source_system_api / source_health_api / source_stats_api / source_custom_api / kl_pipeline_api / search / intel_api / **interest / org_profiles / intelligence / metrics / pipeline** | `ls backend/api/` 匹配：前 13 项存在；`org_profiles` / `intelligence` / `metrics` / `pipeline` 在 `backend/api/` **无任何 `^NAME(_api)?\.py$` 命中**（4/18 名单不实） | **不成立（子项）** —— 实质（违例=0）成立，但改动的文件名单含 4 个不存在的 api 模块名 |
| **D-3 · 全量 4929 passed / 5 skipped** | 见声称 | 按委托未跑全量 | **无法判定（缺口：全量 pytest 未复跑；且与 DEV-0513 声称 4934 存在 5 例差额未说明）** |
| **D-4 · api 层四守卫** | 零 `execute(` / 路由 ≤150 行 / `_REPO_IMPORT_FREEZE` 只降不升（30 文件 47 处）/ `_LINE_EXEMPTIONS` 16 条有效性 | `python3 -m pytest backend/tests/test_api_layer_guard.py -q` → **4 passed**；[test_api_layer_guard.py:L31-46](file:///Users/duke/Documents/hotspot/backend/tests/test_api_layer_guard.py#L31-46) 复算 = **16 条**、L53-82 = **30 文件 / 47 处**；**非空转反证**：导入模块后执行 `_iter_repo_imports()` → 30/47 且 `actual == _REPO_IMPORT_FREEZE → True`（绊线实际在扫描）；对合成脏源码 `_classify_call` 命中 `get_connection`/`execute`/repo-import，干净源码零命中 | **成立** |
| **D-4 · generate_meta 补测** | 28 用例（含负样本） | `pytest backend/tests/test_generate_meta.py -q` → **28 passed**；[test_generate_meta.py:L237-242](file:///Users/duke/Documents/hotspot/backend/tests/test_generate_meta.py#L237-242) `test_returns_missing_when_not_registered` 为真负样本断言（非恒真） | **成立** |
| **D-4 · 双源口径行 + 全量 4934** | ARCHITECTURE.md L7 + AGENTS/CLAUDE 同步 | `python3 scripts/generate_meta.py --check` → **exit 0**，7 个文档字段一致：**jobs 56 / collectors 19 / routers 87 / services 149 / core_routers 76** | **成立（--check 门）**／**无法判定（全量数字）** |
| **D-5 · primitives 存在 + a11y 实装** | Dialog: role=dialog/aria-modal/focus trap/焦点归还/backdrop；Confirm: Promise 化 + 兜底告警 | 实际路径 = **`frontend/src/primitives/`**（非委托说明中的 `src/components/primitives/`），`git status` 显示为未跟踪新文件（`?? frontend/src/primitives/Dialog.tsx`、`Confirm.tsx`、`Dialog.test.tsx`、`Confirm.test.tsx`）。Dialog.tsx 144 行：L54 `role="dialog" aria-modal aria-label tabIndex={-1}`、L89-93 输入态豁免 + Escape、L93-100 Tab focus trap、L107 backdrop `onMouseDown` 判 `target===currentTarget`、L112-113 panel `stopPropagation`、L34-42 焦点归还。Confirm.tsx 94 行：L49 `console.warn('[Confirm] 缺少 ConfirmProvider…')`、L55-56 `window.confirm(message)` 兜底、L64 内部 `<Dialog …>`。App.tsx L4 引入 + L19 挂 `ConfirmProvider` | **成立** |
| **D-5 · window.confirm 零残留** | 除兜底外 0 | `grep -rn "window\.confirm" frontend/src --include='*.tsx' \| grep -v '\.test\.' \| grep -v 'src/primitives/'` → 仅 `frontend/src/App.tsx:11` **一行注释**，无调用 | **成立**（须写明口径：`Confirm.tsx` 自身兜底实现 + 1 处注释仍在，「零残留」指**业务代码零调用**） |
| **D-5 · 6 处弹层迁移 primitives/Dialog** | 点名 ReviewOverlay / InfoFilterCard / SourceSettings / CustomRulesPanel / ReviewManageView / TagsPage，并称「各自自造 fixed inset-0 遮罩（zIndex 50/60/80 混用）删除」 | `grep -n "primitives/Dialog" <上述 6 文件>` → **仅 ReviewOverlay.tsx L21 `import { Dialog } from '../../../primitives/Dialog'` + L57 `<Dialog`**；其余 5 文件引入的是 `primitives/Confirm`（`useConfirm`），不直接渲染 Dialog。`git show HEAD:<file> \| grep "fixed inset-0\|zIndex"` → 5 文件在 HEAD **均无自造遮罩**（InfoFilterCard / TagsPage 仅命中 `window.confirm`）。实际 `primitives/Dialog` 消费方（非测试）= **IntelQueuePanel / CompileTrigger / ConceptDetailDialog / ReviewOverlay / TaskSubmitDialog / ItemDetailDialog**（6 文件，但名单与声称完全不同） | **不成立** —— 数量「6」偶然吻合，**点名名单错误**：真实被迁移的是另一组 6 个 Dialog 消费文件，声称名单里的 5 个属于「确认闸改造」而非「弹层迁移」 |
| **D-5 · window.confirm 3 处 → useConfirm** | 点名 TagsPage / InfoFilterCard / ReviewManageView | `git grep -n "window\.confirm" HEAD -- 'frontend/src/**/*.tsx' \| grep -v '\.test\.' \| grep -v primitives` → HEAD 实际 **2 处**：`InfoFilterCard.tsx:134`、`TagsPage.tsx:75`；`git show HEAD:frontend/src/components/sentinel/review/ReviewManageView.tsx \| grep -n "confirm"` → **0 命中**（该文件 HEAD 无任何确认闸）；第 3 处裸 `confirm(` 在 `git show HEAD:…/SourceSettings.tsx` → L156 | **不成立** —— 计数与位点均偏差（2 处 `window.confirm` + 1 处裸 `confirm(SourceSettings)`；点名 ReviewManageView 不属此项） |
| **D-5 · 裸奔破坏性按钮 8 处补 askConfirm** | resetSource / removeRule / removeCard(OrgProfile) / remove(ReviewManage) / handleResetHealth / NoteEditorList / DatabaseMaintenance×2 | `grep -rn "askConfirm(" frontend/src --include='*.tsx' \| grep -v test \| grep -v primitives` → **11 个调用位点 / 9 个文件**：CustomRulesPanel 1、OrgProfileCard 1、ProxySettings 1、DatabaseMaintenance 2、SourceSettings 2、InfoFilterCard 1、NoteEditorList 1、ReviewManageView 1、TagsPage 1。扣除声称「window.confirm 迁移」的 3 处（TagsPage / InfoFilterCard / SourceSettings 删除信源）= **8 处**，与点名逐一可对上（含 SourceSettings 重置健康度、ProxySettings 重置熔断器） | **成立** |
| **D-5 · useTablistNav ≥5 站点** | 5 站点 + tabpanel/aria-controls/方向键 | `grep -rln "useTablistNav" frontend/src --include='*.tsx' \| grep -v test` → **5 文件**：KnowledgeHomePage / ReportPage / ReviewOverlay / QualityDashboardPage / WorkbenchPage；[hooks/useTablistNav.ts](file:///Users/duke/Documents/hotspot/frontend/src/hooks/useTablistNav.ts) 存在 | **成立** |
| **D-5 · vitest 830/116、CR-3 55** | 见声称 | CR-3 独立复算通过（见全局门）；vitest 数字未复跑 | **部分成立／vitest 子项无法判定（缺口）** |
| **D-6 · config 单轨（feature_\* 仅剩 feature_mcp）** | 删 11 个 `feature_*` 字段，保留 `feature_mcp` | `grep -n 'feature_' backend/config/__init__.py` → 除 L15/L99/L115/L117 **注释**外，唯一字段 = **L118 `feature_mcp: bool = True`** | **成立** |
| **D-6 · 8 core 路由转无条件** | tags / extract / reviews / reviews_manage / annotations / search / recommend / digests 无条件注册 | [_registry_flags.py:L44-62](file:///Users/duke/Documents/hotspot/backend/api/_registry_flags.py#L44-62) 八项均在无条件 `CORE_INCLUDES` 列表内；全文件 `grep 'config\.feature_\|from backend.config import'` → **0 命中**；仅两处条件 L51 `is_extension_enabled("tech_stack")`、L68 `is_extension_enabled("mcp")` | **成立** |
| **D-6 · CORE_ROUTERS 68→76 + CONDITIONAL 置空** | 8 项并入 core 白名单 | 复算 [backend/core/routers.py](file:///Users/duke/Documents/hotspot/backend/core/routers.py)：`CORE_ROUTERS` = **76 项（unique 76）**，8 个点名路由 `in CORE_ROUTERS` 全为 True；L125 `CONDITIONAL_ROUTERS: frozenset[str] = frozenset()`；非注释代码中零 `feature_` 引用 | **成立** |
| **D-6 · i18n 默认恒中文（卡 7 A）** | `getInitialLocale()` 删 `navigator.language` 分支 | `grep -n "navigator" frontend/src/contexts/I18nContext.tsx` → **0 命中**；L64-72 仅剩 localStorage 显式值 → `return 'zh-CN'`（L69-71 注释标 D6/卡7 A） | **成立** |
| **D-6 · 6 脚本 dry-run 门** | 4 个补 `--execute`，2 个既有 `--apply` | 逐一 `grep -n '\-\-execute\|\-\-apply\|\-\-dry-run'` 命中 6/6；`pytest backend/tests/test_scripts_dry_run_guard.py -q` → **3 passed**（守卫按 `^(cleanup\|fix\|backfill)_\|^refresh\|^audit_cleanup` 锁定范围 + 写操作特征 + 门标记三重校验） | **成立** |
| **D-6 · test_feature_flags 重写 13 用例** | 含 `dir(config)` 仅剩 feature_mcp、4 死字段 not hasattr、MCP 双开关、fail-safe | `pytest backend/tests/test_feature_flags.py -q` → **13 passed**；含 [L55](file:///Users/duke/Documents/hotspot/backend/tests/test_feature_flags.py#L55) `test_is_enabled_deleted_single_track_flags`、L104 `test_enabled_names_default`（L109 断言 flag 已随 D-6 删除）、L120 `test_config_single_track_guard`、L132 `test_mcp_double_switch_contract` | **成立** |
| **D-6 · settings_api 消费点收口为 `get_feature_flags()` + `_FEATURE_FIELDS`**（**07:03 前版本**声称；07:03 快照已改为「全部改读 feature_gates.toml」） | 复算：`ls backend/api/ \| grep -i settings` → **无 `settings_api.py`**（实际为 `settings.py` / `settings_flags_api.py` / `mcp_settings_api.py`）；`grep -rn "get_feature_flags\|_FEATURE_FIELDS" --include='*.py' --include='*.md' .` → **全仓 0 命中**（含 DEV_LOG 当前文本 0 命中） | **不成立**（历史声称不实；见发现 F-2） |
| **D-6 · backend 全量 pytest「（回填）」** | 条目验证行原文写作 `backend 全量 pytest：**（回填）**` | 声称自证未回填 | **无法判定（缺口：验证证据缺失，批次收口前必须回填）** |

## 二、全局门复算

| 门 | 命令 | 实际输出 | 结论 |
|---|---|---|---|
| 架构数字 | `python3 scripts/generate_meta.py --check` | exit 0；jobs 56 / collectors 19 / **routers 87** / services 149 / core_routers 76 | **成立** |
| 定向后端测试 | `python3 -m pytest backend/tests/{test_async_sqlite_guard,test_api_layer_guard,test_generate_meta,test_feature_flags,test_scripts_dry_run_guard,test_hotspots_api}.py -q` | **53 passed**（0 失败 0 跳过） | **成立** |
| 前端类型门 | `npx --prefix frontend tsc -p frontend/tsconfig.json --noEmit` | exit 0，无诊断 | **成立** |
| CR-3 路由数 | `grep -rE '<Route' frontend/src --include='*.tsx' \| grep -v '\.test\.' \| wc -l` | **55** | **成立** |
| 工作树一致性 | `git status --porcelain -- frontend/src/primitives` | `?? frontend/src/primitives/Dialog.tsx` 等 **4 个新文件未跟踪**；`git diff --name-only HEAD` = 1263 文件（跨批次未提交） | **风险提示**（见 F-5） |

## 三、总体结论

**R3 工程治理六项的「实质交付」成立，「声称文本」存在 3 处不实/偏差与 2 处证据缺口，批次不满足直接收口条件。**

1. 六项的**可执行守卫全部实装且非空转**，并已被反证（合成违例包、`_iter_repo_imports()` 实测相等、负样本用例），这是本批最重要的结论：D-2/D-3/D-4/D-5/D-6 的技术实质**成立**。
2. **D-1 成立但 CI 首跑证据未回填**，D-3/D-4/D-5/D-6 的**全量测试数字（4929 / 4934 / 844 / 830 / 72.77%）本复核无法独立复算**，按门禁口径不得记为已验证。
3. **D-5 有两处名单不实**（弹层迁移对象、window.confirm 位点），属文档事实错误，不是功能缺陷，但会误导后续接手者定位代码，须同 commit 修正。
4. 依根 `AGENTS.md` 规则 1/2/10「实现与 spec 冲突须同 commit 修正、禁止静默漂移」：**DEV-0516 验证行「（回填）」与 DEV-0514/0512 名单不实，构成 spec 静默漂移**，须先修正 DEV_LOG 再收口。

## 四、发现清单（按严重度）

### Blocker（收口前必须处理）

- **F-1｜D-6 全量测试证据缺失**：DEV-0516 验证行留 `backend 全量 pytest：（回填）`。批次收尾门禁要求证据可核，留空即不成立。→ 处理：回填实跑数字，或显式改写为「未跑，随 R4 批次补」。
- **F-2｜声称文本在复核期间被改写（静默漂移）**：复核早期读到的 DEV-0516 文本含「`settings_api.py` 消费点收口为 `get_feature_flags()` + `_FEATURE_FIELDS`」，经复算 `settings_api.py` 不存在、两个标识符全仓 0 命中 → **该声称不实**；07:03 快照中同句已被替换为「全部改读 feature_gates.toml」，且 `git diff DEV_LOG.md` 显示 267+/336-。→ 处理：DEV_LOG 变更须可追溯（不得在复核窗口内改写被复核文本）；若确有历史不实，按规则 11 在 `docs/audit/` 留痕。

### Major（本批内修，影响后续定位）

- **F-3｜D-5「6 处弹层迁移 primitives/Dialog」名单不实**：声称 6 名单中 5 个文件实际引入的是 `primitives/Confirm`，在 HEAD 也**没有**自造 `fixed inset-0` 遮罩；真实 Dialog 消费方是 IntelQueuePanel / CompileTrigger / ConceptDetailDialog / ReviewOverlay / TaskSubmitDialog / ItemDetailDialog。→ 修正 DEV-0514 名单，并把「确认闸改造」与「弹层迁移」两类计数拆开表述。
- **F-4｜D-5「window.confirm 3 处」计数与位点错误**：HEAD 实测 2 处 `window.confirm`（InfoFilterCard:134、TagsPage:75）+ 1 处裸 `confirm(`（SourceSettings:156）；点名的 ReviewManageView 在 HEAD 无任何确认闸（属「8 处裸奔」项）。→ 修正口径，建议统一表述为「原生 confirm 3 处（2 window + 1 裸）→ useConfirm」。

### Minor（记账/文档精度）

- **F-5｜未跟踪产物**：`frontend/src/primitives/{Dialog,Confirm,Dialog.test,Confirm.test}.tsx` 在 `git status` 为 `??`（未 add）。若按批次提交遗漏，D-5 全部消费方将编译失败。→ 提交前 `git add frontend/src/primitives`。
- **F-6｜D-3 修法 A 点名 4 个不存在的 api 模块**（org_profiles / intelligence / metrics / pipeline）。实质（违例=0）不受影响，但文件清单不可复现。
- **F-7｜D-1 gitleaks 豁免条数 3 ≠ 声称 2**。
- **F-8｜跨条目全量数字不一致**：DEV-0512 = 4929 passed/5 skipped，DEV-0513 = 4934 passed/5 skipped（+5 例来自 D-4 新守卫但未在两处交叉说明）。
- **F-9｜委托说明路径与实际不符**（非仓库缺陷，记录以免后续误判）：primitives 实际在 `frontend/src/primitives/`，非 `frontend/src/components/primitives/`。
- **F-10｜挂账项仍未闭合**（实施方已自declare，复核确认存在）：D-3 挂账① `observability_threshold_check_job` 的 `load_thresholds()` / `record_audit()` 不在守卫 taint 口径内；挂账② `attention_aggregate_job` 改线程后 `conn.total_changes` 日志口径差异；D-2 挂账 `ContentDraftList` 后端无 limit 参数。

### 无法判定项汇总（缺口清单）

| 项 | 缺口 |
|---|---|
| D-1 GitHub Actions 首跑 | 未 push，无 run 日志（实施方已声明） |
| D-2 vitest 844/117 + 覆盖率 72.77% | 按委托未跑全量 vitest |
| D-3 / D-4 全量 pytest 4929 / 4934 | 按委托未跑全量（实施方进程正在跑） |
| D-5 vitest 830/116 | 同上 |
| D-6 全量 pytest | DEV-0516 留「（回填）」 |

---

*复核者：独立只读 reviewer（无实施上下文）。本文件为唯一产出，未修改任何其他文件。*
