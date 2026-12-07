-- ============================================================================
-- 151_quality_logs_archive_main.sql — 修复 quality_check_logs_archive 漂移
--
-- 背景 (v0.9.0 B-3 / 审计 P1-2):
--   062 曾在 main 建 quality_check_logs_archive, 但 scripts/migrate_archive_to_warm.py
--   把归档表从 HOT(main) 删除并迁到 WARM; 后续 WARM 库该表亦缺失。结果:
--     - main.schema_version 仍记 062 (表已不在) — 漂移;
--     - maintenance_service.archive_quality_logs 执行 `INSERT INTO
--       quality_check_logs_archive` 报 "no such table" → 两次 telemetry_window.skip。
--
-- 处置:
--   在 main 幂等补建 quality_check_logs_archive (列结构与 062 完全一致)。
--   quality_check_logs 本体位于 WARM, archive_quality_logs 用裸表名让 SQLite 按
--   main → ATTACH 顺序解析源表 (方案 A), 归档目标落在 main, 跨库 INSERT SELECT
--   在同一连接事务内完成。
--
-- 表保留 90 天 (由 retention.json quality_check_logs_archive truncate 策略),
-- 只建时间索引, 不建其他索引以省空间。
-- ============================================================================

CREATE TABLE IF NOT EXISTS quality_check_logs_archive (
    id              INTEGER PRIMARY KEY,    -- 保留原 id (不 AUTOINCREMENT)
    item_id         TEXT NOT NULL,
    gate_name       TEXT NOT NULL,
    passed          INTEGER NOT NULL,
    score_deduction INTEGER NOT NULL DEFAULT 0,
    flags           TEXT NOT NULL DEFAULT '[]',
    reason          TEXT,
    error_msg       TEXT,
    checked_at      TEXT NOT NULL,
    mode            TEXT NOT NULL DEFAULT 'loose',
    archived_at     TEXT NOT NULL            -- 归档时间, ISO 8601 UTC
);

-- 归档表只建一个索引 (按时间查), 不建其他索引以节省空间
CREATE INDEX IF NOT EXISTS idx_qcl_archive_time ON quality_check_logs_archive(checked_at DESC);
