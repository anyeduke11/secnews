-- migration 159_advice_provider_down.sql
-- 回滚 159: 删除 advice_drafts.provider 列 (v0.11.0 FR-2, D17=a provider 标注)。
-- 前提: SQLite >= 3.35。历史行本就可能为 NULL, 删除不改变「未标注」语义总量。

ALTER TABLE advice_drafts DROP COLUMN provider;
