# B-R2 收口复核（v0.9.0 R2 = C-1~C-8 + KPI 三内核）

- 复核日期：2026-12-06　复核者：无上下文独立只读 reviewer
- 复核对象：DEV_LOG.md 主文件条目 DEV-0501 ~ DEV-0509（工作树未提交，`git log -1` = `d2a492b3` DEV-0497 批）
- 验收口径：`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` §3 R2 行（L61-L71）+ `docs/audit/FULLSITE_AUDIT_2026-12-05.md` 批次 C 出口条件（L581-L588）
- 立场：不采信任何文档中的「已完成 / 已交付」结论，全部以仓库文件原文 + 本次复算为准。

## 0. 复跑的命令（全部只读，唯一写入 = 本文件）

```bash
.venv/bin/python3 scripts/generate_meta.py --check                     # exit 0
.venv/bin/python3 -c "from backend.main import app; ...openapi()"      # paths=345 operations=398
git diff HEAD -- backend | grep -cE '^\+\s*@[a-z]+\.(get|post|...)\('   # 新增端点装饰器 = 0
git diff HEAD -- backend | grep -cE '^-\s*@[a-z]+\.(get|post|...)\('   # 删除端点装饰器 = 24
git show HEAD:backend/api/{alerts,catchup,legacy_*}.py | grep -c '^@router\.'  # 11+5+8 = 24
grep -c "<Route" frontend/src/App.tsx frontend/src/routes/index.tsx    # 0 / 55
.venv/bin/python3 -m pytest backend/tests/test_retired_endpoints_410.py backend/tests/test_feature_gates.py -q          # 59 passed
.venv/bin/python3 -m pytest backend/tests/test_retired_endpoints_410.py -v                                              # 5 passed（12 项断言逐条 PASSED）
.venv/bin/python3 -m pytest backend/tests/test_hotspots_api.py -q / -k SecurityOnly                                     # 16 passed / 3 passed
.venv/bin/python3 -m pytest backend/tests/test_kernel_kpi.py backend/tests/test_workbench_kpi_api.py -q                 # 12 passed
.venv/bin/python3 -m pytest backend/tests/test_content_tier.py test_hub_stats.py test_deep_read_service.py test_knowledge_api.py -q   # 39 passed
.venv/bin/python3 -m pytest backend/tests/test_engine_sandbox.py test_agent_engine.py test_agent_engine_b1.py -q        # 108 passed
.venv/bin/python3 -m pytest backend/tests/test_ssl_tls_guard.py test_url_content_gate.py test_url_safety.py -q          # 67 passed
.venv/bin/python3 -m pytest backend/tests/ -q --tb=line                                                                 # 复核者自跑：4928 passed, 5 skipped, 0 failed, 899.51s
cd frontend && npx tsc --noEmit                                                                                          # exit 0
cd frontend && npx vitest run                                                                                            # 114 files / 820 passed
cd frontend && npx vitest run src/routes/__tests__/nav4_shell.test.tsx src/components/knowledge/DeepReadMode.test.tsx    # 88 passed
cd frontend && npx vitest run src/components/sentinel/SentinelHomePage.test.tsx                                           # 27 passed
.venv/bin/python3 scripts/audit_zero_consumption_endpoints.py --json                                                      # total=398 zero=95 (strict)
.venv/bin/python3 scripts/audit_zero_consumption_endpoints.py --match-mode baseline --json                                # total=398 zero=106
sqlite3（mode=ro）backend/hotspot.db                                                                                      # command_log / v1_cases 实测
grep / awk 定位 DEV_LOG.md、DEV_LOG_INDEX.md、docs/devlog/archive-*.md 条目与计数
```

## 1. CR-1 端点净增 ≤ 0 —— **成立**

