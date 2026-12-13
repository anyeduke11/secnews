-- migration 159_advice_provider_down.sql
-- 回滚 159: 删除 advice_drafts.provider 列 (v0.11.0 FR-2, D17=a provider 标注)。
-- 前提: SQLite >= 3.35。历史行本就可能为 NULL, 删除不改变「未标注」语义总量。

-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '159_advice_provider';
ALTER TABLE advice_drafts DROP COLUMN provider;
