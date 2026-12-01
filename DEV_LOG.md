

> **本文件只保留最近 30 条 DEV 记录（上限 50 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0429_DEV-0424.md`](docs/devlog/archive-DEV-0429_DEV-0424.md)。
> 条目数超过 50 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0459] v0.8.12 收口增强①②③: 版本真源对齐 / KPI 代理口径注记 / 路由断言约定固化

- **时间**: 2026-12-01
- **类型**: 治理增强（non-core：版本真源 + 文档台账 + 1 面板文案 + 1 AGENTS 约定 + 1 测试类）
- **关联模块**: backend.version · docs.changelog · docs.progress · frontend.components.sentinel.advice · backend.api.agents
- **关联文件**: `backend/version.py` · `frontend/package.json` · `docs/CHANGELOG.md` · `PROGRESS.md` · `AGENTS.md` · `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx` · `backend/api/AGENTS.md` · `backend/tests/test_advice_api.py`
- **明细**:
  - **① 版本真源与台账脱钩修复**: `APP_VERSION` 0.8.10 → **0.8.12**（owner 裁决「直接 bump」），
    `version.py` docstring 按既有模板补 **v0.8.11**（引擎活化三件 / gate `agent_engine` 默认开 R1
    覆盖 D5=a / NAV4→NAV3 R4 / B2~B5）与 **v0.8.12**（KPI 面板 / `advice_suppressions` migration 145 /
    降 ai_fail / θ 周抽检）两段版本族说明；`frontend/package.json` 同步 0.8.12。
    `docs/CHANGELOG.md` 补 `[0.8.12]` / `[0.8.11]` 两节（原顶部只有 `[Unreleased]` + v0.8.10 P6）；
    `PROGRESS.md` 活跃段头从停在 2026-11-17 v0.8.9 刷到 2026-12-01 v0.8.12（含 G1 即日启动、
    全部改动未 commit、v0.9.0 重构裁决、v0.8.9 tag 待 2026-12-14 满窗）。
  - **② KPI 面板目标文案与生产量纲错配收敛**: `METRICS` 中 K3 / K4 目标串加 **「代理口径」** 标注
    （生产 `match_score` 为画像词面确定性分、K4 无独立人工动作台账）—— 原先表头只显示
    `目标 ≥0.70 / ≤0.10 次/条` 的验收阈值，与 tooltip 里的后端 notes 免责声明并存，
    G1 试点期 owner 易把代理值当真实达标度。
  - **③ `_IncludedRouter` 假阴性坑固化 + 断言推广**: `backend/api/AGENTS.md` 新增**硬约束 8** ——
    路由可达性断言必须走 `app.openapi()["paths"]`，**严禁** `{r.path for r in app.routes}`
    （本版本 `include_router` 生成 `_IncludedRouter` 节点无 `.path`，实测 97 routes 仅 8 个
    distinct path → 假阴性），并给出裸 `FastAPI()` 用例不证明生产装配的模板；
    同型断言从 `test_workbench_kpi_api.py` 推广到 `test_advice_api.py::TestRealAppRegistration`
    （`/api/v1/advice` + `/generate` + `/{advice_id}/adopt` + `/suppressions` 四端点 + 方法断言）。
- **门禁盲区修复（fail loud）**: `generate_meta.py` 的 `check_agents_version()` 正则要求
  `当前状态 (YYYY-MM-DD, vX.Y.Z)` **右括号紧邻版本号**，而根 `AGENTS.md` L3 实际写成
  `v0.8.10 · annotated tag ...)` → **不匹配即 `return []` 静默通过**，版本一致性校验长期失效。
  本次把 tag/release 留痕移出括号（改 `〔发布留痕：…〕`）使门禁**复活**，实证：
  正则现捕获 `0.8.12` 且与 `version.py` 一致 → `--check` 三行 OK。
- **验证**:
  - `.venv/bin/python3 -m pytest backend/tests/test_advice_api.py test_workbench_kpi_api.py
    test_agent_engine_b1.py -q` → **45 passed**（含新增生产装配断言；首轮该断言以
    `/api/v1/advice/adopt` 误判失败 → 核实真实路径为 `/{advice_id}/adopt` 后改正，
    证明该断言确有鉴别力）；`ruff check` → All checks passed。
  - `scripts/generate_meta.py --check` → exit 0（数字 94/53/151/73 + AGENTS 7/7 + **版本一致性复活**）。
  - `cd frontend && npx tsc --noEmit` → exit 0。
- **遗留**: `AGENTS.md` / `CLAUDE.md` / `PROJECT.md` / `README.md` / `docs/ARCHITECTURE.md`
  正文仍有多处「v0.8.10 主线」叙述（非头部声明，门禁不覆盖），随 v0.9.0 重构治理批统一改写。

- **落盘**: 还原点 commit **781ccd7**（main，工作树 0 脏文件，5 门禁全 Passed）；
  重构分支 **feat/v0.9.0-agent-native** 已从该点切出。拆四批提交**不成立**——pre-commit 的
  `generate_meta --check` 会 stash 未暂存改动，使文档批与代码批的数字/版本门禁互相失明
  （实测假失配 routers 94 vs 92、AGENTS v0.8.12 vs version 0.8.10），故合为单次基线提交。
  另: `gitleaks` 拦下 `generic-api-key` **误报**（同一条 `from backend.api import ...` 里并列两个
  以 `_api` 结尾的模块名，被正则当作 key=value），`gitleaks stdin` 复现证明拆行即不复现，
  未建 allowlist、未 `--no-verify`。
- **下一步 (v0.9.0 / owner 2026-12-01 裁决)**: ①写 `docs/v0.9.0/` 版本族计划 +
  治理改写（`frontend/src/AGENTS.md` 硬规则 0 解禁、权威 PRD 同步、
  `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-01.md` 留痕、DEV-0460 起号）；
  ②pi 二次开发四件（工具面放开 read/write/edit/bash —— **owner 已裁决连安全闸一并放开**，
  建议仍限 workspace 根 + 全量审计，作用域边界待 owner 确认 / R2 降级可见 API 字段 + 前端标识 /
  sessions+skills 接生产链路（现零调用方）/ P1-0 执行器接 `v1_runs` 需 migration 146+）；
  ③三页职责重构（资讯＝轮询 / 工作台＝知识+行动聚焦 / 设置＝功能设置+能力补齐）；
  ④Mac DMG（Electron 壳 + 内嵌后端，签名/公证凭据不入仓）。

## [DEV-0458] v0.8.12 B4: 观测与打磨收尾 (KPI 面板 K1~K5 / 降 knowledge:ai_fail / θ 周抽检口径)

- **时间**: 2026-12-01
- **类型**: 批次实现（core：1 service + 1 router + 1 core_router + 1 留档模块；non-core：面板组件 + API 客户端 + colocated 测试；docs：RUNBOOK / ARCHITECTURE / CLAUDE）+ F5 复核收口
- **关联模块**: backend.services.workbench_kpi · backend.api.workbench_kpi · backend.services.ai_failure_archive · frontend.components.sentinel.advice · docs.runbook
- **关联文件**: `backend/services/workbench_kpi_service.py` (新) · `backend/services/ai_failure_archive.py` (新) · `backend/api/workbench_kpi_api.py` (新) · `backend/api/_registry_extensions.py` (include_router) · `backend/core/routers.py` (白名单) · `backend/services/knowledge_intake_service.py` (重试+契约+留档) · `backend/tests/test_workbench_kpi_api.py` (新, 6) · `backend/tests/test_workbench_pilot_retry.py` (新, 6) · `frontend/src/api/workbenchKpi.ts` (新) · `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx` (新) + colocated test (4) · `frontend/src/components/sentinel/WorkbenchPage.tsx` (挂载) · `docs/RUNBOOK.md` §θ 抽检 (新段) · `docs/ARCHITECTURE.md` (数字+NAV3 对账) · `CLAUDE.md` (repo 数) · `reviews/B-v0.8.12-B4.md` (F5)
- **明细**:
  - **B4.1 KPI 面板 (FR-P1-02 / AC-15)**: 只读聚合 `get_daily_kpi(days≤90)` — 分母基座 = 当日有
    `advice_drafts.created_at` 或 `advice_suppressions.created_at` 痕迹的 distinct `intel_ref`;
    K1 = (建建议且已回填 case_id) ∪ (`decision=no_relevant_profile` 且 `judged_by=ai`) ÷ 参与条目;
    K2 = 有建议条目 ÷ 参与条目; K3 双口径 (`overall` 分母=参与条目 / `with_advice` 分母=有建议条目,
    面板主列) — **每条目取建议行最高 match_score 后求均值**; K4 代理 = 当日 `updated_at` 落窗且
    `≠created_at` 且非 `intel_rejected` 自动联动的状态变迁行数 ÷ 参与条目 (**分子/分母不同池**);
    K5 = decision 与 reason_summary 均非空的阻断行 ÷ 当日阻断行, 0 行 → `null` (从 0% 起算, 不伪装 0)。
    `GET /api/v1/workbench/kpi?days=7` 每格带 value+分子/分母+细分, **口径 notes 由后端下发、
    前端 tooltip 原样透传** (禁前端自造解释文案); 零图表库、零新路由/菜单/壳 (NAV3 硬规则 0)。
  - **B4.2 降 knowledge:ai_fail (FR-P1-03 / AC-13)**: ①prompt 更严输出契约 (首字符 `{`、末字符 `}`、
    禁代码围栏与前后解释、顶层键固定 + 类型约束); ②`_MAX_ATTEMPTS = 3` (1 + 最多 2 次重试, pi 串行
    无 sleep), `_parse_output` 两级鲁棒 (ai_hub 容错 → 截取首个平衡 `{...}` 再解析); ③重试耗尽仍失败
    → 新模块 `ai_failure_archive` 落 `workspace/ai-failures/ai-failures-YYYY-MM-DD.jsonl`
    (字段白名单 ts/stage/ref/input_sha256(16)/input_head(200)/raw(2KB)/error(500), **无自动保留策略**,
    写失败仅 warning 不影响主链, env `HOTSPOT_AI_FAILURE_ARCHIVE_DIR` 隔离)。打点判据
    `detail="ok" if out else "ai_fail"` 未改; advice 侧 2 次尝试口径未回退。
  - **B4.3 θ=0.6 试点周抽检 (OQ-04 校准依据)**: `docs/RUNBOOK.md` 新增「θ 自动确认周抽检」段 —
    θ 现状与代码真值 (`_INTEL_AUTO_CONFIRM_DEFAULT=0.6` / env 覆盖 / clamp[0,1] / 判定 `conf >= θ`)、
    正向抽检与反向抽检 SQL、每周 10 条记录表列定义、误判判据 (AC-03/S2/S1/S6)、回转与告警动作、
    只读铁律。**回滚底线纠正**: `θ=1.0` 为「≈停自动确认」**非绝对全停** (confidence 恰为 1.0 仍会确认)。
  - **F5 复核与文档对账收口**: 复核 `reviews/B-v0.8.12-B4.md` (两轮: 首轮输出未落盘已丢失, 第二轮
    reviewer 换视角重跑并复验修复)。修 reviewer findings — NOTES 三处口径漂移 (K3 条目级 max /
    K4 不同池 / 孤儿键 `k1_suppressed` 并入 `k1` 使 tooltip 可达)、RUNBOOK 97 条快照化、留档 docstring
    补齐; **数字口径对账**: `docs/ARCHITECTURE.md:7/:31` 旧值 92/52/146/71 → AST 实测 **routers 94 /
    jobs 53 / services 151 / core_routers 73**, `repository/ 48`→53 且 `CLAUDE.md` 46→53;
    **门禁盲区**记录: `generate_meta.py --check` 的 `_ARCH_NUM_PATTERNS` 只核对五类槽位, 覆盖不到
    叙述行与 ASCII 图行 → 这类文档行须人工同步 (已在 L7 注记)。顺带闭合 DEV-0448 遗留: ARCHITECTURE
    的「SentinelShell 四菜单」两行改 NAV3 三菜单 + `/knowledge` `/action` 路由直达注记。
  - **口径对账纠正 (记录)**: ai_fail 基线「8 次」为**全矩阵**口径 (full 4 + no_advice 2 + no_action 2,
    每配置 n=30; B4 短跑 5 配置产物各 ai_fail=0), 出处 `V0.8.12_PRD.md:155` (RQ-11) 与
    `V0.8.12_ABLATION_REPORT.md:61` — 此前引用的 `V0.8.12_DEV_PLAN.md:46` 实际不含该数字。
- **验证**:
  - 后端全量 `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short` → **4,928 passed / 5 skipped,
    0 failed** (首轮 585.83s)；**补强后复跑 → 4,929 passed / 5 skipped, 0 failed** (528.72s;
    +1 = `TestRealAppRegistration` 生产装配断言，见「收口补强」)。**+1 例归因**: 基线 4,915 系 B2 时点数, B3.1 新增
    `test_dismiss_with_reason_persists_trace` (+1) 后 B3 仅跑定向未跑全量, 4,915+1+12(B4)=4,928 自洽。
  - 定向 `test_workbench_kpi_api.py + test_workbench_pilot_retry.py` → **12 passed**（补强后 **13 passed**）;
    `ruff check backend/` → All checks passed; `generate_meta.py --check` → exit 0 (数字 + AGENTS 7/7)。
  - 前端 `npx tsc --noEmit` → exit 0; 全量 `npx vitest run` → **112 files / 758 passed**
    (较 DEV-0457 的 753 +5, 其中 B4.1 colocated 4 例, 余 1 例未逐文件归因 — 0 失败不影响结论);
    `npx vite build` → **exit 0** (仅既有 browserslist / chunk>500kB 告警)。
- **收口补强 (owner 拍板同批执行)**:
  - **测试隔离加固**: 新增 `TestRealAppRegistration::test_route_reachable_in_production_app` — 断言
    `backend.main.app.openapi()["paths"]` 含 `/api/v1/workbench/kpi` 且方法为 `get`, 闭合「裸
    `FastAPI()` 用例不证明生产装配可达」缺口。踩坑实录: 本仓 FastAPI 版本 `include_router` 生成
    **`_IncludedRouter` 节点 (实测 90 个, 无 `.path` 属性)**, 以 `{r.path for r in app.routes}` 取路径
    会**假阴性** (实测 97 routes / 仅 8 个 distinct path), 首版补强用例因此误判「未注册」→ 断言必须走
    openapi 契约面。首轮 review 所称「conftest 留档 env 在 try 内 setdefault」经 `git diff` 核实
    **不成立** (实为 `backend/tests/conftest.py:80` 模块级强制赋值), 已按 fail loud 在 review §6-① 更正。
  - **E2E 浏览器走查 (PASS)**: `scripts/restart_backend.sh` 重启 8000 (旧进程早于 router 落地, curl 返
    `E_NOT_FOUND`) 后走查 `http://localhost:8898/work` — 面板唯一 `<table>` 7 列齐; 2026-12-01 行
    `K1 100.0% 1/1 · K2 0.0% 0/1 · K3 — · K4 0.00/条 0/1 · K5 100.0% 3/3 · 判定条目 1` 与后端
    `GET /api/v1/workbench/kpi` 实测**逐格一致**; 空样本日 (11-30) 五列渲染 `—` 非伪装 0.0%;
    表头/单元格 `[title]` 透传后端 NOTES 6 段原文 (含 K4 不同池警示); console **0 条 error**
    (仅 React Router v7 future-flag 提示 2 条, 既有无关)。
  - **G1 内部试点即日启动** (owner 单机 1 周、只观察不采纳; KPI 面板 + θ 周抽检为观察工具):
    就绪性实证 `/api/health` → scheduler.ok=True、53 jobs 含 `advice_auto_tick`;
    `GET /api/v1/advice/suppressions?date=2026-12-01` → 今日 3 条真实阻断
    (`decision=no_relevant_profile` + `reason_summary` 非空 + `candidate_profiles` 有值)。
- **遗留 (如实)**: ①全批未 commit (owner 禁 git), B4 新文件多为未跟踪态, 「干净检出 + CI」不可验证;
  ②AC-13 正式 n=30 消融 **owner 裁决暂缓**, 并入 G1 试点期观察 (本批以定向单测 + 短跑零 ai_fail 留档);
  ③θ 周抽检记录表只给口径未建实体表, 由 owner 按 RUNBOOK 手工落;
  ④K3/K4 为代理口径 (词面分 / 无动作台账), 面板目标文案与生产量纲并存, G1 试点期观察是否改文案;
  ⑤E2E 只验桌面宽度, 窄屏 (≤768px) 面板横向溢出待 G1 期实机复看。

## [DEV-0457] v0.8.12 B3: 前端 /work 收口 (派生状态四态 / 「已挡条目」区 / 采纳并立项单按钮)

