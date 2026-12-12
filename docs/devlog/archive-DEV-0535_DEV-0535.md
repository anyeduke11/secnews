# DEV_LOG 归档：DEV-0535 ~ DEV-0535

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 02:47 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0535] 2026-12-09 · B-0534 复核回改：声明池自噬 / 手工源唯一归属 / PATCH 复活


- **时间**: 2026-12-09 13:35
- **类型**: Bug修复（P1 回归回改 + 既存缺陷收口）
- **关联模块**: `collectors:declared-pool` · `collectors:source-index` · `services:collection-pipeline` · `api:source-system`
- **关联文件**: `backend/collectors/{declared_pool,source_index,base,paper_sources,arxiv_paper_collector}.py`, `backend/services/{collection_pipeline,source_activation_service}.py`(后者新), `backend/api/source_system_api.py`, `backend/tests/{test_dev0535_declared_pool_and_primary_owner,test_source_system_api}.py`
- **问题描述**（四条，均来自 `reviews/B-0534.md`）:
  1. **P1-N3 声明池自噬**：`self.sources` 同时是「声明池」与「本轮抓取集」。`collect()` 每轮用表装载结果覆盖它，而归属白名单 / 常量回填 / renderer 查找又拿它当"我拥有哪些源"。某轮装载返回 `[]`（paper 行全 cadence 未到期）就清空白名单 → 下一轮起永久 0 源。实测 `OpenAlex` tick2 起 `sources=0`，PAPER 5 provider 整类停摆。
  2. **P2-N4 手工源重复抓取**：`inject_custom_sources` 对同分类每个 collector 都 append，且直接改类常量 list。SECURITY(2)/FINANCE(2)/TECH(5) 把同一手工 URL 各抓一遍，`crawler_runs` 写双份、健康度互相污染。
  3. **P2-N5 paper 窗口吞手工源**：arXiv 轮转窗口用"名字在窗口内"过滤全部装载行，表驱动的手工 paper 源被静默丢弃。
  4. **P2-N6 PATCH 假开**：迁移 157 把 wechat 行置 `disabled`+`enabled=0`；`PATCH /api/sources/system` 只改 enabled，采集器终态闸仍永久跳过 → 开关是开的、永远不抓。
- **实现思路**: 先把「声明池」与「抓取集」拆成两份状态（`DeclaredPoolMixin`：外部赋值刷新 `_declared_pool`，`collect()` 内部改写走 `_set_fetch_sources` 只动抓取集）。白名单/回填/renderer 一律改锚声明池，自噬从根上消失。手工源归属改成确定性规则「该分类主 collector 独家认领」（`source_index.build_primary_by_category` 按 `COLLECTOR_CLASSES` 声明序，与 CollectionService 注册序一致），且注入写实例副本不污染类常量。paper 窗口改为只过滤自身领域源。PATCH 复活语义抽到 `source_activation_service`：`disabled`/`retired` → `grace`（清失败计数/cooldown），`dead` 仍只走每日探活漏斗。
- **核心变更**:
  - `declared_pool.py`(新): `DeclaredPoolMixin` — `sources` 赋值同步声明池快照；`_set_fetch_sources` 只改抓取集。
  - `base.py`: 继承 mixin；`collect()` 三处 `self.sources =` 改 `_set_fetch_sources`；`by_name`/renderer/回填/出口白名单改读 `_declared_sources()`；主归属与兄弟认领判定委托 `source_index`（780 行，回到阈值内）。
  - `source_index.py`: 新增 `build_primary_by_category` / `claimed_by_sibling` / `is_primary_for_category`；主归属只对 `COLLECTOR_CLASSES` 内登记的类生效（测试替身不参与）。
  - `paper_sources.py`: 删除二次白名单过滤（基类统一做，且原实现就是自噬点）。
  - `arxiv_paper_collector.py`: 窗口只过滤 `PAPER_SOURCES` 自身领域名，其余行透传。
  - `collection_pipeline.inject_custom_sources`: 只注入主 collector；`c.sources = list(常量) + extra` 写实例副本。
  - `source_activation_service.py`(新) + `source_system_api.py`: PATCH 开启时同步 status → grace，响应新增 `revived`；API 文件 154 → 118 行（回到 150 行治理内）。
  - **B-0535 复核回改（同日）**: `declared_pool.py` 新增 `_sync_custom_sources()` —— 以「上次注入前的声明池」为基准幂等同步（先剔除上轮注入 URL 再追加本次 `extra`，`extra==[]` 即撤销），替换 `inject_custom_sources` 里以 `c.sources`（上轮抓取集）为基准的重建；`catchup_service.py` 的 save / restore / 过滤 / 计数全部改走 `_declared_of()`（声明池优先，MagicMock 测试替身回退 `sources`）；`run_single_source` 的 collector 归属查找改用声明池（否则未到期轮会错配到首个 collector）；`BaseCollector.__init__` 调 `_init_declared_pool()` 落实例副本，杜绝就地 `append` 污染类常量。
  - `test_source_system_api.py`: 原精确相等断言随 `revived` 字段更新；新增 2 条复活/死源守卫。
  - `test_dev0535_...py`(新, 12 条): paper 三 tick 恢复 / 声明池独立 / 手工源主归属 / 类常量不被污染 / paper 窗口透传 / grace 态进轮转 / 禁用后立刻停抓 / 多轮不堆积 / catchup 备份走声明池 / 同 URL 不误删既有源 / 同 URL 不双抓 / dead 排除集生效。
  - **B-0536 复核回改**: `_sync_custom_sources` 改为「基线池 + (name,url) 身份键去重追加」（旧实现按裸 URL 差集，会误删同 URL 既有源并造成同 URL 双抓）；新增 `_set_exclusions()` 显式排除集供 catchup dead 过滤（旧做法从声明池删名字会被出口规则重新纳入，过滤无效），catchup `finally` 清空。3 条新守卫已验证在旧实现上 FAILED。
  - **B-0537 复核回改**（同日 20:40）: 三条 P1 收敛到**同一个函数** `declared_pool._finalize_fetch_sources()` —— 排除集与同端点去重都必须作用在「最终抓取集」上，因为 registry 出口无法覆盖常量回退路径（生产 `ai_security` 0 表行 + 2 个 dead 源，死源仍每轮被采）。去重从声明池彻底移除（放声明池会误删合法共用入口），`BaseCollector.collect()` 只在两条装载路径之后调一次收尾函数；`catchup_service._attempted()` 按声明池扣除排除名计数。
  - **去重键口径（全量测试抓出的新回归）**: 初版按展示用 `url` 去重，把 arXiv 14 个领域源共用的 `https://arxiv.org/` 当成重复，一轮只剩 1 个领域 → `test_rotation_two_rounds_pick_different_domains` 变红。改为 `rss_url > api_url > url` 的**真实端点**键，与 `fetch_source` 的 rss → json → html 分支顺序一致。新增守卫 `test_fetch_dedup_uses_real_endpoint_not_display_url`，旧口径实测 `kept=['AI']`（有区分力）。
  - 顺手把收尾逻辑从 `base.py` 迁出（809 → 786 行，回到 800 阈值内），`large_file_guard` 随之变绿。
