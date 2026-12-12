-- ============================================================================
-- 154_hotspot_gate_enrich.sql — DEV-0532 多模型闸门 + 分阶段录入
--
-- 设计依据: docs/audit/MULTI_MODEL_STAGING_GATE_2026-12-08.md
--
-- 为什么不新建表:
--   项目已因「双本体」(同一批数据多套身份) 付出过代价 (DEV-0531)。
--   情报与知识的阶段状态已由 intel_items.status / v1_knowledge.status 承载,
--   这里只需要给「资讯本身」补上闸门与加工两个阶段位, 挂在 hotspots 行上即可。
--
-- 为什么不塞 quality_flags (JSON 数组):
--   闸门状态要按值过滤 + 计数 + 建索引, JSON 字符串 LIKE 无法走索引;
--   且 quality_flags 语义是「质量检查标记」, 与「准入判定」不是一回事。
--
-- 状态机 (权威定义见设计文档 §3.2):
--   gate_status   : pending → allowed / rejected / error
--   enrich_status : pending → processing → ready / partial / failed
--
-- 幂等: 全部 ADD COLUMN 带 IF NOT EXISTS 语义由 _replay_migration_tolerant
--       兜底 (重复列容忍); 索引用 IF NOT EXISTS。空表/全新库安全。
-- ============================================================================

ALTER TABLE hotspots ADD COLUMN gate_status TEXT NOT NULL DEFAULT 'pending';
ALTER TABLE hotspots ADD COLUMN gate_verdict TEXT;
ALTER TABLE hotspots ADD COLUMN gate_model TEXT;
ALTER TABLE hotspots ADD COLUMN gate_reason TEXT;
ALTER TABLE hotspots ADD COLUMN gate_role_fit REAL;
ALTER TABLE hotspots ADD COLUMN gate_topic TEXT;
ALTER TABLE hotspots ADD COLUMN gate_at TEXT;

ALTER TABLE hotspots ADD COLUMN enrich_status TEXT NOT NULL DEFAULT 'pending';
ALTER TABLE hotspots ADD COLUMN enrich_payload TEXT;
ALTER TABLE hotspots ADD COLUMN enrich_brief TEXT;
ALTER TABLE hotspots ADD COLUMN enrich_errors TEXT;
ALTER TABLE hotspots ADD COLUMN enrich_attempt INTEGER NOT NULL DEFAULT 0;
ALTER TABLE hotspots ADD COLUMN enrich_leased_at TEXT;
ALTER TABLE hotspots ADD COLUMN enrich_at TEXT;

CREATE INDEX IF NOT EXISTS idx_hotspots_gate_status
    ON hotspots(gate_status, gate_at);

CREATE INDEX IF NOT EXISTS idx_hotspots_enrich_status
    ON hotspots(enrich_status, enrich_leased_at);
