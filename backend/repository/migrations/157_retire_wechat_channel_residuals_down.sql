-- migration 157_retire_wechat_channel_residuals_down.sql
-- 回滚 157: 按 DEV-0534 notes 标记分类处理 (owner 2026-12-09 裁决「微信通道放弃」
-- 的回退; 回滚=推翻裁决, 仅用于灾备取证场景)。best-effort:
--   * 仅被 157 停用 (finance/tech/startup) 的行 → 恢复 active/enabled, media_kind 回 'web';
--   * 155 已停用、157 只补标注的行 → 保持停用, 由 155 down 负责恢复;
--   * (搜狗) 占位行 → 121 建档时即 retired+wechat, 只摘 notes, 状态不动;
--   * notes 移除用与 157 up 逐字一致的 replace 串, 未命中即残留可见。
-- 边界 (R1 复核 F3, 如实声明): 157 up 的 WHERE 含「已停用但 media_kind/status
-- 非目标态」的行——若某行在 up 之前已因 DEV-0533/121 以外的原因被手动停用,
-- 其原始停用态未被记录, 本 down 第 1) 段会将其误恢复为 active/enabled=1
-- (活库 2026-12-13 实测该类行 0, 灾备取证前先 SELECT 复核名单再执行)。

-- 1) 157 新增停用的行 (无 155 标记) → 恢复启用并摘标记
-- 用法注记 (FR-14② / R1 复核 F7): 手工回滚后须同步清版本行, 否则 runner
--   重启即静默跳过重放 (缺列后炸): DELETE FROM schema_version
--   WHERE version = '157_retire_wechat_channel_residuals';
UPDATE crawler_sources
SET status = 'active',
    enabled = 1,
    media_kind = 'web',
    notes = replace(replace(COALESCE(notes, ''),
            ' | DEV-0534: 微信通道放弃 (搜狗镜像 0 字节), 已停用; 复活走 RSSHub/自建代理', ''),
            ' | DEV-0534: 微信通道放弃, (搜狗) 旧行归档 (历史产出保留)', ''),
    updated_at = datetime('now')
WHERE COALESCE(notes, '') LIKE '%DEV-0534: 微信通道放弃%'
  AND COALESCE(notes, '') NOT LIKE '%DEV-0533%'
  AND name NOT LIKE '%(搜狗)%';

-- 2) 155 已停用 / (搜狗) 行 → 只摘 157 标记, 状态保留
UPDATE crawler_sources
SET notes = replace(replace(COALESCE(notes, ''),
            ' | DEV-0534: 微信通道放弃 (搜狗镜像 0 字节), 已停用; 复活走 RSSHub/自建代理', ''),
            ' | DEV-0534: 微信通道放弃, (搜狗) 旧行归档 (历史产出保留)', ''),
    updated_at = datetime('now')
WHERE COALESCE(notes, '') LIKE '%DEV-0534: 微信通道放弃%'
  AND (COALESCE(notes, '') LIKE '%DEV-0533%' OR name LIKE '%(搜狗)%');