- **测试验证**:
  - `pytest backend/tests/test_dev0535_declared_pool_and_primary_owner.py` → **16 passed**
  - `pytest backend/tests/test_catchup_phase9.py` → **12 passed**（新增 1 条真实 catchup 声明池守卫）
  - `pytest backend/tests/test_source_system_api.py` → **8 passed**
  - 受影响范围定向回归（crawler_sources / collectors / collection_service / pipeline_p1 / arxiv / catchup / dev0534 / source_system_api / dev0535）→ **124 passed**；`arxiv + dev0535 + large_file_guard` → **31 passed**
  - `ruff check backend/` → All checks passed
  - `python scripts/generate_meta.py --check` → 7/7 OK（jobs 57 / collectors 19 / routers 82 / services 151 / core_routers 72 / migrations 154）
  - 行数：`base.py` 786（≤800）· `declared_pool.py` 174 · `source_system_api.py` 118（≤150）
  - 全量 `pytest backend/tests/ -q --ignore='*_smoke.py' -p no:randomly` → **5037 passed / 5 skipped / 0 failed @1148.2s**（B-0536 轮 5030 → +7；B-0537 轮曾出现 5034 passed / 2 failed 的 arXiv 与 line-guard 回归，本轮回改后归零）
- **潜在风险**:
  - 主归属规则改变手工源落点：SECURITY 手工源从此只由 SecurityCollector 抓（原先 GDELT 也抓）。若将来希望手工源绑定次 collector，需在 `custom_sources` 增加目标 collector 字段（当前 schema 无此列）。
  - `PATCH` 复活固定落 `grace` 而非 `active`：源需 3 轮真实产出才升 active，UI 上会显示"恢复中"；这是刻意设计（不把未验证源标成健康）。
  - `dead` 源仍无法经 PATCH 复活（只走 03:00/03:30 探活）；若 owner 需要手工强制复活，需另开"强制复活"审计动作。
  - 声明池快照在 `__setattr__` 中生成：若某子类在 `__init__` 之前依赖 `_declared_pool` 会读不到，当前无此用法。
  - `_baseline_pool` 取自实例初始化时的类常量。若某个 collector 在运行期**刻意**改类常量（当前全仓无此用法），基线不会跟着变；这比「按 URL 差集」安全，但需要新增长期源时改常量并重建实例。
  - 手工源与既有源**完全同端点**（rss_url/api_url/url 逐级取到的值相等）时，本轮只抓一次（先出现的源胜出）；声明池两条都保留，归属不受影响。若两者需要分别抓取，必须在端点上区分（arXiv 14 领域即共用展示页、靠 `rss_url` 区分，属正确形态）。
  - N9（跨批同 URL 归属冻结）未修，属 dedup/upsert 语义变更，独立批处理。
