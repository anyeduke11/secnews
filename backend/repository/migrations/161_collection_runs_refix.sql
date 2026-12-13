-- Migration 161: collection_runs 缺失自愈重立 (v0.11.0 B6 · E2E D2)。
--
-- 背景: 2026-12-13 独立 E2E (reviews/v0.11.0-e2e/E2E_REPORT.md 缺陷 D2) 实测
-- 活库 schema_version 已录 001/041 但 collection_runs 表整体缺失 →
-- /api/health components.collectors 报 no such table, 采集心跳落库静默失效。
-- 漂移成因未证实 (001→041 链在新鲜库可复现全表; 疑带外删除/备份回灌),
-- 本迁移只做**幂等补建**到 041 终态: 健康库 (表已存在) no-op。
--
-- 列/约束/索引与 041 重建后完全同构 (CHECK 含 'running' 态, watchdog 依赖)。

CREATE TABLE IF NOT EXISTS collection_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    category        TEXT    NOT NULL,
    started_at      TEXT    NOT NULL,
    finished_at     TEXT,
    status          TEXT    NOT NULL CHECK (status IN ('success','partial','failed','running')),
    item_count      INTEGER NOT NULL DEFAULT 0,
    fallback_count  INTEGER NOT NULL DEFAULT 0,
    error_msg       TEXT
);

CREATE INDEX IF NOT EXISTS idx_runs_started ON collection_runs(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_runs_category ON collection_runs(category, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_runs_status_started ON collection_runs(status, started_at DESC);
