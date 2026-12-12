# DEV_LOG 归档：DEV-0536 ~ DEV-0536

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 03:24 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0536] 2026-12-09 · HN 归属稳定性：写库层归属单调守卫

- **时间**: 2026-12-09 22:10
- **类型**: Bug修复（跨批归属降级 + 存量数据回填）
- **关联模块**: `repository:hotspot-upsert` · `domain:enums` · `collectors:attribution`
- **关联文件**: `backend/repository/hotspot_upsert.py`(新), `backend/repository/hotspot_repo.py`, `backend/domain/enums.py`, `backend/collectors/attribution.py`, `backend/tests/test_hotspot_repo.py`
- **问题描述**: DEV-0534 的归属裁决只在**批次内**生效。但同一 `hn:item:{sid}` 会被三条链路（TECH 的 `HNCollector` / `TechCollector`，AI 的 `AICollector`）重复采集，而单源调度（`source_scheduler.tick` → `run_one_source`）与部分采集失败会把同一 id 拆成多次 upsert；SQL `ON CONFLICT ... DO UPDATE` 是 latest-wins，后写的低优先级归属就把高优先级降级覆盖（复现实测：批次选 TECH → 单源 AI 重采后变回 AI）。DEV-0534 定的规则（TECH > AI，有测试锁死）在跨批路径上没有执行点，属规则落地不完整。
- **实现思路**: 把"归属优先级"变成**写库层不变量**而不是调用方约定。
  - 优先级表单一定义在 `backend.domain.enums.CATEGORY_PRIORITY`（枚举键），`collectors.attribution` 改为再导出，杜绝两处各写一份的静默漂移；
  - UPSERT 的 `category` 列改成 `CASE WHEN ? >= ? THEN excluded.category ELSE hotspots.category END`，只升不降；其余列仍是 latest-wins（标题/摘要/分数照常刷新）；
  - 守卫的"当前行优先级"分母同时包含**库内既有**与**本批已写入**，因此同一批里"先 TECH 后 AI"也不会降级（正常路径已由 `resolve_attribution` 归并，这里是兜底）；
- **核心变更**:
  - `hotspot_upsert.py`(新, 132 行): `UPSERT_SQL` + `build_url_to_id()` + `load_existing_priority()` + `priority_params()`。写入 SQL 与守卫计划整体从 `hotspot_repo.py` 迁出 —— 后者已登记在行数基线（只减不增），新增带注释的 UPSERT 语句若不外移会让 1578 上限爆掉（实测 1618 行）。
  - `hotspot_repo.upsert_many`: 改为调用上述四个函数；参数从 17 列扩到 17 + 2 个守卫占位。
  - `domain/enums.py`: 新增 `CATEGORY_PRIORITY`（枚举键，8 个分类全覆盖）+ `category_priority(str)` 查表函数（未知值 → 0）。
  - `collectors/attribution.py`: `CATEGORY_PRIORITY` 改为从 domain 层再导出，规则与写库守卫共用同一张表。
  - **不做存量回填（设计决定）**: 曾起草迁移 158（把 `hn:item:% + category='ai' + HN 来源名` 的行统一改回 tech），复核时判定**不成立**：AI 分类的 HN 源（`hnrss.org/newest` + `ai` 关键词白名单）产出的 `ai` 行是**真实的 AI 资讯**，而 TECH 的两条链路覆盖的是 topstories / frontpage 榜单——同一篇只在 AI 流里出现的条目，库里没有任何「TECH 也采到它」的证据，回填等于凭空改归属。故只保留写库守卫：新采集按规则收敛，历史行保持原样（无证据不动）。