- 现网口径复算：装载 `backend.main.app` → `paths=345`，`operations=398`。
- 净增判定：`git diff HEAD -- backend` 中新增路由装饰器 **0** 个（`grep -cE '^\+\s*@[a-zA-Z_]+\.(get|post|put|patch|delete)\('` = 0），删除 **24** 个；HEAD 侧五个退役文件自身装饰器计数 = alerts 11 + catchup 5 + legacy_migrate 3 + legacy_items_migrate 2 + legacy_migrate_v1 3 = **24**，与差集完全吻合 → 退役前 = 398 + 24 = **422 operation**，R2 净变化 **−24 ≤ 0**。
- 410 垫片不计入 schema：`backend/main.py:547,549` 两条 `app.api_route(..., include_in_schema=False)`，故 OpenAPI 398 未因垫片抬升。
- 登记瑕疵（不影响结论）：DEV-0509 写「与审计原数 **106/433** 吻合证明复刻有效」，但本脚本 baseline 模式实测端点总数 = **398**（非 433）；106 可复现、433 不可复现，该句为措辞过强，应改为「106 吻合；总数 398 系退役后现网值，审计期 433 为另一口径」。

## 2. CR-2 深读出口保留 —— **成立**

- `frontend/src/routes/index.tsx:65` `/knowledge/deep/:itemId` → `ReaderPage`（DeepRead 重定向）；`:66` `/knowledge/deep-read/:itemId` → `KnowledgeDeepReadPage`；`:62` `/knowledge/inbox/:itemId` → `ReaderPage`。
- 组件与测试在位：`frontend/src/components/knowledge/DeepReadMode.tsx` + `DeepReadMode.test.tsx`；本次定向 vitest `nav4_shell.test.tsx` + `DeepReadMode.test.tsx` = **88 passed**；全量 vitest **820 passed**。
- DEV-0501 删除的 5 个孤岛页不含深读出口（`/knowledge/process/related` 重定向至 deep-read，出口未减）。

## 3. CR-3 前端路由只降不升 —— **成立**

- `grep -c "<Route" frontend/src/App.tsx` = **0**（路由已迁出 App.tsx）；唯一路由定义文件 `frontend/src/routes/index.tsx` = **55**；`grep -rln "<Route " frontend/src --include=*.tsx | grep -v test` 仅命中 `routes/index.tsx` → 全仓无第二处路由源。
- 静态守卫在位：`frontend/src/routes/__tests__/nav4_shell.test.tsx:590` 起「静态守卫」含 `<Route` 计数断言（基线 ≤57，实际 55），随 vitest 全绿。

## 4. 架构数字门禁 —— **部分不成立**

- 门禁：`python scripts/generate_meta.py --check` → `OK（routers 87, jobs 56, collectors 19, services 149, core_routers 66/66）`，**exit 0** ✓。
- 文档一致性：
  - `README.md:72` = 87 routers / 149 services / 56 jobs / 19 collectors ✓
  - `PROJECT.md:25-27` = 87 routers / 149 services / 19 collectors / 56 jobs ✓
  - `docs/ARCHITECTURE.md`：门禁槽位行已同步（L35 `scheduler/ 56 jobs`、L40 `api/ 87 router`、`services/ 149`）✓，但叙述与模块地图仍为旧值 ✗：
    - L7：`迁移 142 文件（编号至 145…）/ routers 94 / jobs 54 / collectors 19 / services 151`
    - L33：`FastAPI 单进程 … 94 router / 151 services`
    - 复现：`grep -n "94 router\|151 services\|54 jobs\|迁移 14[0-9] 文件" docs/ARCHITECTURE.md` → 命中 L7、L33；实际迁移目录 `ls backend/repository/migrations | grep -cE '^[0-9]{3}_.*\.sql$'` = **150**（含非 sql 共 152 文件），最新编号 **153**。
  - `CLAUDE.md:102`：`143 SQL migration files (001-146 …)` — 与实测 152/153 不符（AGENTS.md 同块同源，须由 `generate_agent_docs.py` 一并修）。
