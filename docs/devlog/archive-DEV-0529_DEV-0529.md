# DEV_LOG 归档：DEV-0529 ~ DEV-0529

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-12 23:48 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0529] 2026-12-07 · P1 治理批 · `cleanup_history` 表不存在静默吞没根因修复 + 回归守卫

- **类型**: Bug修复（静默失败 / 误导性 ok）；零端点增删（CR-1 净增 0），services 计数保持 149。
- **关联模块**: `maintenance:cleanup` · `services/maintenance/retention`。
- **背景**: 承接 `docs/audit/REPO_QUALITY_ANALYSIS_2026-12-07.md` 的 D2「宽泛异常吞没 / 失败静默」。第一性原理复核后**收窄并重构了该项**——
  822 处 `except Exception` 绝大多数是「有日志 + 有降级返回 + 有计数」的健康防御式降级（如 `run_auto_execute_tick` 的 `logger.error` +
  `_settle_abandoned_run` + `stats["failed"]` 计数），**不是**可靠性根因；真违反「失败显式可归因」公理的是 `cleanup_history` 这类
  「静默吞掉 + 返回误导性 ok」的死代码。
- **问题描述（可复现）**: `backend/services/maintenance/retention.py::cleanup_history` 扫描 `sync_history / collection_history /
  hotspot_history / export_cache` 四张表，全用 `except Exception: pass` 吞没。实测这四张表**在当前 schema 全部不存在**：
  `sync_history` 已在 migration 137（四域删除）被 `DROP TABLE`；`collection_history` / `hotspot_history` 从未有过 `CREATE TABLE`；
  `export_cache` 实为文件缓存（`data/export_cache.html`）而非 DB 表。即该函数**永远返回 `total_rows=0`**，而 API 文档仍写
  "Delete historical data"，让调用方误以为清理成功——典型「空转 + 误导」双反模式。
- **实现思路**: 按「表存在性」分流，而非一刀切吞异常：表存在 → 正常 count/delete；表不存在（`sqlite3.OperationalError` 且含
  `no such table`）→ 记入响应字段 `missing_tables`（**显式报告**，不再静默）；其他 DB 错误（锁 / 约束 / SQL 损坏）→ **原样上抛**，
  绝不吞没。抽内部 `_cleanup_one(table, ts_col)` 统一四条路径，消除重复。
- **核心变更**:
  - `backend/services/maintenance/retention.py`: 重写 `cleanup_history`；新增 `missing_tables` 返回字段；`except: pass` → 表缺失登记
    / 真错误上抛；补完整 docstring 说明根因。
  - `backend/api/maintenance_db_api.py`: `/maintenance/cleanup` docstring 如实标注「sync_history 已 DROP / export_cache 是文件缓存，
    不存在会列入 missing_tables」。
  - `backend/tests/test_cleanup_history_tables.py`（新建）: 3 条回归守卫——① 四表缺失时 `missing_tables` 全列、`deleted` 为空；
    ② 真实存在的表正常 count/delete 且不计 missing；③ `database is locked` 等真错误必须上抛（负例）。
- **测试验证**:
  - 本模块定向: `pytest backend/tests/test_cleanup_history_tables.py test_maintenance_api.py test_history_api.py
    test_wiki_archiver_retention.py test_repo_write_guard.py -q` → **55 passed**（含新守卫 3 条）。
  - 实跑核实行为: `cleanup_history(days=90, dry_run=True)` → `deleted={}`、`missing_tables=['sync_history','collection_history','hotspot_history','export_cache']`、`total_rows=0`。
  - 静态门: `ruff check` 三文件 All passed；`generate_meta.py --check` → 81/71/149/150/21 全 OK（架构数字未变）。
  - 全量 pytest（排除本机容器不可用的 sandbox-exec / socket / port-probe 用例）: **4866 passed / 5 skipped**；21 条失败均为
    `sandbox-exec: Operation not permitted` 类环境限制（macOS seatbelt 无法在受限容器 apply），与本改动无关，CI 正常 runner 下应绿。
- **潜在风险**: ① `missing_tables` 是新增响应字段，前端实测只读 `deleted`/`total_rows`，向后兼容；② 四张表当前全不存在 → 该清理功能实质仍空转，
  真正的「历史清理」已迁到 `quality_check_logs`（`archive_quality_logs`，有覆盖）；本批只负责「不再撒谎」，不负责重建已退役历史表；
  ③ 若彻底删除死代码须 owner 裁决（涉及 `/maintenance/cleanup` 端点去留）。
