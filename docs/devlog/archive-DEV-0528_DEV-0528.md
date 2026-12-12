# DEV_LOG 归档：DEV-0528 ~ DEV-0528

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-12 23:18 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0528] 2026-12-07 · v0.9.0 治理批 P0-3 · 巨型文件拆分（prompts / maintenance_service）+ 行数守卫

- **类型**: 重构（纯物理搬迁，零行为变更）；新增守卫。零端点/路由变更（CR-1 净增 0），services 计数保持 149。
- **背景**: 外部分析指出巨型文件可维护性下降。本批先把「口头约定」变成可失败守卫，再拆两个可机械搬迁的文件。
- **内容**:
  1. **行数守卫**（`backend/tests/test_large_file_guard.py` 新建）: 阈值 800 行；三条断言 = 超阈值必须登记 / 登记项只减不增 / 失效登记必须删除。
     负例实证：注入 801 行探针文件 → 变红（`{'backend/_large_probe.py': 801}`），删除后复绿。
  2. **守卫首次扫描即发现 5 个此前无人登记的存量巨型文件**：`scheduler/jobs/maintenance.py` **1599** / `repository/hotspot_repo.py` **1578** /
     `collectors/fetchers.py` **1043** / `repository/db.py` **837** / `repository/knowledge_repo.py` **817**。本批只登记锁「不增长」，不拆（改面过大会失控）。
  3. **`services/ai_hub/prompts.py` 1019 行 → 包 `prompts/`**（8 文件，最大 251 行）：`_scoring` / `deep_read` / `cve_brief` / `inspection` /
     `knowledge_publish` / `daily_intel` / `advisors` + `__init__.py` 显式 re-export **39** 个符号（含私有名；`__all__` 31 项与原版相等）。
     原 `prompts.py` 已删。口径注：初稿写「47 名」系 `dir()` 计数（把 8 个子模块名也算进去了），F5 复核后按 `ImportFrom` 符号数回改为 39。
  4. **`services/maintenance_service.py` 877 行 → 薄门面 55 行 + 包 `maintenance/`**（5 文件，最大 295 行）：`db_health` / `retention` / `telemetry` / `dedup`；
     门面显式 re-export **27** 个名。**保留门面的原因**：`generate_meta.py:176` 的 `count_services()` 按 `services/*.py` 顶层文件计数（149），
     若把文件直接变成同名包会掉到 148 并使 CI 数字门变红。
     连带改动：`test_repo_write_guard.py` 的 `_EXEMPT_TABLES`（`export_cache` / `quality_check_logs_archive` → `services/maintenance/retention.py`）
     与 `_DYNAMIC_SQL_FILES`（原单条拆为 `retention.py` / `dedup.py` / `db_health.py` 三条）；
     `TELEMETRY_RETENTION_PATH` 的相对深度 `parents[2] → parents[3]`（文件下移一层，须仍指向仓库根）。
  5. **`services/ai_hub/gateway.py` 明确不拆（登记基线锁不增长）**：1375 行中 **1184 行是单个类 `LLMService`**（AST 跨度 188–1371），内含红线方法
     `_try_order` / `resolve_provider_for_task` 与 9 个 provider 适配方法；拆它等于重排类组合（mixin/委托），属架构变更而非机械搬迁，
     须按 AGENTS.md「ai_hub 红线」由 owner 单独裁决。尾部 6 个 `_parse_score` 类方法是 v0.7 已外移至 prompts 的**向后兼容委托**，非重复代码。
- **验证**:
  - 全量 pytest **4953 passed / 5 skipped / 0 failed**（730.83s）；较上批 4950 净增 **3**（行数守卫 3 条），零回归。
  - `generate_meta.py --check`：services 仍为 **149**（门面保住计数）、routers 81 / core_routers 71 / migrations 150 / mcp_tools 21 全 OK。
  - `ruff check backend/`：All checks passed。
  - **独立复算（不采纳子代理自评）**: 以 `git show HEAD:backend/services/ai_hub/prompts.py` 与拆分后 8 个文件的
    AST 字符串常量做多重集比对 —— 差异仅「1 条旧模块 docstring → 8 条新模块 docstring」，**全部提示词文本逐字节相同**。
- **口径声明**: 两个拆分由子代理并行执行，但实现侧结论一律经主代理独立复算后才采信（Rule 2「实现与验证分离」）；
  测试全量与常量比对均由主代理亲跑。
- **F5 复核**（`reviews/B-P0-SPLIT.md`）: A1~A3 / B1·B3 / C1~C4 / D1 / E1 全部成立；B2 的**数字**不成立（47 → 39，已回改），
  D1 的类跨度按 AST 精确值由 1187 回改为 **1184**。复核员同时确认 gateway 0 行改动、`_EXEMPT_TABLES` 改动属真实宿主搬迁而非放宽守卫。
