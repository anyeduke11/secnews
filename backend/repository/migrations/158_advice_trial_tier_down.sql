-- migration 158_advice_trial_tier_down.sql
-- 回滚 158: 删除 advice_drafts.low_relevance 列 (v0.11.0 FR-3 门禁三态化, D14=d)。
-- 前提: SQLite >= 3.35。列值 (低相关标注) 随列删除, 无独立索引引用。

ALTER TABLE advice_drafts DROP COLUMN low_relevance;