- 结论：**门禁绿 ≠ 文档一致**。R2 各批宣称「文档同步」只覆盖五类槽位与 7 份指令文件的 services/jobs 行，未覆盖 ARCHITECTURE 叙述行 / 模块地图 / 迁移数。该漂移为审计已登记项（`FULLSITE_AUDIT_2026-12-05.md` L567「`ARCHITECTURE.md:7` 漂移而门禁绿」），且 `docs/ARCHITECTURE.md:7` 同句自述「门禁只核对上述五类槽位，本行叙述与「模块地图」图内数字须人工同步，见 DEV-0458」；同句测试基线仍写「pytest 4,945+5skip」，实测 4928 passed / 5 skipped。属**既存债 + R2 未清**，非 R2 新增破坏。复现命令：`grep -n "94 router\|151 services\|迁移 14[0-9] 文件" docs/ARCHITECTURE.md` → 命中 L7、L33；`ls backend/repository/migrations/*.sql | wc -l` = 150（目录含 `__init__.py`/`__pycache__` 共 152 项），最新编号 153。

## 5. C-5 退役断言 —— **代码层成立，数据层登记不成立**

成立部分（逐项复算）：
- 文件不存在：`backend/api/{alerts,catchup,legacy_migrate_api,legacy_items_migrate_api,legacy_migrate_v1_api}.py`、`backend/services/command_bar_service.py`、`backend/repository/command_repo.py` → 7/7 `absent`（`git status --porcelain` 显示为 `D`，工作树已删）。
- `backend/repository/migrations/153_drop_command_log.sql` 存在，内容 `DROP TABLE IF EXISTS command_log;` ✓。
- `backend/main.py:531-553`：`_RETIRED_PREFIXES` 覆盖 `/api/dsh`、`/api/legacy`、`/api/alerts`、`/api/alerts/v2`、`/api/legacy/v1/migrate` **五前缀**，每条响应体含 `detail / code=E_GONE / deprecated_since / replacement / sunset_date` **五键**（dsh、legacy 的 `replacement` 为 `null`，键在位）；`register_retired_endpoint_shims(app)` 在 L553、`register_routers(app)` 在 L496 → 真实路由优先 ✓。
- 定向 pytest：`test_retired_endpoints_410.py + test_feature_gates.py -q` = **59 passed**；单跑 410 文件 `-v` = 5 passed，其中 `test_unread_count_survives_shim`（`GET /api/alerts/v2/unread-count` → 200）PASSED ✓，`test_all_retired_prefixes_return_410` 断言 5 键 + `code=="E_GONE"` ✓。
- 其他：`feature_gates.toml` `[extensions] alert_hub = true` 已不在（注释登记 `disabled=true`）✓；`backend/api/observability_router.py:15` 不再读 `command_log` ✓；生产代码 `ssl=False` 仅出现在 `backend/utils/url_security.py` 与 `backend/quality/url_content_gate.py` 的注释/文档串中（`grep -rn "ssl=False" backend --include=*.py | grep -v tests` 无调用命中），`test_ssl_tls_guard.py` 在位并随 67 passed 通过 ✓。

不成立部分（复现）：
```bash
.venv/bin/python3 -c "from backend.config import config; print(config.db_path)"
# /Users/duke/Documents/hotspot/backend/hotspot.db          ← 权威库（backend/data/hotspot.db 为 0 字节）
.venv/bin/python3 -c "import sqlite3;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);\
print(c.execute('select count(*) from command_log').fetchone()[0])"
# 2
```
- 权威库 `schema_version` 最大 = **152**，migration 153 **尚未应用**；`command_log` 表**仍在**且有 **2 行**（`cmd_MLDXABOQ…` / `cmd_HG67HXWL…`，2026-10-03 命令栏验收数据）。
- 故 DEV-0509「migration 153 落表（DROP TABLE command_log；**现库实测 0 行**，无数据损失）」两句在本库均不成立：表未落 DROP、行数非 0。收口前须二选一：启动后端应用 153 后复测，或把登记改为「migration 已入库，待下次启动应用；现库残留 2 行测试数据」。

## 6. C-4 `security_only` 语义 —— **成立**

