# DEV_LOG 归档：DEV-0533 ~ DEV-0533

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 01:18 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0533] 2026-12-08 · 信源覆盖按附件补齐 + 两条静默丢源链路修复

- **时间**: 2026-12-08 20:05
- **类型**: 功能开发（补源）+ Bug修复（seed 漏写 api_url / 同名源劫持 / 上游时间格式漂移）
- **关联模块**: `crawler_sources:seed` · `security_collector:json` · `tech_collector:rss` · `publisher_registry:nsfocus`
- **关联文件**: `backend/collectors/security_collector.py`, `backend/collectors/tech_collector.py`, `backend/collectors/base.py`, `backend/scripts/seed_crawler_sources.py`, `backend/quality/publisher_registry.py`, `backend/repository/migrations/155_source_coverage_wechat_retire.sql`(前批新), `backend/repository/migrations/156_restore_secrss_json_source.sql`(新), `backend/tests/test_crawler_sources.py`
- **问题描述**: 以附件《安全资讯日报 2026-12-08》（13 条正文 + 11 条监管情报）为覆盖率基准逐条比对，发现三类问题：
  1. **信源缺失**：附件第 5/6 条来自 Check Point Blog / Research，第 7~13 条来自 Hacker News Front Page，第 1 条来自绿盟科技 CERT —— 三者在本仓均无可用源（Check Point 完全无条目；HN 只有 topstories/newest 两个口径；绿盟仅官网空壳）。
  2. **seed 漏写 `api_url`**：055 建表就有该列，但 `seed_crawler_sources.py` 的 INSERT 一直没有它。凡是 `renderer="json"` 的源（安全内参 / AIhot）一旦切表驱动，`_fetch_json_source` 拿不到端点，只能 fallback 到 url 首页解析，必然失败。这是「配置看着对、运行必失败」的静默缺陷。
  3. **同名源 + 按名字批量停源误杀**：「安全内参」在 `SECURITY_SOURCES` 里定义两次 —— JSON API 版（`secrss.com/api/articles`，score 80）与 wechat 版（score 83）同名。复核更正（此前记录了错误因果）：seed 去重是「先出现者胜出」（`if prev is None or (enabled and not prev['enabled'])`），两条都 enabled 时**落库的是 JSON 条目**（priority=80 可印证，若 wechat 胜出应为 83），但该条目当时没有 `api_url` 列写入、`kind` 被错标 html。前批迁移 155 按 **name 名单** 批量停用「微信通道」，把这条**可用的 JSON 源**一并停掉（且误标 `media_kind='wechat'`）。真正的问题是「按名字批量治理 + 同名多形态」，不是「wechat 劫持」。
  4. **上游时间格式漂移**：secrss 的 `published_at` 已从 Shanghai naive（`2026-07-31 18:32:00`）改成 ISO-8601 UTC（`2026-12-08T09:41:21.000000Z`）。旧解析只认前者，20 条全部 `published_at=None`，被 `item_builder` 的「无发布时间即拒收」整批丢弃。
- **实现思路**: 以「附件信源清单 = 验收清单」为准做定向补齐，只补有实测可抓通道的源，不为凑数量硬接不可抓站点。
  - 绿盟：官网 `nsfocus.com` 是 JS 空壳（466B），但官方技术博客 `blog.nsfocus.net` 暴露 WordPress REST（200 / 10 条，含 GeoServer、vCenter 漏洞通告），与附件 CERT 口径同源 → 走 `renderer=json`，不复用脆弱 HTML 列表解析。
  - HN Front Page：既有两条 HN 线分别是 Firebase topstories（TECH）与 hnrss newest（AI），都不产出「首页榜」口径 → 单列一个新源，不动既有语义。
  - 安全内参：删除重复的 wechat 别名，保留唯一 JSON 定义；解析器改为「带时区后缀走通用 ISO 解析，naive 才按 +08:00 解释」，同时兼容新旧两种上游格式。
  - seed：补 `api_url` 列与 `kind=json` 判定（同时带 `rss_url` 的 AIhot 仍标 rss，因为 RSS 分支优先，标 json 反而失真）。
