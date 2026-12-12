-- ============================================================================
-- 157_retire_wechat_channel_residuals.sql — DEV-0534 微信通道放弃的收尾
--
-- 背景:
--   owner 裁决 (2026-12-09): 搜狗微信镜像通道正式放弃。迁移 155 已停用
--   security 10 条 + ai 6 条, 但:
--     1. finance 5 条 (华尔街见闻/券商中国/中国基金报/第一财经/雪球)
--     2. tech 5 条 (极客时间/InfoQ/程序人生/开源中国/51CTO)
--     3. startup 3 条 (创业邦/亿欧网/铅笔道)
--   仍处于启用态 (常量 renderer=wechat, 由迁移 089 约定"不入表、类常量
--   加载"; seed 从未为它们写行, 但历史手工/早期 seed 可能落过行)。
--   这些源在通道失效后每轮产生 crawler_runs 失败记录, 且 UI 源矩阵按
--   media_kind 统计时口径不实。
--
-- 本迁移做的事:
--   1. 对上述 13 个名字 + security/ai 既有名单中的 wechat 名, 凡表内仍
--      enabled=1 的行一律标 disabled+enabled=0+media_kind='wechat';
--   2. 统一 media_kind: 所有 name 命中 wechat 名单的行 (无论此前 enabled)
--      都补 media_kind='wechat', 让源矩阵"微信"tab 能如实展示这批退役源;
--   3. 清掉迁移 121 遗留的「(搜狗)」占位行: 它们由旧 sogou.com/web 路径
--      产生, 通道同样放弃, 一并 retired+enabled=0 (历史产出保留, 不删行)。
--
-- 幂等: 全部 UPDATE 带「非目标态才触碰」守卫 (重复执行 0 行); notes 追加
-- 带 LIKE 守卫 (手动重跑不堆文案)。
--
-- 不删行的原因: source_stats 有历史产出, 属"可复活候选"; 迁移 155 已把
-- 复活所需信息 (账号名/搜索键) 记在 notes。删行会丢失统计口径与复活线索。
-- ============================================================================

-- 1) 全量 wechat 名单 (security 10 + ai 6 + finance 5 + tech 5 + startup 3)
--    —— 任何分类下同名、仍 enabled=1 的残留行统一停用。
UPDATE crawler_sources
SET status = 'disabled',
    enabled = 0,
    media_kind = 'wechat',
    notes = CASE
        WHEN COALESCE(notes, '') LIKE '%DEV-0534: 微信通道放弃%' THEN notes
        ELSE COALESCE(notes, '') ||
             ' | DEV-0534: 微信通道放弃 (搜狗镜像 0 字节), 已停用; 复活走 RSSHub/自建代理'
    END,
    updated_at = datetime('now')
WHERE name IN (
    -- security (migration 155 已停 security 名单, 此处兜底 + 新增分类)
    '微步在线', '360威胁情报中心', '奇安信集团', '看雪学院', '腾讯安全',
    '火绒安全', '长亭科技', '青藤云安全', '阿里云安全', '中国信息安全',
    -- ai
    '新智元', '硅星人', '极客公园', '爱范儿', '品玩', 'AI科技评论',
    -- finance
    '华尔街见闻', '券商中国', '中国基金报', '第一财经', '雪球',
    -- tech
    '极客时间', 'InfoQ', '程序人生', '开源中国', '51CTO',
    -- startup
    '创业邦', '亿欧网', '铅笔道'
)
  AND (enabled = 1 OR COALESCE(status, '') != 'disabled'
       OR COALESCE(media_kind, '') != 'wechat');

-- 2) 补 media_kind: 名单内已是 disabled/enabled=0 但 media_kind 未标 wechat
--    的残留行 (155 停用过的行可能漏写 media_kind, 或早期 seed 写成 web)。
UPDATE crawler_sources
SET media_kind = 'wechat',
    updated_at = datetime('now')
WHERE name IN (
    '微步在线', '360威胁情报中心', '奇安信集团', '看雪学院', '腾讯安全',
    '火绒安全', '长亭科技', '青藤云安全', '阿里云安全', '中国信息安全',
    '新智元', '硅星人', '极客公园', '爱范儿', '品玩', 'AI科技评论',
    '华尔街见闻', '券商中国', '中国基金报', '第一财经', '雪球',
    '极客时间', 'InfoQ', '程序人生', '开源中国', '51CTO',
    '创业邦', '亿欧网', '铅笔道'
)
  AND COALESCE(media_kind, '') != 'wechat';

-- 3) 迁移 121 遗留的「(搜狗)」占位行 (旧 sogou.com/web 路径), 一并归档。
UPDATE crawler_sources
SET status = 'retired',
    enabled = 0,
    media_kind = 'wechat',
    notes = CASE
        WHEN COALESCE(notes, '') LIKE '%DEV-0534: 微信通道放弃%' THEN notes
        ELSE COALESCE(notes, '') ||
             ' | DEV-0534: 微信通道放弃, (搜狗) 旧行归档 (历史产出保留)'
    END,
    updated_at = datetime('now')
WHERE name LIKE '%(搜狗)%'
  AND (COALESCE(status, '') != 'retired' OR enabled != 0
       OR COALESCE(media_kind, '') != 'wechat');
