# DEV_LOG 归档：DEV-0457 ~ DEV-0453

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-03 08:00 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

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
