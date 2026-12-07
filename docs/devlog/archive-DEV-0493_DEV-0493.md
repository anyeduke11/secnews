# DEV_LOG 归档：DEV-0493 ~ DEV-0493

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 08:25 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0493] P1 整站修复与五轮独立复核（R0-2～R0-5、R2-2）

- **时间**: 2026-12-04
- **类型**: P1 后端/前端修复批；含 migration 150；无版本 bump
- **触发**: owner 要求开始 P1 优先级问题修复，并按对应 Spec 独立复核。
- **内容**: Wiki 统一 `wiki_root()`/根 `graph.json` 并拆薄路由，补足 5 个真实 summaries；attention 移除跨库 FK、保留索引、父条目显式校验、孤儿审计/dry-run 清理与前端失败重试；报告全量统计与 Top-N 样本分离；复习孤儿默认隔离/评分 409；移动导航四主题 AA 与抽屉 Esc/Tab/焦点/inert。
- **验证**: 后端全量 **4901 passed / 5 skipped / 0 failed**；聚焦 **62 passed**，独立 reviewer 复跑 **69 passed**；Wiki 五目录 **100/100 真实文件** GET 200 且字节/SHA-256 一致；前端 tsc/build 通过，Vitest **114f/808t/0f**，Playwright **11/11**；ruff/meta/diff check 通过。
- **独立复核**: 五轮报告 `reviews/B-P1-REPAIR-2026-12-04.md`、`reviews/B-P1-REPAIR-2026-12-04-R2.md`、`reviews/B-P1-REPAIR-2026-12-04-R3.md`、`reviews/B-P1-REPAIR-2026-12-04-R4.md`、`reviews/B-P1-REPAIR-2026-12-04-R5.md`。R5 最终 **A1–A6 全部成立**。
- **挂账**: 生产库 migration 150 与 API 重启待批准维护窗，本批未写生产库。
- **关联文件**: `backend/api/wiki_tools.py` · `backend/services/wiki_tools_service.py` · `backend/repository/migrations/150_attention_events_drop_fk.sql` · `backend/services/report_window.py` · `backend/services/review_enrich.py` · `frontend/src/components/knowledge/DeepReadMode.tsx` · `frontend/src/shell/MenuNav.tsx` · `docs/audit/P1_REPAIR_2026-12-04.md` · `reviews/B-P1-REPAIR-2026-12-04-R5.md` · `docs/CHANGELOG.md`
- **补记 (2026-12-05, 本会话登记提交时)**: 「后端全量 4901 passed / 0 failed」**不可复现** — 本会话全量复跑 (mixed 状态) 得 `test_metric_registry.py` 2 failed:
  ① `weekly_report == 2` / `monthly_report == 2` 与同文件自证的 `metric_window` 契约 (周窗 [11-30,12-07)、月窗 [12-01,01-01)) 矛盾, 播种的 `old(2026-12-03)` 在窗内 → 实算 3;
  ② `test_knowledge_and_review_metrics` 未播种 hotspot 却断言 `payload["value"] == 1` (恒 0, 永不自洽)。
  两处已按实现契约改判 (3/3 + 补播种一行), 复跑 16 passed。教训: 断言须与注册表窗口定义同源自洽, 否则 CI 绿只是日期巧合。