- 后端：`backend/services/hotspot_service.py:307-311` —— `intel_domain` 显式优先（逗号多值）> `security_only`（`sorted(d.value for d in IntelDomain if d is not IntelDomain.other)` = ai/security/threat/vuln 四域，程序化派生排除 `other`）> 全域；`:314-316` `if (security_only or dom_values) and "balanced" in filters: filters.remove("balanced")`；`backend/repository/hotspot_repo.py:539,545` 以 `intel_domain IN (…)` 下推 SQL；`backend/api/hotspots.py:142` 暴露 `security_only: bool = Query(False, …)`。
- 前端：`SentinelHomePage.tsx:51,52` localStorage 键 `hotspot.security_only` 且默认 `'true'`；`:406` 传参；`:799` `security-scope-bar` 控件；`api/hotspots.ts:46` `security_only?: boolean`；`hooks/useHotspotData.ts:35,49` 透传。
- 测试：`test_hotspots_api.py -q` = **16 passed**，`-k SecurityOnly` = **3 passed**（域过滤 / 显式优先 / balanced 禁用）；`SentinelHomePage.test.tsx` = **27 passed**。
- 口径差异（须登记，非实现缺陷）：审计 C-4 出口条件为「首页显示三级占比且与 SQL 复算一致；Case 标题 `Article URL:` 开头 = 0」之外的另两条（`启用 security 类闲置源`、`同事件重复 ≤1 组/日（跨源事件聚合）`）在计划 L65 与 DEV-0508 中均未列入 R2 C-4 范围（计划 L23 把 R2 §C-4 收窄为「相关性（默认只看安全）」）。→ 审计原出口与计划 R2 行口径不一致，须 owner 裁决是并批还是留 R3，不得默认视为已满足。

## 7. 冻结清单交付 —— **成立**

- `scripts/audit_zero_consumption_endpoints.py` 存在、只读可跑；`--json` 实测：`endpoints_total=398`、`zero_consumption=95`（strict）、`consumed=303`；`--match-mode baseline --json` 实测 `zero_consumption=106`。
- 与 `docs/v0.9.0/V0.9.0_C5_ENDPOINT_FREEZE_2026-12-06.md` 一致：L42「398 / strict **95** / baseline **106**」、L45-46 分桶 strict（扩展面 35 / core 60）与 baseline（44 / 62）—— 与脚本 `by_scope_extended_core` 输出结构吻合 ✓。
- 「≤60 未达成、第二批留 owner 裁决」三处一致 ✓：冻结文档 L53-54（§5 未达成项）、DEV-0509 风险①、计划 L71 状态行「C-5 出口条件「净减 ≥35」达成（−24 + 反事实 −11）但 ≤60 未达成…第二批留 owner 裁决」。
- 附带不一致（须修）：同一计划 L23 §CR-1 行写「基线 = C-5 冻结清单（当前实测 **433**）」，与同文档 L71 及冻结文档 L48（422 反事实 / 398 现网）自相矛盾 —— 属计划文件内部口径冲突，按规则 7 应择一（取可复算的 398/422）并就地修正。

## 8. KPI 三内核 —— **成立**

- `backend/services/kernel_kpi_service.py` 存在；`_k1` 与 `scripts/drill_v3.py` 同源：两侧均 `FROM {WIKI_ITEMS_TABLE} WHERE ingested_at >= ?` 取 new_7d、均 `SELECT COUNT(*) FROM hotspots WHERE ingested_at >= ?` 取 hotspots_7d，均 `traceability = count(source_intel_id IS NOT NULL)/count(*) FROM {WIKI_ITEMS_TABLE} WHERE ingested_at >= ?`；服务侧文档串 L4-8 显式标注「口径 1:1 对齐 … drill_v3.py T-2a conversion_rate_7d / T-2b traceability（默认 7 日窗口）」，`DEFAULT_DAYS = 7`（L27）与 drill 的 `time_window='7d'` 一致 ✓。
- 端点复用无新路由：`backend/api/workbench_kpi_api.py`（HEAD 已存在，本次为 M 非 ??）单条 `@router.get("/kpi")`，返回 `{"version":…, **result, "kernels": kernels}`（L36）；前端消费 `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx` 渲染 `kernels`。全量 OpenAPI 398 与「0 新增装饰器」共同证明无新端点。
- 测试：`test_kernel_kpi.py + test_workbench_kpi_api.py -q` = **12 passed** ✓。
- 诚实性：服务不回退旧 K1~K5（L119-123 置 `null` 并给 `note`），符合 CR-4，未见「面板总分/等级/进度条」合成逻辑。