- **核心变更**:
  - `security_collector.py`: 新增 `Check Point Blog`(82) / `Check Point Research`(84) / `绿盟科技博客`(80)；删除重复的「安全内参」wechat 条目；`_parse_json` 改为按响应类型分发（list → WordPress，dict → secrss），`_parse_secrss` 兼容 ISO-Z 与 legacy naive，新增 `_parse_wordpress_posts`。
  - `tech_collector.py`: 新增 `Hacker News: Front Page`（`hnrss.org/frontpage`, 72）。
  - `seed_crawler_sources.py`: INSERT 补 `api_url` 列；`kind` 增加 json 分支。
  - `publisher_registry.py`: 新增 `checkpoint.com` / `blog.checkpoint.com` / `research.checkpoint.com` / `blog.nsfocus.net` 映射，使企业博客、研究博客、官网企业站三者可区分。
  - `tech_collector.py` + `fetchers.py`: 新增 `Hacker News: Front Page` 时发现同批入库重复 —— 该源与 `HNCollector` 会抓同一篇 HN 文章（实测重叠 2~14 条），前者 id=URL 指纹、后者 id=`hn:item:{sid}`，而 `upsert_many` 的 URL 复用只查批次**开始前**的库内快照，批内两条都按自身 id 插入 → 同 URL 两行。修法：RSS 抓取把 `<guid>` 透传为 `raw["guid"]`，新增 `_rss_native_id` 钩子（默认 None），TechCollector 对 HN 系源从 guid 提取 story id 复用 `hn:item:{sid}`。临时库实测：修前 2 组重复（29 行 / 27 唯一 URL），修后 0 组（26 行 / 26 唯一）。
  - `base.py`: 注册表合并语义修正 —— 表内启用行优先，但「常量启用且无法入表」的源（wechat/sogou 无 url，被 seed 守卫按设计排除）必须回填；`retired`/`disabled`/`dead` 三类终态都不复活。此前 `self.sources = registry` 整体覆盖，导致安全类 21 个启用源里只有 5 个在跑。
  - `base.py` 复核修正（本批引入的 2 个 P1，独立 reviewer 发现）: ①回填分支漏 `status='dead'` → 死源被复活（生产库命中 `finance:金十数据`），已并入 governed_off；②回填完全跳过 `_cadence_due` → 表行即使 cadence 未到期也被常量补回重抓（实测 55/55 enabled 行全部重抓），改为「有 URL 但被节奏/终态跳过的名字记入 blocked_names 不回填，只有 url/feed/api 全空才回填」。`has_cat` 排除 disabled 的既有语义**保留不动** —— 那是 migration 121 （YouTube×2 disabled 落库导致 security 整类采集死）的修复，改动它会恢复更严重的 bug；其「全 disabled 分类回退常量」副作用已作为已知项记入代码注释（代价是 wechat 空跑，非误入库）。
  - `ai_collector.py` 复核修正: AI 分类 `HackerNews`（hnrss newest）与 TECH `Front Page` 会抓同一篇文章，前者走 URL 指纹 id、后者 `hn:item:{sid}` → 跨分类同 URL 双行（实测稳定 2 行）。补同款 `_rss_native_id`，两边统一原生 id。
  - `migrations/156`: 把被 155 误杀的「安全内参」行纠正为 JSON 源并重新启用。只改 `name='安全内参'` 一行；`notes` 追加加了「未追加过」守卫，手动重跑 3 次长度不变（复核指出原版每次追加，生产仅靠 `schema_version` 单次执行兜底）。
  - `security_collector._parse_json` 复核修正: 原「list→WP / 其余→secrss」两分支在结构漂移时静默返回 []（secrss 改返回 list 会被当 WP 全丢；WP 返回错误 dict 会被当 secrss 全丢），健康机只看到「无产出」。改为严格校验 list 必须有 `link`、dict 必须有 `data`，否则抛 ValueError → `_fetch_json_source` 记 `parse_error`（可见错误）。