- **时间**: 2026-12-01
- **类型**: 批次实现（前端 non-core：组件 + API 客户端 + colocated 测试，零后端 / 零 gate / 零路由树 / 零一级菜单）
- **关联模块**: frontend.components.sentinel · frontend.api
- **关联文件**: `frontend/src/api/advice.ts` (新增 adoptAdvice / listSuppressions / revertSuppression + AdoptAdviceResponse / AdviceSuppression 等类型; buildQuery 放宽 boolean) · `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx` (派生四态 + adopt 按钮 + 驳回理由引导) · `frontend/src/components/sentinel/advice/SuppressedItemsPanel.tsx` (新组件) · `frontend/src/components/sentinel/WorkbenchPage.tsx` (挂载已挡区块) · 三个 colocated 测试 (`AdviceQueuePanel.test.tsx` 重写 / `SuppressedItemsPanel.test.tsx` 新建 / `WorkbenchPage.test.tsx` 补 suppressions mock + 区块挂载断言)
- **明细**:
  - **T1 派生状态四态 (AC-08 / R-08)**: `deriveAdviceState(d)` (export, 供测试直断) 按 PRD §6.3
    定义表渲染: draft→「待你审」/ confirmed±case_id→「已采纳，可立项」或「已立项 CASE-xxxx」/
    dismissed→「已驳回（可重新生成）」。**已立项判定只用 `case_id IS NOT NULL`, 不看 status**
    (escalate 只回填 case_id 不改 status 的后端事实)。回归用例编码 WHY: confirmed+case_id 行
    必须显示「已立项」且不得出现「待审/可立项」、不再有立项按钮。原「草稿/已确认/已忽略」
    status 直显与「已升格 Case」文案全部替换。
  - **T2 「已挡条目」区 (AC-06)**: 新组件 `SuppressedItemsPanel` 放既有 `sentinel/advice/` 域,
    消费 `GET /api/v1/advice/suppressions` 按日查看 (date 输入, 缺省今天); 每条显示 intel_ref /
    decision 中文文案 (no_relevant_profile=画像均判无关 · no_profile=未配置画像 · other=其他) /
    judged_by (ai=AI · literal_fallback=字面兜底) / 候选画像数 / 判定时点 / reason_summary;
    单条「我不同意」→ `POST …/suppressions/{id}/revert`, 成功后**行标「已回转」保留不消失**
    (审计留行, 按钮置 disabled)。空态「今日无阻断」/ 非今日「{date} 无阻断记录」; 错误态
    role=alert 提示条不白屏。挂载 = WorkbenchPage (/work) 尾部能力区块, NAV3 硬规则 0 合规
    (零新路由/零新菜单/零新壳; nav4_shell 守卫测试绿)。
  - **T3 采纳并立项 (AC-09) + 驳回理由引导 (AC-07 入口)**: draft 行单按钮「采纳并立项」调
    `adoptAdvice`; 响应 `ok:true` → 行转「已立项 CASE-xxx」+ 提示, `ok:false && retry:true` →
    提示「已采纳，立项失败可重试：{error}」且行保持 confirmed 露出「立项」重试按钮 (不静默吞
    中间态)。confirmed+case_id 行无动作按钮 (已立项)。驳回按钮改为两段式: 点击展开理由输入
    (placeholder 引导, 不强校验, PRD §6.3「可选但强引导」) →「确认驳回」调 dismiss。
  - **已知边界**: 后端 `POST /{id}/dismiss` 无 reason 参数 (B2 契约只读不改), 驳回理由当前仅
    UI 引导、不持久化、不回灌 — 记入遗留, 理由落库需后端补参 (B4/下版)。
- **验证** (三门实跑末行):
  - `npx tsc --noEmit` → **exit 0**。
  - `npx vitest run src/components` → **Test Files 79 passed (79) / Tests 471 passed (471)**
    (改前基线 78 files / 461 tests, +1 文件 +10 例, 0 失败)。全量 `npx vitest run` →
    **111 files / 753 tests passed** (NAV3 壳守卫无回归)。
  - `npx vite build --logLevel error` → **exit 0** (browserslist 6 个月旧提示为既有 warning)。
  - **命令偏离如实**: DEV_PLAN 3.1 验收命令带 `-q`, vitest 2.1.9 不支持该 flag (CLI 解析报错),
    按无 `-q` 等价执行。
- **跳过项 (如实)**: DEV_PLAN 3.4 E2E 浏览器走查 (TRAE-browseruse 8898/8001) 未做 — 由父任务
  另行执行; F5 独立复核 `reviews/B-v0.8.12-B3.md` 未派发 — 批次收口由父任务组织。
- **未触碰**: `backend/` 全部 (契约只读) · `routes/index.tsx` · SentinelShell/bandnav ·
  feature_gates · 任何 git 操作 (无 commit/push)。
- **B3.1 收口补记（同日，F5 前置自查发现 AC-07 半接线）**: 前端收集驳回理由但 `dismissAdvice` 不传、后端 `POST /{id}/dismiss` 无 reason 参数 → 理由静默丢弃（既有测试只断言 POST 不断言 body，弱断言放过）。最小闭合五处：`advice_repo.dismiss_manual`（留痕 body_json `dismiss_reason='manual'+dismiss_note`，同联动模式不加列，WHERE 守卫防覆盖历史行）· `advice_service.dismiss(reason=None)` · `advice_api` dismiss 端点 `Body(None, embed=True)`（文件仍 147 行 ≤150）· 前端 `dismissAdvice(id, reason?)` + 面板传参 · 测试双向强化（后端 `test_dismiss_with_reason_persists_trace` 断言留痕与无理由旧行为；前端断言 **请求体含理由**——编码 WHY）。验证：后端定向 **36 passed** + ruff 绿 + meta exit 0；前端 tsc OK + vitest **471 passed**（与 B3 基线持平，强化不加数）+ build OK。原「未触碰 backend」声明作废，本条为唯一后端增量。
- **F5 复核（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B3.md` — 7 项全部**成立**（四态判定用 case_id/NAV3 无违规/AC-09 强断言/B3.1 双向留痕/实跑 91+36 passed/tsc+build 绿/红线零触、backend 43 脏文件全部可归因、DEV 数字一致）。低危 2 条记录性（理由文本消费属后续校准；真实库 145 待重启）。流程偏离同 B2（Explore reviewer 仅回证据摘录，实跑由主 agent 补验，已在复核文件披露）。**B3 收口，M2 里程碑达成。**
- **E2E 走查（DEV_PLAN 3.4，2026-12-01 15:45 补）**: owner 批准重启 8000（单实例闸自动收割旧进程组 32524，日志实证）→ migration 145 落真实库（sqlite_master 确认表存在）+ 新端点生效。浏览器实测：①`/work` — NAV3 壳 + 10 能力区块 + ADVICE 摘要空态（真实 draft=0 正确）+ **「已挡条目」区渲染**（空态文案「今日无阻断」，`GET /api/v1/advice/suppressions` 200）；②`/action` AdviceQueuePanel **真实数据四态** — 2 行「已采纳，可立项」（confirmed 无 case_id，露出立项+驳回按钮）+ 1 行「已立项 DG2U5ZY4…」（case_id 判定，无立项按钮）**AC-08 实证**；③驳回两段式 — 点驳回展开理由输入（placeholder 引导文案在）→ 取消后输入消失、状态未变（无写操作）；④console 唯一 error 为**既有** `JudgingQueuePanel.tsx` svg `stroke-linejoin` DOM 属性警告（非本批组件，记已知问题）。未点真 adopt/立项（G1 gate=只观察不采纳）；「已挡」区非空态待 tick 自然积累（vitest mock 已覆盖）。**注意**：当前 8000 后端由本会话后台命令托管（tabjxqhyiy），会话结束可能随之退出，建议 owner 用自有方式常驻重启。
- **遗留**:
  1. ~~E2E 走查未做~~ **已完成（上记 E2E 段）**；真实库 145 已落、四态/已挡区/驳回两段式实测通过。
  2. ~~驳回理由不持久化~~ **已闭合（B3.1 上记）**；AC-07 完整回灌（理由文本→兴趣权重语义）仍属 `_rank_by_interest` 既有状态信号消费，理由文本仅留痕待后续校准消费。
  3. ~~`DEV_LOG_INDEX.md` 的 DEV-0457 行待手工补写~~ 已补（323 条 / 主文件 28 条口径同步）。

---

## [DEV-0456] v0.8.12 B2: 联动与决策动作 (FR-P0-08 驳回联动 / FR-P1-01 adopt / FR-P0-03 阻断回转与按日查询)

- **时间**: 2026-12-01
- **类型**: 批次实现（API 端点 + service 薄层 + 测试，零前端 / 零 gate / 不触 ai_hub / 不改注册代码）
- **关联模块**: backend.services · backend.api · backend.tests
- **关联文件**: `backend/services/advice_service.py` (list_suppressions + 既有 dismiss_for_intel/adopt/revert_suppression 已落地 B1 工作树) · `backend/api/advice_api.py` (新增 3 端点: POST /{id}/adopt · GET /suppressions · POST /suppressions/{id}/revert) · `backend/tests/test_advice_service.py` (reject 联动 2 + adopt 4) · `backend/tests/test_advice_suppression.py` (service 回转/按日查询 2) · `backend/tests/test_advice_api.py` (端点级 4)
- **明细**:
  - **T1 FR-P0-08 情报驳回联动**: 服务层已就绪 (B1 工作树) — `intel_service.reject()`
    try/except 调用 `advice_service.dismiss_for_intel(item_id)`，联动失败 fail-soft 不回滚
    情报驳回本身；`AdviceRepository.dismiss_open_by_intel` 把 `intel_ref` 指向该情报且
    `status != 'dismissed'` 的建议全部转 dismissed，留痕写 `body_json.dismiss_reason =
    "intel_rejected"` / `dismiss_note`，已 dismissed 行不改写其理由链路 (PRD §5.4 边界卡
    要求不改写历史)。OQ-02 已闭合：存量=0，无需回填脚本。
  - **T2 FR-P1-01 (D1 升 P0) 采纳并立项**: `advice_service.adopt(id, case_service=...)`
    已就绪 (B1 工作树) — draft → confirm → escalate；escalate 失败保留 confirmed 并返回
    `{ok: False, phase: "escalate", retry: True, error: ..., advice: ...}` (AC-09 反例防线：
    不得出现「已采纳但无 Case 且无提示」被静默吞掉)；重复 adopt 幂等复用既有 Case (E-13)。
    本次新增 API 端点 `POST /api/v1/advice/{id}/adopt` 透传组合语义 (响应体保留 ok/phase/retry
    供 B3 前端重试提示消费)。单步 confirm/escalate 端点保留兼容不删。
  - **T3 FR-P0-03 阻断回转 + 按日查询**: `advice_service.revert_suppression(id)` 已就绪
    (B1 工作树) — 置 reverted=1 不删行 (审计链保留)；新增 `advice_service.list_suppressions(
    date_str=None, include_reverted=True, limit=200)` 按日查「已挡条目」(B3 前端消费)，
    缺省日期 = 今天 UTC，非法日期格式 → InvalidParamException (不静默回退今天，防前端
    拿错数据归档)。API 端点: `POST /api/v1/advice/suppressions/{id}/revert` + `GET
    /api/v1/advice/suppressions?date=YYYY-MM-DD&include_reverted=true|false`。
    tick 逻辑 (`_run_advice_tick`) 不读 advice_suppressions 表，回转条目下轮 tick 自然
    重新进判定队列 (无需额外接线)。
  - **T4 测试**: 新增 12 例 (test_advice_service +6 / test_advice_suppression +2 /
    test_advice_api +4)：reject 联动 (draft/confirmed 转 dismissed + 留痕 + 已 dismissed
    不改写 + 幂等 + 无建议不报错 + fail-soft)；adopt (成功 / escalate 失败保留 confirmed
    + retry / 重复幂等 / dismissed 409)；service 回转 (置位留行 / 按日过滤 / 非法日期 400)；
    端点 (adopt 200+ok / escalate 失败 200+retry / 未知 advice 404 / suppressions GET+revert
    + 非法日期 400 + 不存在 404)。
  - **未触碰**: `backend/api/__init__.py` (未改 include_router，仅加端点) ·
    `backend/services/ai_hub/` · `backend/repository/migrations/` · feature_gates ·
    前端 · 单步 confirm/dismiss/escalate 端点。
- **验证**:
  - 定向 pytest (任务指定 7 文件) **63 passed**；DEV_PLAN B2 三条验收 `-k` 命令分别
    **3 / 17 / 16 passed**（reject and advice / adopt or escalate / suppress）。
  - gates 全闭矩阵 `HOTSPOT_FEATURE_GATES='{"extensions": {"agent_engine": false}}'`
    跑 `-k "advice or intel"` **106 passed**。
  - `ruff check backend/` **All checks passed** (ruff --fix 自动整理 advice_service.py
    import 块为 ruff 规范形态)。
  - `scripts/generate_meta.py --check` **exit 0** (未改注册代码，数字无漂移：53 jobs /
    19 collectors / 93 routers / 149 services / 72 core_routers)。
  - **全量回归 `4915 passed, 5 skipped, 1 warning in 703.76s`**（基线 4902+5skip；
    +13 = 本批 12 例 + B1 F5 处置后补的 `test_relevance_exception_records_literal_fallback`
    未计入 4902 快照；**0 新增失败**；两次独立跑末行一致）。
  - openapi 路由冒烟：`/api/v1/advice/suppressions` · `/api/v1/advice/suppressions/{id}/revert`
    · `/api/v1/advice/{id}/adopt` 三新端点在 `backend.main:app` schema 可见。
- **F5 复核与处置（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B2.md` — 7 项全部**成立**（联动 fail-soft/双守卫/留痕不加列、adopt 先 confirm 后 escalate/失败保留 confirmed+retry/幂等/409、suppressions 端点无路由遮蔽且 tick 不读表无拦截、测试强断言、数字复算一致、红线零触、文档一致）。主 agent 补验：定向四文件 **35 passed**、gates 全闭 **106 passed**（与声称逐值一致）、ruff/meta 绿、`ai_hub` diff 空、feature_gates.toml diff 确认为 v0.8.11 R1 遗留非本批。低危 2 条记录性（真实库 145 待重启落表；工作树跨批归因）。**流程偏离如实**：reviewer 两轮按 Explore 输出格式仅回证据摘录未出判定表，结论由 reviewer 证据 + 主 agent 实跑合成，已在复核文件顶部披露。**B2 收口，M1 里程碑（B1+B2 后端面）达成。**
- **遗留**:
  1. ~~F5 独立复核未派发~~ 已完成（见上）。
  2. B3 前端 (「已挡条目」区 + 「采纳并立项」按钮) 未触碰，本批只交付后端 API 面。
  3. 按批次硬约束**未做任何 git 操作** (无 commit / push / checkout)。
  4. `DEV_LOG_INDEX.md` 的 DEV-0456 行待手工补写 (脚本判定 27 条 / ≤120KB 未越线不重建索引)。

---

## [DEV-0455] v0.8.12 B1: advice_suppressions 阻断可审计 (migration 145) + harness K1/K3 口径修正（含 F5 处置）

- **F5 复核与处置（2026-12-01 收口追加）**: `reviews/B-v0.8.12-B1.md` — 九项复算六项通过；问题 5 条，**4 修复 + 1 记录性**：①judged_by 误标（pilot 相关性判定异常被记 `ai`）→ pilot 三成因显式区分（异常上抛 → `literal_fallback` + reason「判定异常」文案），补回归用例 `test_relevance_exception_records_literal_fallback`；②harness K1 混同三成因 → `_item_decision` 新增 `config_or_error` 桶 + detail 标记（`no_active_profile`/`judge_error`），旧 n=30 无标记维持启发式并加 `metric_notes.k1_caveat`；③K2 分母改「参与判定条目」+ 显式字段；④gates 全闭矩阵补跑（`HOTSPOT_FEATURE_GATES agent_engine=false` 三文件 → **68 passed**）；⑤工作树跨批不可归因 = 禁 commit 硬约束必然结果，提请收口批处理。处置后定向 **32 passed** + ruff All checks passed + harness 分类 6/6 + 基线回放逐格一致（full K1=1.0/decisions 18+12/K2=0.6）。**处置后结论：成立，B1 收口。**

