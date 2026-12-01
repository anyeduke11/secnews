# F5 独立复核 — v0.8.12 B4（KPI 面板 K1~K5 / 降 knowledge:ai_fail / θ 周抽检口径）

- **复核日期**: 2026-12-01
- **复核人**: 无上下文只读 reviewer（Explore 型，两轮）+ 主 agent 实跑补验
- **流程偏离披露（必须如实，勿与 B1~B3 混读）**:
  1. **首轮判定文本已不可恢复**：首轮（B4 交付当时）复核只在会话内输出、未落盘，会话压缩后原文丢失（reviewer 自证：`reviews/` 无 `B-v0.8.12-B4.md`、全仓 `grep F-16 / DEV-0458` 无命中）。本文件 F-1~F-16 为 **reviewer 换视角重跑（第二轮）** 所得，全部证据为其当轮自行复算/实跑。
  2. 首轮 findings 的处置结果另列「首轮 findings 与处置」表，由 reviewer 第二轮只读复验。
  3. **全量实跑由主 agent 完成**：reviewer 仅跑定向子集（`pytest -k "kpi or failure_archive or ai_failure or auto_confirm"` → 15 passed / 交叉核对 collection 4,933；`vitest run src/components/sentinel/advice` → 19 passed；`tsc --noEmit` exit 0），后端全量 pytest / 全量 vitest / `vite build` 由主 agent 实跑，数值单列不冒充 reviewer 结论。
  4. reviewer 未修改任何文件（只读），修复动作全部由主 agent 执行。

## 逐项结论（第二轮重跑判定）

