-- 141_p3_knowledge_intake.sql
-- v0.8.10 P3 知识沉淀链: v1_knowledge 增加情报溯源锚点
--   一条已确认情报 (intel_items.id) 最多沉淀一条知识 draft (幂等键)
-- v1_materials.source_kind 无 CHECK 约束 (096 注释仅枚举说明), 新增 'intel_item' 无需改表

ALTER TABLE v1_knowledge ADD COLUMN source_intel_id TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS ux_v1_knowledge_source_intel
    ON v1_knowledge(source_intel_id)
    WHERE source_intel_id IS NOT NULL;