# DEV_LOG 归档：DEV-0534 ~ DEV-0534

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 01:59 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0534] 2026-12-09 · 微信通道放弃 + 潜伏缺陷/旧问题修复 + HN 归属确定性

- **时间**: 2026-12-09 08:30
- **类型**: 重构（通道退役）+ Bug修复（has_cat 矛盾态 / GDELT 重复抓取 / HN 归属漂移）
- **关联模块**: `collectors:wechat` · `collectors:registry` · `collectors:attribution` · `crawler_sources:migration`
- **关联文件**: `backend/collectors/{base,fetchers,sogou_search,item_builder,source_index,attribution}.py`, `backend/collectors/{security,ai,finance,tech,startup}_collector.py`, `backend/services/{collection_service,collection_pipeline}.py`, `backend/scripts/seed_crawler_sources.py`, `backend/repository/migrations/157_retire_wechat_channel_residuals.sql`(新), `backend/tests/{test_crawler_sources,test_pipeline_p1_fix,test_collectors,test_collection_service}.py`(改), `backend/tests/test_dev0534_wechat_retire_attribution.py`(新 19 用例)
- **问题描述**（四项，均有实测复现）:
  1. **微信通道已死但仍在轮转**：`renderer="wechat"` 共 **30** 源（security 11 含同名 wechat 版「安全内参」/ ai 6 / finance 5 / tech 5 / startup 3），全部走搜狗微信镜像；`fetch_weixin_html` 对微步在线/绿盟/360 实测一律返回 0 字节。通道不可用，但常量仍保留；迁移 155 只标停了 security+ai 的 17 条，finance/tech/startup 的 13 条仍在轮转，每轮产生空跑失败记录，页数统计失真。
  2. **has_cat 潜伏缺陷**：`_load_sources_from_registry` 用 `(status IS NULL OR status != 'disabled')` 判「分类已注册」。`disabled + enabled=1` 矛盾态会被判否 → 回退类常量 → 常量同名源被复活重抓。生产库当前 0 行，但「只改 status 不改 enabled」的治理动作会被静默绕过。
  3. **GDELT 重复抓取 + 解析器错配（旧问题）**：`GDELTCollector.category=SECURITY` 继承基类按 category 装载，拿到 `SecurityCollector` 全部 9 条表行，与 SecurityCollector 各抓一遍；GDELT 的 `_parse_json` 只认 `{"articles":[...]}`，接到 secrss dict / WP list 必失败，源健康度记到错误 collector。同类问题存在于 TECH 5 / FINANCE 2 / PAPER 6 个 collector（仓内 `PaperProviderMixin` 早已有 name 白名单解法，只覆盖 paper）。
  4. **HN 三链路归属漂移**：HNCollector(topstories) / TechCollector(hnrss frontpage) / AICollector(hnrss newest) 同一篇产出同一 `hn:item:{sid}`，`upsert_many` 是 latest-wins，`asyncio.gather` 完成顺序不定 → 同一文的 category/source 每轮在 TECH 与 AI 间随机漂移。
