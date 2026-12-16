

> **本文件只保留最近 14 条 DEV 记录（上限 14 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0558_DEV-0558.md`](docs/devlog/archive-DEV-0558_DEV-0558.md)。
> 条目数超过 14 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0572] 2026-12-16 · 后端可选路径依赖清零（5 包）+ 前端 browserslist 安全升级 + react-router 大版本立项

- **时间**: 2026-12-16 11:27–11:50
- **类型**: 依赖升级 + 安全审计记录 + 立项文档（零生产代码改动，未改 `backend/*.py` / `backend/tests/*.py` / CI）
- **关联文件**: `backend/requirements-optional.txt`（追加 5 条下限约束）、`frontend/package.json` + `frontend/package-lock.json`（browserslist `^4.28.4 → ^4.29.6`）、`docs/SECURITY_AUDIT.md`（新增 §3.5）、`docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md`（新，立项，不执行）、`docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md`（执行依据，本批入册）
- **问题描述**: §3.4（DEV-0522）只清零了 **lock 口径**；lock 外的 optional 路径（crawl4ai 及其传递依赖 pillow/filelock/soupsieve/brotli/msgpack）长期未纳入审计视野。全环境口径 `.venv/bin/pip-audit --skip-editable` 实测 **records 87 / unique id 86 / 5 包**（pillow 42 / filelock 36 / soupsieve 6 / brotli 2→unique 1 / msgpack 1，跨包重复 id = 0）。前端 `browserslist ^4.28.4` 命中 `<=4.28.6` 的 2 条 high。
- **实现思路**: 依 `FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 决定 1（三维判据：实际兼容性 + 爆炸半径 + 可回滚性，不以 semver 主版本号单独定级）。**soupsieve 目标版本由立项的 2.10.0 修正为 4.0.0**——实测 2.10.0 仍留 3 条（`CVE-2026-126190` fix=4.0.0；`126193`/`126191` fix=3.0.2），与清零目标互斥；bs4 声明 `soupsieve>=1.6.1` 无上界，4.0.0 兼容性由声明 + dry-run 无冲突共同保证。5 包均不在 lock，故以 `requirements-optional.txt` **下限约束**作为重装补偿控制（决定 4 第 5 条：不把 crawl4ai 纳入 lock，避免 CI 引入 playwright 浏览器依赖）。
- **核心变更**:
  - venv: pillow 13.0.0 / filelock 4.3.0 / soupsieve 4.0.0 / brotli 1.2.1 / msgpack 1.2.3（`pip install` 报 `Requirement already satisfied`——前一轮已装到位，本轮以实测审计确认生效）
  - `backend/requirements-optional.txt`: 追加 `pillow>=13.0.0` / `filelock>=4.3.0` / `soupsieve>=4.0.0` / `brotli>=1.2.1` / `msgpack>=1.2.3`，每条带漏洞数与上游声明理由
  - 前端: browserslist `^4.28.4 → ^4.29.6`（官方源实查最新），传递依赖 `baseline-browser-mapping` 2.10.41→2.11.44、`caniuse-lite` 1.0.30001800→1.0.30001834、`electron-to-chromium` 1.5.387→1.5.507、`node-releases` 2.0.50→2.0.69、`update-browserslist-db` 1.2.3→1.4.0。**lock 中 npm 顺带改写的 `version: 0.8.9 → 0.8.12`（与本次无关）已手工回退**；`git diff | grep -c npmmirror` = 0（无 registry URL 重写）
- **测试验证**（全部本机实跑）:
  - `.venv/bin/pip-audit -r backend/requirements.lock --skip-editable` → **No known vulnerabilities found**
  - `.venv/bin/pip-audit --skip-editable` → **No known vulnerabilities found**（残余 0）
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed
  - `import backend.main` → import ok；`import crawl4ai, bs4, PIL, soupsieve` → 0.9.0 / 4.15.0 / 13.0.0 / 4.0
  - `.venv/bin/python3 -m pytest backend/tests/ -q` → **5238 passed / 5 skipped / 0 failed**，490.88s（0:08:10），与任务书基线 5238 一致
  - `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → **2 vulnerabilities (1 moderate, 1 high)**，均为 react-router 家族（4 条 advisory：`GHSA-wrjc-x8rr-h8h6` / `GHSA-337j-9hxr-rhxg` / `GHSA-7m2v-44vx-v55w` / `GHSA-x8j4-g9rr-8j87`；修复版 7.18.3+，6.x 最新 6.30.6 仍在区间）
  - `npx tsc --noEmit` → 0 错；`npx vitest run` → **130 files / 931 tests 全绿**，12.80s；`npx vite build --logLevel error` → exit 0
- **潜在风险**: ① react-router 2 条在册未修（需跨大版本），已立项并写入「升 blocking 三条触发条件」；② crawl4ai 参与采集主路径（`crawl_config.yaml` `enabled: true`），pillow 若 import 期不兼容会经 `try/except ImportError` 静默降级 aiohttp——本轮已用 import 冒烟 + 全量 pytest 覆盖，但未跑真实采集冒烟；③ 5 包仍不在 lock，下限约束是唯一补偿控制，若有人绕过 `requirements-optional.txt` 手工装包仍可能回退。
- **流程留痕**: 本批严格按 `FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md` 执行，未扩大范围（未升级 react-router、未改 CI、未改 lock）。任务书要求的「报告用 records 口径并同时标注 unique id 与包数」「门禁阈值 unique id = 0 且受影响包 = 0」已落入 §3.5 与立项文档 §5。
## [DEV-0571] 2026-12-16 · API 全量实测报告的二次审计与修订（独立复核落地，零生产代码改动）

- **时间**: 2026-12-16 10:37–11:05
- **类型**: 审计复核（对 DEV-0570 前批交付的 `docs/audit/API_FULLSWEEP_2026-12-16.md` 做二次审计；只改审计文档，零生产代码）
- **关联文件**: `docs/audit/API_FULLSWEEP_2026-12-16.md`（修订：§0 双口径、D4 计数、D3 机制、§4 补漏、新增 §6 复核记录）、`reviews/B-API-FULLSWEEP-RECHECK.md`（新，无上下文 reviewer 复核输出 125 行）
- **问题描述**: 首轮 API 全量实测报告（224 GET 实测、3×500 缺陷）交付后按 F5 门禁派独立 reviewer 复核。核心缺陷 D1（`backend/api/cache.py:36` 调不存在的 `list_cache.size()`）/ D2（`backend/api/security.py` get_entity 吞 `NotFoundException` 成 500）/ D3（`backend/services/federation_service.py:342` `title.lower()` 遇 int 500）经独立实测全部复现成立；但报告本身两处失守：① §0 数字求和 225≠224（3 条客户端编码误报既标"已排除"又计入分桶，双重计数）；② D4 反模式计数"全仓 9 处"不实——9 处全部在 `security.py` 单文件，backend 全域实为 **56 处 / 11 文件**（repository 45 + services 2），F9 改造面低估约 6 倍。
- **实现思路**: 派无上下文只读 reviewer（只给 token 接线 + 8 项断言清单 + 只读约束），逐条复算而非背书；本人再对 reviewer 的每条反检复验（其中"§4 漏 `/api/digests/latest`"一条经 results1.json 复核**证伪**——该路径有记录且 200，已如实记入 §4 注）。修订采用**双口径**呈现：请求层 224 次（模板归并后 206 个 GET operation）严格分桶 = 200:181 / 422:21 / 500:2 / 404:16 / status-0:4（超时 1 + 编码错 3），与证据文件逐行一致；缺陷层 = 3 个服务端 5xx（D3 系事后手工探针确证，不并入 224 分桶）。
- **核心变更**: D3 机制精确化——非 pyyaml 解析，是 `backend/services/knowledge_sync.py` 自研 `_coerce_scalar`（:90 定义、:147/:156 调用）对数字标量 `int()` 强转；本批补测 `q=zzzznotaword`→500、纯空格 q→200，证明**任何非空查询必挂**（与查询内容无关，初判只说中文是低估）；确证的吞 NotFound 站点收敛为 1 处（`attention_events_api.py:64` 系正确 re-raise，初版误计入 3 处）；wiki 文件数 5147→5156（时间漂移，"仅 1 例脏 title"断言经 reviewer 用仓库真源复算不变）。
- **测试验证**（实测，均 reviewer 复算 + 本方抽查双轨）:
  - openapi 口径 348 paths / 398 operations / get210+post145+put14+delete15+patch14 —— 双方一致
  - D1 连测 3/3 HTTP 500；`hasattr(list_cache,'size')=False`；`{**list_cache.stats()}` 展开正常（F1 可行）
  - D2 NOPE-9999→500（message 逐字吻合）/ CVE-2024-0001→200；行号 try:65→raise:69→except:71→raise:73 逐行命中
  - D3 双语义查询均 500；脏文件 frontmatter `title: 123`；全量 items 扫描非字符串 title 恰 1 例
  - D5：`test_feature_gates.py:139` 仅 `!=404` + 硬编码 3 路径；`backend/tests/` 全目录 `grep "cache/stats"` 零命中（路由级零覆盖）；collect-only = 5243
  - `grep -ro 'raise InternalException(f"' backend --include=*.py | wc -l` = **56**（11 文件），`backend/api/*.py` = 9（全在 security.py）
- **潜在风险**: ① F9 改造面从 9 处放大到 56 处，原 P2 工作量估算需按新口径重排；② 其余 55 处吞异常是否真吞业务异常未逐一动态验证，报告已标"潜在"而非"确证"；③ 本轮复核未跑全量 pytest（遵守只读约束，仅 collect-only），F5 全绿结论沿用 DEV-0570 批。
- **流程留痕**: 本报告是 AGENTS §2/§F5"实现与验证分离"的正例——初版自查虽已抓出 225≠224 但改错方向（"183"把复测并入分桶），独立复核才收敛到双口径；连续 2 次复核各有有效发现，未触发"3 次零问题失效"条款。
## [DEV-0570] 2026-12-16 · 修 test_intel_gate_service 三条时间炸弹 + npm audit 盲区补信号 + 后端依赖升级立项

- **时间**: 2026-12-16 09:58–10:30（UTC 02:00–02:30）
- **类型**: 测试修复 + CI 配置 + 立项文档（零生产代码改动、零依赖升级）
- **关联文件**: `backend/tests/test_intel_gate_service.py`（三条用例时间来源相对化）、`.github/workflows/ci.yml`（frontend job「Dependency audit (npm)」步骤）、`docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md`（新，立项计划）、`reviews/dispatch/P0_TIMEBOMB_SCAN_2026-12-16.md`（新，同型用例扫描）
- **问题描述**: ① 闸门守卫测试把 `2026-12-08` 硬编码为「今天」，而 `intel_gate_service.DEFAULT_WINDOW_HOURS = 168`（7 天）与 `LEASE_TIMEOUT = 10min` 均相对 `_utcnow()` 计算 —— 到 2026-12-16 该日期已出窗，`test_expired_lease_is_reclaimable` / `test_concurrent_gate_batch_is_skipped_not_duplicated` / `test_backlog_counts_out_of_window_pending` 三条变红（实测 3 failed / 13 passed）。② CI frontend job 的 `npm audit --omit=dev --audit-level=high || true` 在默认 registry 为 npmmirror（audit 端点 404）时静默通过，等于没有审计；官方源实测 4 条漏洞（2 moderate / 2 high）。
- **实现思路**: ① 复用 DEV-0565「测试与墙钟解耦」手法：文件内新增 `_now_iso(minutes_ago)` helper，用 `datetime.now(timezone.utc) - timedelta(minutes=...)` 生成 UTC ISO 串；窗口内样本取 `-60min`，超窗样本取 `-40d`，过期租约取 `-60min`（> 10min 租约超时）。**只换时间来源，断言意图与断言值零改动**。② npm audit 步骤改为显式 `--registry=https://registry.npmjs.org` + 捕获 rc + 非 0 时 `::warning::` 回显摘要，保持非阻断（对齐 weekly pip-audit 报告模式惯例）；末条 `echo` 使步骤退码为 0，CI 不会因已知 4 条漏洞挂红。
- **核心变更**: 测试文件 3 处 INSERT 的 4 个时间列全部相对化（`published_at`/`fetched_at`/`ingested_at`/`enrich_leased_at`）+ 1 个 helper；CI 单步骤改写（含注释说明 npmmirror 404 背景与 4 条已知漏洞去向）；新增依赖升级立项文档与扫描报告。
- **测试验证**（实测）:
  - `pytest backend/tests/test_intel_gate_service.py -q`：修复前 **3 failed / 13 passed** → 修复后 **16 passed in 1.48s**
  - `pytest backend/tests/ -q`：**5238 passed, 5 skipped in 800.50s (0:13:20)**，exit 0
  - `.venv/bin/pip-audit -r backend/requirements.lock --skip-editable` → **No known vulnerabilities found**
  - `.venv/bin/pip-audit --skip-editable` → **5 包 / 87 条**（pillow 12.3.0×42、filelock 3.29.5×36、soupsieve 2.8.4×6、brotli 1.2.0×2、msgpack 1.2.1×1），全部经 Crawl4AI（optional，不在 lock）/ pre_commit 引入
  - `cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → **4 vulnerabilities (2 moderate, 2 high)**；本地模拟 CI 脚本逻辑 → `rc=1`，摘要正确提取为 `4 vulnerabilities (2 moderate, 2 high)`
  - YAML 解析校验：`yaml.safe_load('.github/workflows/ci.yml')` 通过，frontend job 的 audit 步骤含官方源与 `::warning::`
- **潜在风险**: ① 相对 now 的样本依赖墙钟单调前进；若系统时钟被回拨 >1h，「窗口内」样本可能落到未来（`>= cutoff` 仍成立，不影响断言）；② 三条用例的 40 天超窗样本与 `DEFAULT_WINDOW_HOURS` 耦合 —— 若未来把窗口改到 >960h，该用例会失效，需同步调偏移量；③ npm audit 仍为非阻断，4 条漏洞在依赖升级批落地前持续存在（react-router/browserslist 均为构建期或路由层，非服务端暴露面）；④ 全量后端漏洞（87 条）全部在 optional/dev 路径，CI 阻断门禁看不到，已列入 `DEP_UPGRADE_BATCH_2026-12-16.md` 处置。
## [DEV-0569] 2026-12-15 · 深度解读第一性原理分析与自适应解读方案（设计方案 + demo，零生产代码改动）

- **时间**: 2026-12-15 21:51–22:40
- **类型**: 设计方案（纯文档 + 原型；**未改任何生产代码**，P1–P4 待 owner 裁决）
- **关联文件**: `docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`（新，设计方案）、`原型/README_V3_深度解读demo.html`（新，自包含 demo）
- **问题描述**: `/deep/:type/:id` 深度解读被固定在 `what_why_how` / `swot_lite` / `five_w` 三套框架 + 固定头尾节（`key_takeaways` / `next_actions` / `evidence_gaps`），结构由 `ai_hub/prompts/deep_read.py` 常量决定而非文档本身；原文在页面上不可见（`stripInlineMarkdown` 纯文本 + 折叠卡），任何文档看起来都一样。
- **实现思路**: 第一性原理推出解读本质 = 把外部文档转换为读者决策所需的最小认知差分，据此提出 A1–A4 四条属性并逐条对照现状（A2/A4 违背）。方案核心三条：① **信号驱动分节**——`classify_doc_shape()` 抽 8 个 doc-signal 映射为 `kind`，未知 kind 回落 `text`（"适配任何文档"的硬保证）；② **两栏陪读布局**（左原文 sticky / 右解读流）；③ **证据分层**（`evidence: 原文|回源|推断|未提供`）+ 诚实降级。分类从"结构决定源"降级为"领域词表 + 默认 tone"；`framework` 下拉建议移除。
- **核心变更**: 新增 `kind?: 'verdict'|'summary'|'facts'|'text'|'actions'|'timeline'|'gaps'|'claim'`、`evidence?`、`fold?` 三个可选字段（向后兼容）；布局 maxWidth 1080→min(1240px)；前端 `DeepReadPageSectionCard` 拆为 `DeepReadSectionBlock` + `lib/deepReadRender.ts`（安全 MD 渲染：先转义后替换）。**均只写进方案，未落地。**
- **测试验证**（实测）:
  - `sqlite3 -readonly backend/hotspot.db`：`deep_reads` = **24 条**（hotspot 21 / knowledge 2 / wiki 1）；framework 字段 **空 16 / what_why_how 6 / swot_lite 2**（2/3 未记框架）；**空节 3/24**；截断自述 **5/24**；节正文 min 0 / mean 150 / max 1000；`key_takeaways` 均长 **208 字**（超 60~150 预算）；平均时延 **34.9s**（最长 96.6s）；tokens_out 均值 **280** vs 预算 1800
  - `hotspots` = **12799 行**，`enrich_brief` / `enrich_payload` **全为 0**，无全文列 → 深读输入基本只有摘要（median 472 字）
  - demo：无头 Chrome 1440px / 900px 双视口 9 样本全部正确渲染；`node --check` 语法通过；深色/浅色双主题不破版；动作 5 种格式解析正确
  - 演示中修复 3 处布局缺陷并按类登记：原文栏 `max-height:calc(100vh-200px)` 致断崖空白 → 改自适应 + 超视口才内滚；左栏补 `align-self:stretch`；深色 `.topbar` 硬编码浅色 → `var(--paper)` + `color-mix`
- **潜在风险**: ① P1 改 prompt 会改变所有历史解读结构（旧 cache 仍可读，但新旧解读形态不同，需 owner 接受）；② 原文回填（P3）依赖抓全文，受 T3 出站统一出口约束，成本高；③ kind 增多会拉长 prompt，**34.9s 时延是 P1 后的硬指标**需实测；④ 本方案未改 PRD —— 按 AGENTS §1.1，**落地前须先更新 `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`** 再改代码。
- **待 owner 裁决**: ① `framework` 下拉是否彻底移除；② 存量 24 条是否批量 `force` 重生成；③ P3 原文回填是否纳入本批（还是先交 P1+P2）。
## [DEV-0568] 2026-12-14 · v0.11.0 B6 文档收口三件（根 PROGRESS 头部对齐 + CHECK-0007 + 本条目）

- **时间**: 2026-12-14 23:12–23:45
- **类型**: 配置变更（纯文档；零代码零测试改动）
- **关联文件**: `PROGRESS.md`（头部）、`CHECK_LOG.md`（追加 CHECK-0007）、`DEV_LOG.md`（本条）、`DEV_LOG_INDEX.md`（split 刷新，属正常产物）
- **问题描述**: 根 `PROGRESS.md` 头部停在 v0.9.0（标注 2026-12-02），与唯一活跃面板 `docs/v0.11.0/PROGRESS.md`（B6 发布收口）脱节，接手者会读到过期现状；`CHECK_LOG.md` 末条 CHECK-0006 为 2026-09-15 09:43，远超定期检查 40 轮阈值；本批文档动作需按 AGENTS §1.1 登记。
- **实现思路**: ① 根 PROGRESS 只改头部：现状块指向 `docs/v0.11.0/PROGRESS.md`，门禁基线取该面板头部与 DEV-0566/0567 记录值并**注明来源**（预算内不重跑约 8 分钟全量 pytest）；原 v0.9.0 活跃段改标「〔沿革，非现状〕」保留原文不删，避免删历史；v0.8.9 满窗项按「2026-12-14 到期、未见判定记录」如实改写。② CHECK-0007 按五维度模板，检查范围 DEV-0554~0567（14 条逐条回 `DEV_LOG.md:7-176` 原文），每条结论给 `文件:行号` 或本轮实跑命令锚点；新发现一律取自本轮只读实查，不复述观察池。③ 本条目按 §1.1 全字段补齐（0560/0561 缺时间字段的同型问题已在 CHECK-0007 登记，历史条目不改）。
- **核心变更**: 三件文档；根 PROGRESS 不再把 v0.9.0 当现状；CHECK_LOG 恢复定期检查链（0006→0007）。
- **测试验证**（实测）:
  - `sqlite3 -readonly backend/hotspot.db`：`mcp_tool_registry`=**21**（`dsh%`=0）· `schema_version` max=`160_intel_status_source` · `collection%` 表=**0** · `attention_events`=**0** · `advice_drafts`=**12**（MAX `2026-12-03`）· `v1_knowledge_adoptions`=**1**（仅 demo_user）· `settings` 无 `degraded` 键
  - `.venv/bin/python3 scripts/generate_meta.py --check` → **OK**（jobs 58 / collectors 19 / routers 86 / services 156 / core_routers 76 / migrations 169 / mcp_tools 21）+ 版本一致性 7/7
  - `grep -c '^## \[CHECK-' CHECK_LOG.md` = 6 → **7**；`grep -c '\[P[012]\]' CHECK_LOG.md` = 20 → **25**（Codex 复核回改：原记 26 系误计）
  - `date '+%Y-%m-%d %H:%M'` = **2026-12-14 23:33**
  - `git status --porcelain` 仅三件文档（+ split 产物）
- **潜在风险**: ① 门禁数字沿用 `docs/v0.11.0/PROGRESS.md:4` 与 DEV-0566/0567 记录值而非本轮全量实跑，已在 PROGRESS 头部注明来源，勿当作新基线；② CHECK-0007 的活库数字是 2026-12-14 时点快照，下次重启后（迁移 161 应用、attention 起计）需复跑；③ split 脚本刷新 `DEV_LOG_INDEX.md` 后，`AGENTS.md:41` 的「21 条 / 118KB」口径仍与实际漂移，本轮按边界不动 AGENTS，已列 CHECK-0007 后续行动。
## [DEV-0567] 2026-12-13 · v0.11.0 B6：spec 验收首跑落档 + FR-1 P95 基线补采闭环 + B2 drill 口径更正

- **时间**: 2026-12-13 10:00–10:45（spec 首跑落档后的处置窗口；报告本体由独立 agent 于昨晚产出）
- **类型**：docs/验证闭环（实现与验证分离：spec 报告由无上下文独立 agent 产出，主线只闭环其可自闭环项）
- **关联文件**：`reviews/v0.11.0-spec-acceptance.md`（agent 产出入册）、`reviews/v0.11.0-observation/p95-baseline-2026-12-13.md`（新）、`scripts/p95_collect.py`（新）、`reviews/v0.11.0-b2/SUMMARY.md`（追加更正段）、`docs/v0.11.0/RELEASE_NOTES_v0.11.0.md`（数字修订）、`docs/v0.11.0/PROGRESS.md`
- **问题描述**：用户链要求批次收尾派独立 agent 做 spec 验收（无 SPEC 用 PLAN §9 既有条款）。首跑总判定**不满足通过条件**（P0 不成立 FR-1/2/3/6），其中主线可自闭环三项：①FR-1 验收件「三页 P95 基线」缺失；②B2 SUMMARY「FR-6 drill 25/25 成立」行依据错位（4/4+6/6 系 v0810/v0811 两演练，非 v090_v2 本体，实跑 24/25）；③RELEASE_NOTES 工程数字滞后（5,234/167 应更 5,238/169）。
- **实现思路**：P95 用副本库临时实例采集避免触活库（`HOTSPOT_DB_PATH=/tmp/p95_base.db` + 8100 后端 + vite 8899），Playwright headless 三路由各 11 轮独立 page，指标 nav/FCP/LCP，P95=nearest-rank；**不用 networkidle**（SSE 长连接永不空闲）改固定 settle 1500ms。副本起服顺带实证迁移 161 自愈（health components 全 ok）——E2E_VERDICT D2 复验项就此闭环。口径决策：dev 环境数字只作版本间锚点、如实注记非生产构建，生产基线留 FR-17 干净机复采，不假装是打包态性能。B2 更正采「末尾追加更正段、不覆盖原文」（复核件后补更正有 DEV-0560 先例）。
- **核心变更**：spec 报告 + P95 基线件 + 采集脚本入库（参数化 env：BASE/CHROME/ROUNDS）+ B2 更正段 + 发布说明 5,238/169/drill 细行 + PROGRESS B6 块 spec 首跑段。
- **环境实况登记**：venv playwright 1.61 钉 chromium r1228，本机 `playwright install chromium` 挂死 8 分钟零下载（CDN 连通），终止后复用缓存既有 r1234（`executable_path`，CDP 兼容验证通过），差异已写入基线件口径声明。
- **测试验证**（实测）：`HOTSPOT_P95_ROUNDS=2 .venv/bin/python3 -I scripts/p95_collect.py` 冒烟通过（三路由均出数）；主采 11 轮/页全量 JSON 无 null：`/` P95 nav 170.1/FCP 184/LCP 452（中位 59.6/124/184，P95 全由首轮 vite 冷启动样本决定）；`/work` 66.1/136/232；`/knowledge` 66.5/140/140。临时进程与副本库已清（`lsof -ti :8100 -ti :8899` 空、`/tmp/p95_base.db` 删）。
- **潜在风险**：n=11 nearest-rank P95 即 max，样本小偏保守；dev 口径不可与生产构建混比；阻断项（FR-2 owner 签字、FR-3/6 LLM 窗、FR-17 干净机、N1 决策卡）非本件所能闭环，如实留 owner。
## [DEV-0566] 2026-12-13 · v0.11.0 B6：独立 E2E 首跑落档 + D1 裁决不成立（补三面钉测）+ D2 活库漂移 161 自愈

- **时间**: 2026-12-13 17:50–18:40
- **类型**: 验证 + 缺陷裁决（独立 e2e-runner agent 按 PLAN §8 产出 `reviews/v0.11.0-e2e/E2E_REPORT.md`，实现侧只裁决与补防）
- **关联文件**: `reviews/v0.11.0-e2e/E2E_REPORT.md`（agent 产出，主线零改动）+ `reviews/v0.11.0-e2e/E2E_VERDICT.md`（裁决）；`backend/tests/test_advice_api.py`（+3 用例：AI 异常→failed:true / 不可解析→failed:true / 锚齐幂等→不触 AI failed:false）；`backend/repository/migrations/161_collection_runs_refix.sql` + `_down.sql`（幂等补建至 041 终态；down 带禁盲跑边界注记）；`backend/tests/test_fr14_migration_down.py`（RANGE 151→161、roundtrip 复跑、+`test_161_recreates_missing_table`）；`docs/v0.11.0/FR14_DATA_HYGIENE.md`（②节 169 口径 + 161 注记）；`CLAUDE.md`（迁移树行 169=157+12）；`docs/ARCHITECTURE.md`（generate_meta --fix：migrations 167→169）；`docs/v0.11.0/PROGRESS.md`（E2E 首轮 + 观察池三条；基线头 169）
- **问题描述**: E2E 六场景 4 成立 / 2 无法判定（行链 HTTP 段与降级横幅活证据同因 LLM 全断，环境性）。登记两缺陷：**D1**「AI 全挂时 POST /api/v1/advice/generate 返回 `items:[] failed:false` 且无 warning，违背 fail-open 契约（中）」；**D2**「活库副本 /api/health 报 no such table: collection_runs，疑 schema 漂移」。
- **实现思路（含技术决策原因）**: D1 按代码路径核查后**裁决不成立**——AI 真失败（异常或不可解析）两条路径都必 warning + 返回 None → `failed:true`；「无 warning 且 false」只可能是 AI 未被调用的**幂等锚/相关性阻断**分支，E2E 用活库副本（12 条存量 drafts）复现恰命中前者，语义正确。真实缺口是**该面 API 层零覆盖**（既有测试只在 service 层）→ 补三面钉测把「真失败必 true / 锚齐必 false 且不触 AI（call 计数断言）」钉死，防未来回归。D2 **裁决成立**：活库 `schema_version` 已录 001/041 而 `sqlite_master` 无任何 collection% 表（041 是 create→copy→drop→rename，正常链后表必在）→ 带外漂移坐实；只读复核未触活库。修法走守卫测试优先：**幂等补建迁移 161**（IF NOT EXISTS 至 041 终态 + 三索引，健康库 no-op，活库随 owner 下次重启 runner 自动自愈）+ down 文件含「表已有数据禁盲跑」注记（157_down 先例同型）+ `test_161_recreates_missing_table` 钉「缺失补建→running 可写→索引齐→重放不毁数据」。漂移**成因未证实**（疑带外删除/备份回灌，列观察，自愈后看是否复发）。
- **核心变更**: E2E 报告与裁决双件入册；advice generate failed 面 3 钉测；161 自愈迁移（169 文件口径）；FR-14② 测试扩 151-161；文档四处数字/口径同步。
- **测试验证**: `pytest backend/tests/test_advice_api.py -q` → **8 passed**；`pytest backend/tests/test_fr14_migration_down.py -q` → **5 passed**（含 151-161 roundtrip）；`generate_meta --check` + `generate_agent_docs.py --check` 绿；**全量后端 5,238 passed / 5 skipped（494.76s）**（基线 5,234+4，零倒退）。
- **潜在风险**: ① 161 在活库重启时补建**空表**——12-13 前的采集历史已随带外删除丢失，不可回补（观察池①若复发需查备份链）；② E2E 场景 2/3 未闭环，spec 验收（PLAN §9）对这两项只能按「环境性无法判定 + 收口条件」口径出证；③ D1 若 owner 仍要「锚齐 vs 确无」前端可辨，属 FR-4 呈现层候选，本轮不改契约。
## [DEV-0565] 2026-12-13 · v0.11.0 CI 红修复：FR-13 日桶测试锚定今日时刻（跨午夜 flake）

- **时间**: 2026-12-13 17:10–17:20
- **类型**: CI 失败修复（@479366d5 run 49048909031，backend job 唯一红；其余 5 job 绿）
- **关联文件**: `backend/tests/test_fr13_learning_loop.py`（`_attention` 拆出 `_attention_at`；窗口内两事件显式锚 `{today}T01:30Z/T09:00Z`）
- **问题描述**: `test_attention_daily_and_type_with_window` 断言「两条同属今日 → daily 桶=1」，但事件时间戳用墙钟 `now-60min/now-120min`（UTC ISO）——CI 于 **UTC 01:17** 跑时 `now-120min` 落前一日，`substr(created_at,1,10)` 聚出 2 桶 → `assert 2 == 1` 红。潜伏时区/时刻依赖（FR-13 批引入即有，此前 CI 均未在 00:00–02:00 UTC 跑过），非 commit14/15 引入。
- **实现思路（含技术决策原因）**: 修测试不修聚合——`daily` 按 UTC 日切是 FR-13 面板既定口径，生产语义正确；测试的「同属今日」意图必须与墙钟解耦，故改为**当日 UTC 固定时刻**锚定（01:30Z/09:00Z 双点，任何运行时刻都同日且间隔保序）。窗口外 45 天事件保持 `minutes_ago` 相对写法（30 天窗判定不受日切影响）。
- **核心变更**: 日桶断言跨午夜/跨时区免疫；helper 拆分供后续 date 用例复用。
- **测试验证**（实测）: `pytest backend/tests/test_fr13_learning_loop.py -q` → **8 passed**；`ruff check` → All checks passed；CI 重跑结果见 PROGRESS @commit16。
- **潜在风险**: ① 同文件其他「近 N 分钟」类断言若未来改成**日粒度**断言会复发同型 flake——新增 date 桶断言必须显式锚定时刻；② 事件时间可能晚于运行墙钟（午夜后 30 分内跑则「今日 09:00Z」在未来）——聚合仅比字符串/做计数，无时序敏感断言，实测无影响。
## [DEV-0564] 2026-12-13 · v0.11.0 B6 硬步骤：FR-16 keygen 正式密钥对 + 自签发激活码（私钥永不入库）

- **时间**: 2026-12-13 16:40–17:00
- **类型**: feat（B6 收口前置硬步骤——12-27 试用到期前必须可用正式签发链）
- **关联文件**: `backend/license/license_service.py`（`PUBLIC_KEY_B64` 开发占位 `""` → 正式公钥 + 注释改轮换语义）；`scripts/license_issue.py`（零改动，B4 已备 CLI：keygen/issue）；本机 `~/.hotspot-license/`（**仓外**：`ed25519.pem` 0600 + `self_license.txt` 0600，均不入库）
- **问题描述**: FR-16 三态机制 B4 已收口，但签发链停在「开发占位对」——`PUBLIC_KEY_B64=""` 时 `verify_blob` 恒抛 dev notice（`license_service.py:122`），激活面实际不可用；活实例 trial 于 12-13 首读起算、**12-27 到期**，届时无正式码则付费面全锁（GET 放行不崩溃，但 MCP/写面 403）。B4 SUMMARY 已把「keygen 自签发」列为 B6 置顶硬步骤。
- **实现思路（含技术决策原因）**: ① keygen 走既有 `scripts/license_issue.py`（不在 backend 新增密钥代码——签发是 owner 离线动作，运行时无需私钥，D11=a「君子锁」边界不变）；私钥落 `~/.hotspot-license/ed25519.pem`（0700 目录/0600 文件，**永不进仓库/提示词/日志**，泄漏即 `--force` 轮换）。② 公钥 base64 替换 `PUBLIC_KEY_B64` 常量入册（公钥可公开，代码即分发面）。③ 自签发：`machine_id()` 本机 ioreg 指纹（读缓存 miss → 现算，无 DB 写）→ `issue --machine m-D383… --days 365` → blob 写 `~/.hotspot-license/self_license.txt`（含机器指纹，**不入库**）。④ **活实例激活有意不做**：当前 127.0.0.1:8000 进程仍载空钥旧代码（R4-honesty N1 实证 version 0.8.12），激活属 B6 重启走查序列（重启 → /api/license 校 machine_id 一致 → 粘贴激活 → 三态断言 + registry 23→21 收敛一并复验——R3-P2/R4-N2 依赖同一次非锁定态重启）。
- **核心变更**: 许可签发链从占位转正式：公钥常量入册 + 本机 365 天 pro 激活码已签发待激活；轮换/保管语义写进常量注释。
- **测试验证**（实测）: 私钥-公钥配对断言 `match: True`；`~/.hotspot-license/` 权限实测 `drwx------`/`-rw-------`；blob 离线验签（Ed25519 verify OK）payload=`tier=pro, product=hotspot, machine=m-D383BC48…, expires=2027-12-13`；`pytest -k license` → **20 passed**（全部 monkeypatch 自带钥，常量替换零回归）；`grep -rl PUBLIC_KEY_B64 backend/tests/` 仅 test_fr16 一处。
- **潜在风险**: ① 私钥仅存本机——丢失即无法再签发/续期，owner 须尽快离线备份（拷贝到加密介质）；② `keygen --force` 轮换会使全部旧激活码失效（注释已声明）；③ 12-27 前若未重启激活，trial 到期付费面锁定（行为本身 fail-soft 不崩溃，属 D12 设计）；④ self_license.txt 含机器指纹，勿入任何同步/仓库路径；⑤ 干净装机默认带真实公钥——第三方无法再用自制私钥签码激活（此前空钥窗口反而无校验面），属收紧。
## [DEV-0563] 2026-12-13 · v0.11.0 B5 R4 复验残余处置（MCP 启动差集告警守卫 + N1 决策卡落档）

- **时间**: 2026-12-13 15:00–16:00
- **类型**: 复核残余处置（R4 三视角复验：`reviews/v0.11.0-b5/R4-data-migration.md` / `R4-api-chain.md` / `R4-pricing-honesty.md`）
- **关联文件**: `backend/services/mcp_registry_service.py`（66→112 行：`enabled_operation_ids` 增可选 `app` 参 → 拆 `_filter_enabled_ids` 本体 + `_registered_operation_ids`/`_warn_unregistered` 差集告警）；`backend/api/mcp_config.py`（:88 调用点传 `app=app` + docstring 一行注记，**177/177 顶格维持**，净增行 0）；`backend/tests/test_fr18_mcp_tools.py`（8→10 passed：+gate-off 差集告警用例 + 全开零告警用例）；`docs/v0.11.0/FR18_SPLIT_REVIEW.md`（+§6 N1 决策卡与 N2-N5 落点；头部复核基线 FR-14→34ce78d5）；`docs/v0.11.0/PROGRESS.md`（B5 行改「R4 复验通过 + N1 待 owner」；FR-18 观察池 +⑦，⑤并入 R4-N2）
- **问题描述**: R4-api-chain 新发现 **N1（P1）**：MCP server 本体 `feature.mcp` 默认开，但 handler 依赖路由 `mcp_adapters`（get_personal_profile/add_favorite）与 `mcp_phase5_tools.kl_router`（kl_*）随 `extensions.mcp`（默认 false，契约文字「只控 /api/mcp/* 调试路由」mcp_config.py:55）不注册；fastapi-mcp 对 include_operations 中解析不到的 op id **静默丢弃** → 出厂默认暴露面 16/21，与 ungated 卡片宣称 21 矛盾（FR-18 surfaced 卖点数字在默认态不实）。测试体系因 conftest 全开门对 gate-off 态双向失明（R2 复核同源问题的镜像面）。R4-honesty 另附 N2（未收敛窗 dsh 2 行渲染 404）/N3（「升级内含」原则句）/N4（19 路概括口径）/N5（settings/mcp 写端点不在锁表）。
- **实现思路**: 分两层，只先做无争议的一层。① **告警层（本轮落地）**= R4 建议 (b)：差集检查放**服务层**（`mcp_registry_service` 无行数豁免压力；`mcp_config.py` 顶格 177 禁增行——尝试 docstring 拆行实测 178 违例后改单行压缩注记），调用点仅给既有行加 `app=app` 实参（0 净增行）；返回值与 fail-open 语义完全不变（告警不改行为，防「诊断引入新故障面」）；门控在 `_registry_flags.py:67` 为函数内 import，故测试 monkeypatch `backend.extensions.is_extension_enabled` 即可复现默认门态（conftest 全开环境不再构成失明）。② **本体层（不擅动）**：解绑 handler 路由 = 常开 HTTP 面 +2 路由 5 端点 + core_routers 76→78 门禁数字变动 + kl 前缀契约改写，属 owner 级决定 → 出**决策卡**（选项 A 解绑/B 豁免+如实，含代价与风险）落 FR18_SPLIT_REVIEW.md §6，建议 A。N2-N5 全部登记不擅改：N2 并入既有观察⑤（自愈型），N3 并入 D16 定稿清单，N5 并入边界④裁决记录。
- **核心变更**: MCP 启动期「清单声明 vs 实际注册面」差集 loud 告警（`mcp exposure gap: N/21 op ids 未注册将被静默丢弃…检查 handler 路由是否被 extensions.mcp 门关闭`）；守卫双向钉死（gate-off 命中 5/21 且含 kl_enqueue/get_personal_profile / 全开零告警）；N1 决策卡与 R4 注记四处落档。
- **测试验证**（实测）: `pytest backend/tests/test_fr18_mcp_tools.py -q` → **10 passed**；`pytest backend/tests/ -k mcp -q` → **68 passed**（+2 即本用例）；`ruff check` 三改动文件 → All checks passed；`mcp_config.py` `wc -l` = **177**（顶格不违例）；**全量后端 5,234 passed / 5 skipped（556.60s）**（基线 5,232+2，零倒退）。
- **潜在风险**: ① 告警在每次 `build_mcp_server`（非锁定态启动）都会打——默认门态下 5 行 warning 属预期噪音，owner 裁 A 解绑后自动消失，裁 B 后应考虑文案降级为 info；② `_warn_unregistered` 依赖 `app.openapi()`，super-on 启动顺序若在路由注册前调用则全 21 误报——现调用点在 register_routers 之后（main.py lifespan），无此窗口，若未来装配顺序变动需复跑本守卫；③ N1 本体未修，FR-18「21 tools」验收口径在默认态仍为 16——已在决策卡/PROGRESS/复核基线三处显式登记，不构成静默。
## [DEV-0562] 2026-12-13 · v0.11.0 B5 复核 R1/R2/R3 三视角回改（errors 契约接通 + MCP 清单读面 ungated 迁移 + 素材诚实修正）

- **时间**: 2026-12-13 12:30–13:30
- **类型**: 复核回改（B5 复核链 R1 `R1-data-migration.md` / R2 `R2-api-chain.md` / R3 `R3-pricing-honesty.md`）
- **关联文件**: `backend/services/info_filter_gate.py`（errors 写入方 + 日志键）；`backend/scheduler/jobs/collect.py`（crash 返回 errors summary）；`backend/tests/test_semantic_filter_gate.py`（+1 errors 用例）；`backend/api/mcp_settings_api.py`（新 GET /api/settings/mcp/tools + _schema_of，99→141 行）；`backend/api/mcp_types.py`（get_hotspot/add_favorite fastapi_path 声明纠偏）；`backend/services/mcp_registry_service.py`（partial rows warning）；`backend/tests/test_fr18_mcp_tools.py`（+3：配对守卫/端点/回退）；`frontend/src/api/settings/intelligence.ts` + `MCPSettingsCard.tsx/.test.tsx`（ungated 迁移 + enabled 三态 + 409 detail 透传 + 2 用例）；`backend/api/mcp.py` / `backend/mcp_stdio_main.py`（注释 23→21）；10 个 `*_down.sql`（schema_version 用法注记）+ `157_*_down.sql`（误恢复边界注记）；`scripts/fr14_data_hygiene.py`（COALESCE + 快照防覆盖）；`docs/v0.11.0/PRICING_PAGE_DRAFT.html`（买断→形态待定 / Copilot 行 / footer）；`docs/v0.11.0/FR18_SPLIT_REVIEW.md`（§3 活库 23 行如实 + 端点迁移）；`docs/v0.11.0/FR14_DATA_HYGIENE.md`（156 up / 13+23 passed / 7 日窗口径 / schema_version 注记）
- **问题描述**: 三 reviewer 独立复核 B5 六 commit。成立问题：R1-F1 errors 分流后成死字段（真 DB 写失败无计数路径、collect except 吞 None→job 记 ok——FR-14⑥「errors 留给真失败」契约实际未闭合）；R1-F2 日志 `fail_open={summary['errors']}` 读错键恒 0；R1-F3 157 down 对「up 前已因他因停用」行会误恢复（best-effort 固有，活库 0 实害）；R1-F7 手工 down 后 schema_version 不清 → 重启静默跳过重放缺列炸；R1-F8 hygiene `NULL||x` 吞处置原因 + 固定名快照覆盖风险；R2-P1-1（=R3-P3）MCP 卡清单/状态读面挂默认关的 extensions.mcp 调试门 → 默认装机「0 工具」且徽章虚显「已启用」——**FR-18 surfaced 声明在默认配置下不成立**；R2-P2-1/R3 三处源码注释残留「23」；R2-P3-1 双清单等长换序无守卫；R2-P3-2 registry 部分行缺失时 disabled 被无声吞；R2-P3-3 前端 409 固定文案吞后端 detail；R3-P1 定价素材把「买断」写成已定（D16 只裁价位留窗，形态未拍板）；R3-P2 切分复核用完成时态声称「registry 已收敛 21」（活库实测 23，且 expired 态启动不跑 seed/prune 永不收敛）；R3-P4 免费列「建议生成」与已锁 proposals 情报流建议卡并存的边界句未进正文；R3-low /api/collect 不存在（实为 /api/refresh）、advice 前缀 /api/v1/advice、footer 版本、19 路概括。
- **实现思路（含技术决策原因）**:
  1. **F1 errors 接通**：判别成功后的打标写库段 try/except → `errors+=1` + warning + continue（单条失败不中断整轮，未打标下轮重判自愈）；commit 级失败 → errors+=1 + `skipped_reason='commit_failed'`；collect.py crash 路径从 `return None` 改返回 errors=1 的 summary——`_runtime`「errors>0→failed」契约恢复可查询。决策：不在 semantic_verdict 调用处 catch（其恒 fail_open 不抛，catch 是死代码）。
  2. **P1-1 清单读面迁移**：新 `GET /api/settings/mcp/tools`（ungated 基础设施，与 PUT 同家）——registry-first，空表回退代码 MCP_TOOLS 清单（_schema_of 处理 kl_status 无 input_model）+ note 如实声明；响应带 `server_enabled`。前端 getMCPTools 切新端点；`enabled` 初值 true→**null 三态**（未知≠已启用，徽章「状态未知」warn 色），server_enabled 优先 gated status 兜底。决策：不拆 extensions.mcp 默认值（双开关契约有历史裁决），迁读面而非开门——调试路由语义保留。
  3. **P3-1 配对守卫**：新用例用 client.app OpenAPI 把 MCP_TOOL_OPERATION_IDS[i] 解析到 path+method，与 MCP_TOOLS[i] 声明逐位对照（路径模板归一化 {参数名}，method 严格）。**首跑即抓到两处真实声明漂移**：get_hotspot 声明 {hotspot_id} 实为 {item_id}、add_favorite 声明 /api/favorites 实为 MCP 入口 /api/favorites/by-hotspot → 修 mcp_types 声明（该字段无程序消费方，纠偏零风险；行数守卫 mcp_types 247 上限踩线，注释并入 description）。
  4. **文档诚实**：买断→「付费形态待定（D16 未裁形态）」；对照表加「情报流建议卡（proposals 域）试用到期后锁定」行；§3 改为「活库实测仍 23 行，收敛需一次非锁定态重启（expired 不 seed/prune——R3-P2 新登记观察）」；footer 注明发布目标 vs 当前开发基线 0.8.12。
  5. **F7/F8/F3**：10 down 文件统一插「手工回滚须 DELETE FROM schema_version WHERE version='<up stem>'」注记（首版误写含 _down 后缀，实核 db.py:426 version=f.stem 后修正）；hygiene error_msg COALESCE 兜底 + 重跑快照带时间戳不覆盖取证件；157 down 加误恢复边界声明（灾备前先 SELECT 复核名单）。
- **核心变更**: errors 契约从「文档声称」变成「有写入方+有测试」；MCP 卡在默认配置下真正可用；素材页无未裁决项被写成已定。
- **测试验证（命令 + 实测数字）**:
  ```
  $ pytest backend/tests/test_semantic_filter_gate.py -q                  # 13 passed（+errors 用例）
  $ pytest backend/tests/test_fr18_mcp_tools.py -q                        # 8 passed（+配对/端点/回退）
  $ pytest backend/tests/test_api_layer_guard.py test_layering_guard.py … # 守卫 14 passed
  $ ruff check backend/ scripts/                                          # exit 0
  $ vitest run src/components/settings/MCPSettingsCard.test.tsx           # 13 passed（+ungated/未知态）
  $ vitest run（前端全量）                                                 # 931 passed
  $ pytest backend/tests/ -q（全量）                                       # 5,232 passed / 5 skipped
  ```
- **潜在风险**: ① ungated 清单端点无鉴权面扩——与 /api/settings/mcp/* 同家既有语义（单机无多用户），非新增暴露；② 活库 23→21 收敛仍依赖非锁定态重启（expired 态永不 seed/prune 属设计（付费面锁定），B6 窗若 owner 已签 license 则自然收敛）；③ 双清单换序守卫依赖 OpenAPI 解析——路由若加 tags 分组挪动路径会红（属期望行为）；④ R2-P3-4 并发连点两工具回滚基线短暂过期——单机 UI 概率极低，未修，入观察池。
## [DEV-0561] 2026-12-13 · feat(v0.11.0 B5): FR-18 MCP 产品化 surfaced — 单工具启停 + registry 收敛 + 定价素材草案（送审）

- **类型**: 功能实现 + 送审素材（v0.11.0 B5 第六 FR）
- **关联文件**: `backend/repository/mcp_tool_registry_repo.py`（update_enabled/prune_except）、`backend/services/mcp_registry_service.py`（新，过滤/写回服务层门面，services 155→156）、`backend/api/mcp_config.py`（seed prune + build_mcp_server 改调 service，177 行踩豁免上限）、`backend/api/mcp_settings_api.py`（PUT /mcp/tools/{name}/enabled，99 行）、`frontend/src/api/settings/intelligence.ts`（putMCPToolEnabled）、`frontend/src/components/settings/MCPSettingsCard.tsx`（状态列 ON/OFF 徽章→switch + 文案动态化）、`backend/tests/test_fr18_mcp_tools.py`（新 5）、`MCPSettingsCard.test.tsx`（+2 → 11）、`docs/v0.11.0/FR18_SPLIT_REVIEW.md`（新，切分表代码实测+边界①-④）、`docs/v0.11.0/PRICING_PAGE_DRAFT.html`（新）
- **问题描述**: MCP 21 tools 已存在默认开但对用户零可见零可控；FR-18 要求 /settings 卡「清单+启停+配置导出」+ 定价素材 owner 过审 + 切分表与 FR-16 锁定逻辑一致（免费层=代码实测）。
- **实现思路**: ① registry 现状与代码清单漂移（活库 23 行 vs MCP_TOOLS 21——dsh_analyze/dsh_session 残留，seed 只增不减）→ seed 自带 prune_except（空清单防御不清表）；② per-tool 启停真落地必须有消费面：build_mcp_server include_operations 经 `mcp_registry_service.enabled_operation_ids(tool_names, operation_ids)` 过滤——双清单 index 对齐（错位即全集+warning），registry 空表/DB 异常 **fail-open 全集**（启停是收敛开关，故障不得把 MCP 打哑）；服务层门面承接 api→repo 直调禁令（api 层守卫）且**不 import backend.api**（清单作参数注入，依赖方向干净）；时序与全局 feature.mcp 一致=启动期生效，UI toast 注明「重启后生效」；③ 端点 ungated 基础设施（与 mcp_settings 同家），name 越界 404 / 未 seed 409；④ 卡片状态列 switch 乐观更新+失败回滚（组件测试 2 新用例）；⑤ 切分表复核 = 逐行对照 `license/gate.py _LOCKED_PREFIXES` 实测（含观察池 N-2 复验），4 个边界（wiki_write 域归属 / proposals 前缀过锁 / Pi 表措辞 vs GET 可读 / stdio 旁路）列成 owner 裁决清单——**「定价页素材评审通过 owner」不可自评，本条只交送审物**。
- **核心变更**: MCP 从「只有全局开关」升级为「21 tools 逐工具可配可导出」；定价页素材草案 + 复核文档上线。
- **测试验证**（实测）: 新 `test_fr18_mcp_tools.py` **5 passed**（update_enabled rowcount / prune 残留清理+空表防御 / seed 幂等收敛 21 / 过滤 fail-open 四态含清单错位 / 端点 200+404+409）· `MCPSettingsCard.test.tsx` **11 passed**（9 既有 + 启停 PUT 钉值 + 失败回滚）· 前端全量 **929 passed** · 后端全量 **5,228/5skip（578.60s）** · tsc 0 错 · ruff ✓ · api 层/行数/核心路由守卫全绿（mcp_config 177 踩豁免上限、mcp_settings_api 99 行）· 导出与 mcp_integration.md 口径 grep 对照一致（mcpServers/backend.mcp_stdio_main/127.0.0.1:8000）。活库 23 行待下次后端重启 seed 自动收敛 21（不手改 owner 域数据，收敛语义有测试钉）。
- **潜在风险**: ① tool 启停重启才生效——UI 已注明，但用户可能误解即时（与全局 toggle 同语义，维持）；② index 对齐双清单脆弱——长度守卫+错位全集兜底，长期应合并为单清单（列观察池）；③ 定价素材 mailto 占位（owner 过审项⑤）；④ 边界①-④未决前切分表文案可能与最终裁决有差——素材页按现状写死之处均已在 REVIEW 文档标注。
## [DEV-0560] 2026-12-13 · feat(v0.11.0 B5): FR-14 工程债与数据卫生 — S110 治理入 CI + 迁移 down 补齐 + 活库卫生 + semantic_filter 预算

- **类型**: 批次实施（B5 FR-14，7 子项全落）
- **关联文件**: `ruff.toml`（S110 入 select、ignore 删除、scripts 豁免）；backend 45 文件 65 处 `# noqa: S110  # 原因`；`backend/repository/migrations/151~160_*_down.sql`（10 新）；`backend/tests/test_fr14_silent_pass.py`（新 3）/ `test_fr14_migration_down.py`（新 4）/ `test_fr14_readonly_guard.py`（新 3）；`backend/services/info_filter_gate.py` + `backend/scheduler/jobs/collect.py`（⑥）；`scripts/fr14_data_hygiene.py`（新）；`docs/v0.11.0/FR14_DATA_HYGIENE.md`（新）；`CLAUDE.md`/`docs/ARCHITECTURE.md`（migrations 157→167）
- **问题描述**: v0.11.0 FR-14 七子项——65 处立即 pass、156 up/1 down、kl_dead_letters、v1_signals、ai_scores 孤儿、semantic_filter 失败率、_now_iso。（R1 复核 F4 更正：原误记「149 up」，实测 001-160 缺 066-069 = 156 个 up 文件）
- **实现思路（含技术决策原因）**:
  1. **①S110**: 65 处逐条读上下文，全部为有意 fail-soft（SSE/审计/ROLLBACK 兜底/缓存写/停机收尾）→ 选「带原因标注」而非改日志（热路径加日志噪音负收益）；`# noqa: S110  # 原因` 落 except 行 + ruff select 纳入 S110 → **CI 即防回潮守卫**（规则 12），守卫测试只补 ruff 做不到的「noqa 必须带原因」与「配置回退防御」。RUF100 验证：S110 不入 select 时 65 noqa 全判 unused → 必须成对改配置。
  2. **②down**: 命名 `*_down.sql` 走 runner 既有排除规约（db.py:415，先例 046）；schema 类真实可逆（sqlite 3.54 DROP COLUMN 实测 OK），数据类按 notes 标记尽力回滚且 152 不可逆处如实注明；回归 = 空库全链 up→逆序 down→再 up 快照复原 + 152 三行去重语义 + 155/156/157 链标记摘净。预检断言先写错（fresh 库 command_log 已被 153 DROP）→ 修正为「153 down 重建→再 up 又删」闭环。
  3. **③⑤活库**: 快照数字复跑推翻两处旧记录——dead_letters「未处置 317」实为**已处置 317/未处置 2**（方向反）；ai_scores 29,455 → 25,865（152 已消 3,580）且孤儿全部为 `kl-` 前缀旧 id 方案遗存（三域 0 命中），当前写方已改产 ULID。处置=标注原因+退役（error_msg 追加不覆盖）、孤儿=CSV 快照 3.0MB→DELETE→0。幂等脚本 `scripts/fr14_data_hygiene.py`。
  4. **④⑦守卫**: v1_signals 唯一活写点 = C05 R01 evidence commit 链（白名单），scheduler/collectors 零写；_now_iso 口径=生产代码（现 0），tests fixture 辅助不属工具函数重复口径。
  5. **⑥semantic_filter**: 20.6% 快照与今日 job_runs 口径 18/94=19.1% 吻合（97 ticks≈94）；失败 16/18 为 **1500s 看门狗超时**（串行 50 条×90s 慢响应）非 LLM 报错 → tick 自预算 1200s 温和收尾（复用「不打标下轮重扫」既有自愈）+ fail-open 计数移出 errors（P1-3 errors 契约留给真失败，R1 期降级每 tick 必红淹没有效信号；llm_usage_log D2 契约保可见）+ job 透传 summary 落 meta_json。llm_usage_log 调用口径 36.7% 属 R1 供应面归 FR-2，双口径拆分登记。
- **核心变更**: 见关联文件；backend 生产逻辑改动仅 info_filter_gate/collect 两文件（⑥），其余全为注释行/新增文件。
- **测试验证（命令 + 实测数字）**:
  ```
  $ ruff check backend --select S110 -q            # 处置前 65 → 处置后 exit 0
  $ ruff check backend/ scripts/                   # exit 0（RUF100 无 unused noqa）
  $ pytest backend/tests/test_fr14_silent_pass.py -q        # 3 passed
  $ pytest backend/tests/test_fr14_migration_down.py -q     # 4 passed
  $ pytest backend/tests/test_fr14_readonly_guard.py -q     # 3 passed
  $ pytest backend/tests/test_semantic_filter_gate.py -q   # 单文件 13 passed（含复核回改的 errors 用例；四文件集 23——R1-F5 更正原「24」）
  $ python3 scripts/fr14_data_hygiene.py --apply   # 孤儿 25865→0（快照 3.0MB）；dead_letters 319/319=100%
  $ pytest backend/tests/ -q                        # 全量终基线 5,228 passed / 5 skipped（578.60s，+16=FR-14 11 + FR-18 5，零倒退）
  ```
- **潜在风险**: ① 65 处 noqa 依赖 ruff select 生效——ruff.toml 若被回退 S110，RUF100 会反向报错（守卫 test_s110_enabled_in_ruff_config 已钉）；② tick 预算 1200s 下 R1 长期持续时每 tick 判别量下降（24h 窗口 48 ticks 容量足够，无丢失面）；③ 数据操作对活库，快照 CSV 在 backups/（gitignore 域），恢复 = 导入快照；④ semantic_filter 修复后的失败率 <10% 终验需修复后运行数据 → 两层制留 B6 观察窗复跑（复跑命令在 FR14_DATA_HYGIENE.md）。
## [DEV-0559] 2026-12-13 · v0.11.0 B5 FR-12 Pi 多角色消费——advice 角色质检面 + 角色×技能矩阵

- **时间**: 2026-12-13 09:30–10:10
- **类型**: 功能实现（v0.11.0 B5 第四 FR，PRODUCT_DESIGN §4 角色×技能矩阵落点）
- **关联文件**: 新 `backend/config/advice_skills/advisor-qa.md`、新 `backend/services/advice_qa_service.py`（qa_draft + 消毒三函数, 自 advice_service 拆出）、新 `backend/api/advice_qa_api.py`（POST /{id}/qa, 自 advice_api 拆出, 同前缀注册于 _registry_extensions）、`backend/repository/advice_repo.py`（write_qa）、`backend/tests/test_fr12_advice_qa.py`、`docs/v0.11.0/FR12_ROLE_SKILL_MATRIX.md`；`generate_meta --fix` 数字同步（routers 85→86 / services 154→155, ARCHITECTURE/AGENTS×3/README/PROJECT/CLAUDE）
- **问题描述**: 166 session 全 role=intel（advice/knowledge/workflow 三 skill 零消费）——引擎多角色能力面从未生产使用；PRD 建议激活 advice 角色做「画像补齐后建议质检/摘要」。
- **实现思路**: 质检面选 **draft 维度命名会话**而非 tick 隐式触发：① 新 skill `advisor-qa.md`（四维检查：相关性/证据/可执行性/风险标注；裁决规则 编造→reject、有疑→needs_fix、全过→pass）——与生成模板 advisor.md 分离，**advisor.md 是生成侧直读模板（不经 skills.py 注入面），QA 走注入面**，矩阵文档把这条区分写明防误读；② `qa_draft` 按 `advice:{draft_id}` use_session（key 落 session-keys 索引=可取证「哪次会话质检的」），用户消息只放草稿数据块（注入去重取舍与 intel_service v26 同型）；③ 结果消毒：verdict 越枚举钉成 needs_fix 并追加 issue（有疑点交人工，不静默放行）、issues 单条 ≤100 字 ×20 条、summary ≤400 字，然后**合入 body_json["qa"] 留痕**（沿用 dismiss 留痕先例，不新增列/迁移——PRD §5.4 改动边界）；④ 失败全路径 fail-soft（引擎不可达/回合 error/无 JSON/超时 → ok=False+error，**不写脏痕**）；⑤ 端点 `POST /api/v1/advice/{id}/qa`（asyncio.to_thread，get_draft 404 先于引擎触达）。
- **核心变更**: 首个非 intel 角色的引擎会话生产接线落地；角色×技能消费矩阵文档上线（intel 活跃 / advice-qa 本批激活 / advisor.md 直读路径与 knowledge-editor·reporter 零消费各自去向写明）。行数守卫处置：qa 直加使 advice_api 163>150、advice_service 938>800（api 豁免清单**单调收缩禁新增**）→ 按 R3 拆分先例落 `advice_qa_api.py`/`advice_qa_service.py`（URL 不变, 同前缀注册）, 主文件回 149/791 行, 不留新行数债（FR-14 工程债批正是要清这类账）。
- **测试验证**（实测）: 新 `test_fr12_advice_qa.py` → **11 passed**（成功留痕+调用钉值 / prompt 数据块不含生成模板 / 引擎不可达 body 不动 / 无 JSON 不落痕 / 超时 / 轮询中断 / 非法 verdict 钉值 / 消毒截断 / advisor-qa 可发现+注入 / write_qa 缺行 0 / 端点注册+404）· `-k advice` 全族 **95 passed** 无回归 · 后端全量 **5,212 passed / 5 skipped**（459.84s；5,201+11） · ruff ✓。真实非 intel 产出实测受阻于运行环境（引擎进程 401：AGENT_ENGINE_TOKEN env 不一致 + ai_hub 全 provider 熔断 R1），执行序与复跑命令落 `FR12_ROLE_SKILL_MATRIX.md`（owner 同 env 触发），计 B6 观察窗（同 FR-6/FR-7 两层制）。
- **潜在风险**: ① QA 依赖引擎回合，LLM 供应崩塌期端点恒 fail-soft ok=False——机制可用≠内容可用，B6 窗满前面板/统计勿把它读成「质检全部通过」；② qa 写在 body_json 内与生成内容同列共存，未来若加 QA 历史需换独立表（当前只保留最近一次）；③ tick 自动 QA（草稿生成后小批量自动质检）未接——列观察池，等真实回合成功率稳定再扩面，避免熔断期 job 空转刷 session-keys。
