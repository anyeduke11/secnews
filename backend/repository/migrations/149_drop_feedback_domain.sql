-- 149_drop_feedback_domain.sql
-- v0.9.0 V4-4 (PRD §3.6 静默失败 #4): feedback_events 死接口回收。
--
-- 取证 (2026-12-02 实测, 可复跑):
--   sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*) FROM feedback_events"  → 0
--   sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*) FROM user_memory"      → 0
--   grep -rn "/api/feedback" frontend/src → 零命中 (前端零调用)
--
-- 处置: 删除 feedback_api / feedback_service / feedback_repo / profile_service.record_feedback
--       与同一消费者链的 user_memory_service / user_memory_repo (唯一生产调用方 =
--       feedback_service.get_role_summary), 本迁移 DROP 两表。
-- 注: personal_profile / profile_service 保留 — 仍有读取方 (mcp_adapters / secnews_dashboard)
--     与 profile_decay job; 行为信号主路径由 interest_engine (/api/interest/*) 承担。

DROP TABLE IF EXISTS feedback_events;
DROP TABLE IF EXISTS user_memory;
