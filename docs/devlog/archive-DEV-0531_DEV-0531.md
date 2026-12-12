# DEV_LOG 归档：DEV-0531 ~ DEV-0531

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 00:36 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0531] 2026-12-08 · 双本体 KPI 口径迁移（阶段 A）· 设计先行 + 删 signals_today/signals_ratio

- **类型**: 架构债拆除（先设计后实现）；零端点增删（routers 81 / services 149 不变）；删 1 metric + 1 service 方法。
- **关联模块**: `kpi:signals_ratio` · `metric:signals_today` · `v1_signals_api:freeze`。
- **关联设计**: `docs/audit/DUAL_ONTOLOGY_KPI_MIGRATION_2026-12-08.md`（新增，先设计后实现）。
- **背景**: `docs/audit/REPO_QUALITY_ANALYSIS_2026-12-07.md` D4「双本体拖累 KPI」判 P1；owner 指示"单独开一批、先做 KPI 口径迁移设计再做删表"。
- **复核更正（审计 D4 事实纠偏）**: 审计把 `v1_materials` 9411 / `v1_signals` 9305 统称"零消费者应删"，**复核实测两表承重不同、不能一起删**：
  - `v1_materials` **承重** —— `source_kind='intel_item'` **107 行**是 K1 溯源链锚点（`v1_knowledge.source_intel_id` **107** 一一对应；`kernel_kpi.trace_rate` / `judgment_service` / `case_service` / `knowledge_common` / `knowledge_ai` 校验读）。**不可删**，只待清 `source_kind='url'` 9306 行存量。
  - `v1_signals` **近死表** —— 自动采集桥 V3-2 已删，最后写入 2026-12-02；前端 `/api/v1/signals` fetch 零调用；仅剩 3 处 KPI/metric 计数 + `commit_intent` 显式路径 + `case_service` 立项绑定。
  → **真问题是"KPI 把停写只读投影当分母"，不是"删两张表"**。故本批先迁 KPI 口径，暂不删表。
- **核心变更（阶段 A，只改读点不删数据）**:
  - `backend/config/metric_registry.py`: 删 `signals_today` 注册项 + 从 `metric_window` 的当日窗口集合移除；未知 id 走 `metric_definition` KeyError。
  - `backend/services/metric_service.py`: 删 `signals_today` 分支。
  - `backend/services/kpi_service.py`: 删死方法 `signals_ratio`（零调用、分子为停写表恒失真）；更新模块 docstring。
  - `backend/api/v1_signals_api.py`: 顶部标注「待退役」，入 C-5 冻结候选第三批。
  - `docs/v0.9.0/V0.9.0_C5_ENDPOINT_FREEZE_2026-12-06.md`: 新增 §5 第三批候选行（含审计脚本假阳性说明）。
  - `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §3.1: 回写 KPI 迁移结论 + `v1_materials` 不可删的复核更正。
  - 测试更新: `test_metric_registry.py`（11→10 metric，删 signals_today 断言）；`test_kpi_api.py`（删 `test_signals_ratio_reference_math`）。
- **未做（设计 §5 阶段 B/C，需 owner 裁决/数据演练）**: B = 清 `v1_materials` url 9306 行；C = `v1_signals`/`v1_subjects` 整表 DROP（依赖 `commit_intent` 去留裁决）。`triage_latency` 保留读 `v1_signals`（无 case→intel 直连路径，历史只读投影仍有效，如实记录样本冻结）。
- **测试验证**:
  - 定向: `pytest test_kpi_api test_metric_registry test_workbench_kpi_api test_kernel_kpi test_v1_signals_api test_signal_service test_workflow* -q` → **50 passed**；metric 单测 16 passed。
  - 全量 pytest（排除容器不可用 sandbox/socket 5 文件）: **4884 passed / 5 skipped / 0 failed**（746s；较上批 4886 净 −2 = 删 `test_signals_ratio_reference_math` + 1 signals 断言）。
  - 静态门: `ruff check` 六文件 All passed；`generate_meta --check` 81/71/149/150/21 OK（routers/services 不变，未删 router）。
  - 审计脚本: `audit_zero_consumption_endpoints.py --json` 仍 383 端点 / 80 零消费（本批未动路由）。
- **潜在风险**: ① `triage_latency` 依赖的 `v1_signals` 只读投影样本会"冻结"在 2026-12-02（signal 停写后不新增），前端 `WorkflowOverviewPanel` 显示的分诊时延不再随新 case 更新——属产品口径事实（signal 停产），已在设计文档如实登记，非代码缺陷；
  ② `GET /api/metrics/signals_today` 现由 `health_stats.metric` 捕获 `metric_definition` 的 KeyError → 返回 **404**（非 500，已实测代码路径），语义为「未知 metric」；若产品要求 410 Gone 语义，下批随 C-5 统一垫片；
  ③ 阶段 B 删 9306 行真实数据前须备份 + 回滚演练，不可无备份直删。
