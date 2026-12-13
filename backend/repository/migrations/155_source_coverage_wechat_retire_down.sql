-- migration 155_source_coverage_wechat_retire_down.sql
-- 回滚 155: 按 notes 标记把被 155 停用的源恢复 active/enabled (DEV-0533)。
-- best-effort 声明:
--   * 155 只改 status/enabled/media_kind/notes, 原 media_kind 无从推断 → 统一回 'web';
--   * 若 156 已恢复「安全内参」为 JSON 源, 该行带 156 恢复标记 → 保留 JSON 配置不回退
--     (回退它等于重新制造 155 误杀; 156 的独立回滚见其 down 注释);
--   * notes 移除采用 replace 精确串 (与 155 up 追加文本逐字一致), 未命中即残留可见。

-- 1) 未被 156 纠正过的 155 停用行 → 恢复启用
-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '155_source_coverage_wechat_retire';
UPDATE crawler_sources
SET status = 'active',
    enabled = 1,
    media_kind = 'web',
    notes = CASE
        WHEN COALESCE(notes, '') NOT LIKE '%DEV-0533: 搜狗微信通道实测失效%' THEN notes
        ELSE replace(replace(
            replace(COALESCE(notes, ''),
                ' | DEV-0533: 搜狗微信通道实测失效 (fetch 返回 0B), 待 RSSHub/自建代理替代后复活', ''),
            ' | DEV-0533: 搜狗微信通道实测失效 (fetch 返回 0B), 待替代通道复活', ''),
            'DEV-0533: 搜狗微信通道实测失效 (fetch 返回 0B), 待 RSSHub/自建代理替代后复活', '')
    END,
    updated_at = datetime('now')
WHERE COALESCE(notes, '') LIKE '%DEV-0533: 搜狗微信通道实测失效%'
  AND COALESCE(notes, '') NOT LIKE '%DEV-0533: 恢复 JSON API 源%';

-- 2) 「安全内参」JSON 行: 只摘 155 停用标记, 保留 156 恢复后的可用状态
UPDATE crawler_sources
SET notes = replace(replace(COALESCE(notes, ''),
        ' | DEV-0533: 搜狗微信通道实测失效 (fetch 返回 0B), 待 RSSHub/自建代理替代后复活', ''),
        ' | DEV-0533: 搜狗微信通道实测失效 (fetch 返回 0B), 待替代通道复活', ''),
    updated_at = datetime('now')
WHERE COALESCE(notes, '') LIKE '%DEV-0533: 搜狗微信通道实测失效%'
  AND COALESCE(notes, '') LIKE '%DEV-0533: 恢复 JSON API 源%';