| # | 断言 | 结论 | 证据 |
|---|---|---|---|
| F-1 | 4.1 交付「面板 + 聚合查询」K1~K5 日粒度（FR-P1-02 / AC-15） | **成立** | 服务 `backend/services/workbench_kpi_service.py`（NOTES L27-56、返回体 L158）；API `backend/api/workbench_kpi_api.py`（32 行 ≤150，L31 调 `get_daily_kpi(days)`）；面板 `WorkbenchKpiPanel.tsx:56` |
| F-2 | K5「从 0% 起算」口径正确 | **成立** | notes L52-54：B1（migration 145）起阻断必落 decision+reason → 理论 100%；B1 前不落库故基线从 0 起算；当日 0 行 → `value=null`（`_rate` 分母 0 返回 None） |
| F-3 | KPI router 已注册且入 core 白名单（无重复注册） | **成立** | `backend/api/_registry_extensions.py:105-106` include_router(tags=workbench-kpi)；`backend/core/routers.py:78` `"workbench_kpi_api"`（无条件注册注释）；`test_core_routers_completeness.py` 首轮实跑 4 passed；`generate_meta --check` 计 routers 94 / core_routers 73 exit 0 |
| F-4 | NAV3 硬规则 0：零新路由/菜单/壳 | **成立** | 挂载仅 `frontend/src/components/sentinel/WorkbenchPage.tsx:15` import + `:124 <WorkbenchKpiPanel />`（页内区块）；无新路由文件；`git diff --stat -- frontend/src/App.tsx` 空（首轮） |
| F-5 | 前端三门绿 | **成立** | `tsc --noEmit` exit 0；`vitest run src/components/sentinel/advice` **19 passed**（colocated `WorkbenchKpiPanel.test.tsx` 4 例在位）；全量见「主 agent 实跑」 |
| F-6 | notes 键集合与前端列 key 一一对应（口径可达消费者） | **成立（修复后）** | 前端 `notes[col.key]` 动态索引（L53 单元格 / L110 表头 / L115 unit），后端 NOTES 随响应整体下发（L158）；首轮孤儿键 `k1_suppressed` 已并入 `k1`，`grep -rn k1_suppressed` 全域零命中 |
| F-7 | 架构数字门禁与文档一致 | **成立（修复后）** | 首轮**不成立**（`ARCHITECTURE.md:7/:31` 仍 92/52/146/71 而 `--check` exit 0——门禁 `_ARCH_NUM_PATTERNS` 只覆盖五类槽位，不核对叙述行/图行）。现 L7=94/53/19/151/73、L31=94/151、L33=53 jobs、L40=53 repo；`--check` 输出 `{"jobs":53,"collectors":19,"routers":94,"services":151,"core_routers":73}` + 「AGENTS.md 数字一致性 7/7」 |
| F-8 | 4.2 失败样本留档已交付 | **成立** | `backend/services/ai_failure_archive.py:34 archive_failure(...)` → `ai-failures-YYYY-%m-%d.jsonl`（L59-61 纯追加） |
| F-9 | 留档字段白名单与声明一致 | **成立** | L50-58 恰为 ts / stage / ref / input_sha256(16 hex) / input_head[:200] / raw[:2048（`_RAW_LIMIT` L26）] / error[:500]；docstring L5-7 逐项对齐（本轮补写） |
| F-10 | 留档为旁路且不入库、测试可隔离 | **成立** | L62-63 `except Exception → logger.warning`（不抛）；默认目录 L25 `<repo>/workspace/ai-failures`；env 重定向 L29-31；`.gitignore:189 /workspace/*/` 命中（`git check-ignore -v` 首轮实证） |
| F-11 | 4.3 θ 抽检口径入 RUNBOOK（含记录表与判据） | **成立** | `docs/RUNBOOK.md:240-279`：采样 SQL + 反向抽检 SQL、记录表列定义 L267-268、AC-03/S2/S1/S6 判据 L270-275、全程只读声明 L242 |
| F-12 | θ 现状描述与代码真值一致 | **成立（修复后）** | 默认 0.6 `maintenance.py:83`、env L93、clamp L95、判定 `:138 if conf >= auto_conf`；首轮「θ=1.0 = 全量停」措辞过头，现 RUNBOOK:276-279 已改「**非绝对全停**（恰为 1.0 仍会确认，快照实测 0 行）」 |
| F-13 | 重试语义与 ai_fail 判据未被改坏 | **成立** | `knowledge_intake_service.py:167 _MAX_ATTEMPTS = 3`（1+2，pi 串行无 sleep）；末次 log+archive+return None；打点判据 `workbench_pilot_service.py:286 detail="ok" if out else "ai_fail"` 未变；`test_workbench_pilot_retry.py` 首轮实跑 **6 passed in 1.41s** |
| F-14 | 红线：未动 ai_hub、未新增 gate | **成立** | `git status --short` 脏清单无 `backend/services/ai_hub/`；`feature_gates.toml` 改动为 v0.8.11 R1 遗留，B4 未加键（10 gate 口径未变） |
| F-15 | 图内 `repository/ 48` 与实测一致 | **不成立 → 本批已修** | 实测 `ls backend/repository/*_repo.py | wc -l` = **53**（全部 .py 54）；文档原写 48、`CLAUDE.md` 原写 46。两处已改 53；该槽位不在五类门禁内，属人工同步项（已写入 L7 注记） |
| F-16 | 壳口径 / DEV_LOG 联动已同步 | **不成立 → 本批已修** | ①`ARCHITECTURE.md:14/:27` 原仍写「SentinelShell 四菜单」，与 2026-12-01 R4 NAV3 裁决冲突（属 DEV-0448 遗留未覆盖文件，非 B4 引入）——现改 NAV3 三菜单 + `/knowledge` `/action` 路由直达注记；②`DEV-0458` 在 L7 被引用而 DEV_LOG 无该条目（悬空）——本次收口同批补登 DEV-0458 |

## 首轮 findings 与处置

