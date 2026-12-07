# DEV_LOG 归档：DEV-0476 ~ DEV-0476

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 16:50 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0476] 孤儿代码全面清理批（死文件 20 + 死导出 49 + 本地垃圾 86）

- **时间**: 2026-12-03
- **类型**: 孤儿/死代码删除批；无功能改动、无版本 bump（`backend/version.py` 仍 0.8.12）
- **触发**: owner 指令「Use Skill: neat-freak 对于无关代码，孤儿代码进行全面分析和整洁」。
- **方法**: 只读子代理从 `main.tsx`/`App.tsx`/routes 做 import 图可达性盘点 → **主会话逐项 grep 复核后才删**（trust but verify 双向生效：子代理把 `oauth_provider.py` 判为 sync 域残留，主会话首复算纠正为「有测试链消费者不删」；F5 再复算精确化为「仅测试消费者的次级孤儿」→ 挂账 owner 裁决，见下）。
- **删除文件 20 个**（回收站）:
  - 前端 15: `TodoItem.tsx`/`TodoItemActions.tsx`（todo 域 R-13 退役残留）· `layout/LayerCard*.tsx` ×3（零入边孤儿）· `secnews/settings/dshControlCard.types.ts`（dsh 退役残留）· `primitives/{Inspector,Panel,SplitPane,Toolbar}.tsx+test` ×8（仅自身测试引用）· `lib/boundedParallel.ts`（仅 c11 测试引用）
  - 后端 4: `services/webdav_client.py` + `tests/test_webdav.py`（sync 域 2026-11-19 退役**漏删**）· `repository/reading_states_repo.py` + `tests/test_reading_states_repo.py`（死包装 — planning_service.py:50 直用裸 SQL 访问 reading_states 表，repo 单例零消费者）
  - e2e 1: `judge-layer.spec.ts`（整 spec 陈旧：/judge 现为 redirect，/judge/trends、/judge/bid-analysis 路由不存在）
- **修引用链 4 处**: `index.css` 删 layer-card 死样式块（L176-204）· `c11_aggregate_and_sse.test.tsx` 删 boundedParallel import + R19.2 用例 · `action-layer.spec.ts` PAGES 删不存在的 `/action/report`、`/action/review` · `shell-tokens.test.ts` LayerCard 注释收口为历史留痕口径。
- **死导出删除 49 个**（全仓 grep 零外部引用后删）:
  - `types/index.ts` 43 个（885→505 行）: HotspotTag/GetHotspotResponse/HealthResponse/QualityRulesResponse/QualitySummary/ConsistencyDrift/ConsistencyCheck/FavoritesCountResponse/StatsResponse/TIME_OPTIONS/AvailableFavorite + Todo*×8 + Skill*×6 + Secret*×9 + Sync*×9（后四组为 2026-11-19 四域删除的类型残留；Consistency* 为 StatsResponse 传递孤儿）
  - api 6 个: `secnews.ts` DshTaskResult（dsh 残留）· `commands.ts` CommandLogItem · `knowledge.ts` KnowledgeItemsResponse · `v1.ts` T14 Skill Registry 整节（SkillV1Status/SkillV1Target/SkillV1，skills 域残留）
- **死样式块 1**：index.css `.view-more-link`（全仓零消费者，LayerCardStates.tsx 已删）。
- **本地垃圾 86 文件**（gitignored，回收站）: `_v9shots/` 18 png + `.DS_Store` 68 个。
- **保留裁决**（不删，防后续误清）: `source_pipeline.py`（仅 3 测试引用 = 设计未接线非废弃，挂账待裁决）· `todo_repo.py`（core/routers.py:37 注明「R-13: repo/表保留, 仅 router 退场」）· `pi_adapter/v1_admission/knowledge_intake/workbench_pilot_service`（scripts 合法消费者）· `OnboardingHint.tsx`（ReviewMode+DeepReadHeader 消费）· `QualityRule`（3 外部引用）· `reading_states` **表**（planning_service.py:50 裸 SQL 消费，删的是 repo 包装非表）。
- **F5 独立复核（`reviews/DEV-0476.md`，删除行审计视角）**: 6 项验证 **5 成立 / 1 部分不成立 / 0 阻断**；主会话复算：① `.view-more-link` 死 CSS **成立** → 本批已补删（index.css L179-192）；② `reading_states` 表补 DROP migration 建议 **不成立** → 表仍被 planning_service 裸 SQL 消费（活表，仅 repo 死）；③ oauth_provider「活跃模块」原判断 **被推翻** → 复算证实生产零 import、仅 conftest autouse mock + test_pipeline_p1_fix 源码契约测试消费 = 次级孤儿，**改判挂账待 owner 裁决**（删需联动 conftest，风险出本批范围）；todo_repo/source_pipeline 同款（后者本批已挂账）。
- **四门证据（2026-12-03）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 116 passed / Tests 813 passed**（120/829 → 116/813：primitives 4 测试文件 + c11 R19.2 用例随删）；`npx vite build --logLevel error` exit 0；`generate_meta.py --check` OK（**services 147→146**，jobs/collectors/routers 不变；`--fix` 同步 7 文档）。后端 `import backend.main` 冒烟 OK；已删模块全仓零残留引用。
- **文档漂移修正**: CLAUDE.md「53 *_repo.py」为既有陈旧声明（删前实际 52）→ 按实测 51 修正（generate_meta 不跟踪 repo 数，属手工口径）。
- **关联文件**: `frontend/src/types/index.ts` · `api/{secnews,commands,knowledge,v1}.ts` · `index.css` · `c11_aggregate_and_sse.test.tsx` · `action-layer.spec.ts` · `shell-tokens.test.ts` · 删除清单见上
