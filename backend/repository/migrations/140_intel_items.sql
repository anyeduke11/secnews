-- 140_intel_items.sql
-- v0.8.10 P2 情报链: intel_items 表 (资讯 → 分型情报草案 → 人工确认)。
--
-- 设计约束 (实施计划 P2 §设计约束):
--   - anchor_hotspot_id UNIQUE 是幂等锚点: 同一资讯只产出一条情报草案
--     (P2 不做多源聚合, 聚合留后续阶段)。
--   - payload 为 JSON 文本, 字段由 backend/config/intel_skills/<domain>.md 定义;
--     repo/service 负责序列化与校验, 不在 SQL 层做 CHECK。
--   - status / created_by / item_type 为 TEXT 枚举, service 层校验
--     (与 v1_signals 同范式, 不写 SQL CHECK)。
--   - match_score 在 P4 画像前固定 0.0, match_reasons 记原因。
--   - 时间戳统一 ISO UTC (与 repo 写入格式一致, 避免 localtime 混排)。
CREATE TABLE IF NOT EXISTS intel_items (
    id                TEXT PRIMARY KEY,
    intel_domain      TEXT NOT NULL,
    item_type         TEXT NOT NULL,
    anchor_hotspot_id TEXT NOT NULL UNIQUE,
    hotspot_ids       TEXT NOT NULL DEFAULT '[]',
    signal_ref        TEXT,
    payload           TEXT NOT NULL DEFAULT '{}',
    confidence        REAL NOT NULL DEFAULT 0.0,
    match_score       REAL NOT NULL DEFAULT 0.0,
    match_reasons     TEXT NOT NULL DEFAULT '[]',
    status            TEXT NOT NULL DEFAULT 'draft',
    created_by        TEXT NOT NULL DEFAULT 'agent',
    reject_reason     TEXT,
    created_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    updated_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_intel_items_status_domain
    ON intel_items(status, intel_domain);
CREATE INDEX IF NOT EXISTS idx_intel_items_created
    ON intel_items(created_at DESC);