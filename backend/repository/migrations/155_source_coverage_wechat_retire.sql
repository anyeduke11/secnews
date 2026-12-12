-- ============================================================================
-- 155_source_coverage_wechat_retire.sql — DEV-0533 信源覆盖如实化
--
-- 背景 (附件《安全资讯日报 2026-12-08》比对):
--   代码常量 SECURITY_SOURCES 里有 10 个 renderer=wechat 的公众号源,
--   另有 1 个「同名但实为 JSON」的安全内参 (见文末已知副作用), 本迁移的
--   name 名单共 11 条 —— 这是 11 的来源, 不是 11 个 wechat 源。
--   但 migration 121 (2026-09-26) 已裁决「微信通道 (搜狗镜像) 归档待替代」。
--   本批实测 fetch_weixin_html 返回 0 字节 (微步在线/看雪学院均如此),
--   证实通道确已失效。
--
-- 为什么仍要落库 (而不是留在代码里当"配置"):
--   此前这些源既不在 crawler_sources, 又被 collect() 的整体覆盖静默丢弃,
--   导致 UI/常量显示 27 个源、实际只跑 5 个。把"通道失效"显式写进注册表,
--   源矩阵才能如实反映覆盖率, 而不是靠代码注释口头约定。
--
-- 为什么不删常量: 它们是复活候选 (RSSHub/自建代理接管后可直接启用),
--   且 account_name 是复活时的检索键。删掉等于丢失恢复所需信息。
--
-- 幂等: 只对已存在且仍启用的同名 wechat 行做标记; 重复执行为 no-op。
--
-- ⚠ 已知副作用 (DEV-0533 复核发现, 已由 156 纠正):
--   名单里的「安全内参」在常量中**同时**有一份可用的 JSON API 定义
--   (secrss.com/api/articles), 而 seed 去重是「先出现者胜出」—— 落库的是
--   JSON 条目 (priority=80), 不是 wechat 条目 (83)。本迁移按名字命中,
--   于是把这一条**可用的 JSON 源**也一并停用了。156 已把该行纠正回
--   json/active 并补上 api_url。教训: 按 name 批量停源时, 必须先确认
--   该 name 在常量中是单一形态, 否则同名多形态会被一起误杀。
-- ============================================================================

UPDATE crawler_sources
SET status = 'disabled',
    enabled = 0,
    media_kind = 'wechat',
    notes = COALESCE(notes, '') ||
            ' | DEV-0533: 搜狗微信通道实测失效 (fetch 返回 0B), 待 RSSHub/自建代理替代后复活',
    updated_at = datetime('now')
WHERE category = 'security'
  AND name IN (
      '微步在线', '360威胁情报中心', '安全内参', '奇安信集团', '看雪学院',
      '腾讯安全', '火绒安全', '长亭科技', '青藤云安全', '阿里云安全', '中国信息安全'
  )
  AND enabled = 1;

-- AI 分类的同款问题: 5 个公众号源 (新智元/硅星人/极客公园/爱范儿/品玩/
-- AI科技评论) 走同一失效通道, 一并如实标记。
UPDATE crawler_sources
SET status = 'disabled',
    enabled = 0,
    media_kind = 'wechat',
    notes = COALESCE(notes, '') ||
            ' | DEV-0533: 搜狗微信通道实测失效 (fetch 返回 0B), 待替代通道复活',
    updated_at = datetime('now')
WHERE category = 'ai'
  AND name IN (
      '新智元', '硅星人', '极客公园', '爱范儿', '品玩', 'AI科技评论'
  )
  AND enabled = 1;
