# DEV_LOG 归档：DEV-0507 ~ DEV-0507

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-08 08:04 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0507] v0.9.0 R2 · KPI 三内核面板（D7：K1 转化+溯源 / K2 回执 / K3 boost_applied，旧 K1~K5 折叠为决策漏斗）

- **时间**: 2026-12-06
- **类型**: 修复批（后端只读聚合 + 既有端点响应扩展 + 前端面板重做；无 migration、**无新增端点** — CR-1 保持）
- **触发**: 计划 §3 R2「KPI 面板按卡 5 重做为三内核视图」（审计 W-6 / K-1；D7 裁决）。
- **内容**:
  - **后端三内核服务**：新增 `backend/services/kernel_kpi_service.py` ——
    `k1_conversion`（近 N 日 `v1_knowledge.created_at` 增量 ÷ `hotspots.ingested_at` 增量 = `drill_v3.py` 同口径；附溯源率 = intel 来源知识 evidence material 全可解析占比，= drill `traceability`）；`k2_receipt` 原样复用 `kpi_service.run_receipt_stats`（不立第二套口径）；`k3_boost` 读 `job_runs` 中 `advice_auto_tick` 的 `meta_json`（V1 起随 instrument_job 落库）取最近一次 + 窗口累计。
  - **端点**：`GET /api/v1/workbench/kpi` 响应新增 `kernels` 字段（**扩展既有端点，不新增路由** — CR-1）。
  - **前端**：`WorkbenchKpiPanel` 顶部三内核卡（K1 转化率+溯源率 / K2 回执率+自动执行+悬挂 / K3 boost_applied 最近+累计，title 带 source 与口径）；旧 K1~K5 日粒度表收进 `<details data-testid="funnel-kpi">`「决策漏斗」折叠区（默认收起，DOM 保留）；`api/workbenchKpi.ts` 增 `KernelKpis` 类型。
  - **守卫**：`backend/tests/test_kernel_kpi.py`（K1 与独立 SQL 复算一致 / K1 溯源 1/2 / K2 与 run_receipt_stats 逐键相等 / K3 最近=6 累计=10 / 空库 None 语义 / API 响应含 kernels）；`WorkbenchKpiPanel.test.tsx` 新增三内核 + 决策漏斗折叠断言。
- **验证**: 后端 `pytest test_kernel_kpi + test_workbench_kpi_api` **12 passed**；ruff 全过；`generate_meta --fix/--check` OK（services 149→**150**，routers 92 不变 = CR-1 delta 0）；前端 `tsc` 0 / 全量 vitest **819 passed / 114 files** / `vite build` exit 0。
- **风险/挂账**: ① K3 仅覆盖 `advice_auto_tick` 已落库的运行（历史 job_runs meta 缺失 → latest=None，不臆造 0）；② K1 分母随 7 日窗口滑动，与 DEV-0467 记录的 79/1139 差异属窗口漂移（复核 B-v0.9.0-final 已定性）；③ R2 剩余 C-4/C-5；④ 本批未提交。
- **关联文件**: `backend/services/kernel_kpi_service.py`(新) · `backend/api/workbench_kpi_api.py` · `backend/tests/test_kernel_kpi.py`(新) · `frontend/src/api/workbenchKpi.ts` · `frontend/src/components/sentinel/advice/WorkbenchKpiPanel{,.test}.tsx` · `README.md`+`PROJECT.md`(数字 --fix) · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` · `DEV_LOG.md`(本条)
