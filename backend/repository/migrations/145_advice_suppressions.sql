-- 145_advice_suppressions.sql
-- v0.8.12 B1 阻断可审计 (FR-P0-03 / PRD §5.3, OQ-03 拍板新建专表)
--
-- 设计约束 (PRD §5.4 FR-P0-03 改动边界卡):
--   - 记录「判定无相关画像 → 不生成建议」这一动作，使 AI 替用户挡掉的条目可查、
--     可抽检、可「我不同意」回转 (K5 阻断可审计率从 0% 起算)。
--   - judged_by 二态 (CHECK): ai = AI 语义判定；literal_fallback = 非 LLM 的
--     确定性判定 (字面 match_score 兜底 / 无 active 画像)。
--   - decision 三态 (CHECK): no_relevant_profile / no_profile / other。
--   - reverted 行级回转锚点 (置 1 不删行，保留审计) —— OQ-03 不复用 audit_log 的
--     理由之一。
--   - **不存 LLM prompt 与原文响应** (避免 PII/内部信息落库，沿用既有脱敏纪律):
--     candidate_profiles 仅画像 id 数组文本，reason_summary 为人工可读摘要。
CREATE TABLE IF NOT EXISTS advice_suppressions (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    intel_ref          TEXT NOT NULL,
    candidate_profiles TEXT,
    decision           TEXT NOT NULL
        CHECK (decision IN ('no_relevant_profile', 'no_profile', 'other')),
    reason_summary     TEXT,
    judged_by          TEXT NOT NULL
        CHECK (judged_by IN ('ai', 'literal_fallback')),
    reverted           INTEGER NOT NULL DEFAULT 0,
    created_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

-- 按条目回查 (回转锚点) + 按日查看 (/work「已挡条目」区, AC-06)
CREATE INDEX IF NOT EXISTS idx_suppress_intel
    ON advice_suppressions(intel_ref, created_at);
CREATE INDEX IF NOT EXISTS idx_suppress_date
    ON advice_suppressions(created_at);
