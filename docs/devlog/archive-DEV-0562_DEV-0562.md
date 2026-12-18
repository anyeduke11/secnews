# DEV_LOG 归档：DEV-0562 ~ DEV-0562

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-18 16:21 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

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