| 首轮 findings | 级别 | 处置 |
|---|---|---|
| F-7 架构数字文档漂移（`--check` 盲区） | 必须修 | 已修 L7/L31（含门禁盲区自认注记） |
| NOTES 三处口径漂移（K3 条目级 max 未声明 / K4 分子分母不同池未点破 / `k1_suppressed` 前端无消费者） | 建议修 | 已修：K3 改「每条目取最高 match_score 后求均值（非行级均值）」；K4 加「⚠️ 分子/分母不同池 → 比值非每条平均动作数」；`k1_suppressed` 内容并入 `k1` 并删孤儿键（前端零改动即透传） |
| RUNBOOK「67 条存量」已过期、「θ=1.0 = 全量停」过头 | 建议修 | 已修：97 条 + 「取证快照 2026-12-01，以当次 SQL 实测为准」；回滚底线改「非绝对全停」 |
| `ai_failure_archive` docstring 未写保留策略与 input_head 语义 | 建议修 | 已修：字段白名单逐项 + 「无自动保留/清理策略」 |
| ai_fail 基线「8 次」引用位置误记 | 记录 | 「8」为**全矩阵口径**（full 4 + no_advice 2 + no_action 2，每配置 n=30；`*_b4retry.json` 各 5 条 ai_fail=0），出处应为 `V0.8.12_PRD.md:155`(RQ-11) 与 `V0.8.12_ABLATION_REPORT.md:61`，**不是** `V0.8.12_DEV_PLAN.md:46` |
| 全量 4,928 与预期 4,927 差 1 例 | 记录 | 归因：基线 4,915 是 **B2 时点**全量数；B3.1 新增 `test_advice_service.py:177 test_dismiss_with_reason_persists_trace`（+1）后 B3 只跑定向未跑全量；4,915+1+12(B4)=4,928 自洽 |

## 主 agent 实跑（第二轮复算）

| 项 | 结果 |
|---|---|
| `.venv/bin/python3 -m pytest backend/tests/ -q --tb=short`（补强后复跑） | **4,929 passed / 5 skipped, 0 failed**（528.72s）＝首轮 4,928 + 1（`TestRealAppRegistration` 生产装配断言） |
| 首轮全量（修文档前） | **4,928 passed / 5 skipped**，0 failed，585.83s |
| `pytest test_workbench_kpi_api.py test_workbench_pilot_retry.py -q` | **12 passed**（6+6） |
| `.venv/bin/python3 -m ruff check backend/` | All checks passed |
| `python scripts/generate_meta.py --check` | exit 0（五类数字 + AGENTS 7/7） |
| `npx tsc --noEmit` / `npx vitest run`（全量） | exit 0 / **112 files 758 passed**（较 DEV-0457 的 753 +5：B4.1 新组件测试 4 例，余 1 例未逐文件归因，0 失败） |
| `npx vite build --logLevel warn`（收口补跑） | **exit 0**，仅既有告警（browserslist 数据过期 + chunk >500kB 提示），无新增错误 |
| E2E 浏览器走查 `http://localhost:8898/work`（收口补跑） | **PASS** — 面板 7 列齐、逐格与后端实测一致、空样本渲染 `—`、notes tooltip 透传 6 段、console error 0 条（详见「已知限制 §3」） |

## 已知限制（非缺陷，owner 约束）

1. **全批未 commit**：B1~B4 全部改动与 B4 新增文件（`workbench_kpi_service.py` / `ai_failure_archive.py` / `workbench_kpi_api.py` / `WorkbenchKpiPanel.tsx` 等）均为工作树未跟踪状态（HEAD=`491e84c`）——owner 明令禁止 git 操作，故「干净检出可复现」这一 CI 维度本轮不可验证，须由 owner 提交后由 CI 补证。
2. **AC-13 正式验收未做**：本批 ai_fail 降低以 `test_workbench_pilot_retry.py` 单测 + 已有 5×2 短跑产物为据，未复跑完整 n=30 消融（真实 pi，待 owner 决定）。
3. **E2E 浏览器走查（收口批已做，PASS）**：`scripts/restart_backend.sh` 重启 8000（旧进程 PID 41283 早于 router 落地，`curl` 返 `E_NOT_FOUND`）后，用内置浏览器走查 `http://localhost:8898/work`：
   - 面板渲染唯一 `<table>`，表头 7 列 = `日期 / K1 决策完成率 / K2 建议覆盖率 / K3 可执行度 / K4 人工干预 / K5 阻断可审计 / 判定条目`，与后端列序一致；无独立天数选择器（固定 `days=7`，页面文案「近 7 日」）。
   - **前后端口径逐格对账一致**：2026-12-01 行 `100.0% 1/1 · 0.0% 0/1 · — · 0.00/条 0/1 · 100.0% 3/3 · 判定条目 1` 与 `GET /api/v1/workbench/kpi?days=3` 实测 `k1{1.0,1,1}/k2{0.0,0,1}/k3{null}/k4{0.0,0,1}/k5{1.0,3,3}` 完全对应；2026-11-29 行 `100.0% 1/1 · 100.0% 1/1 · 0.50 · 3.00/条 · — · 1` 亦为真实历史值。
   - **空样本不伪装 0%**：2026-11-30（`entries_judged=0`）五列全渲染为 `—`，非 `0.0%`。
   - **notes 透传实证**：表头与单元格 `[title]` 含 K1~K5 + 「条目口径」共 6 段后端 NOTES 原文（含 K4「⚠️ 分子/分母不同池」警示），闭合 F-6 的「口径可达消费者」。
   - **控制台零 error**：28 行消息中 error 级 0 条，仅 React Router v7 future-flag 提示 2 条（既有，与本批无关）。
   - 残余：G1 期需 owner 实机复看窄屏（≤768px）横向溢出，本轮只验桌面宽度。
