# B-neat-freak 修复后独立复核报告

- **复核时间**: 2026-11-28 (Asia/Shanghai)
- **被审 HEAD**: `b1e796fd12399188ff1cd084a5793134bda9d702`
- **复核人**: 无上下文只读 reviewer（仅读 + 只读命令；唯一写入 = 本文件）
- **被复核对象**: 工作树 "neat-freak" 文档/资产整洁化批次 = 18 个未暂存 tracked 文件 + 1 个已暂存 `.pre-commit-config.yaml`
- **复核性质**: 对前序 `reviews/B-neat-freak.md` 列出的 4 个必须修项（C4/C8 architecture.svg、C4 PRD:564、O4 PROJECT.md:25、O5 CLAUDE.md:83）做修复后复算复核
- **B2 隔离**: `stash@{0}: On main: B2-wip-engine-gateway`，本批不含引擎代码（详见第 10 项）

## 逐项结论表

| # | 复核项 | 结论 | 复现命令 + 实际输出摘录 |
|---|--------|------|--------------------------|
| 1 | architecture.svg 修复到位（desc / MCP21 / 135migrations / Layer3 去 codegarden·WebDAV） | **成立** | 见下方「第 1 项细节」四个子检查全部命中现值 |
| 2 | PRD:564 不再以现行口吻把 dsh 当生成方 | **成立** | `sed -n '564p' docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` → "…execution_plan 域生成执行计划，pi 在后端强制边界内运行（**dsh 已于 2026-11-24 整体退役，生成路径收敛 ai_hub 直调**）" |
| 3 | PROJECT.md:25 = "85 routers (66 core 白名单…)"，core=66 | **成立** | 读 PROJECT.md:25 → "85 routers (66 core 白名单, 扩展按 feature gate 条件注册, lazy include)"；与门禁 `core_routers=66` 一致 |
| 4 | CLAUDE.md:83 = "135 SQL migration files (001-138, 缺号 066-069 …)" | **成立** | 读 CLAUDE.md:83 → "135 SQL migration files (001-138, 缺号 066-069 为历史空洞; 137 = 四域 DROP, 138 = dsh settings DROP)" |
| 5 | 全仓 assets/readme 无残留旧数（豁免 roadmap.svg:70 历史里程碑） | **成立** | grep 旧数模式 → 唯一命中 `roadmap.svg:70 "6 tab · dsh 受管子进程"`，其上下文属 v0.6.0 里程碑节点（line 64=v0.6.0），属任务明示豁免；`99 Routers/16 Feature Gates/155 Services/56 Jobs/133·134 migrations/MCP 23` 等 0 命中 |
| 6 | 迁移文件实测（135 / 缺号 066-069 / max 138） | **成立** | `ls *.sql \| wc -l`=135；`ls \| grep -cE '^0[6][6-9]'`=0；max 编号=138；`137_drop_four_domains.sql`、`138_drop_dsh_settings.sql` 存在 |
| 7 | 三 SVG XML 合法性 | **成立** | `xml.etree.ElementTree.parse` architecture/hero/roadmap.svg → 三者均 "OK well-formed" |
| 8 | 双门禁 exit 0 | **成立** | `generate_meta.py --check` → exit 0，`{"jobs":48,"collectors":19,"routers":85,"services":138,"core_routers":66}`；`harness_analyze.py --check` → exit 0，errors=0（5 warnings 全部 pre-policy 豁免） |
| 9 | 本批无可执行逻辑改动（py 仅注释/字符串/docstring） | **成立** | 全 diff 中 `.py` 仅 mcp_config.py / mcp_types.py，逐 hunk 见下；feature_gates.toml 仅删注释行（键值未变）；mcp_tools_schema.json 仅新增 `_status` 元数据字段（tools 仍=13 历史快照）；`git diff \| grep '^+'` 代码模式仅匹配到 2 行 markdown 表格文本，非真实代码 |
| 10 | B2 引擎隔离（agent_engine 不在工作树） | **成立** | `git status --porcelain \| grep -i engine` 空（exit 1）；`git stash show --name-only stash@{0}` 含 main.py / _registry_extensions.py / settings_flags_api.py / extensions/__init__.py 等注册文件（引擎注册在 stash）；门禁 routers=85（无引擎路由）；`command_guard.py`（含 agent_engine 字样）经 `git diff --stat` 证实未改动，属 HEAD 既有文件非本批引入 |

## 第 1 项细节（architecture.svg）

`assets/readme/architecture.svg` 当前工作树内容（行号实测）：

