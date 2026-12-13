-- migration 154_hotspot_gate_enrich_down.sql
-- 回滚 154: 删除闸门/分阶段录入 14 列与 2 索引 (DEV-0532, 多模型闸门)。
-- 前提: SQLite >= 3.35 (ALTER TABLE DROP COLUMN)。索引先删 — 列被索引引用时
-- DROP COLUMN 报错。数据损失如实: gate_*/enrich_* 列值随列删除, 回滚前须自行导出。

-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '154_hotspot_gate_enrich';
DROP INDEX IF EXISTS idx_hotspots_gate_status;
DROP INDEX IF EXISTS idx_hotspots_enrich_status;

ALTER TABLE hotspots DROP COLUMN gate_status;
ALTER TABLE hotspots DROP COLUMN gate_verdict;
ALTER TABLE hotspots DROP COLUMN gate_model;
ALTER TABLE hotspots DROP COLUMN gate_reason;
ALTER TABLE hotspots DROP COLUMN gate_role_fit;
ALTER TABLE hotspots DROP COLUMN gate_topic;
ALTER TABLE hotspots DROP COLUMN gate_at;
ALTER TABLE hotspots DROP COLUMN enrich_status;
ALTER TABLE hotspots DROP COLUMN enrich_payload;
ALTER TABLE hotspots DROP COLUMN enrich_brief;
ALTER TABLE hotspots DROP COLUMN enrich_errors;
ALTER TABLE hotspots DROP COLUMN enrich_attempt;
ALTER TABLE hotspots DROP COLUMN enrich_leased_at;
ALTER TABLE hotspots DROP COLUMN enrich_at;
