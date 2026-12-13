-- migration 158_advice_trial_tier_down.sql
-- 回滚 158: 删除 advice_drafts.low_relevance 列 (v0.11.0 FR-3 门禁三态化, D14=d)。
-- 前提: SQLite >= 3.35。列值 (低相关标注) 随列删除, 无独立索引引用。

-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '158_advice_trial_tier';
ALTER TABLE advice_drafts DROP COLUMN low_relevance;
