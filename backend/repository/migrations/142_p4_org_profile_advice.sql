-- 142_p4_org_profile_advice.sql
-- v0.8.10 P4 画像与建议: org_profiles + advice_drafts
--
-- 设计约束 (实施计划 P4 C1):
--   - org_profiles.tech_stack / compliance_obligations 为 JSON 文本, 形状由
--     org_profile_service 校验, SQL 层不写 CHECK。
--   - advice_drafts 幂等锚点 = 部分唯一索引 (intel_ref, profile_ref, advice_type)
--     WHERE status != 'dismissed' — dismissed 后可再次生成, 其余状态不重复。
--   - status / advice_type 为 TEXT 枚举, 由 service 层校验。
--   - advice_drafts.case_id 由升格动作回填, 指向 v1_cases.id; 无 FK
--     (与 intel_items 同范式, 单机 SQLite 不启用外键约束)。
--   - 时间戳统一 ISO UTC 文本 (与 140/141 一致)。
CREATE TABLE IF NOT EXISTS org_profiles (
    id                         TEXT PRIMARY KEY,
    name                       TEXT NOT NULL,
    industry                   TEXT,
    tech_stack_json            TEXT NOT NULL DEFAULT '[]',
    compliance_obligations_json TEXT NOT NULL DEFAULT '[]',
    environment                TEXT,
    tlp_preference             TEXT,
    status                     TEXT NOT NULL DEFAULT 'active',
    created_at                 TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    updated_at                 TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_org_profiles_status
    ON org_profiles(status);

CREATE TABLE IF NOT EXISTS advice_drafts (
    id                 TEXT PRIMARY KEY,
    profile_ref        TEXT NOT NULL,
    intel_ref          TEXT NOT NULL,
    knowledge_refs_json TEXT NOT NULL DEFAULT '[]',
    advice_type        TEXT NOT NULL,
    body_json          TEXT NOT NULL DEFAULT '{}',
    match_score        REAL NOT NULL DEFAULT 0.0,
    status             TEXT NOT NULL DEFAULT 'draft',
    case_id            TEXT,
    created_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    updated_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_advice_drafts_anchor
    ON advice_drafts(intel_ref, profile_ref, advice_type)
    WHERE status != 'dismissed';

CREATE INDEX IF NOT EXISTS idx_advice_drafts_status_type
    ON advice_drafts(status, advice_type);
CREATE INDEX IF NOT EXISTS idx_advice_drafts_profile
    ON advice_drafts(profile_ref);