- **测试验证**:
  - `pytest backend/tests/test_hotspot_repo.py` → 新增 4 条：降级被拦 / 升级放行 / 同分类照常更新 / 同批"先高后低"不降级
  - 区分力验证: 把 `hotspot_repo.py` 切回 HEAD 版跑新守卫 → `test_recollect_cannot_downgrade_category` **FAILED**（旧实现确实降级），恢复后 passed
  - `pytest {test_hotspot_repo, test_hotspot_url_dedup, test_large_file_guard, test_dev0534, test_collection_service}` → **67 passed**
  - `ruff check backend/` → All checks passed
  - `python scripts/generate_meta.py --check` → 7/7 OK（迁移数保持 157，无新增迁移）
  - 行数: `hotspot_repo.py` 1618 → **1548**（登记上限 1578，已回落）; `hotspot_upsert.py` 132
  - 全量 `pytest backend/tests/ -q --ignore='*_smoke.py' -p no:randomly` → **5045 passed / 5 skipped / 0 failed @924.7s**（基线 5033 → +12：新增加固守卫；B-0538/0539 两轮回改期间出现过的 `test_generate_meta` 154 vs 155、`test_migration_158_*`、`test_favorites` 偶发 error 均为**中间态/并发干扰**，终态全绿）
- **B-0538 复核回改（同日 22:30）**: reviewer 指出的唯一 P2 —— `catchup sources_attempted` 仍按声明池计，包含 `renderer=disabled`(16) / arXiv 轮转窗口外(11) / info_filter deny / 同端点去重 / cadence 未到期等**本轮未出网**的源；终态公式 `succeeded < attempted - skipped` 恒成立 → 生产历史 442 partial / 0 success。改为按 collector 实际产出的 `SourceResult` 去重计数（`dispatched_total`），终态前用 `attempted = dispatched + skipped` 覆盖预计值。新增守卫 `test_attempted_denominator_uses_dispatched_sources`（声明池 20 / 实抓 1 → attempted=1 且 status=success），旧实现实测 FAILED。复验：`test_catchup_phase9.py` 13 passed；受影响 5 文件 73 passed。
- **B-0539 复核回改（同日 22:55）**: 两条 P2 + 两条 P3 收口。
  - **P2-a 落败候选能隐藏赢家行**: `is_hidden` 原先无条件采纳 `excluded.is_hidden`，TECH 行 + AI 候选（带 `semantic_reject`）时分类被守住、行却仍被隐藏。改为落败候选（新值优先级低于当前行）不注入自己的 `is_hidden`；`gate_status='rejected'` 与既有 `semantic_reject` 的保护语义原样保留。守卫参数 2 → 4（`(新,当前)` ×2，依次给 `is_hidden`/`category`）。新增两条反向守卫，旧实现实测 FAILED。
  - **P2-b / 迁移 158 撤除（设计决定）**: 复核指出白名单漏 2 行（Schneier / WSJ，source 被作者门禁改写）；更根本的是**回填前提不成立** —— AI 分类的 HN 源是 `hnrss.org/newest` + `ai` 关键词白名单，产出的 `ai` 行是真实 AI 资讯，TECH 两条链路覆盖 topstories/frontpage 榜单，库里没有「TECH 也采到它」的证据。故删除迁移 158（迁移数回落 154）+ 对应测试，存量不一致作为 N9 遗留写入风险段。
  - **P3**: `category_priority` 支持枚举入参（旧实现 `str(Category.AI)` → 静默返回 0）；`upsert_many` docstring 改为说明两道守卫。
  - 复验: `test_hotspot_repo.py` **27 passed**；`{generate_meta, large_file_guard, hotspot_url_dedup, dev0534}` **60 passed**；`ruff` All checks passed；`hotspot_repo.py` 1555 ≤ 1578。
- **潜在风险**:
  - 守卫只锁 `category`，不锁 `source`。`source` 仍 latest-wins，因此同一篇 HN 的来源名可能随最后写入方变化（`HackerNews` ↔ `HN Front Page`）；这是有意的——来源反映"最近一次采到它的通道"，而分类是归属结论。
  - 若将来某个 collector 需要**刻意**把分类降级（例如人工重归类），`upsert_many` 这条路径会拦住；需要走单独的 `SET category` 治理动作（当前仓内无此路径）。
  - 存量不一致仍存在：生产库当前同一 `source='HackerNews'` 有 `tech` 与 `ai` 两种分类并存。它们多数是「只在 AI 流出现、未进 TECH 榜单」的条目，按规则本可保留 ai；但用户若按分类筛选会看到同一来源跨两类。彻底统一需要「同 URL 跨批去重时保留最高优先级」的 dedup/upsert 语义改造（即 N9），属独立批。
  - 已知未修: 跨批同 URL 但不同 id 的归属冻结（N9），属 dedup/upsert 语义，仍按独立批处理。
