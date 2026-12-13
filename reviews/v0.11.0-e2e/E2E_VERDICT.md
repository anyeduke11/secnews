# E2E 缺陷登记的主线裁决（2026-12-13）

对象：`E2E_REPORT.md`（独立 e2e-runner agent 产出，六场景：4 成立 / 2 无法判定）。
本文件是实现侧对报告内登记的 D1/D2 的**处置与复测记录**，不推翻报告的实测事实，
只对「是否契约违背」给出带证据的裁决。三态口径同规则 2。

## D1（报告判「中危契约违背」）→ 裁决：**不成立**（复现路径混淆，非契约缺陷）

- 报告实测：AI 通道全挂时 `POST /api/v1/advice/generate` → `200 {items:[], failed:false}`，
  且服务端无 warning。
- 代码路径核查（`advice_service.py:477-494`）：AI 调用**抛异常** → warning +
  `return None` → API `failed: true`（advice_api.py:69）；返回不可解析 →
  重试 2 次各 warning → `return None` → 同样 `failed: true`。「无 warning 且
  failed:false」只能发生在 **AI 根本未被调用** 的分支：
  ① 三类幂等锚点已齐（`missing` 空 `continue`）或 ② 候选画像全被相关性阻断
  （B3 分支落 suppressions）。E2E 用活库副本（存量 12 条 drafts）复现，命中
  路径①——**该语义是幂等正确行为，不是违背**。
- 复测钉死（`backend/tests/test_advice_api.py`，E2E 前 API 层从未覆盖 failed 面）：
  1. `test_generate_ai_exception_reports_failed_true` —— caller 抛异常 → `failed:true` ✅
  2. `test_generate_unparseable_output_reports_failed_true` —— 输出不可解析 → `failed:true` ✅
  3. `test_generate_idempotent_all_anchored_failed_false` —— 锚齐二次调用 **不触 AI**
     （call 计数断言）→ `failed:false items:[]` ✅ ← E2E 所踩即此路径
  - 实测：`pytest backend/tests/test_advice_api.py -q` → 8 passed。
- 残留的真实缺口（非 D1 原表述）：前端对「幂等已有建议」与「本轮确无相关建议」
  呈现同形（items:[]）——属 FR-4 队列已有数据兜底显示，无信息错误；不改契约。

## D2（报告判「观察池候选」）→ 裁决：**成立**，已按守卫测试优先修复

- 主线程只读复核：活库 `sqlite_master` 无任何 `%collection%` 表，而
  `schema_version` 已录 `001_init` 与 `041_v1.8_collect_running_status`
  （041 为 create-new→copy→drop→rename，正常链后表必在）→ 活库带外漂移坐实；
  新鲜迁移库正常（与报告一致）。漂移成因**未证实**（观察）。
- 影响：`/api/health` collectors 组件报错、采集心跳 `collection_runs` 写库在活库
  静默失效（collect 侧 fail-soft）。
- 修复：新增迁移 `161_collection_runs_refix.sql`（幂等补建至 041 终态 + 三索引，
  健康库 no-op）+ `161_collection_runs_refix_down.sql`（含「表已有数据禁盲跑」
  边界注记，157_down 先例）。**活库在 owner 下次重启时由 runner 自动自愈**。
- 守卫：`test_fr14_migration_down.py`——RANGE 扩至 151–161、roundtrip 复跑通过、
  新增 `test_161_recreates_missing_table`（缺失→补建→running 可写→索引齐→
  健康态重放不毁数据）。实测 5 passed。
- 数字：migrations 167→**169**（157 up + 12 down），`generate_meta --check` 绿。

## 场景 2/3「无法判定」的收口条件（移交 B6 重启走查）

LLM 供应任一通道可用后复跑报告附录命令：行链 HTTP 全链 + 新生成 advice 的
provider 标注落库（`advice_drafts.provider` 非 NULL）+ 横幅活数据实证。
环境性缺口，不阻断 spec 验收（PRD R1 已备静态兜底口径）。
