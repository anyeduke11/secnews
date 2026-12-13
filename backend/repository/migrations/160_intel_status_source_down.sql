-- migration 160_intel_status_source_down.sql
-- 回滚 160: 删除 intel_items.status_source 列 (v0.11.0 FR-4 研判留痕)。
-- 前提: SQLite >= 3.35。回滚后 revert/auto-confirm 判定失去依据 (K4 人工循环日
-- 口径不可用), 属功能降级而非数据损坏; 列值本身无独立索引引用。

ALTER TABLE intel_items DROP COLUMN status_source;
