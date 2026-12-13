

> **本文件只保留最近 14 条 DEV 记录（上限 14 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0552_DEV-0552.md`](docs/devlog/archive-DEV-0552_DEV-0552.md)。
> 条目数超过 14 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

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
## [DEV-0558] 2026-12-13 · v0.11.0 B5 FR-13 学习回路面板与阅读回流复活

- **时间**: 2026-12-13 06:00–07:10
- **类型**: 功能实现（v0.11.0 B5 第三 FR，PRODUCT_DESIGN §5.1/§5.2/§5.3 落地）
- **关联文件**: `frontend/src/components/knowledge/ReviewMode.tsx`（埋点）、`ReviewMode.test.tsx`（+2）、新 `frontend/src/components/knowledge/LearningLoopPanel.tsx`/`.test.tsx`（+5）、`frontend/src/api/knowledge.ts`（getLearningLoop + 类型）、`frontend/src/components/knowledge/home/KnowledgeHomePage.tsx`（挂载）/`.test.tsx`（重试断言放宽）、`backend/services/attention_events_service.py`（learning_loop_snapshot）、`backend/api/attention_events_api.py`（GET /api/attention/learning-loop）、新 `backend/tests/test_fr13_learning_loop.py`（8）、新 `docs/v0.11.0/FR13_OUTPUT_DIRS.md`
- **问题描述**: 阅读回流死账——attention_events 0 行；根因是埋点只接了 DeepReadMode，ReviewMode（/knowledge 复习主路径）零接线，前端浏览面根本不产生 view/dwell 事件。学习回路面（K3 台账/回流趋势/产出目录现状）无聚合端点也无面板；四空产出目录（digest/sources 从未产出、summaries 快照称停 W44、feed 停 2026-11）无「恢复或退役」判定。
- **实现思路**: ① 埋点接 ReviewMode：`currentReview` 为 `entity_type==='knowledge_item'` 时 effect 报 view、切卡/卸载时报 dwell（dwell_seconds 全量上报，>30 转 SM-2 的判定留在后端 `maybe_create_sm2_review` 单一权威）；hotspot 类型不报——`record_event` 显式校验 knowledge_items 存在性，报 hotspot id 只会制造 404 噪音。effect 位置在 `if (loading)` 早退前属合法（reviews/currentIndex 先算）。② 面板数据面选**单端点聚合**而非前端拼 3 个端点：adoption 全局列表、boost 现状、死信计数、目录现状拼合放服务层，boost 直接复用 `kernel_kpi_service.k3_boost` 同源（PRD「不新增端点」倾向 CR-1 先例）；端点挂既有 attention router（routers 85 不变、零新模块）。K3 三态判定：`real adoption=0 → not_recorded`（demo_user 不计 real，NULL decided_by 亦不计——钉值防口径漂移）；`有 real 无窗口内 boost → no_boost`；否则 normal。③ 面板组件 LearningLoopPanel 挂 KnowledgeHomePage 区块（NAV4 纪律：/knowledge 内新增区块非新入口），三态骨架/错误重试/诚实空态 + demo 诚实披露条 + 底部现状条（boost 落账/死信 unresolved/四目录文件数）；normalize() 防御后端缺字段（home 测试 {} 桩不崩）。④ 目录处置文档以当轮实测推翻 12-10 快照：summaries W50 已生成（weekly_maintenance Sun 04:00 链，generated_at 2026-12-12T20:00Z=上海周日 04:00）→ 恢复；feed 2026-11 是 30 天沉降设计节奏非断链 → 恢复（正常）；digest/sources 全仓零写入方（简报由 digests 表+`/` 简报卡承接）→ 退役登记，目录保留不物理删（wiki 根属 owner 数据域）。
- **核心变更**: 复习主路径产生真实回流事件（埋点面 DeepRead+Review 双路径齐）；学习回路从「无面板无数据」变「一屏三态可见」；四目录 100% 处置登记落文档。
- **测试验证**（实测）: 新 `test_fr13_learning_loop.py` → **8 passed**（空库诚实零态 / 日聚合+窗口截断钉值 / demo-only=not_recorded / no_boost / normal+boost 钉值 / NULL decided_by 不计 real / .gitkeep 忽略 / 端点 openapi 注册+200）· 前端 `LearningLoopPanel.test.tsx` → **5 passed**（loading/error+重试/empty 诚实文案/ready 数字/缺字段归一化）· `ReviewMode.test.tsx` → 8 passed（+knowledge_item 报 view / hotspot 不报）· 前端全量 **927 passed**（920+2+5，130 files）· tsc --noEmit 0 错 · 后端全量 **5,201 passed / 5 skipped（474.99s；5,193+8）** · `generate_meta --check` OK（routers 85/services 154/jobs 58 无新模块零漂移）
- **潜在风险**: ① attention_events>0 且 14 天增长属生产观察项——代码面只保证「埋点已接线」，活库当前仍 0 行（owner 真实复习后才产生，B6 窗满复核，与 FR-7 真实 adoption 同处置）；② dwell 在快速切卡时也会上报（>0 秒即报），量大但都是真实行为，attention_aggregate 1800s 聚合窗口已兜底；③ 面板每次进入 /knowledge 拉一次聚合（adoption/dead_letters 全表计数），当前量级（4234 items/319 dl/1 adoption）毫秒级，若未来 adoptions 涨大需要加索引或 TTL 缓存（heatmap 无缓存同型先例）。
## [DEV-0557] 2026-12-13 · v0.11.0 B5 FR-11 llm_pi_service 旁路收敛（D13=b 等效检查 + 豁免登记）

- **时间**: 2026-12-13 08:50–09:25
- **类型**: 功能实现（v0.11.0 B5 第二 FR，D13 已决=b 落地，依赖 FR-10 判定源）
- **关联文件**: `backend/services/llm_pi_service.py`、`backend/tests/test_llm_pi_accounting.py`（autouse 审计隔离 fixture）、新 `backend/tests/test_fr11_bypass_guard.py`
- **问题描述**: C8 架构悬案——`llm_pi_service.call` 以子进程直调裸 pi CLI（`pi -p --mode text`，provider 配置在 `~/.pi/agent/auth.json`，真实出机），完全绕开出站网关 GW-2 脱敏/GW-3 TLP；v0.10.0 FR-6 只补了记账（llm_usage_log + ProviderHealth）未收敛边界，「AI 单出口」导入层成立运行层不成立。全仓扫描确认运行层裸 pi spawn 面 = 2 处：llm_pi_service（编排层旁路）+ `ai_hub/pi_transport.py`（ai_hub 合法出口内部，非旁路）。
- **实现思路**: D13=b = 旁路保留 + **等效检查** + **显式豁免登记**（c 退役编排层列 v1.0.0 后方向）：① `call()` 在 spawn 前过 `outbound.prepare([prompt], None)`——与网关同一判定源（FR-10 三级判定直接复用，零新逻辑）：GW-2 令牌化后的 `safe_prompt` 才进 argv（原 prompt 不出本机），GW-3 凭据命中 → `OutboundBlocked` → 抛 `PiUnavailable("拒发")` **零 spawn**；规则损坏 ValueError 同样 fail-closed；② 响应 `rehydrate(out, mapping)` 还原（GW-2 对称，凭据类无映射天然永不还原）；③ GW-4 等效审计 `_bypass_audit()` 落同一 `gateway-audit.jsonl`，`event=agent_engine.pi_bypass`、`route=pi_cli` 区分来源，被拒行带 `prompt_sha256` 不落原文；④ 记账 `_record_usage` 全链改传 `safe_prompt`（拒发场景传空串）——**原文不进 llm_usage_log**；⑤ 错误码双轨保留（账本英文 `timeout/exit/empty stdout`，异常中文文案，v0.10.0 钉值不破）；⑥ `BYPASS_EXEMPTION` 模块级登记（module/kind/decided/reason/equivalence/direction 六字段）+ `call_count().exemptions` 暴露可查。
- **核心变更**: 旁路从「无边界直调」变「与网关同判定源的等效通道」；新增 AST 守卫 `test_no_unregistered_pi_bypass`——全仓 `backend/**/*.py` 扫 subprocess run/Popen/check_output 带 `"-p"` 字面量的文件，白名单外即红（先例 credential_egress_guard 思路；新旁路不登记白名单进不了 CI）。
- **测试验证**（实测）: 新 `test_fr11_bypass_guard.py` → **5 passed**（拒发零 spawn+审计 RED 行 / 令牌化+回水合+账本无原文 / 豁免登记结构 / 规则损坏 fail-closed / AST 守卫全仓零违例）· 既有 `test_llm_pi_accounting.py` → **7 passed**（加 autouse 审计隔离 fixture 后；错误码双轨断言 `timeout`/`empty stdout` 原样成立）· `test_pusher_chain_e2e` 等 llm_pi 消费面 14 passed · ruff 全绿 · 全量 **5,193 passed / 5 skipped**（459.18s；5,188+5）
- **潜在风险**: ① advice_tick/workbench_pilot 的 prompt 若含 email/内部域名，pi 看到的是占位符——判断类任务语义基本无损（占位符带类别名），但依赖原文精确字符串的场景（如代码生成含邮箱）质量可能降；先例网关 chat 同模式，未见投诉面；② `_bypass_audit` 在记账桩测试（monkeypatch _record_usage）下仍写真实审计路径——已由 fixture 统一隔离，新增旁路测试需带 `_audit` fixture（T01 守卫会抓）；③ 白名单更新=豁免扩张面，PRD「逐条可查」的审计点，diff review 须盯 `allowed` 集合变更。
## [DEV-0556] 2026-12-13 · v0.11.0 B5 FR-10 TLP 分级实化（C6 空机制 → 服务端三级判定 + 拒发留痕）

- **时间**: 2026-12-13 07:50–08:35
- **类型**: 功能实现（v0.11.0 B5 第一 FR，PRODUCT_DESIGN §4.3 落地）
- **关联文件**: `backend/agent_engine/outbound.py`、`backend/api/agent_engine_gateway_api.py`、`backend/tests/test_agent_engine.py`、新 `scripts/fr10_tlp_probe.py`
- **问题描述**: C6 空机制——pi 引擎走 OpenAI 兼容协议**从不发 tlp 字段**（`agent-engine/src` grep 0 命中），生产 chat 审计 799 条全部 tlp=AMBER 默认值；RED 拒发零生产验证；审计无分级来源列，无法区分「默认 AMBER」与「判定后 AMBER」。session 级传递不可行的事实依据：全部引擎共享单一网关 token（agentdir `_gateway_api_key` 全局物化）、请求构造在 pi SDK 内部、引擎逻辑会话与进程不一一对应。
- **实现思路**: 判定放**网关服务端**（唯一全流量必经点）：① `resolve_level(explicit, kinds, rules)` 三级——显式标签即用（唯一例外：GREEN 声明命中内部类别（email/私网/内部域，rehydrate=true 规则派生）→ 校正降 AMBER，防错报不升不拒；未知标签 422 fail-closed 不变）；② 无标签但内容命中**凭据类**（rehydrate=false 规则派生，非硬编码）→ 自动判 RED **拒发**——行为演进：占位符也不出站（占位符存在本身泄漏「该内容含凭据」；书面依据 §4.3「含凭据=RED」）；③ 其余默认 AMBER 不放松。`prepare` 改为先令牌化取 kinds 再定级（显式 RED 例外先拒）。`OutboundBlocked` 携带 source+prompt_sha256，网关拒发分支落 `ok=False error=blocked` 审计行——「审计 tlp 覆盖率 100%」自此含被拒请求；审计新增 `tlp_source` 字段（explicit/auto_red_credentials/declared_green_verified/declared_green_downgraded/default）。
- **核心变更**: 测试演进 2 处 + 新增 3 用例：`test_tokenize_and_rehydrate_roundtrip` 分离 Bearer 材料（凭据走拒发断言）、`test_bearer_token_never_rehydrated`→`test_credential_request_blocked_at_gateway`（原「脱敏后仍可出站」契约被 §4.3 取代，改钉 403+零模型调用）、新 `test_credential_hit_auto_red`/`test_declared_green_corrected`/`test_resolve_level_pinning`/`test_custom_credential_rule_drives_auto_red`/`test_blocked_audited`；probe 脚本 owner 可复跑。
- **测试验证**（实测）: `test_agent_engine.py` → **74 passed**（69+5 净）· 生产探针 `scripts/fr10_tlp_probe.py` → **6/6 PASS**，真实审计文件 `data/agent-engine/gateway-audit.jsonl` 落 3 行（`RED/explicit/ok=False`、`RED/auto_red_credentials/ok=False`、`GREEN/declared_green_verified/ok=True`；探针打桩 llm_service.chat，验证面=网关判定+审计落盘）· **真实路径补强**（不打桩）：declared-green 请求实走 ai_hub，全 provider 熔断开（R1 供应现状）→ HTTP 503，但审计照样落 `GREEN declared_green_verified ok=False 90061ms`——非默认 tlp 生产记录成立 · drill v0810 **4/4** + v0811 **6/6**（T3-② 项覆盖 RED 403+零调用语义，行为演进不破红线）· ruff 全绿 · 后端全量 **5,188 passed / 5 skipped**（478.27s；5,183+5 用例净增）
- **潜在风险**: ① 行为变化面：告警研判/日志粘贴类 chat 若含 Bearer 样式串，从「脱敏可出站」变「403 拒发」——fail-closed 有意收紧，用户提示文案是否需引导留 owner；② 客户标识（org_profiles 域）作为 RED 来源本批未接（§4.3 三来源之一），规则派生架构已预留（加 rehydrate=false 规则即生效），接线时点观察池；③ GREEN 生产记录当前依赖调用方显式声明（pi 侧无注入点），引擎任务自动 GREEN 判定需内容级公开源特征库——属过度设计暂不做，FR-12 多角色激活时重估。
## [DEV-0555] 2026-12-13 06:30–07:10 · v0.11.0 B4 复验轮：F-I 重做（triage 判定改 drill 布尔真值权威）

- **时间**: 2026-12-13 06:30–07:10
- **类型**: 复核回改的复核（R1 回改轮复验 reviewer 判 F-I **不成立**，先例 DEV-0550 单立条目）
- **关联文件**: `scripts/fr9_alert_triage.py`、`backend/tests/test_fr9_writeback.py`、`docs/v0.11.0/PROGRESS.md`（N-3 锁表/LicenseCard 文案同步）
- **问题描述**: 复验 reviewer 独立实锤——产生器 `runner.py:196-197` `_fire_boundary_alert` 对**每条** boundary_violation 无条件写 `"drill": <bool>` 键（v0.10.0 FR-7 演练/真实分离），`json.dumps` 落库后 detail 文本恒含子串 `drill`（键名本身）→ DEV-0554 的子串特征表 `DRILL_TEST_MARKERS` 对真实越界（`drill:false`）恒命中归 drill_test，**F-I 声称的效果对现行告警形态系统性失效**；且 `--apply` 把 `drill:false` 覆写为 `drill:1`，抹掉 FR-7 分离标记。红测未拦原因：我写的「真实越界」样例 detail 不带 drill 键、非真实产生器形态——与 R1 当年批 F-D 全等查表属同型教训（**钉值测试样例必须取自产生器实际输出形态**）。
- **实现思路**: 判定改两层：**detail JSON 的 `drill` 键存在时布尔真值即权威**（true→drill_test，源头 HOTSPOT_DRILL；false→None 拒跑走人工），仅无 drill 键的历史存量退回子串特征（`DRILL_TEST_MARKERS` 移除 `"drill"` 词，剩 `/var/folders/`/tmp/pytest）；detail 非 JSON dict→None。`apply_` 补标改 `"drill" not in detail` 才写 1，已有布尔原值不覆写。测试以产生器全键形态为基准样例（drill:false 即使 message 含 /tmp 路径仍 None——键优先于特征，防误归类）+ 新用例 `test_triage_apply_preserves_drill_flag` 钉「apply 后 r1 行 `drill is True`、r2 行 `drill==1`」（temp_db + monkeypatch SNAP_DIR 防 T01 写生产 data/，首轮即被 T01 守卫抓红后修正）。
- **核心变更**: F-I 重做完成——真实生产越界（NFR-2 红线信号）不再可被脚本静默清除；历史存量归类行为不变（现库 dry-run 复跑 1 条=llm_outage 吻合）。
- **测试验证**（实测）: `test_fr9_writeback.py` → **17 passed**（16+1 新用例）· ruff 全绿 · **reviewer N-1 场景独立复现**：副本库插产生器形态 `drill:false` 生产行 → dry-run **exit=2 拒跑**、`--apply` 同样拒绝、acked 仍 **0**（修复前：drill_test 1 + 覆写 drill:1）· 活库 dry-run 复跑（1 条 = llm_outage:716）· 后端全量终量 **5,183 passed / 5 skipped**（461.17s；5,182+1 新用例）· R3 复验 reviewer 另独立复现 N-1 拒跑场景并逐条回灌 90 行快照原始 detail（分布与 DEV-0552 完全一致，零拒绝，无需回滚）。
- **复验其余项判定**（reviewer 原文）: F-A/F-B 成立（openapi 枚举 186 写端点/35 锁内、proposals 7+artifacts 4 全锁、动态 402 实测+路径变体无分叉）、F-D 成立（后端 emitted reason 六码全映射、LicenseCard 8 passed）、core.include 成立（--classify 实测 core；license_issue 按真实路径 non-core）。
- **潜在风险**: ① 新发现的 N-2——`POST /api/wiki/write`（MCP 21 tools 家族唯一 HTTP 直连写面）不在锁表，expired 可达参数校验层；属切分表边界问题，与 proposals 域 copilot-draft 过度锁定同并 FR-18 定价页复核 → 观察池；② N-4——`generate_meta --classify` 不校验路径存在性（不存在路径也输出 core），工具卫生 → 观察池；③ drill 键语义若未来产生器改名（如 is_drill），键缺失退回特征路径仍安全（特征不含 drill 词后保守拒跑）。
## [DEV-0554] 2026-12-13 · v0.11.0 B4 复核回改（R1 锁表补全 + triage 条件化 + reason 前缀 / R2 数字残留 + core.include）

- **时间**: 2026-12-13 05:10–06:30
- **类型**: 复核回改（B4 双 reviewer 发现处置，先例 DEV-0550 单立条目；报告 `reviews/v0.11.0-b4/R1-许可与写回安全边界.md` / `R2-兼容门禁数字.md`）
- **关联文件**: `backend/license/gate.py`、`backend/tests/test_fr16_license.py`、`backend/tests/test_fr9_writeback.py`、`scripts/fr9_alert_triage.py`、`frontend/src/components/settings/LicenseCard.{tsx,test.tsx}`、`core.include`、`README.md`、`docs/ARCHITECTURE.md`、`DEV_LOG.md`（DEV-0551 时间字段 + DEV-0552/HANDOFF/PROGRESS 活库口径）、`reviews/v0.11.0-b4/*`
- **问题描述**（双报告合并）: R1 F-A/F-B（中危成立）——切分表「行动链（审批/run/回执）」三项，gate 锁表缺 `/api/proposals`（提案审批→双签 Run）与 `/api/v1/artifacts`（回执登记/verify/accept/reject），expired 用户可绕直接 API 完成行链，与本 diff 自声明「逐行对齐」矛盾；R1 F-I（中危成立）——triage `classify()` 对 `executor.boundary_violation` 无条件归 drill_test，会把真实生产越界（NFR-2 红线信号）当噪声清掉，与头注释声称的特征判定不符；R1 F-D（低危）——后端 `license_invalid: <detail>` 前缀串使前端全等查表永不命中定制文案 + `bad_expiry` 无映射；R2 P1/P2（中）——README「83 个」与 ARCHITECTURE 图题「87 router / 149 services」落在 generate_meta 正则盲区（中文词序/图题头）未随本批刷新；R2 P3（中）——`core.include` 不含 `backend/license/`，付费锁改动可绕完整架构门；R2 P4（低）——「活库 critical 未 ack=0」写时已失真（快照后新触发 id=716 error_rate 一条真实活跃告警）；R2 P5/P6——triage docstring 快照路径口径、DEV-0551 缺时间字段。
- **实现思路**: ① 锁表补两前缀（proposals/artifacts 全写方法），头注释按切分表三行重排，钉值测试扩 8 前缀 + `license_invalid` 不受影响的读面直通断言；② triage classify 增 detail 特征参数（`/var/folders/`/tmp/pytest/drill 命中才归 drill_test，否则 None → 脚本拒绝执行走人工，新增 16 用例钉「真实越界归 None」）；③ 前端 `reasonText()` 冒号前 code 查表（前缀匹配）+ 补 bad_expiry，新 2 用例（前缀命中/未知透传）；④ README 83→85、ARCHITECTURE 图题 87/149→85/154（手改，槽位外漂移同因登记观察池——候选守卫「中文词序数字纳入 --check」与 B3 prose 漂移并案）；⑤ core.include 补 `/backend/license/`（agent_engine 属既有口径不随本批扩大，入观察池）；⑥ 活库口径三处修正为「存量 90→0 + 快照后新增 1 条（716，归 escalation/owner 路径）」。
- **核心变更**: 锁前缀 7→9；triage 规则可重跑安全性（未来真实越界不再被静默归类）；前端 expired 文案命中链修复；license 域纳入 core 架构门。
- **测试验证**（实测）: `test_fr16_license.py`+`test_fr9_writeback.py`+`test_feature_gates.py` → **85 passed**（fr16 20 / fr9 16 / gates 49）；前端 `LicenseCard.test`+`SettingsPage.test` → **16 passed**（8+8）· `tsc --noEmit` **0 错**；triage dry-run 复跑（现库 1 条 = llm_outage:716）；`generate_meta --check` OK；ruff 全绿；后端全量 **5,182 passed / 5 skipped**（461.78s；5,181+triage 新 1 用例）；前端全量 **920 passed**（918+2）。
- **R1 其余项处置**: 「Pi/MCP GET 读面仍开放 vs §6.3 ❌ 字面差」——切分表免费层语义列只约束「能力」非「方法」，GET 浏览属「只读浏览」免费口径（DEV-0551 已注记 FR-18 定价页须一致），判定成立不改，登记观察池；「trial 低时钟钉死无限续期」「tier 签发不校验」「agent-engine autostart 不受许可门控」——D11=a 君子锁口径已认 + 单用户本地场景，入观察池；R2 P7「七钩子」措辞为任务书口径非仓库文本（仓库无落点，不成立）；R2 P8 存量 prose（4,928/NAV3/338 tsx）非本批新增，并入既有 prose 漂移观察项。
- **潜在风险**: proposals 全写方法锁定意味着 expired 用户连「记录 AI 起草失败」（POST /api/proposals/failed）也被 402——起草本属行链（消耗 LLM），与研判域免费的边界待 FR-18 定价页素材时 owner 复核措辞；triage 已处置的 90 条不回滚（分类结果与修正后规则一致：1 条 boundary_violation 的 detail 本就含 /var/folders 特征）。
## [DEV-0553] 2026-12-13 · v0.11.0 B4 FR-17：签名降级交付（D10=b）三文档 + 豁免登记

- **时间**: 2026-12-13 03:50–04:05
- **类型**: 文档交付（v0.11.0 B4，PRD FR-17；D10=b 裁决=未签名 DMG 降级交付+豁免登记，签名/公证留 v1.0.0）
- **关联文件**: `docs/v0.11.0/SIGNING_RUNBOOK.md`（新）、`docs/v0.11.0/INSTALL_UNNOTARIZED.md`（新）、`reviews/V0.11.0-FR17-EXEMPTION.md`（新）
- **问题描述**: DMG 无签名/公证，干净机 Gatekeeper 拦截即产品第一印象崩坏（R3）；D10=b 要求本版交付「可安装说明+演练文档+豁免登记」而非实际公证。
- **实现思路**: 三件套——① 签名流程 runbook（codesign 自底向上签 PyInstaller 树 → notarytool submit → log 下载 → staple → spctl 验证，六步序列 + entitlements 最小集 + v1.0.0 执行清单）；② 未签名安装说明（3 步：拖入 Applications → 右键打开绕过 Gatekeeper → curl /api/health 验证，FAQ 含「本地运行 ≠ 数据不出域」诚实声明）；③ 豁免登记表（构建可重复性引用 build_v5_dmg.sh 既有基线 0.9.0 267MB，本批零改动；干净机 checklist 3.1–3.8 待 owner 执行）。**外部事实纪律**：Apple 文档核实失败（developer.apple.com 域校验拒绝 + 搜索后端 401，写于 2026-12-13），runbook 顶部与豁免文件均标「未证实」+ 执行时官方复核要求，不按记忆伪造命令细节。
- **核心变更**: 纯文档三件，零代码；FR-17 的 B4 退出条件（安装说明+豁免登记+演练文档过审）由本批交付，notarized DMG 干净机双击留 v1.0.0。
- **测试验证**（实测）: 三文件行数与引用路径存在性核对（build_v5_dmg.sh / desktop/ 产物名 grep 命中）；豁免 checklist 3.1–3.8 均为可执行断言格式；`git status` 确认未触碰构建脚本。
- **潜在风险**: ① runbook 命令序列未经真机验证（无 Apple Developer 账号），v1.0.0 执行时须逐步官方文档复核——已在文档内显式声明；② 右键打开绕过步骤随 macOS 版本演进可能变化（Tahoe 系实测口径未知）；③ 干净机走查 checklist 依赖 owner 环境，未执行则 B6 发布门 FR-17 按「豁免登记成立」口径认。
