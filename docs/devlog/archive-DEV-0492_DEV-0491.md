# DEV_LOG 归档：DEV-0492 ~ DEV-0491

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 07:33 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0492] FTS5 P0 健康探测修复（R0-1）

- **时间**: 2026-12-04
- **类型**: 后端数据健康探测修复批；无版本 bump、无 migration
- **触发**: owner 要求开始 P0 优先级问题修复，并按 Spec R0-1 独立复核。
- **根因**: SQLite 3.54 在并发写 contentless FTS5 时，`integrity_check` 与 `quick_check` 的 xIntegrity 间歇误报 `fts5: corruption found reading blob`；FTS5 原生 `integrity-check` 稳定通过。不是持续性索引损坏。
- **内容**: `maintenance_service.probe_schema()` 对含 FTS5 的 full 模式执行 `quick_check + FTS5 native integrity-check`，仅过滤已知 FTS5 表噪声并返回 `ignored_fts_probe_errors`，非 FTS 错误仍失败；无 FTS5 schema 保留完整 `integrity_check`；新增隔离副本 soak 脚本与 7 个契约测试。
- **验证**: 30 分钟 soak **101/101 full、303/303 native、rowid 0/0、搜索 100/100、errors=0**；后端全量 **4886 passed / 5 skipped / 0 failed**（独立 reviewer 新鲜复跑 **4887 passed / 5 skipped / 0 failed**）；ruff/meta/diff check 通过；新探测直击运行库 main/warm 各 30/30 ok。
- **独立复核**: `reviews/B-FTS5-P0-2026-12-04.md`，A1–A5 全部成立，无无法判定项。
- **挂账**: 运行中的 API 进程仍需重启加载新代码；Spec 的线上 24h 30/30 + 7 天 0 复发待观察。未执行生产 FTS 重建、VACUUM、REINDEX 或持久数据库写操作。
- **关联文件**: `backend/services/maintenance_service.py` · `backend/api/maintenance_db_api.py` · `backend/tests/test_maintenance_api.py` · `scripts/drill_fts_integrity.py` · `docs/audit/FTS5_P0_REPAIR_2026-12-04.md` · `reviews/B-FTS5-P0-2026-12-04.md` · `docs/CHANGELOG.md`
## [DEV-0491] 整站评审修复 Spec：R0–R3 与量化成功标准

- **时间**: 2026-12-04
- **类型**: 设计/Spec 批；无版本 bump、无业务代码改动
- **触发**: owner 要求「根据整站评审报告，设计修复 spec，确认修复成功标准」。
- **内容**: PRD 新增 §4.1 横切修复线 R0–R3（R0–R2 发布阻断，R3 单独审批）；新增 `docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md` 与对齐审计。验收线含 FTS5 100/100 + 线上 30/30 + 7 天 0 复发、Wiki 100/100、attention 合法写入 201、报告 COUNT 一致、统计注册表 6/6、复习孤儿=0、36/36 h1、移动对比度 ≥4.5:1。
- **验证**: Spec 章节/链接完整；首轮 4 项问题已修正，第二轮独立复核 A1–A5 全部成立（`reviews/B-WHOLE-SITE-REPAIR-SPEC-2026-12-04-R2.md`）；未运行业务测试。
- **挂账**: 待 owner 批准；FTS5 维护窗与 attention 表重建窗需单独批准；R3 不自动执行。
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` · `docs/v0.9.0/V0.9.0_WHOLE_SITE_REPAIR_SPEC.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-04.md`
