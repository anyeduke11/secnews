# DEV_LOG 归档：DEV-0447 ~ DEV-0447

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 22:59 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0447] feat(v0.8.11 B3 埋点): nav_events 表 + nav API + 前端 navTrack + 导航效率卡 + 90 天保留

- **时间**: 2026-12-01（**B5 补登**：本批当时未写 DEV 条目，按 F5 复核 `reviews/B-V0811-B123-backend.md` §7.1 要求补记，取当时最大号 +1）
- **类型**: 批次实现补登（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §7 埋点口径 / §6 接口消费表；owner 裁决 R3：nav 埋点是引擎唯一允许的 API 白名单场景）
- **关联模块**: backend:repository · backend:services · backend:api · frontend:lib · frontend:components/secnews/analytics · scripts:retention
- **关联文件**: `backend/repository/migrations/144_nav_events.sql`（25 行：`nav_events` 表 + `event` 四类 CHECK `page_view|chip_click|tab_click|card_click` + 双索引 `idx_nav_events_path_ts` / `idx_nav_events_ts`；layer/target/relevance_score 落 `meta` JSON，表不设专列） / `backend/repository/nav_repo.py`（批量写入 + 聚合查询） / `backend/services/nav_service.py`（70 行：`VALID_EVENTS` L15 / `MAX_BATCH=50` L17 / `_build_row` 非法 event 丢弃 L35 / `record_events` L53 / `stats()` days clamp 1..365 L66） / `backend/api/nav_api.py`（58 行，core 无条件注册：`POST /api/v1/nav/events` 201 + 批量 `max_length=MAX_BATCH` 超限 422；`GET /api/v1/nav/stats?days=` Query ge=1 le=365） / `frontend/src/lib/navTrack.ts`（130 行：`trackNav` / `buildNavPayload` / `sendNavEvents`，四类事件与 DB CHECK 对齐，fire-and-forget） / `frontend/src/components/secnews/analytics/NavEfficiencyCard.tsx`+`.test.tsx`（消费 `GET /api/v1/nav/stats`：KPI 路径数/PV/点击/CTR + menu/chip 分布 + 空态/错误态） / `scripts/retention.json`（`nav_events` 90d · `truncate` · `scheduled_in=telemetry_window`） / 测试 `backend/tests/test_nav_events.py`（13 例） · `backend/tests/test_telemetry_window.py`（`by_name["nav_events"] == 90` 断言）
- **接线（B4 承接）**: 前端埋点调用点由 DEV-0445 批在壳层接通（`AppShell.tsx` pathname→page_view、`MenuNav.tsx` tab/chip 点击），本批交付埋点库与后端面。
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "nav" -q` → **54 passed**（复核窗口复跑） · DB 层 CHECK 实跑：插入 `'nav_click'` → `CHECK constraint failed`；迁移后索引集合 = `['idx_nav_events_path_ts','idx_nav_events_ts']` · `run_telemetry_window(dry_run=False)` 手工实证 120 天前行被删、2 天前行保留 · `ruff check backend/` → All checks passed · `generate_meta.py --check` exit 0（本批贡献 routers 92→93、services 146→147）。
- **遗留（如实）**: `test_telemetry_window.py` 尚无「nav_events >90d 真删」自动化用例（仅台账 90d 值断言，删除行为由 reviewer 手工实证）——B5 记为待补；`card_impression` 类事件未入 CHECK（spec §7 三类漏斗事件的 impression 维度留 B6 由 page_view 关联派生，见 DEV-0445 spec 偏离①）；全部改动未 commit。