## 9. DEV_LOG 纪律 —— **成立**

- 条数：`grep -c '^## \[DEV-' DEV_LOG.md` = **25**（≤25 阈值，与规则 10 / DEV-0509 风险⑥一致）。
- 编号唯一：DEV-0501~0509 在主文件各 **1** 条、在 `docs/devlog/archive-*.md` 中 **0** 条、在 `DEV_LOG_INDEX.md` 各 **1** 行；主文件最大号 = **DEV-0509**（`grep -ohE "DEV-[0-9]{4}" DEV_LOG.md DEV_LOG_INDEX.md | sort -u | tail -1`），0497→0509 连续、无复用。
- 索引算术自洽：索引声明「共 374 条（主文件 25 条 + 归档 349 条）」，实测索引行 `grep -c "^| \[DEV-" DEV_LOG_INDEX.md` = **374**，实测条目 `{主文件 ^## [DEV-] + 归档 ^## [DEV-}` = 25 + 349 = **374** ✓。
- 披露合规：历史编号复用（DEV-0076/0179~0190 等）在索引头 L11 显式披露，未声称无重复。
- 未提交状态如实登记：DEV-0509「本批未提交」，与 `git log -1 = d2a492b3 / git status 202 项变更` 一致。

## 10. 全量测试宣称 —— **全量成立，一处聚焦数字不成立**

- 复核者自跑全量（独立于实现侧日志）：`pytest backend/tests/ -q` → **4928 passed, 5 skipped, 1662 warnings in 899.51s**，0 failed、0 error —— 与 DEV-0509「**4928 passed / 5 skipped / 0 failed**」完全吻合 ✓；5 项 skip 与 CLAUDE.md 登记的环境性 skip 数量一致。
- 前端：`npx tsc --noEmit` exit 0；`npx vitest run` = **114 files / 820 passed** —— 与 DEV-0501/0508 宣称（tsc 0、vitest 820）吻合 ✓。
- 抽验聚焦数字：
  - DEV-0503「39 passed」→ 复跑 4 文件 = **39 passed** ✓
  - DEV-0504「108 passed」→ 复跑 3 文件 = **108 passed** ✓
  - DEV-0505「67 passed」→ 复跑 3 文件 = **67 passed** ✓
  - DEV-0507「12 passed」→ 复跑 2 文件 = **12 passed** ✓
  - DEV-0508「16 passed / vitest 27 passed」→ 复跑 = **16 / 27 passed** ✓
  - DEV-0509「复跑 **23 passed**（4 用例：phase3×3 + t17）」→ 复算 `test_phase3_acceptance(11) + test_alert_engine(9) + test_t17_e2e_audit_sse(3)` = 23 ✓（口径可复现）
  - DEV-0509「聚焦回归 **10 文件 139 passed**」→ **不成立**：关联文件实列 11 个，逐文件复跑计数 = 410 测试 5 / phase3 11 / alert_engine 9 / t17 3 / legacy_items 6 / search_p4 11 / mcp_write 7 / api_layer_guard 2 / feature_gates 54 / run_ledger 33 / db_diet 11，合计 **152 passed**；152 − 139 = 13，而任取 10 文件（即剔除 1 个）需剔除文件恰为 13 例，仓库内无 13 例文件 → 该 139 与任一 10 文件组合均不可复现，判定为修复前旧值未随批更新（规则 1「禁止静默漂移」）。

## 11. 附加发现（超出 10 项清单，影响「R2 出口 = 审计原验收全项」判定）

