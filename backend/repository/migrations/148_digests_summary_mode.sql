-- 148_digests_summary_mode.sql
-- v0.9.0 V4-3 (PRD §3.6 静默失败 #3): 简报摘要降级原因上屏。
-- 背景: _summarize_with_llm 失败/不可用时返回空串, 前端只显示笼统
--       "LLM 叙事未生成", 无法区分「无输入 / ai_hub 不可用 / 生成异常」。
-- 枚举: llm | no_input | llm_unavailable | llm_failed
-- 历史行 (本迁移前的简报) 为 NULL, 前端按旧文案兜底。

ALTER TABLE digests ADD COLUMN summary_mode TEXT;
