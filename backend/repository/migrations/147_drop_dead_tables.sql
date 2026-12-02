-- 147_drop_dead_tables.sql
-- v0.9.0 V3-3 (K1 知识转化率 / 四轴本体收敛): 死表处置 — HOT 真死表 DROP。
-- 权威清单 = docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md §2.3 死表处置表。
-- 判定依据 (2026-12-02 实测, 可复跑):
--   sqlite3 backend/hotspot.db "SELECT COUNT(*) FROM <t>" → 6 张全部 0 行
--   且全仓零业务写路径 (详见 docs/devlog DEV-0464)。
--
-- 逐表判定 (为什么 DROP 而不是接写路径):
--   security_taxonomy          — 唯一读侧 GET /api/security/terminology/taxonomy
--                                前端零调用; 本批同 commit 删除端点与
--                                security_repo.get_taxonomy;
--   compliance_controls        — 仅 migration 077 建 DDL, 无任何 service/repo/API
--   compliance_event_map         引用 (合规映射当前由 security_entities 承载);
--   favorites_snapshot         — 仅 hotspot_repo.scrub_legacy_bid_rows 一条 DELETE,
--                                全仓无 INSERT;
--   proxy_health_log           — 仅 migration 053 建 DDL;
--   _migration_056_placeholder — migration 056 的历史 no-op 占位表, 使命已尽。
--
-- 附带处置 WARM 孤儿表 weekly_reports / trend_daily_snapshots (migration 017 建,
-- 周报能力 v0.7.0 已删, 全仓零 Python 引用; 现存 WARM 副本 3 / 175 行历史快照):
--   本迁移只 DROP 全新安装时落在 HOT 的那份 DDL (否则重建库会残留);
--   现存 WARM 副本由 scripts/cleanup_v3_dead_tables.py --apply 处置 — warm 未
--   ATTACH 时 DROP warm.x 会报 unknown database, 不能放迁移里。
--
-- 迁移历史不改写: 017/022/053/056/077 保持原样 (schema_version 已记录),
--   重建库时先建后删, 终态一致。表被 DROP 时其索引由 SQLite 自动一并删除。

DROP TABLE IF EXISTS weekly_reports;
DROP TABLE IF EXISTS trend_daily_snapshots;
DROP TABLE IF EXISTS security_taxonomy;
DROP TABLE IF EXISTS compliance_controls;
DROP TABLE IF EXISTS compliance_event_map;
DROP TABLE IF EXISTS favorites_snapshot;
DROP TABLE IF EXISTS proxy_health_log;
DROP TABLE IF EXISTS _migration_056_placeholder;