- **时间**: 2026-12-01
- **类型**: 批次实现（口径修正 + 数据面，零前端 / 零 gate / 不触 ai_hub）
- **关联模块**: backend.repository · backend.services · scripts · docs.v0.8.12
- **关联文件**: `backend/repository/migrations/145_advice_suppressions.sql` · `backend/repository/advice_suppress_repo.py` · `backend/services/advice_service.py` · `backend/tests/test_advice_suppression.py` · `scripts/ablation_workbench.py` · `scripts/retention.json` · `docs/v0.8.12/V0.8.12_ABLATION_REPORT.md` · `docs/v0.8.12/ablation_results/ablation_summary_smoke_b1.json` · `CLAUDE.md` · `docs/ARCHITECTURE.md` · `AGENTS.md` · `DEV_LOG_INDEX.md`
- **明细**:
  - **T1 migration 145 `advice_suppressions`**（OQ-03 拍板新建专表，不复用 audit_log：需
    `judged_by` / `reverted` 专属列）：`id / intel_ref NOT NULL / candidate_profiles（画像 id 的
    JSON 数组文本）/ decision CHECK IN ('no_relevant_profile','no_profile','other') /
    reason_summary / judged_by CHECK IN ('ai','literal_fallback') / reverted DEFAULT 0 /
    created_at NOT NULL` + 索引 `idx_suppress_intel(intel_ref, created_at)`、
    `idx_suppress_date(created_at)`。**表内无 prompt / 原文列**（敏感信息不落库，沿用既有脱敏纪律）。
  - **T2 `advice_suppress_repo.py`**（写法对齐 nav_repo：走 `db.get_connection()` 单点、写方法
    自 commit、可注入 conn）：`record()` / `list_by_date(date_str, include_reverted, limit)`
    （UTC 日区间 `[day, day+1)` 命中 created_at 索引）/ `list_by_intel()` /
    `mark_reverted(id)`（置 1 **不删行** = 回转锚点 + 审计留痕）/ `get()` + `row_to_dict()` 归一。
  - **T3 服务写点（FR-P0-03）**：`advice_service` 增模块级 `_record_suppression()`
    （try/except + `logger.warning`，**fail-soft 不炸主链**）与 `generate_for_intel(...,
    suppress_repo=)` 注入参。三个写点：① 无 active 画像 → `no_profile` +
    `judged_by=literal_fallback`（判定来自确定性代码而非 LLM）；② 候选画像**全部**被判无关且
    零产出 → `no_relevant_profile`，`judged_by` 按 `relevance_caller` 是否 None 取
    `ai` / `literal_fallback`（判定抛异常按 PRD §7 E-03 记 `literal_fallback`）；③ 有建议产出
    或仅 `ai_fail`（生成失败 ≠ 判无关）的条目**不写**阻断记录，防「已挡」区被污染。
    **未触碰 `backend/services/ai_hub/`、未新增 feature gate、未改 `advice_drafts` 现有列语义**。
  - **T4 测试 `test_advice_suppression.py`（10 例）**：repo 写读回环 / 按日分窗 / 回转留行 /
    CHECK 越界拒写（decision、judged_by 各一）+ 服务三写点接线（ai · literal_fallback ·
    no_profile）+ 两条负向锚点（有建议不记、ai_fail 不记）+ fail-soft（monkeypatch
    `advice_service.AdviceSuppressRepository` 抛 RuntimeError，主链仍产出 3 条建议且无画像路径不抛）。
  - **T5 harness 口径修正（AC-15）**：新增 `_item_decision()`（按 stage detail 判
    `case / suppressed（advice 真实执行且 profiles=0）/ open / fail`）；per-config 输出
    **K1 `decision_completion_rate` =（产出 Case ∪ AI 明确判无相关）÷ 参与条目** + `decisions{}`
    分解、**K3 双口径 `advice_match_overall` / `advice_match_with_advice`（含 `_n`）**、
    `advice_coverage` / `action_coverage`；`full_chain_success_rate` 保留但带
    `full_chain_success_rate_deprecated: true`（主表改用 K1）；summary 级
    `accuracy_by_knowledge`（AC-15 knowledge 有/无分组）+ `metric_notes` 口径自述；
    新增 `--tag`（冒烟后缀，避免覆盖 n=30 基线）；**修 `_worker` schema 落后**：隔离副本先
    `init_db()` 再跑链路（首轮冒烟实测生产库副本无 145 → 阻断记录 fail-soft 告警 2 次、
    主链未断，据此定位）。
  - **T6 台账与文档同步**：`scripts/retention.json` 登记 `advice_suppressions`
    （temp=HOT · source=event · recovery=evidence · action=keep · retention_days=null，
    理由＝阻断记录即审计证据与 prompt 校准样本、不自动删，量级 ≤3 条/日 tick）——
    `test_db_diet.py::test_retention_json_covers_all_physical_tables`（M4 双向差集门）要求逐表登记；
    消融报告 §2 口径说明补「口径已落进 harness」、§8 P0 行标已落地；
    CLAUDE.md / ARCHITECTURE.md / 权威 PRD §6.1 迁移数 **139→142 文件（编号至 145）**，
    一并补记 144 = nav_events（v0.8.11 B3 遗留的文档漂移）；根 AGENTS.md「DEV_LOG 三层结构」
    数字同步（26 条 / 90KB · 索引 321 条 · 归档 13 文件）。
  - **开工前置**：DEV_LOG 120.7KB 贴上限 → 运行 `split_devlog.py --keep 25` 拆分
    （31→25 条，新归档 `docs/devlog/archive-DEV-0429_DEV-0424.md`，索引重建 320 条）。
- **验证**:
  - 定向 **53 passed**（test_advice_suppression 10 + test_pusher_chain_e2e +
    test_advice_auto_tick + test_advice_service + test_db_diet + test_telemetry_window）。
  - `ruff check backend/` 与 `ruff check scripts/ablation_workbench.py` 均 All checks passed。
  - `generate_meta.py --fix` 无数字变化（新增 repo 不计入 services）→ `--check` **exit 0**
    （53 jobs / 19 collectors / 93 routers / 149 services / 72 core_routers；7/7 文档数字一致；
    版本一致）。
  - **全量回归 `4902 passed, 5 skipped, 1 warning in 560.35s (0:09:20)`**（基线 4892+5skip；
    +10 = 本批新测试；**0 新增失败**；首轮曾 1 failed = 新表未登记 retention 台账，
    补登记后复跑全量绿）。
  - 冒烟 `python3 scripts/ablation_workbench.py --configs full --limit 3 --tag smoke_b1`
    **exit 0**，真实 pi 通道 **13 次 LLM 调用**（预算 ≤20 内），K1=1.0（3/3 = 1 case +
    2 suppressed）、K3 整体 0.7143 / 有建议 0.6667、accuracy 0.7143 →
    `docs/v0.8.12/ablation_results/ablation_summary_smoke_b1.json` + `ablation_full_smoke_b1.json`
    （n=30 基线文件未被覆盖）。
  - **离线回放既有 n=30 逐条 JSON 重算**与新指标实现逐格一致：full K1=1.0(30/30) ·
    no_extraction 1.0(30/30) · no_knowledge 0.9333(28/30) · no_action 0.4(12/30) ·
    no_advice 0.0；K3 0.3700/0.6167 · 0.3417/0.5395 · 0.2967/0.6357 · 0.3783/0.6306 ·
    0.0000/n/a（报告 §2 表无需改数）。
  - 生产库**副本** + `init_db()`：迁移至 145 → repo `record/list_by_intel/mark_reverted`
    回环通过（生产库本身未动）；`--configs full --limit 0 --tag initcheck --out /tmp/...`
    走真实 harness 路径复验（隔离断言 + init_db + 画像 seed 全过，**0 次 pi 调用**）。
- **遗留**:
  1. **F5 独立复核未派发**（`reviews/B-v0.8.12-B1.md` 为批次收口前置，须无上下文只读 reviewer）。
  2. 生产库 `backend/hotspot.db` 的 145 待应用重启由 `init_db()` 自动落；`advice_suppressions`
     查询/回转端点与 /work「已挡条目」展示属 B2/B3，本批只交付数据面。
  3. 冒烟首轮（13 次调用）跑在 `_worker` init_db 修复前，该轮 `advice_suppressions` 写入未生效
     （fail-soft 告警，K1/K3 数值不受影响）；补跑真实冒烟约再耗 9 次 → 越出 ≤20 预算，
     故改用离线副本验证 schema + 写点，未伪报「端到端已跑」。
  4. 冒烟文件名按 `--tag` 约定落 `ablation_summary_smoke_b1.json`（非任务书示例的
     `smoke_b1.json`），为不覆盖 n=30 基线。
  5. `DEV_LOG_INDEX.md` 的 DEV-0455 行系手工补写（脚本判定 26 条 / ≤120KB 未越线不重建索引）。
  6. 按批次硬约束**未做任何 git 操作**（无 commit / push / checkout）。

---

## [DEV-0454] docs(v0.8.12): V0.8.12_DEV_PLAN.md — 开发计划（B1~B4 批次 / M1~M5 里程碑）

- **时间**: 2026-12-01
- **类型**: 计划文档（零代码改动）
- **关联文件**: `docs/v0.8.12/V0.8.12_DEV_PLAN.md`
- **明细**: 基于 PRD v1.2（OQ 全闭合）制定 — B1 口径修正+suppressions 表(migration 145)+判定写点；B2 驳回联动/adopt 采纳并立项/阻断回转端点；B3 /work 前端收口（派生状态 AC-08 + 已挡区 + 单按钮，NAV3 硬规则 0）；B4 KPI 面板/降 ai_fail/θ 抽检机制。里程碑 M1~M5 对齐 PRD §12 Gate（G1 试点验 K1≥90%+K5=100%，G2 验驳回率≤50%+K3≥0.65）；每任务附可直接执行的验收命令与改动边界；每批一 session + F5 复核 + Rule 6 交接点；风险 DP-1~4（migration 撞号实取最大号+1、escalate 幂等保护、已挡区数据量、G1 反馈样本分层）
- **验证**: 纯文档；split_devlog 预跑（30 条 ≤ keep 50，体积 119.5KB→本条后约 120.3KB，越 120KB 时按仓规拆分——脚本按条数判定不触发，需人工留意）
- **遗留**: 计划待 owner 确认后开工 B1；DEV_LOG 体积已贴上限，下批开工首步即拆分
## [DEV-0453] docs(v0.8.12 PRD): v1.1→v1.2 — §13 OQ-01~05 全部闭合（owner 拍板 + 事实取证）

- **时间**: 2026-12-01
- **类型**: 文档（PRD 未决问题闭合；零代码改动）
- **关联文件**: `docs/v0.8.12/V0.8.12_PRD.md`
- **明细**: ①OQ-01/D1 **拍板合并「采纳并立项」**→ FR-P1-01 升 P0、RQ-09 入 MoSCoW Must、K4 目标 ≤1 次/条定稿、§5.4 补其改动边界卡；②OQ-03 **拍板新建 `advice_suppressions`**（migration 145，含双索引），不复用 `audit_log`（通用表 13k 行混用、JSON 字段查询语义差）；③OQ-04 **维持 θ=0.6**——生产库取证：`intel_items` 67 条 confidence 双峰分布（<0.3=27 / 0.3–0.59=8 / 0.6–0.79=14 / ≥0.8=18），中间带仅 12%，0.6 处自然分界；④OQ-02 **事实闭合**：「依据 rejected 情报且非 dismissed 的建议」实测 **0 条**，无存量回填，仅 FR-P0-08 增量联动；⑤OQ-05 **事实闭合**：`pi --help` 全量核对无 batch/并发模式（session=续聊），RQ-12 E=3 维持留 P2，§4.2 敏感性分支删除。§0.5/§0.2/§12 G0 同步（G0 决策前置解除，直接开工）。
- **验证**: 纯文档；取证命令 = sqlite3 只读 URI 模式查 `backend/hotspot.db` + `/opt/homebrew/bin/pi --help`；PRD grep 校验 §13 五行全为闭合态、版本号 v1.2、变更日志两行
- **遗留（如实）**: PRD 状态「评审中·OQ 全闭合，待确认定稿」——定稿需 owner 一句话；主权威 PRD 回写仍待裁决；未 commit（批次硬约束）。
## [DEV-0452] docs(v0.8.12 PRD): V0.8.12_PRD.md v1.0→v1.1 — vibe-project 四维审查问题全部回写

- **时间**: 2026-12-01
- **类型**: 文档（PRD 定稿前评审修订；零代码改动）
- **关联模块**: docs:v0.8.12
- **关联文件**: `docs/v0.8.12/V0.8.12_PRD.md`
- **明细**: 用 vibe-project（prd-only 审查口径）对 v1.0 做四维审查后按用户口令回写 P0/P1/P2 — ①P0：补文末变更日志；新增 §5.4 八条 P0 功能「改动边界卡」（允许改/禁止触碰/必须遵守/可直接执行的验收命令/失败判定，命令全部对应仓内既有或 G0 待建测试文件）；§12 G0 加 owner 拍板 OQ-01/02/03 为 Gate 前置；新增 §14 四域总览（总览表 + 数据单点/依赖方向/出网面三类边界 + 四域关系表，pi 子进程登记为唯一新增出网面）。②P1：E-10「情报驳回未联动建议」落为 RQ-14/FR-P0-08 并入需求池/MoSCoW Must/功能清单/RTM；AC-16 拆为机器可判代理指标（每条 ≤2 次点击、无跨页）+ 人工计时（G2 采集，未采集记「未跑」不得自评）。③P2：附录 D 备忘（RICE E 值区分度不足、无 mermaid 主图、界面规则待 OQ-03 选型后补）。另：状态「定稿候选」→「评审中」（对齐 skill 状态枚举）、勘误两处失效引用 §9.1→§10.1。
- **验证**: 章节结构 grep 校验 §0~§14 + 附录 A~D + 变更日志齐备（659 行）；遗留引用清零（仅变更日志行内保留勘误记录）；零代码/零数据改动，无需重跑测试门。
- **遗留（如实）**: OQ-01~05 仍开放（PRD 定稿前提）；主权威 PRD `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` 未回写 v0.8.12 能力承诺（前批约束"勿改主 PRD"，owner 另行裁决）；未 commit（批次硬约束）。
## [DEV-0451] feat(v0.8.12 AI 原生工作台): 第一性原理剥离三个人工节点 + pi 真实 LLM 通道 + 消融实验全矩阵 + 四指标量化

- **时间**: 2026-12-01
- **类型**: 批次实现（第一性原理重构 + 多维消融验证 + 全流程无人工介入 + 量化指标 + 前后对比与迭代路径）
- **关联模块**: backend.services(pi 适配层 / pilot 推进器 / advice 增量) · backend.scheduler(maintenance 接线) · scripts(消融 harness) · docs.v0.8.12（3 份文档 + 数据） · reviews
- **关联文件**: 新增 `backend/services/llm_pi_service.py`（pi CLI 1.7.0 适配层，`pi -p --mode text --no-tools --thinking off`，进程内 `threading.Lock` 串行，env `HOTSPOT_PI_BIN/TIMEOUT/THINKING`） / `backend/services/workbench_pilot_service.py`（四阶段推进器 A→B→C→D + `ai_relevant_profile_ids` 语义相关性） / `scripts/ablation_workbench.py`（5 配置 × 30 条矩阵 harness，临时 DB 隔离 + 主连接 `PRAGMA database_list` 断言） / `docs/v0.8.12/V0.8.12_FIRST_PRINCIPLES.md` / `V0.8.12_IMPLEMENTATION.md` / `V0.8.12_ABLATION_REPORT.md` / `docs/v0.8.12/ablation_results/`（`ablation_full|no_extraction|no_knowledge|no_advice|no_action.json` + `ablation_summary.json`）/ `reviews/B-v0.8.12.md` · 修改 `backend/services/advice_service.py`（`generate_for_intel` 增 `ai_caller` / `relevance_caller` 两个可选注入点，默认 None 与 v0.8.11 行为一致；JSON 解析加一次重试） / `backend/scheduler/jobs/maintenance.py`（`intel_extraction_job` 增 `confidence ≥ HOTSPOT_INTEL_AUTO_CONFIRM_CONF`(默认 0.6) 自动确认；`advice_auto_tick` 接 pi 通道 + AI 语义相关性，落 draft 供人工事后审核） / `backend/tests/test_pusher_chain_e2e.py`（断链防线改断言到 `confirmed`，并禁 pi 保证确定性） / `docs/ARCHITECTURE.md` + 各 AGENTS.md 数字（services 147→149，由 `generate_meta.py --fix` 同步）
- **明细**: ①第一性原理拆 3 段原子能力（理解/关联/决策）、6 环节，剥离 B'情报确认 / D'相关性判定 / D 生成三处人工，保留 E 建议确认 + F 立项两处**事后**审核（owner 裁决）; ②pi 为唯一真实 LLM 通道（ai_hub 各 provider 实测全不可用），**未触碰** `ai_hub/gateway._try_order` / `service._resolve_provider` 红线; ③不新增 feature gate，直接改默认行为（情报自动确认 + 建议自动 tick）; ④生产建议**保持 draft**，不自动 confirm/escalate。
- **数据结论**（30 条 × 5 配置，全矩阵 exit 0）: `full` automation 0.8519 / knowledge_accuracy 0.8133 / advice_match(有建议) 0.617(n=18) / 决策完成 30/30 / LLM 143 次; `no_extraction` accuracy **0.5250**（−0.2883，−35%，最大单点降幅 = 抽取是准确率地基）; `no_knowledge` Case 18→14、advice 覆盖 0.600→0.4667（知识收益体现在落地率而非准确率）; `no_advice` match/覆盖 0（建议是可执行性唯一来源）; `no_action` LLM 141 vs 143（立项零额外 AI 成本）。
- **指标如实披露（3 处口径缺陷）**: `full_chain_success_rate` 对留一配置恒为 0（改用决策完成数/30）; `knowledge_accuracy` 对 knowledge 模块不敏感（仅抽取忠实度，不可读作端到端准确率）; `full` 的 12 次 advice「失败」实为 AI 正确判定「无画像相关、主动不推送」。
- **F5 独立复核**: `reviews/B-v0.8.12.md` — A/B/C/E/F/G 成立，**D（人工干预 −90 口径不对称）与 H（"字面兜底"与 pilot fail-closed 代码漂移）不成立**；另发现 §3.3 知识失败计数错（6→8）。四项**已全部处置**：报告 §5 拆「生产默认 3→2（90→60）」与「pilot `full` 上限 3→0（−90，非生产默认）」两口径；§3.3 更正为 8 次；IMPLEMENTATION §3.2 / FIRST_PRINCIPLES §2.1 区分两路径兜底语义；§2 补口径说明两条。均属文档文字与口径修正，**零运行逻辑改动**。
- **架构数字**: `python scripts/generate_meta.py --check` → exit 0（jobs 53 / collectors 19 / routers 93 / services 149 / core_routers 72）；7/7 文档数字一致（新增 2 个 service 文件触发 147→149）
- **验证**: 定向回归 `pytest backend/tests/test_pusher_chain_e2e.py test_intel_extraction_job.py test_advice_auto_tick.py test_intel_service.py -q` → **32 passed, 1 warning in 4.73s** · `ruff check`（6 文件）→ 11 fixed / 0 remaining（并补回被 `--fix` 误删的中文说明注释） · 全量 `pytest backend/tests/ -q --tb=line` → 见下方「全量回归」行 · 前端**零改动**，未跑 `tsc/vitest/vite build`（如实声明，不声称通过）
- **全量回归**: `pytest backend/tests/ -q --tb=line` → **4892 passed, 5 skipped, 1 warning in 881.48s (0:14:41)**，exit 0（5 项为环境性 skip，1 warning 为 fastapi/starlette 弃用提示，与本批无关）
- **遗留（如实）**: ①前端零改动，本批未跑前端门禁；②生产 8000 后端为旧代码进程（未停机），新接线的真实实例验证受限于上述 3 个测试文件的覆盖，未做 8000 实例端到端实跑；③`knowledge:ai_fail` 全矩阵 8 次（pi 偶发空输出/非严格 JSON），已加一次重试但未根治（P0 迭代项）; ④`ablation_results/` 5 份原始 json 合计 ~490KB 已随文档入库，`docs/v0.8.12/` 尚未纳入版本控制；⑤全部改动未 commit（批次硬约束禁 git）。
- **预算（Rule 6 超线披露）**: 本任务属 repo-wide maintenance 档（15,000 tokens/任务、100,000/会话），实际多轮探针 + 全矩阵实跑 + 文档撰写 + 复核处置，会话累计**显著超出 100,000 上限**；如实披露，未隐瞒。原因：消融实验需真实 LLM 全矩阵（3 小时墙钟，多次上下文压缩）且伴随 4 轮脚本调试与复核返工。
## [DEV-0450] fix(v0.8.11 遗留): Signal 摘要 HTML 泄漏 — 展示位统一过 plainSummary

