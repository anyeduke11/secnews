-- migration 156_restore_secrss_json_source_down.sql
-- 回滚 156: **单独回滚无意义且有害** — 156 是 155 误杀的纠正 (DEV-0533 复核),
-- 把它「退回」= 重新停用可用 JSON 源。正确顺序: 整体回滚 155+156 链时用
-- 155 down (其 WHERE 已排除 156 标记行并保留 JSON 配置), 本文件仅摘除 156 追加的
-- notes 标记, 让源配置回到「无 155/156 标注」的干净态, 不改 kind/api_url/status。

-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '156_restore_secrss_json_source';
UPDATE crawler_sources
SET notes = replace(COALESCE(notes, ''),
        ' | DEV-0533: 恢复 JSON API 源 (155 按同名 wechat 行停用, 实测 20 条可用)', ''),
    updated_at = datetime('now')
WHERE COALESCE(notes, '') LIKE '%DEV-0533: 恢复 JSON API 源%';