| 检查点 | 期望 | 实际 | 行号 |
|--------|------|------|------|
| `<desc>` 数字串 | 85 Routers / 19 Collectors / 9 Feature Gates / 138 Services / 48 Jobs / MCP 21 工具 / 135 migrations | 完全一致 | 5 |
| desc Layer 3 描述 | 无 CodeGarden / dsh 受管子进程 / WebDAV 作为现存持久层 | 改为 "SQLite WAL 135 migrations / llm-wiki-2.0 md 真源 / workspace 脚手架 / agent-engine 受管子进程 / COLD 密文备份" | 5 |
| MCP SERVER 节点 | "21 工具"（非 23） | "MCP SERVER · 21 工具"，副标 "14 读 + 7 写" | 162–164 |
| hotspot.db 节点 | "135 migrations"（非 133/134） | "hotspot.db · 135 migrations · 24h 备份" | 197 |
| Layer 3 节点集合 | 无 codegarden / WebDAV SYNC 绘制；改为 workspace/ + agent-engine | 4 节点：SQLite / llm-wiki-2.0 / `workspace/ · agent-engine`（副标"脚手架·受管子进程·会话 JSONL"）/ COLD 备份；全文 grep `codegarden\|CodeGarden\|WebDAV\|dsh` 0 命中 | 190–225 |

## 第 9 项细节（py 仅元数据/注释）

- `mcp_config.py`：5 处 hunk 全在 module docstring（"21 个 FastAPI 路由""当前 21""21, 14 读 + 7 写"）、注释头（"# 21 个 MCP tool 对应…"）、`build_mcp_server(description=...)` 描述字符串、seeding 函数 docstring（"首次启动 = 21"）。`include_operations=MCP_TOOL_OPERATION_IDS`、函数签名、调用结构均未改。
- `mcp_types.py`：2 处 hunk 均为 docstring/注释（"21 个 MCP tool (14 读 + 7 写)"）。`MCP_TOOLS = [...]` 列表本体未改。

## 附加观察（不在 4 必修项 / item1 检查清单内，非阻断）

architecture.svg 两处模块副标签仍含已退役域名文字，属示意性副标，未影响本批复核项判定：
- 行 127 `SERVICES` 副标："ai_hub · **Skills** · Security Graph"（技能域已于 2026-11-19 删除）。
- 行 142 `APScheduler` 副标："Collection · **Sync** · Catchup · Revival"（同步域已于 2026-11-19 删除）。

建议 owner 在下一文档批顺手清理；**不阻断**本批提交。

## 整体结论

**可安全单独提交。**

依据：
1. 前序 4 个必须修项（architecture.svg 的 C4/C8、PRD:564、PROJECT.md:25、CLAUDE.md:83）经逐项复算全部由旧数/旧表述改为现值（85/9/138/48/21/135、core=66、dsh 退役表述），自相矛盾已消除。
2. 全部 10 个复核项结论均为「成立」，无「不成立」项。
3. 两道 CI 门禁 `generate_meta.py --check`、`harness_analyze.py --check` 均 exit 0，routers=85 / core_routers=66 与文档数字闭合。
4. 三 SVG XML 合法，可正常渲染。
5. 本批确为文档/资产/配置元数据整洁化，零可执行逻辑改动；B2 引擎批次完整隔离于 `stash@{0}`，工作树为纯 neat-freak 状态。

唯一遗留为两条 out-of-scope 示意性副标签（Skills/Sync），属建议清理、非阻断。

## 实施补记（实现侧，2026-11-28）

针对「附加观察」两条逐项核对真源后处置：

- **行 127 `Skills` → `Knowledge`（已修）**：技能域已 2026-11-19 删除，`ls backend/services | grep skill` / `ls backend/api | grep skill` 均无命中，确认 stale；改为现行知识域（子系统 02，与同行 ai_hub / Security Graph 一致）。
- **行 142 `Sync`（保留，复核为误判）**：`backend/scheduler/scheduler.py` 实测存在 `mitre_sync` / `cve_sync_to_security` / `security_entity_concept_sync` 等数据同步 job；此处 `Sync` 指数据同步 job，**非**已删除的跨端同步域，故保留。

修后复验：`architecture.svg` XML 合法；`generate_meta.py --check` 仍 exit 0（routers=85 / core=66）；全仓 `assets/readme/` 无 `99 Routers / 16 Gates / 155 Services / 56 Jobs / 133·134 migrations / 23 工具` 残留。复核「可安全单独提交」结论维持不变。
