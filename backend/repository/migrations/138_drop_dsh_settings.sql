-- 138_drop_dsh_settings.sql (v0.8.10 P0-a, 2026-11-21)
-- dsh 域整体退役 (owner A5 裁决): settings KV 中 dsh.* 键清理。
-- (dsh.command / dsh.autostart / dsh.endpoint / dsh.bridge_mode 等 —
--  原 supervisor(_SETTINGS_PREFIX='dsh.') 与 live_bridge(_BRIDGE_MODE_KEY) 消费)
-- append-only 纪律: 历史 SQL 不删, 本文件为销毁型迁移。
DELETE FROM settings WHERE key LIKE 'dsh.%';
