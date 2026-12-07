-- 153_drop_command_log.sql
-- C-5 (v0.9.0 R2): 对话式命令栏 CommandBarService 整体退役。
--
-- 取证 (2026-12-06):
--   grep -rn "CommandBarService" backend --include=*.py → 仅服务本体 + 测试
--   grep -rn "/api/commands" frontend/src → 零命中 (DEV-0494 已删路由文件)
--   command_log 写入方只有 command_bar_service.run_command (本次同步删除)
--
-- 处置: 删除 command_bar_service.py / command_repo.py / test_command_bar.py;
--       /api/commands 由 main.register_retired_endpoint_shims 统一回 410 带迁移说明;
--       本迁移 DROP migration 131 建的 command_log 表 (P1-4 命令 run record)。

DROP TABLE IF EXISTS command_log;
