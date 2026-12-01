-- 144_nav_events.sql
-- v0.8.11 B3 导航效率埋点: nav_events (V0.8.11_PLAN §7)
--
-- 设计约束 (V0.8.11_PLAN §7, spec 为准):
--   - route/page 级导航行为埋点, 补齐既有 attention_events (item 级) 之外的页面/点击维度。
--   - event 四类 (CHECK): page_view | chip_click | tab_click | card_click。
--   - meta 为 JSON 文本 (service 层 json.dumps): 承载 layer / target(chip/menu) /
--     card_impression 的 intel_id / advice_id / relevance_score 等结构化字段
--     (表本身无 layer/target 列, 按 §7 落 meta)。
--   - ts 为 ISO UTC 文本 (+00:00), 与 142/143 一致; 90 天滚动清理经
--     scripts/retention.json 登记 (scheduled_in=telemetry_window, truncate)。
CREATE TABLE IF NOT EXISTS nav_events (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    event    TEXT NOT NULL CHECK (event IN ('page_view', 'chip_click', 'tab_click', 'card_click')),
    path     TEXT,
    ref_path TEXT,
    meta     TEXT NOT NULL DEFAULT '{}',
    ts       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'))
);

-- 路径维度 (route PV/漏斗) + 时间窗清理 (db_diet WHERE ts < cutoff)。
CREATE INDEX IF NOT EXISTS idx_nav_events_path_ts
    ON nav_events(path, ts);
CREATE INDEX IF NOT EXISTS idx_nav_events_ts
    ON nav_events(ts);