- **实现思路**: (1) 通道放弃 = 删入口而非留桩——`fetch_source` 删 wechat/sogou 路由、删 `_fetch_wechat_source` / `_fetch_sogou_source`（净减 214 行），`sogou_search` 只留「恒返 None/[] 且不发请求」的退役桩 + 解析器（复活可复���、现有单测仍锚定）；(2) has_cat 改 `enabled=1 OR status NOT IN (disabled,retired,dead)`，同时兼顾「121 整类采集死」「用户全禁用→[]」「矛盾态不复活」三条契约；(3) 源归属隔离放进 `_load_sources_from_registry` 末尾，判据是「被**同 category 的兄弟** collector 常量认领」而不是「不在我的常量里」——后者会误删用户手工加的源；(4) 新增 `attribution.resolve_attribution`，在 upsert 前对整批同 id 候选按 `CATEGORY_PRIORITY → score → source 字典序` 选唯一赢家，输入顺序无关。
- **核心变更**:
  - `fetchers.py`: 删 wechat/sogou 两条抓取路径（HEAD 1043 → 817 行，同时把 `test_large_file_guard` 登记从 1043 **下调到 818**）；`no_fetchable_url` 守卫不再豁免 wechat。
  - `base.py`: has_cat 口径修正（**复核 P1-N1 回改**：解耦「分类有无行」与「有无可轮转行」—— 只看 `all_rows` 是否为空判注册，末态行全 `disabled+enabled=0` 才按 121 语义回退，全 retired/dead 返回 `[]` 不复活）；`_load_sources_from_registry` 末尾加归属隔离；renderer/owner 索引拆到新模块 `source_index.py`（base 752 行，回到 800 阈值内），类属性 cache 与 patch 点不变。
  - `attribution.py`(新) + `source_index.py`(新): 归属裁决 + 源索引。`_descending_name` **复核 P1-N2 回改**：旧 `chr(0xFFFF-ord)` 对非 BMP（emoji / CJK 扩展）抛 ValueError 炸掉整个 `run_once`；改为 `tuple(-ord)` + 尾部 0 哨兵，任意码点安全且严格符合「字典序较小者胜」。
  - `sogou_search.py`: 删 HTTP 抓取与 `_fetch_html`，保留解析器；fetch/search 改为退役桩（HEAD 667 → 532 行）。
  - 5 个 collector 常量摘除 **30** 个 wechat 源（HEAD 实测：security 11 / ai 6 / finance 5 / tech 5 / startup 3）。
  - `item_builder.py`: 删 wechat 专用时效分支。
  - `seed_crawler_sources.py`: 空 URL 守卫不再豁免 wechat/sogou。
  - `collection_service.py` / `collection_pipeline.py`: 两条 upsert 路径（run_once / run_category）都接 `resolve_attribution`；**同时把 `report.total` 从「各 collector 产出之和」改为「归属合并后的真实条数」**——否则合并会把 total 虚高，`/api/refresh` 的 total 与 catchup 的 `items_ingested` 和真实入库数不符（复核视角自检发现并修复）。
  - 迁移 157: 按精确 name 名单停用残留 wechat 行 + 补 `media_kind='wechat'` + 归档 `(搜狗)` 旧行；全部 UPDATE 带状态守卫、notes 带 LIKE 守卫（幂等）。
- **测试验证**:
  - `pytest backend/tests/test_dev0534_wechat_retire_attribution.py` → **24 passed**（微信常量清零 / 入口已删 / 退役桩不联网 / 迁移 157 停 finance + 幂等 + 不误伤 / has_cat 矛盾态不复活 + 121 语义 + 全禁用→[] + **全 retired/dead→[]（P1-N1 守卫）** / GDELT 与 TECH 五 collector 归属隔离 + 手工源不被误删 / 归属裁决顺序无关 + 6 排列同一赢家 + TECH>AI + SECURITY>TECH + **emoji 源名不崩溃（P1-N2 守卫）** + **前缀 tie-break 取短者**）
  - `pytest backend/tests/{test_crawler_sources,test_pipeline_p1_fix,test_collectors,test_collection_service,test_large_file_guard}.py` → 全绿（含新增 `test_run_once_resolves_cross_collector_attribution`）
  - `ruff check backend/` → All checks passed
  - `python scripts/generate_meta.py --check` → 7/7 OK（--fix 顺带回写 migrations 154 / routers 82 / jobs 57 / services 150 / core_routers 72）
  - 全量 `pytest backend/tests/ -q --ignore=*_smoke.py`（排除 5 个联网 smoke）→ **5013 passed / 5 skipped / 0 failed @906.8s**（基线 4993 → +20，本批新增 19 守卫用例 + 1 归属裁决用例，无回归）
- **潜在风险**:
  - 归属裁决会**减少** `report.total`（同 id 多候选合并为 1），`/api/refresh` 的 total 口径随之变化——属预期（反映真实入库条数），但历史对比数字会跳变。已把 total 计算点改到合并之后，保证「报告 total == upsert 条数」。
  - 归属裁决只在 upsert 前生效；若某篇文章此前已以 AI 分类入库，后续 TRAFFIC 才含 TECH 候选且同 id，则整行按赢家覆盖（latest-wins 语义保留，仅「同批内」确定性）。
  - `sogou_search` 解析器保留但无运行时消费者；若日后误把 wechat 源加回常量，`fetch_source` 会直接走 `no_fetchable_url` 干净失败（不会静默抓 0 字节），属有意的 fail-loud。
  - 迁移 157 按 name 名单停源，与 155 同类风险：若将来有同名可用源（非微信），会被误停——名单已在 SQL 注释逐条列出，新增同名前须先改迁移口径。
