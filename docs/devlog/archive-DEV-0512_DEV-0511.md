# DEV_LOG 归档：DEV-0512 ~ DEV-0511

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-08 20:15 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0512] v0.9.0 R3 · D-3 async 内同步 sqlite 清零 + AST 守卫入仓

- **时间**: 2026-12-06
- **类型**: 修复批（约 30 个 backend 文件；无路由增删，CR-1 净增 0）
- **触发**: 计划 §3 R3 批次 D-3；审计 FULLSITE_AUDIT P1-9/P2-15「66 处 async handler/job 内同步 sqlite 阻塞事件循环」。本仓以 AST 污点量测口径复算 = 初始 **101 处**（含仓储实例方法），修复目标 0。
- **内容**:
  - **修法 A（API 层，async→def）**：体内无 await 的纯同步 handler 直接改 `def`，FastAPI 自动放 threadpool（测试均经 router 调用，无直接 `await handler()`，安全）。覆盖 `knowledge_ops` / `knowledge_items` / `knowledge_concepts` / `knowledge_classify_api` / `digests` / `knowledge_plans`（13 个 handler 全部）/ `source_system_api` / `source_health_api` / `source_stats_api` / `source_custom_api` / `search` / `intel_api`（`_run_intel_query` 连带改同步）/ `interest` / `sources` 等（F5 复核修正：原名单「`kl_pipeline_api` / org_profiles / intelligence / metrics / pipeline」表述不实 —— ①`kl_pipeline_api` 当时实余 **11 处无 await async handler 未转**，已于复核修复批（DEV-0517）全部转 `def`；②「org_profiles/intelligence」实体为 `org_profile_api.py`/`intel_api.py`，其保留的 async handler **体内均含 await**属修法 B 域而非漏改，从修法 A 名单剔除；③「metrics」实体 `kl_metrics_api`/`observability_metrics_api` 本就全同步）。
  - **修法 B（含 await 路径，to_thread）**：`source_custom_api.add_custom_source`、`source_probe_api.re_probe_source`（并补漏 `import asyncio`）、`source_health_api.list_source_health`（既有）、`main._run_startup/_run_shutdown_chain`（init_db/close_db）、`collectors/quality_hook._run_quality_gates`、`quality/jobs.run_url_content_check`、`services/outbox_dispatcher.flush_once`、`services/intel_domain_service.backfill_other_domains`、`services/collection_pipeline.run_single_source`（提 `_fetch_crawler_source_row`）、`services/observability_alert_service.fire_alert`（提模块级 `_fire_alert_row`）、`scheduler/jobs/knowledge.py` 3 job（嵌套同步帮助函数）、`scheduler/jobs/maintenance.py` 4 job（`_purge_expired_events`/`_delete_ttl_rows`/`_aggregate_buckets`/`_api_summary`+`_insert_breach_alert`）。
  - **守卫入仓**：`backend/tests/test_async_sqlite_guard.py` — AST 污点跟踪（仓储类/实例/`get_connection()` 句柄 + SQLITE_METHODS；`to_thread`/`run_in_executor` 参数子树豁免；嵌套 `def` 豁免；repository 模块导入函数仅函数体实触 DB 才传染，排除 `new_ulid` 类纯工具误报），扫描 backend/ 排除 tests/repository/migrations/scripts。`test_no_async_sqlite_violations` 断言违例=0。
- **验证**: 守卫 `1 passed`（TOTAL=0）；全量 pytest **4929 passed / 5 skipped**（基线 4928+守卫 1；F5 复核注：与 DEV-0513 的 4934 差 5 = D-4 守卫合入后的复跑轮，0 failed 事实一致，非测试删改）；`ruff check backend/` All checks passed；`generate_meta.py --check` 7/7 OK；`generate_agent_docs.py --check` 差异 0。
- **挂账**: ① `observability_threshold_check_job` 内 `load_thresholds()`/`record_audit()` 为同步 DB 但非 repository 导入符号，不在本守卫 taint 口径内（可后续扩展）；② `attention_aggregate_job` 改线程后 `deleted` 取 `conn.total_changes` 为 thread-local 连接累计值，日志口径与旧行为理论上有差（为不改语义保留）。
- **关联文件**: `backend/main.py`、`backend/api/*.py`（约 20 个）、`backend/collectors/quality_hook.py`、`backend/quality/jobs.py`、`backend/services/{observability_alert_service,outbox_dispatcher,intel_domain_service,collection_pipeline}.py`、`backend/scheduler/jobs/{maintenance,knowledge}.py`、`backend/tests/test_async_sqlite_guard.py`、`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`
## [DEV-0511] v0.9.0 R2 F5 复核修复批（数字门同步 + 权威库 153 + 登记修正）

- **时间**: 2026-12-06
- **类型**: 复核修复（docs + 数据；无代码逻辑改动）
- **触发**: `reviews/B-R2-REMEDIATION-2026-12-06.md` 判定「不可按全项达成收口」，修复清单 #4/#5/#10 + 附加项按 F5 门禁义务处置。
- **内容**:
  - **#4 数字滞后**：`docs/ARCHITECTURE.md` L7 口径行 + L33 图内数字按 AST 实测同步 — routers 94→**87** / jobs 54→**56** / services 151→**149** / core_routers 73→**68** / 迁移 142→**150 文件（编号至 153，066-069 缺号，046 up/down 双文件）** / pytest 4,945→**4,928+5skip**（2026-12-06 R2 全量实测，C-5 退役批删测试净减；同批 coverage TOTAL 89% / 899.51s）；`CLAUDE.md` L102 迁移行 143→150（146 = v2_run_receipts 更名 + 147-153 逐项注释）。
  - **#5 权威库**：`backend/hotspot.db` 经 `init_db()` 落 migration **153_drop_command_log**（schema_version 152→153，`command_log` 表连同 2 行残留 DROP — C-5 出口条件闭合）。
  - **#10 DEV-0509 两处不实**：聚焦回归「139 passed」→ **152 passed**（附复核修正注）；「106/433 吻合」→「106 吻合；398 现网/433 审计期两种口径」措辞修正。
  - **附加**：`frontend/src/AGENTS.md` L44 SUBNAV「3/3/5/2=13 条」→「3/3/5/3=14 条」（对齐 DEV-0508 C-1 settings 挂 1 后实况）；计划 L23 CR-1 基线「当前实测 433」→「现网 398 / 反事实 422 可复算口径」（review 11.4 自相矛盾结清）；C-3 出口 `v1_cases` 1 行「Article URL:」脏标题删除（before 1 → after 0；信号升级路径的标题消毒守卫**挂账**未建）。
  - **留 owner 裁决（不擅断）**：C-1「36/36」路由指标是否随 NAV4 重定基线；C-4 审计出口（并批完成 or 留 R3）口径。
- **验证**: `generate_meta.py --check` 数字一致性全过（7/7 文档）；`generate_agent_docs.py --check` 共享块差异 0；权威库复查询询 version=153 + command_log 不存在 + Article URL 行 0。
- **关联文件**: `docs/ARCHITECTURE.md`、`CLAUDE.md`、`DEV_LOG.md`、`frontend/src/AGENTS.md`、`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`、`backend/hotspot.db`
