-- v0.11.0 FR-2: advice_drafts 增 provider 列 (AI 产出 100% provider 标注, D17=a)
--
-- provider = 生成该行时实际成功的 LLM provider 名 (来自 ai_hub 统一记录入口
-- record_llm_call 的 contextvar 快照)。可为 NULL:
--   - 历史行 (本迁移前生成) 无 provider → NULL, 表示「未标注」而非「无来源」;
--   - 测试/注入 caller (FakeAI) 不经真实 LLM → provider 留空, 不伪造。
-- 诚实约束 (Spec §0 防作弊): 只有真实成功调用才写值; 失败/旁路不得臆造 provider。
ALTER TABLE advice_drafts ADD COLUMN provider TEXT;
