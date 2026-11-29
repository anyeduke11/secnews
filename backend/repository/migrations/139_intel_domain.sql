-- 139_intel_domain.sql
-- v0.8.10 P1 四域定标: hotspots 新增 intel_domain 列。
--
-- 归域轴与 category(来源分类) / practice_domain(兴趣域) 正交, 不合并:
--   compliance_regulatory 合规监管
--   security_tech         安全技术 (含 AI 安全)
--   vulnerability         安全漏洞 (CVE / 漏洞披露 / 补丁)
--   threat_intel          威胁情报 (APT / 攻击活动 / 威胁报告)
--   other                 其他 (待 LLM 兜底或人工修正)
--
-- 存量行不在此全量 UPDATE (避免启动期大事务), 由
-- scripts/backfill_intel_domain.py 与调度 job 分批回填。
ALTER TABLE hotspots ADD COLUMN intel_domain TEXT NOT NULL DEFAULT 'other';

CREATE INDEX IF NOT EXISTS idx_hotspots_intel_domain
    ON hotspots(intel_domain, ingested_at);