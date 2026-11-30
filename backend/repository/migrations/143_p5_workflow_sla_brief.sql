-- 143_p5_workflow_sla_brief.sql
-- v0.8.10 P5 跟踪与理解: workflow_slas + workflow_briefs
--
-- 设计约束 (实施计划 P5 C1):
--   - workflow_slas 唯一锚 = (tracked_ref, sla_type): 同一对象同类 SLA 仅一行,
--     sync 重跑幂等; 对象退场置 closed, 不复活。
--   - sla_type 三类: vuln_fix | obligation_deadline | advice_due (PRD §4.6)。
--   - status 四态: active | reminded | overdue | closed。
--   - remind_policy 为 JSON 文本 ({"lead_hours": 24}), service 层解析。
--   - workflow_briefs 期号与日期双唯一, 供 Watchdog 每日简报与 G4 回填。
--   - 时间戳统一 ISO UTC 文本 (与 140/141/142 一致)。
CREATE TABLE IF NOT EXISTS workflow_slas (
    id               TEXT PRIMARY KEY,
    tracked_ref      TEXT NOT NULL,
    ref_type         TEXT NOT NULL,
    sla_type         TEXT NOT NULL,
    title            TEXT NOT NULL,
    due_at           TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'active',
    remind_policy    TEXT NOT NULL DEFAULT '{"lead_hours": 24}',
    last_reminded_at TEXT,
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
    updated_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_workflow_slas_key
    ON workflow_slas(tracked_ref, sla_type);
CREATE INDEX IF NOT EXISTS idx_workflow_slas_due
    ON workflow_slas(status, due_at);
CREATE INDEX IF NOT EXISTS idx_workflow_slas_type
    ON workflow_slas(sla_type, status);

CREATE TABLE IF NOT EXISTS workflow_briefs (
    id          TEXT PRIMARY KEY,
    brief_date  TEXT NOT NULL,
    period_no   INTEGER NOT NULL,
    body_md     TEXT NOT NULL,
    stats_json  TEXT NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'published',
    source      TEXT NOT NULL DEFAULT 'watchdog',
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_workflow_briefs_date
    ON workflow_briefs(brief_date);
CREATE UNIQUE INDEX IF NOT EXISTS ux_workflow_briefs_period
    ON workflow_briefs(period_no);