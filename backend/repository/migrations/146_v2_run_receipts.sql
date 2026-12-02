-- 146_v2_run_receipts.sql
-- v0.9.0 V2 (K2 有回执的行动): run 侧回执落表 — 三件套 (run + artifact + receipt) 取证
-- (PRD §4 V2 行: run_receipt_rate = 100%; 权威口径 docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md)
--
-- 为什么新表而不是复用既有:
--   1. run 侧此前没有回执实体 — 只有 observability 的 web/run.* 审计流水
--      (run_service._audit_receipt → record_audit), 不可按 run 聚合计数;
--   2. v1_evidence_receipts (migration 096) 是**情报证据**收据
--      (entity_type ∈ subject|material|signal), 与 run 生命周期无关, 混用会污染
--      两条口径 (勘察: docs/audit/PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md)。
-- 口径: 一行 = 一次「执行成功且已登记 artifact」的收口凭证; run_id 唯一 —
--   重放同 run 走 upsert 覆盖 (updated_at 动, created_at 保持首写)。
--   失败/无产物的 run **不写** receipt (禁止空回执), 缺哪一件由统计侧显式给出。
-- receipt_hash 取 **artifact 内容 sha256** 而非信封 boundary_hash:
--   回执要证明「产出了什么」, 内容哈希可在 v1_artifacts + run_artifacts 落盘副本
--   上独立复算取证; boundary_hash 只冻结审批时的命令边界, 与产物内容无关。
-- 时间戳 / 无 FOREIGN KEY 子句风格照抄 101 与 136 (v1_* 主表关系由 service 层维持);
-- 实际写入由 run_receipt_repo 显式给 ISO-UTC 文本 (与 v1_runs.created_at 同形),
-- 窗口聚合统一用 datetime(col) 归一后再比较。
CREATE TABLE IF NOT EXISTS v1_run_receipts (
    id              TEXT PRIMARY KEY,                       -- rcpt_<ULID 26>
    run_id          TEXT NOT NULL,                          -- Run FK
    artifact_id     TEXT NOT NULL,                          -- Artifact FK
    executor        TEXT,                                   -- 'manual'|'pi' (v1_runs.executor)
    outcome         TEXT NOT NULL,                          -- 恒 'done' (成功收口才写回执)
    receipt_hash    TEXT NOT NULL,                          -- sha256 of artifact content
    summary         TEXT,                                   -- ≤ 500 产物摘要
    created_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 一 run 一回执 (幂等键) + 反查产物 + 7d 窗口聚合。
CREATE UNIQUE INDEX IF NOT EXISTS uniq_v1_run_receipts_run ON v1_run_receipts(run_id);
CREATE INDEX IF NOT EXISTS idx_v1_run_receipts_artifact ON v1_run_receipts(artifact_id);
CREATE INDEX IF NOT EXISTS idx_v1_run_receipts_created ON v1_run_receipts(created_at);
