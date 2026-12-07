-- ============================================================================
-- 152_hotspot_url_dedup.sql — B-3 (v0.9.0) hotspots 存量 URL 去重 (同 URL 重复组 = 0)
--
-- 背景 (审计 P1-2):
--   item_builder 旧 id = `{collector}_{source}_{url_hash}` 含采集器名, 同一 URL
--   跨源/跨轮得到不同 id → 重复入库。实测同 URL 821 组 / 1,696 行。
--   `hotspots.url` 此前无唯一约束, 重复永久堆积。
--
-- 处置 (先快照后清理 — 见 DEV-0500 / 计划 §6.1; 本迁移在快照之后由 init_db 触发):
--   1. 按字面 URL 分组, 保留 quality_score 最高 (同分取最新 ROWID) 的一行为胜者,
--      其余为落选行; 先清引用子表 (FK 已 OFF, 手工删避免级联语义歧义 — 模板源自
--      112_remove_bid_data.sql), 再删 hotspots 落选行。
--   2. 「同 URL 恒一行」不变量在写入层保证 (非 DB 硬唯一索引):
--        - item_builder: id = item_id_from_url(url) (URL 规范化哈希) → 同 URL 同 id;
--        - hotspot_repo.upsert_many: 按 url 预查复用已有行 id → ON CONFLICT(id)
--          合并, 既不新建重复行也不丢历史关联。
--      本迁移不建 hotspots.url 硬唯一索引 —— 现有 50+ 测试 fixture 会故意插入
--      同 URL 多行 (FTS 召回 / 看板聚合 / cross_source 跨源), 硬索引会大面积破坏
--      这些与去重无关的用例; 写入层去重已满足验收「同 URL 重复组 = 0」, 硬 DB 约束
--      列为后续可选项 (DEV-0500 偏差登记, Rule 7)。
--
-- 空表安全: 全新库 (test/CI) 无重复 → 落选行集为空 → 三条 DELETE 均 no-op。幂等:
--   重复组清完后再跑, 落选行集仍为空。
-- ============================================================================

PRAGMA foreign_keys = OFF;

-- 落选行 = 同 URL 组内除「最高质量 / 最新 ROWID」外的其余行。
-- 子表先于 hotspots 删, 且都用同一落选行子查询 (此时 hotspots 尚未删, 子查询稳定)。
DELETE FROM hotspot_tags
WHERE hotspot_id IN (
    SELECT id FROM (
        SELECT id,
               ROW_NUMBER() OVER (
                   PARTITION BY url
                   ORDER BY COALESCE(quality_score, 0) DESC, ROWID DESC
               ) AS rn
        FROM hotspots
        WHERE url IS NOT NULL AND url <> ''
    ) WHERE rn > 1
);

DELETE FROM ai_scores
WHERE hotspot_id IN (
    SELECT id FROM (
        SELECT id,
               ROW_NUMBER() OVER (
                   PARTITION BY url
                   ORDER BY COALESCE(quality_score, 0) DESC, ROWID DESC
               ) AS rn
        FROM hotspots
        WHERE url IS NOT NULL AND url <> ''
    ) WHERE rn > 1
);

DELETE FROM content_fingerprints
WHERE hotspot_id IN (
    SELECT id FROM (
        SELECT id,
               ROW_NUMBER() OVER (
                   PARTITION BY url
                   ORDER BY COALESCE(quality_score, 0) DESC, ROWID DESC
               ) AS rn
        FROM hotspots
        WHERE url IS NOT NULL AND url <> ''
    ) WHERE rn > 1
);

-- 收藏清理 (模板源自 112_remove_bid_data.sql): 落选行的 favorites 引用先删, 避免删
-- hotspots 后留下指向空行的孤儿收藏 (favorites_snapshot 已于 147 退役, 不再引用)。
-- 胜者行 (同 URL 保留) 的收藏不受影响; 经 upsert_many 写入层去重的新数据不会走到这里。
DELETE FROM favorites
WHERE hotspot_id IN (
    SELECT id FROM (
        SELECT id,
               ROW_NUMBER() OVER (
                   PARTITION BY url
                   ORDER BY COALESCE(quality_score, 0) DESC, ROWID DESC
               ) AS rn
        FROM hotspots
        WHERE url IS NOT NULL AND url <> ''
    ) WHERE rn > 1
);

DELETE FROM hotspots
WHERE id IN (
    SELECT id FROM (
        SELECT id,
               ROW_NUMBER() OVER (
                   PARTITION BY url
                   ORDER BY COALESCE(quality_score, 0) DESC, ROWID DESC
               ) AS rn
        FROM hotspots
        WHERE url IS NOT NULL AND url <> ''
    ) WHERE rn > 1
);

PRAGMA foreign_keys = ON;
