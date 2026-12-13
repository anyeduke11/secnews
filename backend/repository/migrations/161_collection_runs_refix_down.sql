-- Migration 161 DOWN (手工回滚脚本; runner 绝不自动执行 — db.py:414 约定)。
--
-- 边界声明 (同 157_down 先例): 本 up 为**条件补建** (IF NOT EXISTS)——只有
-- 表原本缺失才产生效果。若执行前表已存在且含数据, 回滚即删表 = 丢采集历史,
-- 禁止盲跑; 先 `SELECT COUNT(*) FROM collection_runs;` 复核。
-- 手工回滚步骤:
--   1) DROP TABLE IF EXISTS collection_runs;
--   2) DELETE FROM schema_version WHERE version='161_collection_runs_refix';
--      (schema_version 存 up 文件 stem, 不含 _down — db.py:426)
--   不执行 (2) 则重启后迁移重放, 表会被再次补建。

DROP TABLE IF EXISTS collection_runs;
