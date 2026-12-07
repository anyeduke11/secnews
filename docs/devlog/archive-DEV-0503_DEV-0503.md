# DEV_LOG 归档：DEV-0503 ~ DEV-0503

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 21:06 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0503] v0.9.0 R2 · C-3 知识全文率三级标识（full/summary/stub + 首页占比 + 深读门控）

- **时间**: 2026-12-06
- **类型**: 修复批（后端服务 + API 字段 + 前端标识/门控；无 migration）
- **触发**: 计划 §3 R2 C-3（审计 PRD-3 K-1 / C-3，P1-1「仅元数据不进深读/沉淀」）。
- **内容**:
  - **口径服务**：新增 `backend/services/content_tier_service.py` — 真源 = `llm-wiki-2.0/items/*.md` 文件字节（含 frontmatter，与审计 §PRD-3 的 574B/89.1%<1KB 同口径）；`full ≥1024B / summary 200–1023B / stub <200B（仅元数据）`；`classify_size` / `item_tier(s)` / `tier_counts`（单次 rglob，独立复算命令写进 docstring）。
  - **hub-stats**：新增第 8 源 `content_tiers` = `{full, summary, stub, total, full_ratio}`（逐源容错，失败置 None）。
  - **items API**：`GET /api/knowledge/items` 每行附 `content_tier`（单页 ≤200 次 stat）；`GET /api/knowledge/items/{id}` 同样附 `content_tier`（供深读页门控）。
  - **深读门控（后端）**：`deep_read_service._fetch_source` wiki 分支 — 空正文仍先报 empty body；`stub` 条目显式抛 `DeepReadError`「仅元数据条目 (<200B), 不进入深读」（`knowledge` 旧兼容分支不动，DEVIATION 登记）。
  - **前端**：知识首页新增「全文率 + 全文/摘要/仅元数据」条（`data-testid=content-tier-bar`）；编目室新增「内容」列三级徽标，stub 行不给深读链接、显式标「仅元数据」；DeepReadMode 对 `content_tier=stub` 渲染阻断卡（不渲染正文栏，给出「去知识流水线」入口）。
  - **说明**：验收原文「首页占比与 SQL 复算一致」——真源为 md 文件系统而非 DB 表，无 SQL 可复算；以独立 os.stat 复算等价（测试断言二者相等），**DEVIATION 登记**：口径复算命令 = `find llm-wiki-2.0/items -name '*.md' -exec stat -f%z {} +`（macOS）。
- **验证**: 后端 `pytest test_content_tier + test_hub_stats + test_deep_read_service + test_knowledge_api` **39 passed**；ruff 触碰文件 All checks passed；`generate_meta --check` OK（services 148→**149** 已 --fix 同步 7/7 文档）；前端 `tsc` 0 / 全量 vitest **812 passed / 113 files**；新增守卫：后端 `test_content_tier.py`（阈值/独立复算一致/hub-stats 暴露/深读拒 stub）6 例、前端 KnowledgeHomePage 三级占比、KnowledgeLibraryPage stub 无深读入口、DeepReadMode stub 阻断 2 例。
- **风险/挂账**: ① 「知识沉淀」侧仅保留既有类目闸（A-6），stub 不参与 compile 的过滤未做（编译队列口径变更影响面大，列后续批次）；② `entity_type=knowledge` 深读旧兼容分支未加 stub 闸（既有测试依赖，登记 DEVIATION）；③ R2 其余项（C-4~C-8、KPI 面板）未完成；④ 本批未提交。
- **关联文件**: `backend/services/content_tier_service.py`(新) · `services/hub_stats_service.py` · `services/deep_read_service.py` · `api/knowledge_items.py` · `tests/test_content_tier.py`(新) · `tests/test_deep_read_service.py` · `backend/services/AGENTS.md`+`scripts/AGENTS.md`+`README.md`+`PROJECT.md`(数字 --fix) · `frontend/src/components/knowledge/home/KnowledgeHomePage{,.test}.tsx` · `components/knowledge/KnowledgeLibraryPage{,.test}.tsx` · `components/knowledge/DeepReadMode{,.test}.tsx` · `components/knowledge/deepReadModeModel.ts` · `api/knowledge.ts` · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-06.md` · `DEV_LOG.md`(本条)
