# P0 时间炸弹同型用例扫描（只扫不改）

> 范围：`backend/tests/*.py` 中硬编码绝对日期且处于窗口/时效/过期类断言上下文的用例。
> 方法：正则扫 `20XX-XX-XX` 字面量 → 取该行 ±12 行上下文 → 匹配 `window|recent|backlog|stale|expire|since|age_|days=|hours=|cutoff|recency` → 人工判读每条是否参与「相对 now」的比较。
> 时点：2026-12-16。**本轮未修改下列任何文件**。

## 一、当前已红且同型（本轮已修，不在「不改」清单）

| 文件:行 | 用例 | 状态 |
|---|---|---|
| `backend/tests/test_intel_gate_service.py:162,170-173,189-191,223-229` | 三条闸门/租约/积压用例 | **本轮已修**（相对 now，见 DEV-0570） |

## 二、会随墙钟过期（建议后续批次处理）

| 文件:行 | 内容 | 是否会过期 | 建议 |
|---|---|---|---|
| `backend/tests/test_quality_rejection_replay.py:182` | `checked_at = '2026-09-01'` 后断言 `list_rejections(hours=24)` 为空 | **不会**：该用例意图就是「30 天前必须被 24h 窗口排除」，日期越旧断言越成立；注释虽写「拨到 30 天前」而已过 100+ 天，但方向一致 | 可选：改成 `now - 30d` 使注释与事实一致；非必须 |
| `backend/tests/test_metric_registry.py:82-89` | 注释已自述「硬编码 2026-12-06 会时间腐坏」，实际已改用 `now ± timedelta` | **不会**（已根治） | 无需动作；仅记录为正面样例 |
| `backend/tests/test_observability_thresholds.py:156` | `now_iso = "2026-08-31"` 用于 ack 幂等用例 | **不会**：该用例只验 ack 幂等，不查 recent 窗口（对比同文件 :137 已改相对 now） | 可选统一为相对 now；非必须 |
| `backend/tests/test_workflow_service.py:41-44` | hotspot `ingested_at='2026-11-20'`，断言 `oldest_age_hours is not None` | **不会**：断言只要求「有值」，年龄越大越成立 | 无需动作 |
| `backend/tests/test_workflow_brief_service.py:31-121` | `brief_date='2026-11-10'` 等显式参数 | **不会**：`brief_date` 是显式入参而非「今天」 | 无需动作 |
| `backend/tests/test_fr9_writeback.py:249-286` | `classify(metric, '2026-12-XX')` 时间戳 | **不会**：时间戳仅为分类输入，规则不比较 now | 无需动作 |
| `backend/tests/test_ops_runs.py:280` | `record_missed_job_run(..., '2026-10-02')` 且 DB 已 mock 抛错 | **不会**：用例验「DB 挂时返回 None」，时间不入库 | 无需动作 |
| `backend/tests/test_warm_indexes.py:38`、`test_warm_write_paths.py:79-81` | warm 库预置数据日期 | **不会**：warm 写入/索引用例，无 now 比较 | 无需动作 |
| `backend/tests/test_rebuild_fts_index.py:82-84` | hotspot 行日期 | **不会**：FTS 召回用例，无时间过滤 | 无需动作 |
| `backend/tests/test_cve_enrich.py:66-67,141,185` | NVD payload 的 `published`/`lastModified`/`fetched_at` | **不会**：mock 出站解析用例 | 无需动作 |
| `backend/tests/test_copilot_drafter.py:55-56`、`test_run_ledger.py:473-494`、`test_trunk_trace.py:175-181`、`test_intel_service.py:303-304`、`test_migrations_v1_7.py:127-162`、`test_quality_query_service.py:64-98`、`test_mitre_offline_cache.py:195`、`test_api_observability.py:376-390`、`test_c13_legacy_promote_jobs.py:150`、`test_llm_service.py:320` | 各类 fixture / 断言字面量 | **不会**：均为显式输入或精确值比对，不参与 now 比较 | 无需动作 |
| `backend/tests/test_catchup_repo.py`、`test_catchup_service.py`、`test_imported_aggregator.py`、`test_knowledge_imported_api.py`、`test_quality_hook_filter.py`、`test_recency_gate.py`、`test_batch_service.py`、`test_characterization_golden.py`、`test_wiki_archiver_retention.py` | `since_window` / `until` / `published_at` 等显式参数或冻结时钟 | **不会**：窗口两端都由用例显式给出，或已冻结 now（`test_characterization_golden.py:211` 自述「now 注入, P3-1 根治时间炸弹」） | 无需动作 |

## 三、已自证根治的正面样例（供后续参考）

| 文件:行 | 手法 |
|---|---|
| `backend/tests/test_observability_thresholds.py:136-139` | 注释记录「硬编码跨天后超窗，2026-09-01 起挂过一次」→ 改 `now - 5min` |
| `backend/tests/test_proxy_builtin_fallback.py:562-566` | 注释记录「2026-09-10 于 09-14 起必然 item_count=0」→ 页面时间动态生成 |
| `backend/tests/test_metric_registry.py:82-89` | 硬编码「未到期」样本 → `now ± timedelta` |
| `backend/tests/test_list_urls_fetched_since.py:42-67` | 全程 `now ± timedelta` |
| `backend/tests/test_fr13_learning_loop.py:50-64` | `_now_iso(minutes_ago)` helper（DEV-0565） |

## 四、结论

- 本轮只发现 `test_intel_gate_service.py` 一个文件当前已红且同型，已修。
- 其余 50+ 处硬编码日期**均不参与「相对 now」的比较**，不会随墙钟过期。
- 唯一值得后续顺手统一的是 `test_quality_rejection_replay.py:182` 的注释与事实不符（写「30 天前」，实际已 100+ 天），但断言方向不变，属文档性问题，不构成红。
- 本文件未改动任何测试文件（除第一节已说明的三条用例）。
