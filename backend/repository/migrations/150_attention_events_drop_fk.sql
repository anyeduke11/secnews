-- 150_attention_events_drop_fk.sql
-- P1: attention_events 保留在 HOT main，但 knowledge_items 生产态位于 warm。
-- SQLite 外键不能跨 ATTACH schema，main.attention_events -> main.knowledge_items
-- 在分库部署下恒指向 0 行空壳表，导致合法 warm 知识条目的 view/dwell/scroll
-- 写入全部 FOREIGN KEY constraint failed。
--
-- 处置：剥离无法成立的跨库 FK，保留 HOT live 表与全部历史行；知识条目存在性
-- 由 attention_events_service.record_event 在写入前显式校验（404），不再依赖
-- SQLite 跨库外键。此迁移不改写 054 历史迁移。

PRAGMA foreign_keys = OFF;

CREATE TABLE IF NOT EXISTS attention_events_new (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id         TEXT NOT NULL,
    event_type      TEXT NOT NULL,
    detail_json     TEXT DEFAULT '{}',
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

INSERT OR IGNORE INTO attention_events_new (id, item_id, event_type, detail_json, created_at)
SELECT id, item_id, event_type, detail_json, created_at FROM attention_events;

DROP TABLE attention_events;
ALTER TABLE attention_events_new RENAME TO attention_events;

CREATE INDEX IF NOT EXISTS idx_ae_item_time ON attention_events(item_id, created_at);
CREATE INDEX IF NOT EXISTS idx_ae_type_time ON attention_events(event_type, created_at);

PRAGMA foreign_keys = ON;