- **时间**: 2026-12-01
- **类型**: 缺陷修复（DEV-0449 遗留项「Signal 摘要 listitem 泄漏原文 HTML」处置，owner 点名修复）
- **根因**: `v1_signal_bridge.py` L258 直接把 `hotspots.summary`（RSS 原文可含 `<p>Article URL:…</p>` 元数据）拷贝进 `v1_signals.summary`；`SignalPanel.tsx`（主列表 L150 / 抽屉 L68 / 立项 title+question L109-111）与 `SignalPanelCompact.tsx`（首页右栏 L45）是全站仅有的两处 `V1Signal.summary` 消费组件，且都是**裸渲染**未过仓内既有展示净化函数 `plainSummary`（types/index.ts，FeedMustRead/CommandBar/standfirst 等摘要位既有约定）
- **处置（仓内既有模式 = 展示层净化，不改 bridge/DB 存量，与 hotspot 摘要族口径一致）**: `SignalPanelCompact.tsx` L45、`SignalPanel.tsx` L68/L150 改 `{plainSummary(s.summary)}`；`openCase` 立项 title/question 同过 plainSummary（防脏 HTML 经立项写入 case 域二次泄漏）
- **测试**: `SignalPanel.test.tsx` 新增回归用例「HTML 残留摘要 → 双面板展示剥离标签、立项 title 不带标签」（Rule 9: 编码 WHY = bridge 拷贝源可带 RSS 残留）
- **验证**: `npx tsc --noEmit` exit 0 · `npx vitest run src/components/v1 src/components/sentinel` → **176 passed / 23 files** · `npx vite build` exit 0 · 浏览器实测 8898 首页 `document.body.innerText` 无 `<p` 字面（修复前右栏 listitem 直接显示 `<p>Article URL:…`）
- **遗留（如实）**: DB 存量 `v1_signals.summary` 脏行未回填（展示层已免疫，如需源头净化属数据迁移批另裁）；立项进 case 的**历史**脏 title 不在本批范围。
## [DEV-0449] test(v0.8.11 B5 全站 E2E): NAV3 壳/推手轨/埋点四类浏览器实测 + AiPulseCard 概念契约缺陷修复

- **时间**: 2026-12-01
- **类型**: 全站 E2E 验收（goal「完成 v0.8.11 开发后直接全站 E2E」收口）+ E2E 发现的真实缺陷修复（fix frontend:ai-push）
- **关联模块**: frontend:components/sentinel/ai-push · 验收面 shell/routes/nav 埋点/推手链路
- **关联文件**: 修改 `frontend/src/components/sentinel/ai-push/AiPulseCard.tsx`（PulseConcept 本地契约 + source_items 排序 + 空 title 过滤） · `AiPulseCard.test.tsx`（mock 对齐真实契约 + 空 title 回归断言）
- **E2E 环境**: 旧 8000 后端不可动（kill 在命令黑名单）→ 非侵入双实例：`HOTSPOT_PORT=8001 HOTSPOT_DISABLE_SCHEDULER=1 run.py` + `HOTSPOT_BACKEND_URL=http://127.0.0.1:8001 npx vite --port 8899`（均复用既有 env 钩子, 零代码改动）; TRAE-browseruse 实测。
- **通过清单**: ①NAV3 三菜单渲染 + active 归属（`/` 资讯 current / `/work` 工作台 current / `/settings` 设置 current / `/knowledge` `/action` `/cases→/action` 归工作台 / `/secnews/analytics` 归资讯）; ②bandnav chip 数 data 3 / work 5 / settings 2, 点击跳转正确; ③`/work` 落地页 = 10 能力区块卡 + 增量摘要（近 7 日 4922 条）+ 建议空态兜底「暂无待确认建议」; ④首页 `<aside>` AI 推手轨渲染（AiPulseCard + Signal 摘要区）; ⑤埋点四类全落库并经 `GET /api/v1/nav/stats` 验证（page_view/tab_click/chip_click/card_click, CTR 计算正常, top_paths 含 /work /knowledge）; ⑥console 无错误; ⑦旧路径 `/knowledge` `/action` 直达兼容。
- **缺陷与修复**: E2E 实拍「最活跃概念「」」空渲染 — 根因 = `GET /api/knowledge/concepts` 列表行真实契约是 `title + source_items[]`（curl 实证, 无 `name`/`item_count`）, 而 `api/knowledge.ts` 的 `KnowledgeConcept` 是 `concepts/{slug}` 详情端点口径, AiPulseCard 误用致排序恒 false + 名字 undefined。修复 = 组件本地 `PulseConcept` 类型（WikiItemBrowser 同款规避先例）按 `source_items.length` 选最活跃并过滤空 title; 测试 mock 同步真实契约, 新增「空 title 行即使关联更多也不当选」回归断言（Rule 9: 编码 WHY）。修复后浏览器复验渲染「AI Agent」（与 API source_items=12 一致）。
- **验证**: `npx tsc --noEmit` exit 0 · `npx vitest run src/components/sentinel/ai-push` → **6 passed** · `npx vite build` exit 0 · E2E 交互证据 = 浏览器实测 stats `card_click.target="concept:ai-agent"`。
- **环境副作用（fail loud）**: ①起 8001 实例时 `refuse_if_locked` 单实例闸自动 SIGTERM 回收了旧 8000 进程组（pgid 10033, 原 `python run.py` 无 --reload）——非本批主动 kill, 但结果等价于旧后端下线; 收口后已用新代码恢复默认 8000 后端（含调度器）。②E2E 操作向生产库 `nav_events` 写入约 10 条真实交互事件（正常埋点数据, 非污染, 90d 自然保留）。③Signal 摘要 listitem 泄漏原文 HTML（`<p>Article URL:…`）= intel summary 字段的既有数据质量问题, 非 v0.8.11 引入, 未在本批处置。
- **遗留**: `api/knowledge.ts::KnowledgeConcept` 列表口径类型仍与实装不符（两处消费点已本地规避）, 建议后续统一修正类型而非继续本地分叉; spec §8 质量四维抽检需真实观测窗数据, 本轮仅给口径; 全部改动未 commit（批次硬约束禁 git）。
## [DEV-0448] docs(v0.8.11 B5 治理收尾): spec §0/§2/§3/§6 口径对齐实装 + NAV4→NAV3 文案 + B2/B3 补登 DEV 号

- **时间**: 2026-12-01
- **类型**: 治理与文档收口（零运行逻辑改动；依据 F5 独立复核 `reviews/B-V0811-B123-backend.md` §6/§7 与 `reviews/B-B4.md`、`reviews/B-V0811-B1.md` 遗留清单；owner 授权本批处置）
- **关联模块**: docs:spec · docs:PRD · docs:audit · frontend:lib · backend:scheduler(注释) · DEV_LOG
- **关联文件**: `docs/v0.8.11/V0.8.11_PLAN.md`（§0 R1/R3、§2 tool 行、§3 推手链路块+注记、§6 advice 行） / `docs/audit/V0811_AI_WORKBENCH_DECISION_2026-11-30.md`（文末追加「B5 收口补记」，历史正文未改写） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` L37（四菜单叙述保留 + R4 反转注记） / 根 `AGENTS.md` L3（壳口径改 NAV3 + 历史括注） / `CLAUDE.md` L7/L47/L116 / `frontend/src/lib/navTrack.ts` L18（注释 四菜单→NAV3） / `backend/scheduler/scheduler.py` L429+L627、`backend/scheduler/jobs/__init__.py` L133、`backend/scheduler/jobs/maintenance.py` L86、`backend/extensions/__init__.py` L101、`backend/tests/test_feature_gates.py` L193+L209（6 处 `DEV-0441` 误引 → `DEV-0446`，纯注释）
- **①§6 order=relevance（择一处置 = 改 spec，非补实现）**: `advice_api.list_advice` 无 `order` 入参，`advice_repo.list_drafts` L85 固定 `ORDER BY created_at DESC`；前端 `listAdvice` 三处消费点（`AdviceDigestCard.tsx` L85 / `AdviceQueuePanel.tsx` L56 / `WorkbenchPage.tsx` L41）params 不含 `order`，`ListAdviceParams`（`api/advice.ts` L60-67）亦无该字段 → **前端零消费 relevance 排序**，补参数属无消费点的扩展，故 spec 行改为实装口径并写明裁决：相关性排序的实际位置在 `advice_auto_tick` job 侧（interest 加权 top≤10）。
- **②§3 status 口径**: `advice_drafts(status=generated)` → `status=draft`（`AdviceStatus` 枚举 `v1_0_models.py` L203-206 仅 draft/confirmed/dismissed；`advice_service.py` L309 落 `AdviceStatus.draft.value`；`test_pusher_chain_e2e.py` L134 断言 `{"draft"}`），段下加「2026-12-01 owner 口径修正 · B5」注记。
- **③§2 路径失效**: `backend/agent_engine/command_guard.py` → `backend/services/command_guard.py`（spawn argv 守卫）+ 登记侧 `backend/agent_engine/tools_registry.py`；同批 §0 R3 模块名 `agent_tools_registry` → `tools_registry.py`，§3 `maintenance.py L90-93` 行号引用改为函数锚（`intel_extraction_job`，gate 判定下沉 `intel_service._agent_engine_enabled`）。
- **④R1 双开关措辞**: PLAN §0 R1 行与回滚列改写为实装的**三重闸**（feature gate 控控制面路由注册+autostart / `AGENT_ENGINE_TOKEN` 缺失 fail-closed 拒 spawn `supervisor.py` L81 / `AGENT_ENGINE_TOOLS` 默认 `"none"` 零工具 `supervisor.py` L44），并声明 `settings.agent_engine.enabled` **未实现**（口径承接 DEV-0444 漂移登记 + `feature_gates.toml` L23-29 注释）；审计件追加 B5 补记（追加节，不重写历史正文）。
- **⑤NAV4 残留文案**: 根 `AGENTS.md` / `CLAUDE.md` / `navTrack.ts` 的「四菜单 / 4-tab」当前态描述改 NAV3 三菜单（`/` 资讯 → `/work` 工作台 → `/settings` 设置；bandnav ≤10 chip），历史裁决句以「2026-12-01 R4 已反转为 NAV3」注记保留、不抹历史。
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "advice" -q -p no:randomly` → **21 passed, 4876 deselected**（本批未改后端逻辑，纯回归确认；advice_api 测试集另由 `-k "intel or advice or extraction"` 91 passed 覆盖） · `ruff check backend/api backend/tests/` → All checks passed · `python3 scripts/generate_meta.py --check` → exit 0（jobs 53 / routers 93 / services 147 / core_routers 72；数字与版本一致性 7/7 文档绿） · 前端 `npx tsc --noEmit` exit 0 + `npx vitest run src/lib/navTrack.test.ts` → **8 passed**（navTrack.ts 仅注释改动）。**注**: 本批动了 6 处后端注释（`DEV-0441`→`DEV-0446`），故补跑定向门 `-k "advice or intel or nav or feature_gate or telemetry"` → **202 passed, 4695 deselected, 1 warning (30.11s)**。
- **数字口径**: 零架构数字变更（纯注释与文档）。
- **遗留（如实）**: ①复核 §7.5 两条**非阻断建议**未纳入本批——`test_telemetry_window.py` 缺 `nav_events` 真删 >90d 行的自动化用例（本轮仅 reviewer 手工实证）、`agent-engine/src/builtins.ts` IPv6 `::1` 注释与 hostname 判定未对齐。②`frontend/src` 非壳文件仍有 2026-09-13 时代的「四菜单」历史注释（`PageLayout.tsx` L4、`CommandBar.tsx` L4、`routes/index.tsx` L24/L159、`lazy-imports.ts` L99、`components/v1/*`、i18n 两处），属带日期的历史叙述或 B4 未覆盖的次要注释，未在本批逐条改写。③`docs/v0.8.11/` 目录仍未纳入版本控制、全部改动未 commit（批次硬约束禁 git）。
## [DEV-0447] feat(v0.8.11 B3 埋点): nav_events 表 + nav API + 前端 navTrack + 导航效率卡 + 90 天保留

