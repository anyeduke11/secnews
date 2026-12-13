-- migration 153_drop_command_log_down.sql
-- 回滚 153: 重建 command_log 表 (DDL 逐字复制自 131_run_ledger.sql §3)。
-- 注意: CommandBarService/command_repo 代码已随 C-5 删除 (DEV-0494), 本 down 只恢复
-- 表结构供历史数据快照回灌场景使用, 不恢复任何运行时写入方。

-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '153_drop_command_log';
CREATE TABLE IF NOT EXISTS command_log (
    id          TEXT PRIMARY KEY,                            -- cmd_<26 ULID>
    input_text  TEXT NOT NULL,
    intent      TEXT,
    action_ref  TEXT,                                        -- proposal_id 等动作引用
    run_id      TEXT,
    outcome     TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_command_log_created ON command_log(created_at);
CREATE INDEX IF NOT EXISTS idx_command_log_run ON command_log(run_id);
