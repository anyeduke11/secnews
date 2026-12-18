# DEV_LOG 归档：DEV-0561 ~ DEV-0561

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-18 16:07 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0561] 2026-12-13 · feat(v0.11.0 B5): FR-18 MCP 产品化 surfaced — 单工具启停 + registry 收敛 + 定价素材草案（送审）

- **类型**: 功能实现 + 送审素材（v0.11.0 B5 第六 FR）
- **关联文件**: `backend/repository/mcp_tool_registry_repo.py`（update_enabled/prune_except）、`backend/services/mcp_registry_service.py`（新，过滤/写回服务层门面，services 155→156）、`backend/api/mcp_config.py`（seed prune + build_mcp_server 改调 service，177 行踩豁免上限）、`backend/api/mcp_settings_api.py`（PUT /mcp/tools/{name}/enabled，99 行）、`frontend/src/api/settings/intelligence.ts`（putMCPToolEnabled）、`frontend/src/components/settings/MCPSettingsCard.tsx`（状态列 ON/OFF 徽章→switch + 文案动态化）、`backend/tests/test_fr18_mcp_tools.py`（新 5）、`MCPSettingsCard.test.tsx`（+2 → 11）、`docs/v0.11.0/FR18_SPLIT_REVIEW.md`（新，切分表代码实测+边界①-④）、`docs/v0.11.0/PRICING_PAGE_DRAFT.html`（新）
- **问题描述**: MCP 21 tools 已存在默认开但对用户零可见零可控；FR-18 要求 /settings 卡「清单+启停+配置导出」+ 定价素材 owner 过审 + 切分表与 FR-16 锁定逻辑一致（免费层=代码实测）。
- **实现思路**: ① registry 现状与代码清单漂移（活库 23 行 vs MCP_TOOLS 21——dsh_analyze/dsh_session 残留，seed 只增不减）→ seed 自带 prune_except（空清单防御不清表）；② per-tool 启停真落地必须有消费面：build_mcp_server include_operations 经 `mcp_registry_service.enabled_operation_ids(tool_names, operation_ids)` 过滤——双清单 index 对齐（错位即全集+warning），registry 空表/DB 异常 **fail-open 全集**（启停是收敛开关，故障不得把 MCP 打哑）；服务层门面承接 api→repo 直调禁令（api 层守卫）且**不 import backend.api**（清单作参数注入，依赖方向干净）；时序与全局 feature.mcp 一致=启动期生效，UI toast 注明「重启后生效」；③ 端点 ungated 基础设施（与 mcp_settings 同家），name 越界 404 / 未 seed 409；④ 卡片状态列 switch 乐观更新+失败回滚（组件测试 2 新用例）；⑤ 切分表复核 = 逐行对照 `license/gate.py _LOCKED_PREFIXES` 实测（含观察池 N-2 复验），4 个边界（wiki_write 域归属 / proposals 前缀过锁 / Pi 表措辞 vs GET 可读 / stdio 旁路）列成 owner 裁决清单——**「定价页素材评审通过 owner」不可自评，本条只交送审物**。
- **核心变更**: MCP 从「只有全局开关」升级为「21 tools 逐工具可配可导出」；定价页素材草案 + 复核文档上线。
- **测试验证**（实测）: 新 `test_fr18_mcp_tools.py` **5 passed**（update_enabled rowcount / prune 残留清理+空表防御 / seed 幂等收敛 21 / 过滤 fail-open 四态含清单错位 / 端点 200+404+409）· `MCPSettingsCard.test.tsx` **11 passed**（9 既有 + 启停 PUT 钉值 + 失败回滚）· 前端全量 **929 passed** · 后端全量 **5,228/5skip（578.60s）** · tsc 0 错 · ruff ✓ · api 层/行数/核心路由守卫全绿（mcp_config 177 踩豁免上限、mcp_settings_api 99 行）· 导出与 mcp_integration.md 口径 grep 对照一致（mcpServers/backend.mcp_stdio_main/127.0.0.1:8000）。活库 23 行待下次后端重启 seed 自动收敛 21（不手改 owner 域数据，收敛语义有测试钉）。
- **潜在风险**: ① tool 启停重启才生效——UI 已注明，但用户可能误解即时（与全局 toggle 同语义，维持）；② index 对齐双清单脆弱——长度守卫+错位全集兜底，长期应合并为单清单（列观察池）；③ 定价素材 mailto 占位（owner 过审项⑤）；④ 边界①-④未决前切分表文案可能与最终裁决有差——素材页按现状写死之处均已在 REVIEW 文档标注。
