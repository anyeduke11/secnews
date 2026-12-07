# DEV_LOG 归档：DEV-0495 ~ DEV-0494

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 11:48 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0495] 资讯雷达采集核查与优化 + AI 介入抓取设计

- **时间**: 2026-12-05
- **类型**: 采集链核查/优化批 + 设计文档；无 migration、无版本 bump
- **触发**: owner 要求「检查资讯雷达自动抓取是否按设置 30 分钟一次，异常则第一性原理分析并解决，优化抓取脚本与能力，参考 crawl4ai 做 AI 介入资讯抓取功能设计」。
- **核查结论**: 节律与吞吐正常 — `config.collect_interval_seconds=1800`；`job_runs` 实测 `collect_all` 每轮 :25:06/:55:06 严格 30 分钟，近 3 天 103/103 ok（仅 12-03 09 时缺 1 格 = 整机休眠）；hotspots 近 4 日入库 324/336/405/374 篇。
- **第一性原理定位的结构性问题**: ① `AI_SECURITY_SOURCES` 中 3 个 `renderer="disabled"` 源仍被每轮拾取，走 `fetchers._dispatch_fetch` disabled 短路写 failed/partial（7 天 ≈276 次空跑，污染 `source_health` 24h 失败率信号；Lil'Log 禁用前归档重放 4876 fetched/0 accepted 为历史口径）；② 一批注册源长期 0 fetched（`proxy_config.json` 未自配已知坑）；③ 安全内参 JSON API 间歇 `JSONDecodeError`（接口契约漂移，走 grace 冷却不可自愈）。
- **内容**: ① 摘除 3 个 disabled 源（复现条件留档注释，恢复路径指向设计文档）；② 新增 `docs/v0.9.0/V0.9.0_AI_CRAWL_设计.md` — A1 渲染接管（crawl4ai 扩面复活反爬源）/ A2 LLM 结构化抽取（ai_hub 单出口，禁 crawl4ai 内嵌 provider）/ A3 Pi 意图驱动发现（受管 job + SSRF 守卫 + proposal 人审）/ A4 零产出源衰减 → 自动 proposal 自愈回路，每层可数退出条件；②③ 判定为 F1~F4 排期项（本批不动框架）。
- **验证**: `test_crawler_sources.py` 10 passed；`-k "ai_security or collector or source_scheduler or source_health"` 222 passed；`generate_meta --check` OK（56 jobs / 19 collectors 不变）。
- **挂账**: 0-fetched 代理源清单复活需 proxy 配置或 crawl4ai 接管（设计 A1）；安全内参接口监控待 A4；设计文档实施前须先回写权威 PRD。
- **关联文件**: `backend/collectors/ai_security_collector.py` · `docs/v0.9.0/V0.9.0_AI_CRAWL_设计.md` · `docs/CHANGELOG.md`
## [DEV-0494] 后端废弃接口退役（picked / alerts-v2 处置面 / commands）

- **时间**: 2026-12-05
- **类型**: 后端接口退役批；无 migration（command_log 表暂留）、无版本 bump
- **触发**: owner 裁决「先退役后端废弃接口」（DEV-0485/0488 挂账项收口）。
- **内容**: ① `GET /api/hotspots/picked` 删（含唯一消费链 `hotspot_service.list_picked` + `hotspot_repo.list_picked_since`；pick_score 列写入链与 wiki_archiver 消费不动）；② `/api/alerts/v2` 收缩至仅 `unread-count`（列表/read/read-all/resolve/evaluate 五端点删，`alert_service` 四孤儿函数删，写者仍 AlertEngine → `test_repo_write_guard` 宿主标注同步收缩）；③ `/api/commands` 路由文件删除 + `_registry_extensions`/`core/routers.py` 白名单摘除（`CommandBarService`+`command_log` 暂留待 M4 整体裁决）；④ 三处退役守卫测试（404/405 断言防复活）+ v2/v1 注册序契约注释更新。
- **验证**: 定向 7 文件 104 passed → 修正一处编辑残留（`unread_alert_count` 误接 `> 0` 返回 bool，复现脚本证实后改回 int）全绿；终态全量 **4908 passed / 5 skipped / 0 failed**（5 为环境性 skip，与本批无关）；前端 **115 文件 / 809 用例 0 失败** + `vite build` OK；`generate_meta --fix/--check` OK（**56 jobs / 19 collectors / 92 routers / 147 services**，routers 93→92）；ruff 0；实弹 `GET /api/hotspots/picked`、`GET/POST /api/commands`、`/api/alerts/v2{,/{id}/read,read-all,evaluate}` → 404/405，`/api/alerts/v2/unread-count?scope=news`、`/api/metrics/today_intake` → 200。
- **过程**: 开工编号原定 DEV-0491，发现外部会话已占用 0491/0492/0493（整站修复系列未提交批），按编号唯一纪律改号 DEV-0494。
- **挂账**: `CommandBarService` 与 `command_log` 表退役需单独裁决；前端 `SentinelHomePage.test.tsx` 的 `PICKED_FIXTURE` 与 `/api/hotspots/picked` mock 分支已随本批同删（原挂账项闭合）。
- **关联文件**: `backend/api/hotspots.py` · `backend/api/alert_api.py` · `backend/api/command_bar_api.py`(删) · `backend/api/_registry_extensions.py` · `backend/api/_registry_flags.py` · `backend/core/routers.py` · `backend/services/hotspot_service.py` · `backend/services/alert_service.py` · `backend/repository/hotspot_repo.py` · `backend/tests/test_alert_engine.py` · `backend/tests/test_command_bar.py` · `backend/tests/test_hotspots_api.py` · `backend/tests/test_pick_service.py` · `backend/tests/test_repo_write_guard.py` · `frontend/src/shell/shell.css` · `docs/CHANGELOG.md`