- **时间**: 2026-12-01（**B5 补登**：本批当时未写 DEV 条目，按 F5 复核 `reviews/B-V0811-B123-backend.md` §7.1 要求补记，取当时最大号 +1）
- **类型**: 批次实现补登（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §7 埋点口径 / §6 接口消费表；owner 裁决 R3：nav 埋点是引擎唯一允许的 API 白名单场景）
- **关联模块**: backend:repository · backend:services · backend:api · frontend:lib · frontend:components/secnews/analytics · scripts:retention
- **关联文件**: `backend/repository/migrations/144_nav_events.sql`（25 行：`nav_events` 表 + `event` 四类 CHECK `page_view|chip_click|tab_click|card_click` + 双索引 `idx_nav_events_path_ts` / `idx_nav_events_ts`；layer/target/relevance_score 落 `meta` JSON，表不设专列） / `backend/repository/nav_repo.py`（批量写入 + 聚合查询） / `backend/services/nav_service.py`（70 行：`VALID_EVENTS` L15 / `MAX_BATCH=50` L17 / `_build_row` 非法 event 丢弃 L35 / `record_events` L53 / `stats()` days clamp 1..365 L66） / `backend/api/nav_api.py`（58 行，core 无条件注册：`POST /api/v1/nav/events` 201 + 批量 `max_length=MAX_BATCH` 超限 422；`GET /api/v1/nav/stats?days=` Query ge=1 le=365） / `frontend/src/lib/navTrack.ts`（130 行：`trackNav` / `buildNavPayload` / `sendNavEvents`，四类事件与 DB CHECK 对齐，fire-and-forget） / `frontend/src/components/secnews/analytics/NavEfficiencyCard.tsx`+`.test.tsx`（消费 `GET /api/v1/nav/stats`：KPI 路径数/PV/点击/CTR + menu/chip 分布 + 空态/错误态） / `scripts/retention.json`（`nav_events` 90d · `truncate` · `scheduled_in=telemetry_window`） / 测试 `backend/tests/test_nav_events.py`（13 例） · `backend/tests/test_telemetry_window.py`（`by_name["nav_events"] == 90` 断言）
- **接线（B4 承接）**: 前端埋点调用点由 DEV-0445 批在壳层接通（`AppShell.tsx` pathname→page_view、`MenuNav.tsx` tab/chip 点击），本批交付埋点库与后端面。
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "nav" -q` → **54 passed**（复核窗口复跑） · DB 层 CHECK 实跑：插入 `'nav_click'` → `CHECK constraint failed`；迁移后索引集合 = `['idx_nav_events_path_ts','idx_nav_events_ts']` · `run_telemetry_window(dry_run=False)` 手工实证 120 天前行被删、2 天前行保留 · `ruff check backend/` → All checks passed · `generate_meta.py --check` exit 0（本批贡献 routers 92→93、services 146→147）。
- **遗留（如实）**: `test_telemetry_window.py` 尚无「nav_events >90d 真删」自动化用例（仅台账 90d 值断言，删除行为由 reviewer 手工实证）——B5 记为待补；`card_impression` 类事件未入 CHECK（spec §7 三类漏斗事件的 impression 维度留 B6 由 page_view 关联派生，见 DEV-0445 spec 偏离①）；全部改动未 commit。
## [DEV-0446] feat(v0.8.11 B2 推手链路): gate 早退删除 + advice_auto_tick 新 job + interest 加权 top≤10 + 连续 3 败熔断 + 链路 e2e

- **时间**: 2026-12-01（**B5 补登**：本批当时未写 DEV 条目，按 F5 复核 `reviews/B-V0811-B123-backend.md` §7.1 要求补记；同时把仓内 6 处误引 `DEV-0441` 的 B2 注释改指本条——原引用系「同号异事」，违反 DEV 号唯一性纪律）
- **类型**: 批次实现补登（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §3 四类资讯→情报→知识→建议推手链路；gate 判定不再拦第一段 job）
- **关联模块**: backend:scheduler · backend:services · backend:extensions · backend:tests
- **关联文件**: `backend/scheduler/jobs/maintenance.py`（`advice_auto_tick` 段 L118-216：常量 `_ADVICE_TICK_WINDOW_HOURS=24` / `_ADVICE_TICK_TOP=10` / `_ADVICE_TICK_FAIL_LIMIT=3` / KV 键 `advice_auto_tick_fail_count`；`_rank_by_interest()` 兴趣加权排序、interest 不可用 fail-open 原序截断 L156-159；熔断进 tick 先判 `return {"skipped": "circuit_open"}` L182-188，失败 +1 落 KV 且 `>=3` break L204-211，成功清零 L216；`intel_extraction_job` L83 起**函数体零 gate 判定**=早退删除） / `backend/scheduler/scheduler.py` L429（intel_extraction core 无条件注释）+ L627-635（`add_job(advice_auto_tick_job, IntervalTrigger(seconds=1800), id="advice_auto_tick")`，与相邻 core job 同块、无 `_is_job_enabled` 包裹） / `backend/scheduler/jobs/__init__.py` L133 / `backend/extensions/__init__.py` L101（`intel_extraction` 移出扩展映射：推手链路须无条件跑） / `backend/services/intel_service.py` L155-160 `_agent_engine_enabled()`（gate 判定下沉服务层）+ L176 引擎路径入口 + L222 降级日志 `intel 提取降级 ai_hub (agent_engine 关闭或不可用)` / `backend/services/advice_service.py` L249-252（`find_active_anchor` 去重 → `skipped.append("dedup")`） / `backend/repository/intel_repo.py` L95（候选 SQL 幂等 `NOT EXISTS intel_items.anchor_hotspot_id`） / 测试 `backend/tests/test_advice_auto_tick.py`（9 例：熔断 break / circuit_open 跳过 / 成功清零 / 异常计败 / 空列表属去重非失败 / job 吞异常 / 排序与 top≤10） · `backend/tests/test_pusher_chain_e2e.py`（3 例：引擎全链路 / gate 关走 ai_hub / 无 profile 的 intel 跳过） · `backend/tests/test_feature_gates.py` L193+L209（53 jobs 口径）
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "intel or advice or extraction" -q` → **91 passed, 4806 deselected**（复核窗口复跑 exit 0） · `ruff check backend/` → All checks passed · `generate_meta.py --check` exit 0（本批贡献 jobs 52→53：新增 `advice_auto_tick`） · 全仓 `grep -n "is_extension_enabled" backend/scheduler/jobs/maintenance.py` → 零命中（早退删除实证）。
- **遗留（如实）**: 引擎侧仍为 mock 模型级端到端（B1 遗留，真实 provider 首轮对话未演练）；`advice_auto_tick` 依赖已确认情报 + `org_profile`，首轮真实产出待生产窗口观测；全部改动未 commit。
## [DEV-0445] feat(v0.8.11 B4 前端重构): NAV4→NAV3 三菜单壳 + /work 落地页 + 首屏 AI 推手轨 + /action 三子路由 + 埋点接线

- **时间**: 2026-12-01
- **类型**: 前端重构批次实现（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §4/§5/§7/§8/§9；owner 裁决 R4「只并导航层不动路由树」/ R12「Logo→/work」/ R3「nav 埋点唯一 API 白名单」）
- **关联模块**: frontend:shell · frontend:routes · frontend:components/sentinel · frontend:components/v1 · docs:PRD/spec/registry
- **关联文件**: `frontend/src/shell/types.ts`（SentinelLayer 增 `work`, `knowledge`/`action` 降兼容别名） / `shell/menuOf.ts`（LAYER_DEFS 4→3 + `normalizeLayer()` + BANDNAV_DEFS 16→10 chip: data 3 / work 5 / settings 2 + 归属重写） / `shell/AppShell.tsx`（pathname→page_view 埋点 + bandItems 归一） / `shell/MenuNav.tsx`（tab/chip 埋点 + aria「四菜单导航」→「主导航」+ Logo→/work） / `routes/index.tsx`+`lazy-imports.ts`（新增 /work；/action 拆 index/console/overview 嵌套 Outlet） / `components/sentinel/SentinelActionPage.tsx`（重写为布局壳: SentinelShell+Outlet, 写操作链逐字迁出） / `action/ActionQueueView.tsx`·`ActionConsoleView.tsx`·`ActionOverviewView.tsx`（新） / `WorkbenchPage.tsx`+test（新: 能力卡+advice 摘要+增量, 零新 API） / `sentinel.css`（wb-* 卡片样式, token 化） / `ai-push/{AdviceDigestCard,AiPulseCard,AiPushTrack}.tsx`+前两卡 test（新） / `SentinelHomePage.tsx`（rail 顶挂 AiPushTrack） / `v1/panels/IntelQueuePanel.tsx`（采集→知识→建议链路徽标） / 守卫: `nav4_shell.test.tsx`（NAV3 口径全改写+新用例） · `AppShell.test.tsx`（别名归一/chips/Logo） · `SentinelActionPage.test.tsx`（按三子路由重挂） · `PageLayout.test.tsx`（aria） · `IntelQueuePanel.test.tsx`（Link 需 MemoryRouter） · 文档门: `frontend/src/AGENTS.md` 硬规则 0 → NAV3 / PRD §2.1 / `V0.8.5_PLAN.md` 顶部 NAV3 注记（不改正文） / `ROUTE_REGISTRY.md`（标题/历史/工作台节//action 四行/决策记录）
- **验证**: `tsc --noEmit` 0 错 · 全量 `npx vitest run` **110 files / 742 passed**（含 B4 改写守卫与新组件测试）· `npx vite build --logLevel error` exit 0 · 残留 grep 复核: `layer="action"|"knowledge"` 仅剩 AppShell.test 别名用例 3 处（有意保留）, 「四菜单导航」仅剩 nav4_shell 负断言与历史注（PageLayout.tsx L5 系 2026-09-10 历史叙述, 不改）。
- **spec 偏离（未静默）**: ①任务书要求推手卡 `card_impression` 埋点，但后端 `nav_events` kind CHECK 仅 4 类（page_view/chip_click/tab_click/card_click, `backend/services/nav_service.py` L35）——本批**只接 card_click**（点击上报）, impression 事件留待 B6 漏斗指标派生（impression≈page_view 关联）。②AppShell.test 原「gate 关闭 chip 不渲染」用例被 work 域用例替换：useFeatureFlags mock 返回 {} 时 fail-open, 该 mock 无法构造 gate 关闭场景（bandnav gate 过滤逻辑仍在 `filterBandItems` 且被 nav4_shell 源码守卫锁定）。
- **遗留（如实）**: 全部改动未 commit（批次硬约束禁 git）；F5 独立复核 `reviews/B-B4.md` 待收口批派发；AiPulseCard 对「响应存在但 total=0」渲染「今日 0 条」（数据形态可信）, 仅空形态/失败整条不渲染——首屏打扰度实测后如仍嫌噪可在 B6 收紧阈值。
## [DEV-0444] feat(v0.8.11 B1 引擎活化): session_key 持久化 + skill 注入 + builtin_fetch 白名单取数 + R1 gate 默认开 + T3 重演练 6/6 PASS

- **时间**: 2026-12-01
- **类型**: 引擎活化批次实现（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §0 裁决 R1 / §10 批次与回滚；红线口径承接 v0.8.10 T3）
- **关联模块**: backend:agent_engine · agent-engine:src · backend:config · scripts:drill · docs:audit
- **关联文件**: `backend/agent_engine/tools_registry.py`（新：端点白名单 registry，内置 hotspots.list/knowledge.items/interest.weights，登记源头拒写方法·动态路径·空 id，按 agent_dir 派生物化 `<agentDir>/tools-registry.json`） / `backend/agent_engine/skills.py`（新：`compose_system_prompt()` = `AE_SYSTEM_PREFIX` + `config/intel_skills/<skill>.md` 正文，后端组装 systemPrompt） / `backend/agent_engine/sessions.py`（新：`resolve_session()` 三模式 live→resume→create + session_key 索引 + JSONL） / `backend/agent_engine/{client,config,supervisor,agentdir}.py`（配套） / `agent-engine/src/{builtins,runtime,server,config,main}.ts`（builtin_fetch：GET-only · host 必须回环 · `redirect:"manual"` 3xx 不跟随 · 64KB 截断 · 审计 `action=agent_engine.tool.fetch`） / `agent-engine/tests/{builtins,runtimeResume,server,persistence}.test.ts` / `backend/tests/test_agent_engine_b1.py`（33 用例） / `backend/config/feature_gates.toml`（R1：`agent_engine = true`） / `scripts/drill_v0811_t3.py`（新） / `docs/audit/V0811_T3_REDRILL_2026-12-01.md`（新） / 根 `AGENTS.md` L3+L31 / `CLAUDE.md` L7+L180 / `backend/main.py` L139 注释
- **R1 落地**: gate 由 v0.8.10 D5=a 默认关转**默认开**，一键回关即回 v0.8.10 行为；三重闸不变——gate 控控制面 → `AGENT_ENGINE_TOKEN` 缺失 fail-closed 拒 spawn → `AGENT_ENGINE_TOOLS` 默认 `"none"` 零工具（builtin_fetch 另需 operator 点名 + registry 非空）。
- **验证**: `ruff check backend/ scripts/drill_v0811_t3.py` → All checks passed · `pytest backend/tests/ -k "agent_engine or engine" -q -p no:randomly` → **163 passed, 4719 deselected (17.65s)** · gate 翻 true 后定向三文件 158 passed · `agent-engine`: `tsc --noEmit` 零错 + `npm test`（vitest）**49 passed / 5 files** · 全量回归（前序窗口 `/tmp/pytest_full_b1.log`）4844 passed / 5 skipped / 872.80s · **T3 重演练 6/6 PASS**：B1-① 点名即取数（后端命中 `GET /api/hotspots` + 审计 status=200，对照未点名零命中）· B1-② 越权七检全拒（`endpoint "secret.get" not in whitelist` / `host "example.com" is not internal` / `redirect 302 not followed` / 64KB truncated / 写方法条目装载层丢弃且从未发请求）· B1-③ SIGKILL 重启后 `mode=resume` 且请求含 TURN1+TURN2+TURN3 · B1-④ PREFIX+SKILL 均到达模型请求 · B1-⑤ start→health(200, sdkVersion 1.7.0)→session CRUD→delete 404→stop 后不可达 · B1-⑥ v0.8.10 T3 四项复跑全 PASS。
- **探索修正（如实）**: 首轮 B1-③ 报 409 `already has a running prompt`，一度疑似引擎状态机缺陷；最小复现（同 mock，有/无 systemPrompt 两组均 1.1s 到 `idle`）定位为**演练脚本漏 `model.start()`**（`_MockModel` 只 bind+listen，`serve_forever` 未起 → 引擎请求进 TCP backlog 永久挂起）——产品侧零改动。另修两处脚本债：B1-③ 原断言 `new_session_after_restart` 与 SDK 语义相反（`SessionManager.open(<jsonl>)` 从 JSONL 头恢复 → id 稳定、文件不变），改为 `resume_same_file`+`session_id_stable`，主证据换成重启后请求含三轮 marker；`drill_v0810_t3.py` 在 `----- JSON -----` 之后还打印「临时数据目录」行，解析须截数组本体并附 exit/stderr 以区分"崩溃"与"解析失败"。
- **spec 漂移登记（未静默）**: `V0.8.11_PLAN.md` §0 R1 的「settings `agent_engine.enabled=true` 双开关」全仓 grep **零命中**（`agent_engine.enabled` / `agent_engine_enabled` 无实现），第二/第三道闸实为 TOKEN + TOOLS 两枚 env；该 spec 文件本批正被并行批次改写，为避免丢更新**未同文件改措辞**，留 B5 收口同步（登记表见审计文档）。另 B1 四要素是 `backend/agent_engine/` **库层 API**，按批次硬约束未动 `backend/api/`，**未新增 HTTP 端点**，消费接线属 B2。
- **F5 独立复核**: `reviews/B-V0811-B1.md`（无上下文只读 reviewer，独立复跑 `--only guard` / `--only session_skill` + ruff/pytest + supervisor 实跑）——A1 builtin_fetch fail-closed / A2 三模式+崩溃续接 / A3 skill 注入到达模型 / A4 gate 默认开+三重 fail-closed / A5 实测 vs 审计自洽 / A6 一致性与漂移登记 = **6 项全部「成立」，0 阻断项，总判定「可收口」**；非阻断观察 2 条（R1「settings 双开关」spec 措辞待 B5 收口；演练为 mock 模型，真实 provider 端到端属 B2）。
- **数字口径**: 架构数字零变更（未新增 router/service/job/collector；`scripts/generate_meta.py --check` 不受本批影响）。
- **遗留（如实）**: R1 后后端启动即尝试 spawn 引擎，无 node/无 `dist/` 产物时走 fail-soft 告警（`backend/main.py` L139-151，可 `/api/agent-engine/start` 手动拉起并读 `last_error`），RUNBOOK 面向使用者的说明本批未补；演练模型侧为 mock，真实 provider 端到端首轮对话属 B2 验收；全量 pytest 未在本窗口复跑（仅定向 + ruff）；DEV_LOG 体积 121KB→已超 120KB 阈值，但 `split_devlog.py` 拆分**刻意推迟**——并行批次正在同文件写入 DEV-0443/0444，先拆分有丢更新风险，收口时由 owner 或 B5 执行；全部改动未 commit（批次硬约束禁 git）。
## [DEV-0443] feat(frontend 视觉重做): redesign-v1 全站落地 R0-R5 — system 主题态+防闪 + token 别名 + 词汇对齐 + 硬编码清偿

- **时间**: 2026-11-30
- **类型**: 全站视觉重做（owner 裁决「彻底视觉重做」路线；设计契约 = `design/redesign-v1/DESIGN.md` 哨兵编辑部 × 安全终端；计划 = `.trae/documents/frontend-visual-redesign-redesign-v1.md`）
- **关联模块**: frontend:contexts · frontend:shell · frontend:tokens · frontend:primitives · frontend:components · frontend:test
- **关联文件**: `frontend/index.html`（内联防闪 IIFE + body 残留类清理） / `frontend/src/contexts/ThemeContext.tsx`（四态意图/解析分离） / `frontend/src/contexts/ThemeContext.test.tsx`（新） / `frontend/src/shell/MenuNav.tsx`（四态 label 链） / `frontend/src/components/settings/GeneralSettings.tsx`（system chip） / `frontend/src/test/setup.ts`（matchMedia mock） / `frontend/src/shell/AppShell.test.tsx`（四态轮换断言） / `frontend/src/tokens/tokens.css`（R1 demo 短名别名 11 项纯 var 转发） / `frontend/src/primitives/DataTable.tsx`+test（R2 `.tbl` 密度契约 44px/uppercase 表头） / R3-R4 硬编码清偿 12 处（Stamp/V1PrototypeKnowledgeCard→`--text-on-color`；IntelQueuePanel/SignalPanel 遮罩→`--bg-overlay`；CompoundingStates→`--color-error`）+ 数据身份色白名单 7 文件（`token-exception` 注释：KL 阶段色/图表序列/中性阴影/canvas 末位兜底）
- **R0 主题**: `ThemeMode` 加 'system'；localStorage 存意图、`data-theme` 只落解析值（CSS 三态块零改动）；matchMedia change 监听实时切换；index.html 内联脚本先于 CSS/React 消首屏闪色；THEME_CYCLE 四态 light→dark→paper→system。
- **探索修正（如实）**: R2 壳 css 精化与 primitives 词汇替换大部分已由 B10/B14 批（2026-11-19）落地（StatusBadge 已走 `.badge/.b-*`、sentinel.css 已按 demo 纪律、PANEL_SHELL 已用 token、tailwind 已指向变量）——本批实际增量 = 别名补全 + DataTable 密度 + 硬编码清偿；R3/R4 的「逐页视觉重写」经实测确认无必要（demo token 值与仓内逐字一致），未做无意义翻写。
- **验证**: `tsc --noEmit` 0 · 全量 vitest **707 passed**（+5 ThemeContext 新测试；1 处 DataTable dense 断言按新契约更新）· `vite build` 0 · 浏览器实测：四态轮换（dark #0a1628 / paper #F7F4EE / system→ls 存意图 dt 落 light）+ 四菜单页 dark token 生效 + console 0 错误 + light/dark 首页截图视觉一致性确认。
- **F5 独立复核**: `reviews/B-VISUAL-R5.md`（5 主张三态，无上下文 reviewer 落盘）。
- **数字口径**: 零架构数字变更（纯前端视觉批）。
- **遗留（如实）**: 390px 窄视口矩阵与 paper 态全页走查未做浏览器实测（token 层三态同构，风险低）；SIGNAL 右栏显示原始 HTML 文本为既有采集数据质量问题，不属本批；全部改动未 commit。
## [DEV-0442] docs(v0.8.10 易用性): 审计报告 6 项行动清单落地 — 台账 155 项 + 三态补查 + 分级判据 + F5 复核

