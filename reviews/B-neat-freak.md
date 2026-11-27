# B-neat-freak 独立复核报告

- **复核时间**: 2026-11-27 (Asia/Shanghai)
- **被审 HEAD**: `b1e796fd12399188ff1cd084a5793134bda9d702`
- **复核人**: 无上下文只读 reviewer（仅读 + 只读命令；唯一写入 = 本文件）
- **范围**: 工作树 17 文件 = 1 暂存 (`.pre-commit-config.yaml`) + 16 未暂存 (AGENTS.md / CLAUDE.md / PROJECT.md / README.md / assets/readme/architecture.svg / assets/readme/hero.svg / backend/api/AGENTS.md / backend/api/mcp_config.py / backend/api/mcp_types.py / backend/config/feature_gates.toml / docs/ARCHITECTURE.md / docs/README.md / docs/RUNBOOK.md / docs/mcp_integration.md / docs/mcp_tools_schema.json / frontend/src/routes/ROUTE_REGISTRY.md)

## 复核结论表

| 编号 | 主张 | 结论 | 证据（命令 + 关键输出） |
|------|------|------|------|
| C1 | ARCHITECTURE.md 改动后数字（迁移135 / routers85 / jobs48 / collectors19 / services138 / core_routers66 / MCP21）与实测一致 | **成立** | `python3 scripts/generate_meta.py --check` → `OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 85, "services": 138, "core_routers": 66})`；`ls backend/repository/migrations/*.sql | wc -l` = 135（max 138）；MCP=21（见 C2）。全部吻合 |
| C2 | MCP 工具 21 个（14 读 + 7 写），operation_id 数一致 | **成立** | AST 解析 `mcp_types.py`：`total 21 counter {'read': 14, 'write': 7}`；`mcp_operations.py::MCP_TOOL_OPERATION_IDS` 逐条计数 = 21。与 README/mcp_config/mcp_types/mcp_integration/ROUTE_REGISTRY 声称一致 |
| C3 | feature_gates.toml = 9 gate（开8关1=mcp），无 dsh/crm 残留键，注释无过时表述 | **成立** | 读文件：扩展键 = mcp/tech_stack/security_graph/secnews/info_filter/interest_engine/semantic_filter/ai_classify/pipeline_ner = 9；`mcp=false` 其余 8 个 true；无 `dsh`/`crm` 键；diff 删除了 crm 与「未配置启动命令 not_configured／P1-2 降级」两条 dsh 遗留注释 |
| C4 | 全仓文档已无「dsh 运行时 / 四域作为现存能力」的现行描述 | **不成立** | ① `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:564` 仍写「…dsh 生成执行计划，pi 在后端强制边界内运行」——把 dsh 当现行生成方 (该 PRD 未被本批修改)。② `assets/readme/architecture.svg:5` desc 仍把「CodeGarden / dsh 受管子进程 / WebDAV 同步」列为 Layer 3 现存持久层；`:208-222` 仍绘制 `codegarden/ · dsh` 与 `WebDAV SYNC` 节点。其余命中多为 archived/devlog/CHANGELOG/审计/版本 PRD 的历史叙述（属正常） |
| C5 | ROUTE_REGISTRY.md 改动的两行与实际路由一致 | **成立** | 改动行①「pi agents /api/agents/*」：`frontend/src/routes/index.tsx` 无任何 dsh 路由（grep index.tsx 全 path= 无 dsh）；②「MCP 专用 … 21 tools」：= C2 实测 21。（本次仅核对两处改动行，全表逐行对账不在本批范围） |
| C6 | 本批无后端/前端可执行逻辑改动（mcp_config.py / mcp_types.py 仅注释/字符串） | **成立** | 全 diff 中这两个 .py 的所有 hunk 均为 docstring / `#` 注释 / `build_mcp_server(description=...)` 元数据字符串；无 handler、路由、校验、返回值逻辑变更；`mcp_operations.py` 未被改动 |
| C7 | 新增 gitleaks-staged hook：gitleaks 缺失时只跳过不阻断；不误伤正常提交 | **成立** | YAML 合法、5 个 hook id 无重复（venv pyyaml 解析通过）。回退分支 `bash -c "...else echo gitleaks-missing-skipped; fi"` 实测 `exit=0`（跳过不阻断）。`git --staged` + `pass_filenames:false` 读暂存索引，无「临时索引误判为未暂存」证据。注：本机已装 gitleaks（`/opt/homebrew/bin/gitleaks`），命中密钥会非 0 阻断——属密钥扫描设计意图，非缺陷 |
| C8 | assets/readme/*.svg 改动与 README 描述一致 | **不成立** | 仅修了 hero.svg「23→21 MCP」与两图「88→85 ROUTERS」，但 `architecture.svg:162` 仍为「MCP SERVER · 23 工具」，`:5` desc 仍为「99 Routers / 16 Feature Gates / 155 Services / 56 Jobs / MCP 23 工具 / 133 migrations」并与 README 改后的 85/9/138/48/21 冲突；且 desc 仍含已退役 CodeGarden/dsh/WebDAV。与 README「21 工具」自相矛盾 |
| O1 | PROJECT.md「migrations 135（编号至 138，缺号 066-069）」 | **成立** | `ls *.sql|wc -l`=135；max=138；`ls |grep ^06[6-9]` 无命中（缺号确认） |
| O2 | PROJECT.md「46 *_repo.py」「6 包」「MCP 21 tools」 | **成立** | `ls backend/repository/*_repo.py|wc -l`=46；`ls -d backend/services/*/` 实际业务包 = ai_hub/llm/pi/execution_plan/execution_runner/triggers（`dsh/` 仅剩空目录+__pycache__，无 .py）；MCP=21（C2） |
| O3 | docs/README.md：删 PORT_SPEC.md 行、标记 mcp_tools_schema.json 为 13 tools 冻结快照、列 v0.8.10 目录 | **成立** | `ls docs/PORT_SPEC.md` → No such file（删除合理）；`mcp_tools_schema.json` 实测 `tools` 数 = 13；`ls docs/v0.8.10/` 存在 |
| O4 | （补充发现）本批已触及的 PROJECT.md 仍写「65 core 白名单」 | **不成立（遗留不一致）** | `PROJECT.md:25` 仍「85 routers (65 core 白名单…)」，而 generate_meta 实测 core_routers=66；本批未回改 |
| O5 | （补充发现）本批已触及的 CLAUDE.md 仍写「134 SQL migration files (001-137 … 137 = 四域 DROP)」 | **不成立（遗留不一致）** | `CLAUDE.md:83` 仍「134 SQL migration files (001-137…)」；实测 135 个 .sql、max=138、138 = `138_drop_dsh_settings.sql`。与同批 ARCHITECTURE.md「迁移135」/PROJECT.md「135」冲突 |

## 整体结论

**不可安全单独提交（需先修复）。**

核心数字门禁（C1）、MCP 口径（C2/C5）、gate 计数（C3）、零逻辑改动（C6）、pre-commit 安全（C7）均成立；但**整洁化未做彻底**，存在自相矛盾的资产：

**必须修复（阻断）**
1. **C8 + C4（同一文件，architecture.svg）**：`assets/readme/architecture.svg` 只把「88→85 ROUTERS」改了，但 `:162` 仍是「MCP SERVER · 23 工具」（应为 21），`:5` desc 仍是「99 Routers / 16 Feature Gates / 155 Services / 56 Jobs / MCP 23 工具 / 133 migrations」并仍把「CodeGarden / dsh 受管子进程 / WebDAV 同步」列为现存 Layer 3；`:208-222` 仍绘制 codegarden/dsh/WebDAV 节点。与 README（85/9/138/48/21、四域已退役）直接冲突。
2. **C4**：`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:564` 仍以现行口吻写「dsh 生成执行计划，pi 在后端强制边界内运行」（该文件不在本批 17 文件内，属全仓残留，需单独处理或纳入本批）。

**建议一并回改（一致性）**
3. O4：`PROJECT.md:25` 「65 core 白名单」→ 实测 core_routers=66。
4. O5：`CLAUDE.md:83` 「134 SQL migration files (001-137 / 137=四域 DROP)」→ 实测 135 文件、max 138、138=drop_dsh_settings。

> pre-commit YAML 在修复后重跑 `python3 scripts/generate_meta.py --check` 与 5 hook id 唯一性仍应保持通过。
