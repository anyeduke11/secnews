-- migration 151_quality_logs_archive_main_down.sql
-- 回滚 151: 删除 main 库的 quality_check_logs_archive 归档表与时间索引。
-- 警告: 表内归档行会丢失 — 回滚前先自行备份 (sqlite3 .dump 或 ATTACH 导出)。

-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '151_quality_logs_archive_main';
DROP INDEX IF EXISTS idx_qcl_archive_time;
DROP TABLE IF EXISTS quality_check_logs_archive;