4. **K3/K4 为代理口径**：生产 `match_score` 是画像词面确定性分（非 harness grader LLM 分）、K4 无人工动作台账；差异已在 notes 声明，面板 `目标 ≥0.70 / ≤0.10` 文案与生产量纲并存属可接受风险，G1 试点期观察是否需改文案。
5. **θ 抽检记录表未建**：RUNBOOK 只给口径与列定义，实际周表由 owner 按 §抽检 手工落（B4.3 范围＝口径入册，非建表）。
6. **测试隔离（首轮 reviewer 提出 → 收口时核实并处置）**：
   - ① **记录纠正（fail loud）**：首轮所称「`backend/tests/conftest.py:88` 用 `setdefault` 且位于 try 块内，
     存在静默不重定向窗口」**与仓库现状不符**——实为 `backend/tests/conftest.py:80` 的模块级**强制赋值**
     `os.environ["HOTSPOT_AI_FAILURE_ARCHIVE_DIR"] = str(_ISOLATION_ROOT / "ai-failures")`（本批 diff 新增行，
     非 `setdefault`、不在 try 内），guarded 模式下无该窗口。唯一残余：`HOTSPOT_TEST_UNGUARDED=1`
     （live/soak 专用逃生阀）时不设此 env，留档落真实 `workspace/`——该模式本就打真实 LLM、留真实失败样本，
     判定为可接受，不改。**结论：①不成立（原记录有误），本条即更正。**
   - ② **已补强（收口批）**：新增 `TestRealAppRegistration::test_route_reachable_in_production_app`，断言
     `backend.main.app.openapi()["paths"]` 含 `/api/v1/workbench/kpi` 且方法为 `get`，闭合「裸 `FastAPI()`
     用例不证明生产装配可达」缺口。踩坑实录：本仓 FastAPI 版本 `include_router` 生成 **`_IncludedRouter`
     节点（实测 90 个，无 `.path` 属性）**，用 `{r.path for r in app.routes}` 取路径会**假阴性**
     （实测 97 routes / 仅 8 个 distinct path，首版补强用例因此误判「未注册」）→ 断言必须走 openapi 契约面。
     定向复跑 `test_workbench_kpi_api.py + test_workbench_pilot_retry.py` → **13 passed**（6+1+6）。

## 结论

**成立（PASS with findings 已闭合）**——16 项中 14 项直接成立、F-15/F-16 首轮不成立项本批已全部修复并复验；首轮 4 条建议修 + 2 条记录项已落；收口补强另计 1 例生产装配断言（§6-②）+ 1 条记录更正（§6-①）。B4 三子任务（4.1 KPI 面板 / 4.2 ai_fail 留档与重试 / 4.3 θ 抽检口径）交付成立，`docs/ARCHITECTURE.md` 与 `CLAUDE.md` 数字及 NAV3 口径同步完成。

**owner 决策（2026-12-01 收口会话）**：①AC-13 正式 n=30 消融**暂缓**，并入 G1 试点期观察；②**G1 内部试点即日启动**（单机 1 周、只观察不采纳，KPI 面板 + θ 周抽检为其观察工具）；③E2E 浏览器走查 KPI 面板与测试隔离加固**同批执行**（结果见「主 agent 实跑」表补记）。仍待 owner：git 提交与 CI 补证。