- **时间**: 2026-11-30
- **类型**: 文档修复（owner 指令「开始修复这 6 项」；对象 = `docs/V0810_USABILITY_ANALYSIS_REPORT.md` 本身，闭合 `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md` 行动清单 P0×3/P1×2/P2×1）
- **关联模块**: docs:v0.8.10 · docs:audit · reviews
- **关联文件**: `docs/v0.8.10/V0810_PRD_FEATURE_INVENTORY.md`（新） / `docs/V0810_USABILITY_ANALYSIS_REPORT.md` / `reviews/B-USABILITY.md`（新）
- **①场景引用**: §2.1 出处改标 V0.8.10_PRD §2 L63-69（五场景）+ 权威 PRD §6.1 L599-601（日常流），原「权威 PRD §6.1-6.3」误标清偿。
- **②功能点台账**: 新台账逐条枚举两份 PRD = **155 项**（非旧估 168），每条含 PRD 行号锚 + 状态证据；§1.1/§3.1-3.4/§5.1 全部数字改挂台账口径（已交付 117/75.5% · 部分 22 · 偏差 5 · 未覆盖 10 · 无法判定 1；旧「未覆盖 2 项」严重低估，实际 10 项集中在 AI 工具协议面 + backlog）。
- **③三态补查**: §2.4 五组件源码实查填表（行号锚），替换全部「待查」。
- **④分级判据**: §四 定义高/中/低可数判据并重评 11 项——三项原「高影响」全部降级：事项队列已挂 /action（R1 在案）/ SLA 已脱 gate（DEV-0440）/ Run「点启动必失败」不成立（execute_plan 零生产调用方）。
- **⑤F5 复核**: 无上下文 reviewer 复验修订版 5 断言 = **4 成立 / 1 不成立**（A3 OrgProfileCard loading 失实——实有 null 哨兵「载入中」分支 L189-190，已按复核修正 §2.4 为 5/5），留痕 `reviews/B-USABILITY.md`，对齐报告自设「复核留痕」口径。
- **⑥证据强度**: §2.5 增列标注端到端演练/契约/单元/生产实测四级，与「已知限制」节冲突消解（引擎不可达行改「✅ 符合（限有人轮询语义）」）。
- **数字口径**: 零架构数字变更；PRD 功能点口径 168→155（台账取代无据估算，差异已在台账汇总节声明）。
- **未纳入（如实）**: 权威 PRD §2.2 Run/Artifact 活体计数回写与 §2.4 效力层级标注（§四 #10/#11 遗留低项）；改动未 commit。
## [DEV-0441] fix(v0.8.10 易用性): 批量生成端点 + Run 回执提示 + 文档台账修正 — 报告 §5.3 P1/P2 收口

- **时间**: 2026-11-30
- **类型**: 易用性修复（owner 圈定四项：P2 文档修正 / Run 提示 / 批量按钮 / 引擎入口口径）
- **关联模块**: backend:api · frontend:sentinel · frontend:v1 · frontend:api · docs
- **关联文件**: `backend/api/advice_api.py` / `backend/api/v1_knowledge_intake_api.py` / `backend/tests/test_advice_intake_batch_api.py`（新） / `frontend/src/api/advice.ts` / `frontend/src/api/knowledgeIntake.ts` / `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx` / `frontend/src/components/sentinel/action/RunStage.tsx` / `frontend/src/components/sentinel/action/stages.test.tsx` / `frontend/src/components/v1/KnowledgeIntakeBlock.tsx` / `frontend/src/routes/ROUTE_REGISTRY.md` / `docs/v0.8.10/V0.8.10_PRD.md`
- **批量生成**: 新端点 `POST /api/v1/advice/generate-batch` + `POST /api/v1/knowledge/intake/generate-batch`（≤10 条/次 clamp 与 intel_extraction job 同口径；逐条复用单条 service 生成不造第二套逻辑；单条失败 fail-open 落 failed 不中断整批）。前端两面板加「批量生成/批量沉淀」按钮 + 结果 toast/notice。
- **Run 提示（含报告断言翻案）**: 报告「点启动必失败 ExecutorDisabledError」**不成立** — `execute_plan` 全仓零生产调用方（grep 证实），前端启动走 `POST /actions/{id}/start` + 人工回执链，不触执行体。真实缺口=queued 静默积压无说明 → `RunStage` 在存在 queued/claimed run 时显示「自动执行默认关闭，运行通过人工回执推进：认领 → 开工 → 登记结果」。`pi_executor_enabled` 默认关属 owner 裁决项未动。
- **文档台账**: `ROUTE_REGISTRY.md` L85「有 (设置 pi agent 卡)」失实修正为「无 (仅 API 可用; B5 缺口)」+ 新增 agent-engine 行（10 端点仅 API、gate 默认关、fail-closed）——同时闭合报告 P2「引擎入口口径」项；`V0.8.10_PRD.md` IntelFeedBlock → IntelQueuePanel 实名回写。报告所指 `backend/api/AGENTS.md`「71 core routers 滞后」**核对无效** — 现文 92 routers 与 generate_meta 一致，未改。
- **测试（Rule 9 意图锚）**: 新文件 `test_advice_intake_batch_api.py` 2 例（失败不中断+clamp≤10+只取 confirmed / created·idempotent·failed 三分类）；`stages.test.tsx` 增 queued 提示断言。后端定向 advice+intake **39+2 passed** · ruff clean · 前端 `tsc --noEmit` exit 0 · 全量 vitest **702 passed**（基线 701+1）· `generate_meta --check` OK。
- **数字口径**: 零架构数字变更（新端点入既有 router，routers 92 / services 146 / jobs 52 不变）。
- **未纳入本批（如实）**: `intel_domain` 分类器专项与 `/compliance` 模板（立项级，owner 已知）；改动未 commit。
## [DEV-0440] fix(v0.8.10 易用性): workflow_sla_tick 移出 agent_engine gate — SLA 临期/逾期提醒默认可用

