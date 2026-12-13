-- migration 152_hotspot_url_dedup_down.sql
-- 回滚 152: **不可逆** — 本迁移是纯数据 DELETE (同 URL 落选行删除), 无 schema 变更,
-- 被删行无法从库内重建。恢复途径 = DEV-0500 的迁移前快照 (先快照后清理流程)。
-- 因此 down 为无操作占位; 「up→down→up 0 fail」回归只要求本文件可执行且不破坏现状。
-- 如需回到「未去重」语义, 请用快照库整体替换, 不要指望本脚本。

-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '152_hotspot_url_dedup';
SELECT 1;  -- no-op: 纯数据删除迁移, 回滚靠 DEV-0500 快照