1. **C-3 出口条件实测不成立**：审计 L583 要求「Case 标题 `Article URL:` 开头 = 0」。实测权威库：
   ```bash
   .venv/bin/python3 -c "import sqlite3;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);\
   print(c.execute(\"select count(*) from v1_cases where title like 'Article URL:%'\").fetchone()[0])"
   # 1   （v1_cases 共 11 行）
   ```
   DEV-0503 全文未涉及该出口项，`grep -rn "Article URL" backend/tests/*.py` 无命中 → 既未清理也未留守卫。
2. **C-1 出口指标未在新口径下复现**：审计 L581 写「36 路由持久入口覆盖 36/36（静态守卫）；二级导航 ≤16 项」。后半条成立（`menuOf.ts:43-72` SUBNAV = data 3 / work 3 / knowledge 5 / settings 3 = **14 ≤ 16**，且 `nav4_shell.test.tsx:510-513` 硬断言）；前半条的「36 路由」为 R2 前旧指标，仓库现有守卫为「`menuOf()` 覆盖 27 条路由归属 + `<Route` ≤57」（L465、L590），无 36/36 同名守卫 → 记为**无法判定（缺口：审计指标未随 NAV4/路由树重构重定基线）**。
3. **指令文件漂移**：`frontend/src/AGENTS.md:44` 硬规则 0 仍写「四键 3/3/5/2 = **13 条**」，而代码与守卫已是 3/3/5/3 = 14（DEV-0501 挂入 `/settings/observability`）。该门自述「增删条目须同批改此门」，本批未改 → 同批文档同步遗漏。
4. **计划内部基线自相矛盾**：见第 7 项末（L23 的 433 vs L71/冻结文档的 398/422）。

## 12. 总判定

**R2 不可按「全项达成」收口。** 理由（按严重度）：

- 阻断级（登记与事实不符，须先改再收）：
  1. DEV-0509「command_log 现库实测 0 行 / migration 153 落表」—— 权威库实测**表在、2 行、schema_version 止于 152**（第 5 项）。
  2. DEV-0509「聚焦回归 10 文件 139 passed」—— 复算 **152 passed** 且 139 无任一 10 文件组合可复现（第 10 项）。
  3. 审计 C-3 出口「Case 标题 `Article URL:` 开头 = 0」—— 实测 **1 行**未清、无守卫（第 11.1 项）。
  4. 审计 C-1 出口「36 路由持久入口 36/36」—— **无法判定**，指标未随 NAV4 重定基线（第 11.2 项）。
- 非阻断但须同批登记/修正：ARCHITECTURE.md L7/L33 与 CLAUDE.md L102 的数字漂移（第 4 项）；`frontend/src/AGENTS.md:44` 的 13 条旧值（第 11.3 项）；计划 L23 与 L71 基线自相矛盾（第 11.4 项）；C-4 审计出口 vs 计划 R2 行的范围差（第 6 项）；DEV-0509「106/433 吻合」措辞（第 1 项）。

- 成立面（可确认交付）：C-5 代码层退役 + 410 五键 + 定向测试、C-4 `security_only` 后端/前端/测试全链、C-6 ssl/verify 守卫、C-1 SUBNAV ≤16 与路由只降不升、C-2 深读出口、C-8 冻结清单（脚本 + 95/106 复算 + ≤60 未达成三处一致登记）、KPI 三内核（口径与 drill_v3 同源、复用端点、12 passed）、DEV_LOG 编号与索引纪律、全量后端 4928 passed / 5 skipped / 0 failed（复核者自跑）+ 前端 tsc 0 / vitest 820。

- 收口前最小动作（不改功能，只清事实）：应用或改述 migration 153 状态；把 DEV-0509 聚焦数字更正为可复现值并补注修复前后差异；清理 `v1_cases` 1 行 `Article URL:` 标题（或写守卫并留 owner 裁决豁免）；由 owner 明确 C-1「36/36」与 C-4 范围差的裁决口径；同步 ARCHITECTURE.md / CLAUDE.md / frontend AGENTS.md 三处数字。上述完成后，R2 可按「代码全绿 + 文档登记已纠偏」成立收口。