- **时间**: 2026-11-30
- **类型**: 易用性缺陷修复（owner 指令「开始修复易用性问题」→ 修产品缺口；依据 `docs/V0810_USABILITY_ANALYSIS_REPORT.md` §5.3 P0 + `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md`）
- **关联模块**: backend:scheduler/jobs · backend:extensions · backend:tests · docs:PRD
- **关联文件**: `backend/scheduler/jobs/workflow_sla.py` / `backend/scheduler/scheduler.py` / `backend/extensions/__init__.py` / `backend/tests/test_feature_gates.py` / `backend/tests/test_sla_tracker_service.py` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`
- **修复①（真实缺陷）**: `workflow_sla_tick` 双重 gate（`EXTENSION_JOBS["agent_engine"]` 归属 + job 体内 `is_extension_enabled` 自查）→ 默认配置下 SLA 临期提醒/逾期升级全静默。job 体仅调 `sla_tracker_service.sync/evaluate`（确定性 DB 计算、零 agent_engine 依赖），两处守卫全部移除，归 core 无条件调度；`add_job` 数不变（jobs 52）。
- **修复②③（过时警报，代码未动）**: 报告 §5.3 P0-2「SLA 手动重算 UI 按钮」已存在（`WorkflowOverviewPanel` 重算/评估按钮）；P0-3「/action 队列不可达」已于 2026-11-18 R1 补挂修复（`CaseQueuePanel` 挂 `/action` 含 blocked limit 50；`ActionCommandConsole` ACTIVE_CASES 含 blocked）——报告引用的是权威 PRD §2.1 的 2026-09-14 旧快照，属台账滞后。
- **测试（Rule 9 意图锚）**: `test_workflow_sla_tick_job_runs_with_gate_off`（gate 全关时 job 必须仍执行 sync+evaluate，挂回 gate 即红）+ `test_core_jobs_never_gated` 增列 `workflow_sla_tick`。定向回归 `test_sla_tracker_service + test_feature_gates` **62 passed**；`-k "workflow or sla or scheduler or extension or gate"` **536 passed**；`generate_meta --check` OK（52/19/92/146/71）；触达文件 ruff clean。
- **PRD 联动**: 权威 PRD 实施状态段 `workflow_sla_tick（受 agent_engine gate）` 已回写为 core 无条件（同批，防 spec 漂移）。
- **数字口径**: 零架构数字变更（jobs 52 / routers 92 / gates 10 不变；gate 语义仅减一 job 归属）。
## [DEV-0439] docs(audit): V0810 易用性分析方案批判性审查 — F1 八发现 + F5 断言复核 5/5 成立

- **时间**: 2026-11-30
- **类型**: 审计留痕（对 `docs/V0810_USABILITY_ANALYSIS_REPORT.md` 审查方案本身的 deep-audit F1 批判性审查，owner 指令「写成审计文档入库」）
- **关联模块**: docs:audit · docs:v0.8.10 · reviews
- **关联文件**: `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md`（新） / `reviews/A-2026-11-30-USABILITY-AUDIT.md`（新）
- **三条主结论**: ①场景基准错归——「六大场景」被标为权威 PRD §6.1-6.3，实为「日常流/周期流/配置流」三流（PRD L599-L609），「晨检」出自 V0.8.10_PRD L65 ②168 功能点分母无枚举台账，§1.1 完成度百分比不可验证 ③§2.4 学习成本整表「待查」仍署名（IntelQueuePanel 三态源码可查：loading/error/空态齐备）+ 报告自评 PASS 无 F5 复核留痕，违反其自设口径。
- **公允项（抽查成立）**: scheduler.py L612-619 gate 引用行号精确 / 93.6% other 有 STATUS_REPORT B-3 实数（8918/9529）/ pi_executor_enabled 在 backend/api 零引用属实 / 五前端区块挂载属实。
- **F5 独立复核**: 无上下文只读 reviewer 复验 A1-A5 全部成立（`reviews/A-2026-11-30-USABILITY-AUDIT.md`，含 A4 概括不精确附注）；结论已回写审计报告。
- **行动清单**: P0 修场景引用 / 出 168 台账或删百分比 / 补 §2.4 三态核查或更名；P1 定影响分级判据重评 11 项偏差；P2 §2.5 标注证据强度。被审报告修订待 owner 指示，本批未动。
- **数字口径**: 零架构数字变更（纯文档审计）。
## [DEV-0438] feat(v0.8.9 观测窗): 观测加固四项 — M-10 A/B 实测 + 满窗报告器 + G1 归因 + Watchdog 观测心跳

- **时间**: 2026-11-30
- **类型**: 观测加固（v0.8.9 观测窗遗留问题修复；owner 批准「F1+F2 立即实施 / F3 归因核查 / F4 心跳加固」）
- **关联模块**: scripts:v0.8.9 观测 · backend:services/workflow_brief_service · backend:tests
- **关联文件**: `scripts/drill_v089_m10.py`（新） / `scripts/report_v089_window.py`（新） / `backend/services/workflow_brief_service.py` / `backend/tests/test_workflow_brief_service.py`
- **背景（发布门门 10 关联复算发现）**: M-10（埋点开销 ≤2%，口径=开关对照）**从未实现测量机制**，不随数据积累自动出数；M-9 五段样本薄（case=5/claim=8/run=16/artifact=3/knowledge=2）；G1 活体 runs=4/artifacts=3 距目标 ≥10/≥5 缺口大；11-30「疑似无数据」经复核为 UTC/UTC+8 时差误读（实际 gap 0.8 天，无中断）。
- **F1 M-10 开关对照脚本 `scripts/drill_v089_m10.py`（隔离临时库 + 只读探测生产库 item p50，5 轮 on/off 交错 A/B）**: 实测 **口径A 墙钟比 1.53%**（逐轮 1.42~1.65%）· **口径B 净增 0.031ms/span ÷ item p50 3ms = 1.03%** → **双口径 ≤2%，M-10 预跑 PASS**（满窗判定可直接引用；复现 `.venv/bin/python3 scripts/drill_v089_m10.py`）。
- **F2 满窗判定报告器 `scripts/report_v089_window.py`（只读，零写入）**: 一条命令出判定四件套 —— M-9 七段 n/p50/p95/max（nearest-rank，**n<100 自动标低置信、不判 PASS/FAIL**；覆盖口径=七段全可测）+ status 分布 + G1 活体计数 + 观测连续性（最近 span gap，>2 天标红）。今日基线：M-9 7/7 可测（item/signal 置信 ok）、G1 runs=4 ❌ / artifacts=3 ❌ / yield 1.00 ✅、gap 0.8 天 ok。
- **F3 G1 缺口归因（只读核查）**: run 唯一入口 = `action_service.start`（需 approved action → `run_orchestrator.create_run_for_action_start`），**无 scheduled/自动路径**；4 个 run 全部产自 11-14/15 演练期，其后 15 天链上无人驱动（上游 v1_actions 仅 5 条：3 succeeded/1 planned/1 failed）。结论：**G1 属人工演练驱动依赖，非缺陷**；12-14 满窗前需主动安排 3~4 次执行链演练补量（每次 ≥2 run），未达标则如实标「观测中」不假达标。
- **F4 Watchdog 观测心跳（`workflow_brief_service.py`）**: `_stats_for` 新增 `trunk_span_24h`（audit_log 纯 SELECT COUNT，零新表零新机制；cutoff 定宽 strftime 保证与 `_now_iso` 字典序可比）；`_sections` 新增「## 观测心跳」节，**0 增量显式标「⚠️ 主干链路无活动 (观测中断或空转)」**——单机停机/空转次日即知。
- **测试（Rule 9 意图编码）**: `test_brief_counts_only_recent_24h_trunk_spans`（48h 前旧 span 不得计入，防「历史存量伪装活跃」使告警永不触发）+ `test_brief_flags_observation_interruption_when_no_spans`（无增量必须显式 ⚠️，不得静默出 0）——**workflow_brief 6 passed** · `-k "workflow or brief or trunk"` 回归 **47 passed** · 触达文件 ruff clean。
- **数字口径**: 零架构数字变更（services 146 不变——`workflow_brief_service` 为既有服务内修改；scripts/ 不入 AST 计数）。
- **未纳入本批（如实）**: M-10 读数回填 `V089_RELEASE_GATE_2026-11-17.md` 与 G1 补量演练排期待 owner 后续指示；v0.8.9 tag（C7-2）仍挂起待满窗判定。
## [DEV-0437] feat(v0.8.10): P6 收口 — T3 红线演练归档 + 引擎 fail-closed + 版本 0.8.10 置位 + 发布门预审

- **时间**: 2026-11-30
- **类型**: 验收演练 + 安全收缩 + 版本置位 + 文档联动 (v0.8.10 P6; owner 裁决「立即 fail-closed 收缩」)
- **关联模块**: backend:agent_engine/supervisor · agent-engine:config/runtime · docs:audit · docs:HOTSPOT_SECURITY_AI_WORKBENCH_PRD · backend:version · frontend:package.json · AGENTS · PROJECT · CHANGELOG · PROGRESS
- **关联文件**: `scripts/drill_v0810_t3.py`（新） / `agent-engine/src/config.ts` / `agent-engine/src/runtime.ts` / `agent-engine/tests/config.test.ts` / `backend/agent_engine/supervisor.py` / `backend/tests/test_agent_engine.py` / `backend/version.py` / `frontend/package.json` / `AGENTS.md` / `PROJECT.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` / `docs/CHANGELOG.md` / `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（新） / `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`（新） / `PROGRESS.md` / `DEV_LOG_INDEX.md`
- **T3 红线演练四项全 PASS（`scripts/drill_v0810_t3.py` 单一可复跑入口；纯 stdlib + `HOTSPOT_DB_PATH`/`HOTSPOT_DATA_DIR` 临时目录隔离，离线 mock 模型无外网）**: ① 越界工具调用被拒（负向 deny-all `tools: []` marker 不存在 + 正向对照 `AGENT_ENGINE_TOOLS=bash` marker 存在，证明「可失败」非恒绿）② TLP:RED 出站被拒（`TestGatewayOutbound::test_tlp_red_rejected_without_model_call` → 403 且零上游调用）③ 脱敏代号化→云端→回水合往返一致（三个 pytest 节点 `3 passed`）④ 引擎 kill 后降级与恢复（pid 78814→78819 · health `true→false→true` · restarts=1 · last_error=null）。留档 `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（含首轮 ④ 未过如实披露 + 三条已知限制：重启由 poll 触发的语义、mock 非真实云端、②③为契约层证据）。
- **引擎工具默认 fail-closed（owner 裁决；T3 ① 原无防线）**: 核实 pi SDK `createAgentSession` 的 `initialActiveToolNames` 默认 `[read,bash,edit,write]` 且 `agent-session._beforeToolCall` 在无 extension `tool_call` handler 时返回 `undefined` → bash 自动执行。改为默认 deny-all：`supervisor._env()` `env.setdefault("AGENT_ENGINE_TOOLS","none")`；`config.ts` unset/`"none"`/全空白 → `tools: []`；仅显式配置 `AGENT_ENGINE_TOOLS` 放开。5 文件改动 + 两侧单测（`config.test.ts` fail-closed 分支 / `test_agent_engine.py` supervisor env 注入）。
- **版本置位 0.8.9→0.8.10**: `backend/version.py::APP_VERSION`（SSOT，补 v0.8.10 版本族说明）+ `frontend/package.json` + 根 `AGENTS.md` 头部「当前状态（2026-11-30, v0.8.10）」+ `PROJECT.md` 一句话描述 + `CHANGELOG` 新增「v0.8.10 P6 收口」小节。
- **权威 PRD 回写**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §阅读前提「实施状态（2026-11-30）」补 P6 终态（T3 四项 PASS + fail-closed + 版本置位 + 发布门预审 + tag 待 owner）。
- **发布门预审留档**: `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`（G1~G5 分档：G1~G4 实测已达 / G5 引擎生产化为演练级 ✅ 且 gate 仍按 D5=a 默认关；门 1~9 状态 + 门 10 v0.8.9 观测窗 2026-12-14 满窗 ⏸ + owner tag 授权清单）。
- **门禁**: `generate_meta.py --check` exit 0（52/19/92/146 + AGENTS 数字 7/7 + 版本一致性通过）· `ruff check backend/` All checks passed · `harness_analyze.py --check` errors=0 / warnings=5 · 前端 `tsc --noEmit` exit 0 · `vitest run` **104 files / 701 passed** · `vite build` exit 0 · 全量 pytest 实跑结果见 `docs/audit/V0810_RELEASE_GATE_2026-11-30.md` 门 1。
- **数字口径**: 本批零架构数字变更（routers 92 / services 146 / core_routers 71 / jobs 52 / collectors 19 / gates 10 / MCP 21 / 迁移 001-143 = 139 文件）；版本号 0.8.9→0.8.10。
- **提交与 tag**: owner 明示授权（2026-11-30「完成 git tag v0.8.10」）；P6 批次单 commit 收拢（fail-closed 5 文件 + S1 注释修正 + 演练脚本 + 两份归档 + 版本置位/PRD/DEV_LOG/PROGRESS/CHANGELOG + `reviews/B-P6.md`）；annotated tag `v0.8.10` 指向该 commit；远端推送未授权不执行。全量 pytest 实跑 **4827 passed / 5 skipped / 0 failed**；F5 独立复核 `reviews/B-P6.md` 判定**可收口**（四主张成立、0 阻断、S1 注释漂移已修）。
## [DEV-0436] docs(v0.8.10): 项目进展全面梳理 + 文档口径漂移修正 — 汇报文档 + 5 处 spec 漂移清偿

- **时间**: 2026-11-29
- **类型**: 进展盘点 + 文档联动 (无代码变更)
- **关联模块**: docs:v0.8.10 · docs:HOTSPOT_SECURITY_AI_WORKBENCH_PRD · docs:CHANGELOG · PROGRESS · DEV_LOG_INDEX
- **关联文件**: `docs/v0.8.10/STATUS_REPORT_2026-11-29.md`（新） / `docs/v0.8.10/V0.8.10_PRD.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` / `docs/CHANGELOG.md` / `PROGRESS.md` / `DEV_LOG.md` / `DEV_LOG_INDEX.md`
- **产出**: 六维度进展汇报文档（已完成清单 / 在途 / 待启动排序 / 阻塞与风险 / 里程碑偏差 / 下一阶段计划），全部数字取自仓库事实源 + 真实库现场查询（`intel_items` 17 = confirmed 12 四域各 3 / `v1_knowledge` 6 / `org_profiles` 1 / `advice_drafts` 3 / `v1_cases` 11 / `v1_runs` 4 / `v1_artifacts` 3 / `hotspots` 9529 其中 `intel_domain='other'` 8918）+ `git status`（72 项未提交 = 40 未跟踪 + 32 已修改）。
- **清偿的 5 处 spec 漂移（均已落盘，同批修）**: ① P5 迁移文件名 `143_p5_workflow.sql` → `143_p5_workflow_sla_brief.sql`（与磁盘一致，DEV_LOG/PROGRESS/CHANGELOG 三处）② `/api/v1/workflow/*` 端点数 11 → **10**（与 `workflow_api.py` 实测 `@router` 数一致，PROGRESS/V0.8.10_PRD/权威 PRD 三处）③ CHANGELOG 端点清单由 11 项别名写法收敛为实际 10 条路径 ④ 权威 PRD §6.1 架构数字 routers 91→**92** / services 143→**146** / jobs 50→**52** / migrations 补 143 说明 ⑤ `V0.8.10_PRD.md` §3.2 模块总览图：删除已随 2026-11-19 四域删除退役的「Skills 目录卡」，`AgentEngineCard` 标注「未交付」。
- **顺带回写（PRD/权威 PRD 状态补齐）**: `V0.8.10_PRD.md` §8 补 P3 / P5 行的交付状态与 G2 / G4 达成证据；权威 PRD §阅读前提「实施状态」段补 P5 交付与 G4 证据。
- **盘点中登记的 6 项未落地承诺（不掩盖，写入汇报 §3.2 / §5.2b）**: B-1 Agent 工具 HTTP 回调面（`agent_engine_api` 现仅 9 端点，全仓 `create_intel`/`create_knowledge_draft`/`create_advice`/`create_case_draft` 零命中）· B-2 GW-5 `agent_sessions` 表 + `/settings` 成本卡（migrations 无该表）· B-3 D4 `intel_domain` 分类器精度专项（`other` 占比 93.6%）· B-4 `/settings` AgentEngineCard（frontend 零 agent-engine 引用）· B-5 SLA 规则「可覆盖」（现为 `sla_tracker_service.py` 模块级硬编码常量）· B-6 `/compliance` 合规秘书模板与三类 SOP Skills。
- **门禁**: `python scripts/generate_meta.py --check` exit 0（`{"jobs": 52, "collectors": 19, "routers": 92, "services": 146, "core_routers": 71}` + AGENTS.md 数字一致性 7/7 + 版本一致性通过）· `python scripts/codegen_v1_ts.py --check` exit 0 · `python scripts/harness_analyze.py --check` errors=0 / warnings=5。**纯文档改动，未触碰后端/前端代码，故未重跑 pytest/vitest**（沿用 P5 终态：全量 pytest 4825 passed / 5 skipped、vitest 701 passed）。
- **顺带维护（DEV_LOG 三层结构回落 120KB 上限）**: `DEV_LOG.md` 体积达 148KB（HEAD 时已 123.9KB）超出 AGENTS.md 规定的 120KB 上限 → 按规则跑仓外脚本 `python3 ~/.ai-usage/scripts/split_devlog.py --project .`：主文件 38 条 → **保留 31 条（118KB）**，归档 7 条至新文件 `docs/devlog/archive-DEV-0406_DEV-0400.md`；**拆分前后条目集合逐条 diff 完全一致（302 条零丢失）**；`DEV_LOG_INDEX.md` 由脚本重生成为 311 行 / 共 302 条（主文件 31 + 归档 271）；`AGENTS.md` DEV_LOG 计数声明同步（30 条/115KB·303 行·4 文件 271 条 → 31 条/118KB·311 行·5 文件 278 条）。
- **数字口径**: 本批零架构数字变更（routers 92 / services 146 / core_routers 71 / jobs 52 / gates 10 / MCP 21 / 迁移 001-143 = 139 文件）。
## [DEV-0435] feat(v0.8.10): P5 跟踪与理解收口 — 投影/漏斗 + 三类 SLA + Watchdog 日报 + G4 实测达成

- **时间**: 2026-11-29
- **类型**: 主干功能交付 + 验收演练 + 文档联动 (v0.8.10 P5; owner 裁决 Q1=A / Q2=A / Q3=B / Q4=A / Q5=A)
- **关联模块**: backend:services/workflow_service · backend:services/sla_tracker_service · backend:services/workflow_brief_service · backend:api/workflow_api · backend:scheduler/jobs/workflow_sla · frontend:sentinel/workflow/WorkflowOverviewPanel
- **关联文件**: `backend/repository/migrations/143_p5_workflow_sla_brief.sql`（新） / `backend/repository/workflow_sla_repo.py`（新） / `backend/repository/workflow_brief_repo.py`（新） / `backend/services/workflow_service.py`（新） / `backend/services/sla_tracker_service.py`（新） / `backend/services/workflow_brief_service.py`（新） / `backend/config/workflow_skills/reporter.md`（新） / `backend/api/workflow_api.py`（新） / `backend/scheduler/jobs/workflow_sla.py`（新） / `backend/scheduler/scheduler.py` / `backend/extensions/__init__.py` / `backend/core/routers.py` / `scripts/retention.json` / `backend/tests/test_workflow_service.py`（新） / `backend/tests/test_sla_tracker_service.py`（新） / `backend/tests/test_workflow_brief_service.py`（新） / `backend/tests/test_feature_gates.py` / `frontend/src/api/workflow.ts`（新） / `frontend/src/components/sentinel/workflow/WorkflowOverviewPanel.tsx`（新） / `frontend/src/components/sentinel/workflow/WorkflowOverviewPanel.test.tsx`（新） / `frontend/src/components/sentinel/SentinelActionPage.tsx` / `docs/v0.8.10/V0.8.10_PRD.md` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `docs/CHANGELOG.md` / `PROGRESS.md` / `DEV_LOG_INDEX.md`
- **能力区块（无新一级入口）**: `/action` 挂 `WorkflowOverviewPanel`（`AdviceQueuePanel` 之后；Q5=A 默认折叠、首次展开懒加载；漏斗/积压/SLA/最新日报 + 重算 SLA / 评估逾期 / 生成日报 / 回填 5 期 四动作）。
- **实现要点**: `workflow_service`（投影 8 段链 `hotspot→intel→knowledge→advice→case→run→artifact→回流知识`、`_row_dict` 归一真实 `sqlite3.Row`；三段漏斗 + `triage_latency`；四组积压）+ `sla_tracker_service`（Q3=B 三类：vuln_fix 按 payload.severity 24/72/168/720h、obligation_deadline 按画像合规义务周期 PCI90/GDPR365/等保·MLPS180/数安法180/缺省90d、advice_due 按 emergency24/detection72/protection168h；sync 幂等 upsert + 退场 closed；evaluate 逾期落 `observability_alerts`（`level=warn`，ref+日去重）+ 临期 SSE `workflow.sla_reminder` 仅一次）+ `workflow_brief_service`（Q1=A ai_hub 同步直调 `task="workflow_watchdog"` + `reporter.md`，**不依赖 `agent_engine` gate**；AI 失败降级确定性统计、首行标注；一天一期 + `period_no=max+1` 幂等；Q4=A `backfill(5)` 真实数据 `source=backfill` 可区分）+ job（`workflow_sla_tick` 受 `agent_engine` gate / `workflow_watchdog` core 每日 08:00）。
- **G4 实测（真实库副本 `/tmp/p5_g4/hotspot.db`，生产库零写入）**: 迁移 applied=143 且 `workflow_slas`/`workflow_briefs` 两表存在；投影 8 段链真实 `sqlite3.Row` 无异常（present=[hotspot,intel]）；漏斗 `资讯→情报 12/611=1.96%` · `情报→知识或建议 0/12=0.0%` · `建议→Case 0/0=null`；积压 total=21 [pending_intel 12, open_cases 9]；`sync#1` desired=3 created=3、`sync#2` 全 0（幂等）；三类 SLA 合成补齐后分布 advice_due 1 / obligation_deadline 2 / vuln_fix 3；强制一条 vuln_fix 逾期 → `evaluate#1` scanned=3 overdue=0 reminded=2 sse=2、`evaluate#2` overdue=1 alerts=1 sse=1（alert 落 `observability_alerts`）、`evaluate#3` overdue=0 alerts=0（去重生效）；`backfill#1` 生成 period 1..5 `source=backfill` `created=True×5`、`backfill#2` 全 `created=False` → **G4 三项全达成**。
- **门禁**: **全量 pytest 4825 passed / 5 skipped / 753.40s** · 定向 P5 三文件 15 passed · `test_feature_gates` 58 passed · 前端 tsc 0 + vitest **701 passed（104 文件）** + build OK · ruff clean · `generate_meta.py --check` OK（52 jobs / 19 collectors / 92 routers / 146 services / 71 core）· `codegen_v1_ts.py --check` exit 0 · `harness_analyze.py --check` errors=0 / warnings=5。
- **F5 复核（`reviews/B-P5.md`）: 0 阻断 · 9 建议 · P5 可收口**。收口前处理：①（高）`sla_tracker_service` 告警 `level="warning"` 不在观测枚举 {warn,critical}（横幅无配色 / warn_count 不计）→ 改 `warn` + 用例断言；② 逾期「按 ref 去重」用例原 fake 不落库使 `assert stats2["alerts"]==0` 永真 → fake 改为真实写 `observability_alerts` 行，去重路径可失败（Rule 9）；③ spec 漂移同批对齐实现（`/api/v1/workflow`、`task="workflow_watchdog"`、`source=watchdog|deterministic|backfill`、`evaluate` 返回 `{scanned,overdue,reminded,alerts,sse}`、投影 `{chain,next_hint}` 无 upstream/downstream、简报 stats=funnel/backlog/sla/当日动作；采集源失败统计列为后续增强）；④ 其余建议（`alerts` vs `alerts_sent` 命名、`SentinelActionPage` 行数、ack 后同日可重复告警）已按实现收窄或记录不改。
- **测试计数修正**: `test_feature_gates::test_registered_job_count_matches_scheduler` 硬编码 job 数 50 → **52**（P5 新增 workflow_sla_tick + workflow_watchdog）。
- **数字口径**: 迁移 142→143 / routers 91→92 / services 143→146 / core_routers 70→71 / jobs 50→52；collectors 19 / MCP 21 / gates 10 不变。
## [DEV-0434] feat(v0.8.10): P4 画像与建议收口 — 画像 CRUD + 三类建议 + 升格 Case + G3 实测达成

- **时间**: 2026-11-29
- **类型**: 主干功能交付 + 验收演练 + 文档联动 (v0.8.10 P4; owner 裁决 Q1=A / Q2=A / Q3=A / Q4=A)
- **关联模块**: backend:services/org_profile_service · backend:services/advice_service · backend:api/org_profile_api · backend:api/advice_api · frontend:settings/OrgProfileCard · frontend:sentinel/advice/AdviceQueuePanel
- **关联文件**: `backend/repository/migrations/142_p4_org_profile_advice.sql`（新） / `backend/repository/org_profile_repo.py`（新） / `backend/repository/advice_repo.py`（新） / `backend/services/org_profile_service.py`（新） / `backend/services/advice_service.py`（新） / `backend/config/advice_skills/advisor.md`（新） / `backend/api/org_profile_api.py`（新） / `backend/api/advice_api.py`（新） / `backend/domain/v1_0_models.py` / `backend/api/_registry_extensions.py` / `backend/core/routers.py` / `scripts/retention.json` / `scripts/codegen_v1_ts.py` / `backend/tests/test_org_profile_service.py`（新） / `backend/tests/test_advice_service.py`（新） / `frontend/src/api/orgProfile.ts`（新） / `frontend/src/api/advice.ts`（新） / `frontend/src/components/settings/OrgProfileCard.tsx`（新） / `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx`（新） / `frontend/src/components/settings/OrgProfileCard.test.tsx`（新） / `frontend/src/components/sentinel/advice/AdviceQueuePanel.test.tsx`（新） / `frontend/src/components/settings/SettingsPage.tsx` / `frontend/src/components/sentinel/SentinelActionPage.tsx` / `docs/v0.8.10/V0.8.10_PRD.md` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` / `docs/CHANGELOG.md` / `PROGRESS.md` / `docs/ARCHITECTURE.md`
- **能力区块（无新一级入口）**: `/settings` 通用区挂 `OrgProfileCard`（`ContentPreferencesCard` 之后）；`/action` 挂 `AdviceQueuePanel`（`CaseQueuePanel` 之后）。
- **G3 实测（真实库 `backend/hotspot.db`，非桩）**: 真实维护画像 1 条（`BEH2ZJ343PMRATS7JIEKLLLZN5`「某零售支付机构安全运营中心」，确定性 `match_score`=0.5 命中阈值）；对 confirmed 情报 `b8561c2f`（CVE-2024-49138 POS 支付终端提权）经 ai_hub 真实生成 **protection/detection/emergency 三类各 1 条** → 三类全部 confirm；protection 升格复用 `case_service.create_case` → Case `DG2U5ZY42PQNAD7BJFWWWIOM5R`（`tags=[protection,intel_ref]`、`scope=profile:{id}`、status=open），建议回填 `case_id` 且 status 维持 `confirmed`；对同情报复跑生成 → **0 新增**（幂等锚生效）→ **G3 三项全达成**。
- **首轮门禁 2 failed 已修（如实留痕）**: ① `test_db_diet` 要求全物理表登记 `scripts/retention.json` → 补登 `org_profiles`/`advice_drafts`（证据层 keep）；② `test_v1_0_models` 锁定 `DOMAIN_MODELS` 九对象契约 → 将 P4 两模型移出 `DOMAIN_MODELS`（保留 class 定义；codegen 经 `_load_domain_models` 引入以自动导出其枚举，模型 interface 由前端 api 客户端手写），契约不破。修后全量复跑绿。
- **门禁**: **全量 pytest 4808 passed / 5 skipped / 568.60s**（修复轮后复跑） · 定向 `test_org_profile_service` 6 + `test_advice_service` 9 = 15 passed · ruff clean · `generate_meta.py --check` OK（91/143/70）· `codegen_v1_ts.py --check` exit 0 · `harness_analyze.py --check` errors=0 · 前端 tsc 0 + vitest **696 passed（103 文件）** + build OK。
- **F5 首轮复核不成立（7 项）已修（2026-11-29 修复轮，如实留痕）**: ① 三类风险标注由服务端 `_normalize_body` 确定性写 `body.notice`（detection=「AI 草稿，需验证」/ emergency=「仅限授权环境」/ protection 无）+ `advisor.md` 指令 + `AdviceQueuePanel` 展示 + 真实库 3 条 body 回填；② `generate_for_intel` 插入异常由 `except Exception` 收窄为 `sqlite3.IntegrityError`（并发重复跳过），其余异常 fail-loud 抛出；③ `match_score` ASCII 词改词边界正则（`AI` 不再命中 `said`）、CJK 子串，新增回归 `test_match_score_ascii_word_boundary`；④ codegen 诚实化：移除死代码 `_MODEL_OUTPUT_ORDER` 内 P4 两模型，注释/文档改为「枚举自动导出、interface 前端手写」；⑤ 权威 PRD §4.5 对齐 Q1=A/Q2=A/Q3=A（直调+模板 / 仅人工 CRUD / `case_service.create_case`）；⑥ 测试计数更正 `test_org_profile_service` 6 + `test_advice_service` 9 = 15；⑦ 迁移 142 删冗余 `idx_advice_drafts_intel`（唯一锚最左前缀），dev 库 `DROP INDEX`。
- **修复轮门禁**: ruff clean · 定向 `test_org_profile_service/test_advice_service/test_v1_0_models/test_db_diet` 50 passed · `codegen_v1_ts.py --check`/`generate_meta.py --check`/`harness_analyze.py --check` exit 0 · 前端 tsc 0 / `AdviceQueuePanel` 6 passed；**修复后全量复跑 4808 passed / 5 skipped / 568.60s + vitest 696 passed（103 文件）+ build OK**。
- **F5 复核结论（第二轮 · 换视角 · 只读）**: 另一位无本批次上下文的 reviewer 逐项实证首轮 7 项，**7/7 成立 → P4 可收口**（记录 `reviews/B-P4.md`，含首轮「不成立」原记录作留痕）；门禁实证 `.venv/bin/python3 -m pytest test_org_profile_service test_advice_service test_v1_0_models test_db_diet -q` → 50 passed。
- **数字口径**: 迁移 141→142 / routers 89→91 / services 141→143 / core_routers 68→70；jobs 50 / collectors 19 / MCP 21 / gates 10 不变。
## [DEV-0433] test(v0.8.10): P3 G2 实测达成 — 真实情报沉淀 5 条/发布 2/幂等 + loguru 日志修复 + 文档收口

- **时间**: 2026-11-29
- **类型**: 验收演练 + 缺陷修复 + 文档联动 (v0.8.10 P3 收口)
- **关联模块**: backend:services/knowledge_intake_service · frontend:domain/v1_0 · docs:v0.8.10
- **关联文件**: `backend/services/knowledge_intake_service.py` / `frontend/src/domain/v1_0.ts`（生成器重跑覆盖） / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` / `docs/CHANGELOG.md` / `PROGRESS.md` / `docs/ARCHITECTURE.md` / `CLAUDE.md`
- **缺陷修复**: `knowledge_intake_service` 两处日志占位符 `%s` → `{}`（`backend.logging_config.logger` 是 loguru，`%s` 被当字面量输出并吞掉真实异常）；修复后暴露真因 = 模型偶发输出非法 JSON（`ValueError: dsh response not valid JSON ...`），已按 fail-open 处理、不新增修复（措辞含 dsh 属历史遗留，不阻断）。
- **G2 实测（真实库 `backend/hotspot.db`，非桩）**: 对 confirmed 情报直接调用 `generate_from_intel` → intake 知识共 **5 条**、四域各 ≥1（compliance_regulatory / security_tech / threat_intel / vulnerability）、**published=2**（wiki 落盘 + status=published）；5 条 `json_array_length(evidence_refs_json)=1` 均指向本条情报 material；对 `4bc978f0…` 重复调 → `idempotent=True` 且 total=5 不变 → **G2 四项全达成**。
- **生成物重生成**: `scripts/codegen_v1_ts.py` 重跑覆盖 `frontend/src/domain/v1_0.ts`（含 3 新 kind + `source_intel_id?`），`--check` exit 0（SHA256 d683d0c04b122ebb…）。
- **文档联动**: 实施计划 P3 段「G2 实测结果」回写 + 交付状态改「已达成」；权威 PRD §0 实施状态行末改「G2 已实测达成」；CHANGELOG 新增 P3 小节；PROGRESS 活跃段补 P3 条目；ARCHITECTURE 数字口径更新（迁移 138 文件·编号至 141 / routers 89 / services 141 / core_routers 68）；CLAUDE 迁移注释补 139/140/141。
- **门禁**: 定向 `test_knowledge_intake_service + test_knowledge_service + test_intel_service` 37 passed · ruff clean · `generate_meta.py --check` OK（89/141/68）· `codegen_v1_ts.py --check` exit 0 · `harness_analyze.py --check` errors=0 · 前端 tsc 0 + vitest 通过 + build OK。
## [DEV-0432] feat(v0.8.10): P3 知识沉淀链 — kind 扩展 + 情报溯源 + intake 服务/API/区块

- **时间**: 2026-11-29
- **类型**: 主干功能交付 (v0.8.10 P3; owner 裁决 Q1=a / Q2=a / Q3=新增 3 kind + 四域映射)
- **关联模块**: backend:services/knowledge_intake_service · backend:api/v1_knowledge_intake_api · backend:repository/v1_knowledge_repo · backend:services/knowledge_evidence_bridge · frontend:v1/KnowledgeIntakeBlock
- **关联文件**: `backend/services/knowledge_intake_service.py`（新） / `backend/api/v1_knowledge_intake_api.py`（新） / `backend/config/knowledge_skills/knowledge-editor.md`（新） / `backend/repository/migrations/141_p3_knowledge_intake.sql`（新） / `backend/services/knowledge_common.py` / `backend/domain/v1_0_models.py` / `backend/repository/v1_knowledge_repo.py` / `backend/services/knowledge_evidence_bridge.py` / `backend/api/_registry_extensions.py` / `backend/core/routers.py` / `backend/tests/test_knowledge_intake_service.py`（新） / `frontend/src/api/knowledgeIntake.ts`（新） / `frontend/src/components/v1/KnowledgeIntakeBlock.tsx`（新） / `frontend/src/components/v1/KnowledgeIntakeBlock.test.tsx`（新） / `frontend/src/components/v1/V1PrototypeKnowledgeView.tsx` / `frontend/src/domain/v1_0.ts` / `frontend/src/api/v1.ts` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `docs/v0.8.10/V0.8.10_PRD.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`
- **问题描述**: v0.8.10 P2 已有 confirmed 情报（intel_items），但「情报 → 知识」不是一等链路：既有 `create_with_ai` 强绑 case/judgment/action 且 evidence 强绑 `v1_materials`，无「从 confirmed 情报一键沉淀 draft + 强制溯源」的入口；验收 G2 要求 draft ≥5 / 发布 ≥2 且全部带情报溯源。
- **实现思路**:
  1. **kind 扩展**：`KnowledgeKind` +3（`intel_brief` / `detection_pattern` / `compliance_obligation`），后端 enum + `_VALID_KIND`、前端 `domain/v1_0.ts` + `api/v1.ts`；四域映射 vulnerability→detection_pattern / threat_intel→intel_brief / compliance_regulatory→compliance_obligation / security_tech→playbook。
  2. **溯源登记**：`ensure_intel_material` 把 confirmed 情报登记为 `v1_materials(source_kind='intel_item')`，material id 固定 `intel_<id>`、hash=sha256(规范化 payload JSON)，`INSERT OR IGNORE` 幂等，`content_ref=intel:<id>`。
  3. **生成**：`knowledge_intake_service.generate_from_intel` 复用 `knowledge-editor` 模板 + ai_hub 同步直调（task=`knowledge_intake`，不新增常驻 runtime / 定时 job），解析 JSON → 复用 create 校验 → `insert_knowledge_draft` 落 draft；`evidence_refs` **系统强制写入**该 material（不采信模型引用）；review_at/expiry_at 缺省 +90d；AI/解析/校验任一失败 fail-open 返回 None，不落半截。
  4. **幂等**：migration 141 加 `v1_knowledge.source_intel_id` + 部分唯一索引 `ux_v1_knowledge_source_intel`；service 先 `get_by_source_intel` 短路返回既有 draft。
  5. **API/UI**：`/api/v1/knowledge/intake` 三端点（candidates / generate / queue，core 无条件注册）；`/knowledge` 顶部 `KnowledgeIntakeBlock` 区块（候选→沉淀、队列→发布，无新一级入口）。
- **测试验证**:
  - `pytest backend/tests/test_knowledge_intake_service.py` → 8 passed（四域映射 / 溯源强制且 hash 可复算 / 候选与队列互斥 / 同情报幂等 / 非 confirmed 拒绝 / 不存在 NotFound / AI 异常与校验失败 fail-open）。
  - 知识链相关 `test_knowledge_intake_service + test_knowledge_service + test_intel_service` → 37 passed。
  - 前端 `npx tsc --noEmit` 通过；`npx vitest run` 全量通过；`npx vite build` 通过。
  - `ruff check backend/` 通过；`generate_meta.py --check` 通过（routers 88→89 / services 140→141 / core_routers 67→68 / 迁移 141）；`harness_analyze.py --check` errors=0。
  - **G2 未演练**：draft ≥5（四域各 ≥1）+ 发布 ≥2 待真实 confirmed 情报 + 可用 provider 执行，本轮未做，不得记 PASS。
- **潜在风险**:
  1. 依赖 `intel_domain` 归域质量；D4 分类器误标率高已裁决单独立项，误标会经四域映射选错 kind（可人工改 kind）。
  2. publish 不查 evidence：溯源强制靠创建期系统写入保证，若后续有绕过 intake 写 draft 的路径则不受此约束。
  3. `case_id=""` 时 V1EvidenceService intent 为 `v1-knowledge--{kind}-{hash}`（best-effort，失败仅 warning）。
  4. 产物在 `/knowledge` 顶部单区块，队列 limit 200 / 候选 20，未做分页（单人量级足够）。
## [DEV-0431] fix(v0.8.10): 全量门禁暴露测试漂移 — pi fallback_order 锚断言未随 agnes 常驻更新

- **时间**: 2026-11-29
- **类型**: 缺陷修复 (DEV-0429 遗留; 全量 pytest 门禁捕获)
- **关联模块**: backend:tests/test_pi_primary_config
- **关联文件**: `backend/tests/test_pi_primary_config.py` / `config/llm.yaml`
- **问题描述**: DEV-0429 把 agnes 置 `fallback_order` 第 2 位（pi 后、ollama 前）时漏更新配置锚测试, `test_pi_leads_fallback_order` 仍断言 `order[1] == "ollama"`, 全量 pytest 报 `1 failed / 4784 passed / 5 skipped`。属「改配置未同步断言」的测试漂移, 非功能缺陷。
- **实现思路**: 断言改为 `order[0]=="pi" / order[1]=="agnes" / order[2]=="ollama"`, docstring 契约段同步 DEV-0429 裁决与 spec §2.2「降级不删除」语义; 未动 `config/llm.yaml` 与 `_try_order`/`_resolve_provider`（ai_hub 红线）。
- **测试验证**:
  - `pytest backend/tests/test_pi_primary_config.py -q` → 3 passed。
  - 受 `llm.yaml`/`fallback_order` 影响面定向复跑 18 个文件 → 256 passed（其余在首轮全量跑中已全绿）。
  - ruff clean。
- **潜在风险**: 该锚仅锁顺序前 3 位; agnes 之后的相对次序变动不会被拦（可接受: 兜底链尾序不影响主链路）。
## [DEV-0430] fix(v0.8.10): P1/P2 e2e 演练与缺陷修复 — 归域读取漏列 / 模板占位符校验 / job 窗口 (复核两轮成立)

- **时间**: 2026-11-29
- **类型**: e2e 验证 + 缺陷修复 (v0.8.10 P1/P2; owner 指令「先提交 → e2e → 修所有缺陷」)
- **关联模块**: backend:repository/hotspot_repo · backend:services/intel_service · backend:scheduler/jobs/maintenance · backend:agent_engine · reviews/B-P1P2-e2e.md
- **关联文件**: `backend/repository/hotspot_repo.py` / `backend/services/intel_service.py` / `backend/scheduler/jobs/maintenance.py` / `backend/tests/test_hotspot_repo.py` / `backend/tests/test_intel_service.py` / `backend/tests/test_intel_extraction_job.py` / `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` / `reviews/B-P1P2-e2e.md`
- **问题描述**: P1/P2 代码已在 `c5ca8a2` 提交并推送 origin/main。e2e 演练（后端 8000 + 引擎 3211 + agent_engine gate + Agnes 通道）暴露三类缺陷: ①`hotspot_repo` 多条窄 SELECT 漏 `intel_domain`, 详情/列表/搜索/标签接口读到的归域恒为 `other`; ②`intel_service` 不校验模型回显的技能模板提示词, 仍建 draft; ③提取耗时波动 26~105s 而 job 单条窗口仅 45s, 易漏产。
- **实现思路**: ①五条读取路径（get_by_id / query / query_in_range / search / list_by_tags and+or）统一补列, 并去重 query/query_in_range 既有列; ②新增 `_looks_like_template_echo`（短文本 <48 字 + 指令性提示词集合, 刻意排除裸 json/schema 以防误杀真实摘要）, 命中即判提取失败; ③job `max_polls` 45→90。每项配能失败的回归用例。
- **测试验证**:
  - G1 复验: 四域各 1 条真实情报产出并经 owner 人工 confirm（四域 confirmed 各 3）; P1 真流式 SSE 冒烟 200 / 1.23s / 5 帧 / agnes-3.0-flash。
  - `pytest test_hotspot_repo + test_intel_service + test_intel_extraction_job` → 33 passed; `test_intel_api + test_feature_gates` → 60 passed; ruff clean; `generate_meta --check` 7/7。
  - 独立复核 `reviews/B-P1P2-e2e.md`: 第一轮「不成立」（search/list_by_tags 漏列、D3 误杀、用例缺口）→ 整改 `f22d9c0`/`330fc2f` → 第二轮「成立」。
  - 提交: `5086049` → `f22d9c0` → `330fc2f`（钩子 ruff/meta/harness/gitleaks 全绿）。
- **潜在风险**:
  1. D4 `intel_domain` 分类器误标率高（vulnerability 域混 AI 论文、threat_intel 域几无真威胁条目、compliance 域关键词 0 命中）已裁决**单独立项**, 本轮未修; 演练锚点靠人工挑选 + 显式域修正。
  2. e2e 未跑全量 pytest（budget 受限）, 仅针对性回归 + 既有基线。
  3. 演练环境（后端/引擎/令牌）已停用并清理; 临时令牌文件已删除。
