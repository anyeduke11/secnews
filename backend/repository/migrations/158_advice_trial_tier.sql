-- 158: v0.11.0 FR-3 门禁三态化（D14=d）
--
-- 三态语义（PRD FR-3 / 设计方案 §3.2）：
--   score >= 0.5  -> allowed（确信生成，现状）
--   0.3 <= score < 0.5 -> trial（照常生成，advice_drafts.low_relevance=1 带低相关标注）
--   score < 0.3  -> blocked（现状：落 advice_suppressions 可查可回转）
-- MATCH_THRESHOLD(0.5) 不变——trial 不是放宽阈值，而是把「静默丢弃」改为「带标注产出」。
--
-- 预置画像包不在迁移里 INSERT：org_profiles 行须过 OrgProfile ULID 校验
-- （id ^[A-Z2-7]{26}$），且迁移污染测试库语义——种子改在应用启动
-- org_profile_service.ensure_preset_pack() 幂等执行（先例: mcp_tool_registry_seed）。

ALTER TABLE advice_drafts ADD COLUMN low_relevance INTEGER NOT NULL DEFAULT 0;