- **测试验证**:
  - `test_crawler_sources.py` 用例 10 → **24**（本批新增 16：Check Point×2、seed api_url、安全内参唯一定义、ISO-Z、legacy naive、WordPress、绿盟发布者、HN TECH 原生 ID、RSS guid 钩子、AI 原生 ID、回填 respect cadence+dead、回填覆盖 url-less wechat、JSON 结构漂移抛错 等）
  - `pytest backend/tests/test_crawler_sources.py backend/tests/test_collectors.py backend/tests/test_hn_collector.py -q` → **46 passed**
  - 全量 `pytest backend/tests/ -q`（`--ignore` 5 个联网 smoke：`test_e2e_real_pipeline` / `test_real_sources_smoke` / `test_live_ai_smoke` / `test_collector_network_smoke` / `test_network_integration`）→ **4984 passed / 5 skipped / 0 failed** @827s（首轮，HN 去重与复核修正**之前**）
  - 受影响面回归 `pytest -k "collector or crawl or rss or source or hotspot_repo or collection"` → **631 passed / 4360 deselected**（首轮修法后）
  - `ruff check backend/collectors/ backend/tests/test_crawler_sources.py` → All checks passed；`scripts/generate_meta.py --check` → 7/7 OK（migrations 计数 153 = 真实 .sql 文件数，066–069 为历史缺口）
  - 真实抓取：`SecurityCollector().collect()` → 22 条（安全内参 20、Check Point Research 1、Check Point Blog 1）；逐源：FreeBuf 12、Check Point 各 1/raw 15 与 1/raw 10、绿盟博客 raw 20 但 0 入库（时效窗口，见风险）
  - **F5 两轮复核后终态全量**: `4993 passed / 5 skipped / 0 failed` @817s。第二轮复核新发现 1 条 P1（`retired + enabled=1` 被表行主循环纳入），已修：批量闸覆盖 `dead/retired/disabled` 三类终态，同时保留 `only_source` 强刷豁免（否则死源无法探活救回），并补 3 个 parametrize 用例。`test_large_file_guard` 曾因 `fetchers.py` 1043→1059 变红，已把 `_rss_native_id` 默认实现移到 `BaseCollector`、`fetchers.py` 净减到 **1042 行**。
  - **复核口径更正（第二轮）**: ①155 头注「11 个 wechat」实际是 10 个 wechat + 1 个同名 JSON（安全内参），已改；②156 头注「wechat 胜出落库」与 155 矛盾，已统一为「先出现者胜出，落库的是 JSON 条目（priority=80）」；③`has_cat` 副作用描述有误：常见治理形态 `disabled+enabled=0` 走 `return []` 不回退，只有 `disabled+enabled=1` 矛盾态才回退，注释已按实测改正（代码不改，理由：排除 disabled 是 migration 121「整类采集死」的修复）。
  - **复核口径更正**（独立 reviewer 指出，均已在文档中改正）: ①早前「wechat 劫持落库」因果链错误 —— seed 去重是「先出现者胜出」，落库的是 JSON 条目（priority=80 可印证），真问题是 155 按 name 批量停源误杀同名 JSON 源；②早前「91 passed / 修法后 70」实为「5 文件 93 / 4 文件 70」，91 不可复现；③「新增 9 条」在复核时点为 10 条，上好最终为 16 条；④155 头注「10 个 wechat」实为 11 个，已改。
- **潜在风险**:
  - 绿盟博客更新频率低（最新 12-02 早于本周一），被 `item_builder` 的本周窗口过滤为 0 产出 —— 属设计内行为（宁缺毋滥），非抓取失败。若需要「厂商通告」类周更源，需单独讨论窗口策略。
  - 附件里的 360数字安全、奇安信威胁情报中心均为微信公众号内容；微信通道实测 0 字节已由前批如实标记 disabled。`cert.360.cn` 虽有 JSON 接口但数据停在 2024-04，不可用；奇安信博客是 SPA，无 Playwright 环境下不可解析。三者均未硬接。
  - 附件 11 条监管情报来自「网信办 / 工信部 / 公安部」政府公开数据库，与本仓 `crawler_sources` 不是一套体系，本批未纳入。
  - 微信通道如何恢复（RSSHub / 自建代理 / 放弃）仍待 owner 拍板。
  - **已知潜伏缺陷（非本批引入，未修）**: `has_cat` 排除 `status='disabled'`，若某分类被治理成「全部 disabled」，
    会回退类常量并把同名 wechat 源带回轮转（实测 10/10 重抓）。当前生产库无此形态分类；代价是空跑（通道 0 字节），
    不产生误入库。改动它会恢复 migration 121 的「整类采集死」bug，故本批只记录不修，待 owner 决定治理口径。
  - **已知重复抓取（非本批引入，影响面被本批扩大）**: `GDELTCollector`(category=SECURITY) 与 `SecurityCollector`
    共用同分类表行，各自都会抓一遍同样的源（本批新增 3 源后从 6 条扩到 9 条），且 GDELT 用 `{"articles":...}`
    解析器解 secrss/WP 结构必然失败。属既有架构问题，建议单开批次处理。
