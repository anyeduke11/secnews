-- ============================================================================
-- 156_restore_secrss_json_source.sql — DEV-0533 修正 155 的误杀
--
-- 背景:
--   SECURITY_SOURCES 里「安全内参」有两个同名条目 —— 一个是有
--   api_url=https://www.secrss.com/api/articles 的 JSON 源 (renderer=json),
--   另一个是 renderer=wechat 的公众号别名 (score 83)。
--   seed 去重是「先出现者胜出」(`if prev is None or (enabled and
--   not prev["enabled"])`), 两条都 enabled 时**先出现的 JSON 条目胜出** ——
--   落库行 priority=80 正好印证 (若 wechat 胜出应为 83)。问题是该行当时
--   没有写入 api_url、kind 被错标 html。
--   迁移 155 按 **name 名单** 批量停用「微信通道」, 把这条**可用的 JSON 源**
--   一并停掉并误标 media_kind='wechat'。本迁移恢复它。
--   (复核更正: 早前 156 头注写成「wechat 胜出、落库微信行」, 与 155 头注
--    及生产行 priority 矛盾, 已按实测统一。)
--
-- 实测 (2026-12-08):
--   GET https://www.secrss.com/api/articles → 200, code=10000, 20 条,
--   published_at 为带 Z 的 ISO 时间。通道完全可用。
--
-- 修复:
--   1. 常量侧删除重复的 wechat 别名 (见 security_collector.py);
--   2. seed 侧补写 api_url 列 (见 seed_crawler_sources.py);
--   3. 本迁移把已落库的「安全内参」行纠正为 JSON 源并重新启用。
--
-- 幂等: 只改 name='安全内参' 且 category='security' 的行; notes 追加带
-- 「未追加过」守卫, 手动重复执行也不会重复堆文案 (复核: 原版每次执行都追加,
-- 生产仅靠 apply_migrations 的 schema_version 去重兜底, SQL 本身不幂等)。
-- 注意: 正常的单次执行由 apply_migrations 保证 (version=f.stem 已在
-- schema_version 中即跳过), 本守卫只是防御手动重跑。
-- ============================================================================

UPDATE crawler_sources
SET kind = 'json',
    url = 'https://www.secrss.com/',
    feed_url = '',
    api_url = 'https://www.secrss.com/api/articles',
    media_kind = 'web',
    status = 'active',
    enabled = 1,
    notes = CASE
        WHEN COALESCE(notes, '') LIKE '%DEV-0533: 恢复 JSON API 源%' THEN notes
        ELSE COALESCE(notes, '') ||
             ' | DEV-0533: 恢复 JSON API 源 (155 按同名 wechat 行停用, 实测 20 条可用)'
    END,
    updated_at = datetime('now')
WHERE category = 'security'
  AND name = '安全内参';
