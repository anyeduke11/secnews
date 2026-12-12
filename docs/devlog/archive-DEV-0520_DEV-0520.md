# DEV_LOG 归档：DEV-0520 ~ DEV-0520

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-10 12:50 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0520] 2026-12-07 · v0.9.0 R2 / C-5 第二批退役 · 15 端点 / 6 路由文件 + 7 条 410 垫片 + tech_stack 域路由面/gate 退场（服务与表遗留见 ④）

- **类型**: Backend API 退役（CR-1 端点净减的执行面）+ feature gate 收敛 + 前端 gate 消费面同步（无新增端点；CR-1 净 −15 ≤ 0 ✓ / CR-3 出口口径**无法判定**，见验证段）
- **关联文件**: 删 `backend/api/tech_stack.py`、`backend/api/image.py`、`backend/api/kl_metrics_api.py`、`backend/api/kl_rollback_api.py`、`backend/api/knowledge_classify_api.py`、`backend/api/kpi_api.py`；改 `backend/main.py`（`_RETIRED_PREFIXES` +7 = 12 条）、`backend/api/_registry_core.py`、`backend/api/_registry_flags.py`、`backend/core/routers.py`、`backend/extensions/__init__.py`、`backend/config/feature_gates.toml`、`backend/api/settings_flags_api.py`、`backend/tests/test_retired_endpoints_410.py`、`backend/tests/test_kpi_api.py`、`backend/tests/test_kl_metrics.py`、`backend/tests/test_phase10_integration.py`、`backend/tests/test_t5_trigger.py`、`backend/tests/test_api_layer_guard.py`、`backend/tests/test_feature_gates.py`、`backend/tests/test_settings_flags_api.py`、`backend/tests/conftest.py`、`frontend/src/hooks/useFeatureFlags.ts`、`frontend/src/App.test.tsx`、`frontend/src/components/settings/FeatureGatesCard.tsx`、`frontend/src/components/settings/FeatureGatesCard.test.tsx`、`AGENTS.md`、`docs/v0.9.0/V0.9.0_C5_ENDPOINT_FREEZE_2026-12-06.md`、`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`；删测 `backend/tests/test_image_api.py`、`backend/tests/test_tech_stack_api.py`
- **背景**: C-5 第一批（DEV-0509）后出口「零消费端点 ≤60」未达成（strict 95 / baseline 106），冻结清单 §5 第二批候选已点名六组；owner 裁决（2026-12-07）「推进 C-5 第二批退役 + 统一 410 垫片，CR-1 净增 ≤0」。`tech_stack` 域经零消费审计确认前端/脚本/runbook 三面全零，连同其 extension gate 键一并退场。
- **内容**:
  1. **15 端点 / 6 路由文件删除**：`tech_stack` 5（list/create/detail `{tech_id}` GET+DELETE）· `image` 2（generate/understand）· `kl_metrics_api` 4（metrics/counters/stage-counts/**health**；审计记 4、第一批后台账误记 3 漏 health，本批已按 git HEAD 实测回改三处文档）· `kl_rollback` 1（POST `/{item_id}`）· `knowledge_classify` 2（batch/stats）· `ops/kpi` 1。
  2. **统一 410 垫片 5 → 12 条**（`main.py::_RETIRED_PREFIXES`，沿用第一批五键契约 `detail / code=E_GONE / deprecated_since=0.9.0 / replacement / sunset_date=0.9.0`）：新增 `/api/tech-stack`、`/api/image`、`/api/kl/metrics`、`/api/kl/health`、`/api/kl/rollback`、`/api/knowledge/classify`、`/api/ops/kpi` 七前缀；replacement 逐字对齐归属（内部实现 → `internal: …`，作业 → `job: knowledge_classify_job`，路由迁移 → `/api/health`，无替代 → None）。`register_routers()` 先于垫片注册 ⇒ 存活路由优先匹配。
  3. **遮蔽审计**：`backend/api/knowledge.py` 为聚合器（裸 `APIRouter()`、无装饰器、include 6 子 router 且 prefix 由子 router 自带），全仓无存活单段动态路由吞掉新前缀；`knowledge_import.py` 仅注释提及 classify 拆分史，无路由残留 → 7 条新垫片 410 语义可达性成立。
  4. **gate 收敛 10 → 9**：`feature_gates.toml` 删 `tech_stack` 键（留退役注释）；`_registry_flags` / `core/routers.py` 注册面同步；`settings_flags_api.py` 按 `extension_names()` 自动收敛输出键；`AGENTS.md` 开关源段改「**9 gate**: 默认开启 8」。
  5. **前端 gate 消费面**：`useFeatureFlags.ts` 删接口/默认值/映射三处 `techStack`；`FeatureGatesCard.tsx` 删 `tech_stack` 描述并把注释更新为「C-5 删 tech_stack 后共 9 键」；`App.test.tsx` mock 与 `FeatureGatesCard.test.tsx`（NAMES/count/测试名/toHaveLength）同步为 9。
  6. **守卫测试同步**：`test_retired_endpoints_410.py` — `RETIRED_PREFIXES` 期望表 +7 键（与 main.py 逐字一致）、写方法用例 +3（`POST /api/knowledge/classify/batch`、`/api/kl/rollback/probe`、`/api/image/generate` → 410）、生产 openapi 无退役路径断言 +12 条、模块不可 import 断言 +6。
- **验证**: 定向守卫/回归 `test_retired_endpoints_410 + test_core_routers_completeness + test_feature_gates + test_settings_flags_api` **62 passed**（此前写 `test_core_routers`，实测仓内**仅** `backend/tests/test_core_routers_completeness.py`，无同名文件 —— F5 F-11 成立）；本批触及的其余 5 测试文件 **35 passed**；`test_kl_metrics + test_retired_endpoints_410` 复跑 **17 passed**；`ruff check backend/` All checks passed（含 `test_kl_metrics.py` I001 修复后复验）；`scripts/generate_meta.py --fix` AST 同步 **routers 87 → 81**、**core_routers 76 → 71**，`--check` 7/7 全绿；`generate_agent_docs.py --check` OK；`harness_analyze.py --check` exit 0；前端 `tsc --noEmit` **0** / vitest **845 passed / 117 files**。**`@router.*` 口径回改（F5 F-07，本代理复算背书）**：此前写「装饰器计数 398 → 383」，**398 在 git 任何口径下均不可复现**
  （`git grep -hoE "@router\.(get|post|put|patch|delete)" <ref> -- backend/api | wc -l`：`219d29ec`=430 / `41ae4918`=**422** / `d2a492b3`=**422** / `5315d3e8`=**383** / HEAD=**383**；
  限定 `backend/api/*.py` 同为 422→383）。398 的真实来源是 **C-5 冻结清单的「端点总数」口径**（`docs/v0.9.0/V0.9.0_C5_ENDPOINT_FREEZE_2026-12-06.md:42`「端点总数 398」、`:48`「反事实 398+24=422」），
  与 `@router.*` 计数**不是同一口径** → 登记值改为「git 可取证 **422 → 383**（次批 −15、首批 −24）；398 为冻结清单端点数口径」；净增 ≤0 的 CR-1 判定不变。
  `scripts/audit_zero_consumption_endpoints.py` 两档实测端点 **383**、零消费 strict **80** / baseline **91**（与 95−15 / 106−15 账目自洽）。
  **CR-3 出口无法判定（F5 F-09）**：计划 CR-3 写「路由数只降不升（36 → ≤30，按卡 3 方案 A）＋路由静态守卫测试」，但本仓实测
  `frontend/src/routes/index.tsx` `<Route` **55**、unique `path="` **50**（`grep -c`/`sort -u`）—— 36/≤30 属**页面数口径**、与 `<Route` 计数无桥接定义，且仓内**无对应静态守卫测试**；
  此前「`<Route` 55 持平 ✓」是按自择口径判的，**不能算作计划出口达成**，改为「按出口原样判定：无法判定」，口径桥接待 owner 明确。
  backend 全量 pytest（本批终态复跑）：**4943 passed / 5 skipped / 0 failed**（归因 4964 − 31 + 10 中「删 31 用例」为**未逐条核对的估算**，F5 F-12；
  取证点（2026-12-07 F5 回改后终版）：**收口批 tip commit `589a244e` 工作树本代理亲跑 480.42s / exit 0（4943+5skip）**，`docs/ARCHITECTURE.md` L7 记 4,928 为 **2026-12-06 R2 收口基线**（该行已声明 pytest 数非 AST 反推、人工维护 —— 与 4943 并存可解释）；
  另两次同数记录 DEV-0523 批 766.81s、复核时点 1077.49s —— 后者的**执行方本代理无法自证**（系前序会话登记），故本条不再声称「本批工作树两次」，改以 tip commit 亲跑值 + CI `backend` job 1020s success 为权威取证）。
- **遗留**: ① **出口「零消费端点 ≤60」两批后仍未达成** — strict 80 扣外部 agent 面 12（agent-engine 7 / agents 2 / wiki 3；mcp 面因 gate 默认关不入 openapi 装配面）= **68 > 60**；原条件算术 `106−24−15−15=52` 依赖审计原 106/433 不可复现口径，台账 §5 已如实修正。剩余大头为未点名域 `sources` 17 / `observability` 11 / `kl` 9 / `knowledge` 9，压入 ≤60 需第三批退役，**是否开第三批待 owner 裁决**（未粉饰、未缩范围）。② 410 垫片 sunset 后需物理摘除（当前统一挂 0.9.0）。③ `kl/health` 语义由 `/api/health` 承接，前端未消费故无迁移工作量。
  ④ **tech_stack 域未「整体」退场（F5 复核 Major，本代理复算成立）**：本批只退**路由面 + gate + 前端消费面**，服务与数据层仍是孤儿 ——
  `backend/services/tech_stack_service.py`（1188B）**零外部引用**（`grep -rn "tech_stack_service\|TechStackService" backend scripts --include="*.py"` 仅命中该文件自身）、
  `backend/repository/tech_stack_repo.py` 仅被上述 service 引用、`tech_stack` 表仍在现库（`sqlite_master` 命中，**0 行**；migration `137` 只 disable `tech_stack_cve` 告警规则，未 DROP 该表）。
  二者仍计入 `generate_meta` 门禁数字 `services: 149`。摘除需新 migration（DROP TABLE）+ services 数字 AST 同步，属独立清理批，本批未做（Rule 3 不扩面），**登记为 C-5 第三批同批候选**。
- **关联**: 计划 §3「R2 执行状态 · C-5 第二批执行状态」行；`docs/v0.9.0/V0.9.0_C5_ENDPOINT_FREEZE_2026-12-06.md` §4.1 / §5；DEV-0509（第一批）；本批复核 `reviews/B-R0.5-C5B2.md`。
