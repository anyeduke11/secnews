# DEV_LOG 归档：DEV-0566 ~ DEV-0563

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-18 23:53 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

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
