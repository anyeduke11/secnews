# DEV_LOG 归档：DEV-0458 ~ DEV-0458

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-03 12:13 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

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
