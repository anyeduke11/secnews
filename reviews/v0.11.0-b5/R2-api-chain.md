# v0.11.0 B5 独立复核 R2 — api 层纪律与 MCP 启停链路端到端正确性

- 复核人：无上下文只读 reviewer（本文件唯一产物，未改任何仓库文件；活库仅 SELECT/PRAGMA 只读探针）
- 基线：HEAD=e6863248，区间 8b338791..HEAD
- 复核日期：2026-12-13
- 环境：.venv/bin/python3 · ruff 0.16.3（.venv/bin/ruff）· node/npx

## ① 可复现问题清单（按严重度排序）

### P1-1 FR-18 启停链路的工具清单数据源仍受 `extensions.mcp` gate 管辖，默认配置下整张卡不可用（链路断裂）

- 位置：
  - `backend/api/_registry_flags.py:67-68`（`if is_extension_enabled("mcp"): app.include_router(mcp.router)`）
  - `backend/config/feature_gates.toml:6`（`mcp = false`，注释自述「只控制 /api/mcp/* 调试路由」）
  - `backend/api/mcp.py:57-70`（`GET /api/mcp/tools` 在被 gate 的 router 内）
  - `frontend/src/api/settings/intelligence.ts:154-160`（`getMCPStatus`→`/api/mcp/status`、`getMCPTools`→`/api/mcp/tools`）
  - `frontend/src/components/settings/MCPSettingsCard.tsx:85,104-114`（两请求失败 `.catch(() => null)` 静默；`enabled` 初始硬编码 `true`）
- 复现命令：

  ```bash
  .venv/bin/python3 - <<'PY'
  import os; os.environ.pop('HOTSPOT_FEATURE_GATES', None)
  from fastapi import FastAPI
  from backend.api import register_routers
  app = FastAPI(); register_routers(app)
  paths=[]
  def walk(rs):
      for r in rs:
          p=getattr(r,'path',None)
          if p: paths.append(p)
          o=getattr(r,'original_router',None)
          if o is not None: walk(o.routes)
  walk(app.routes)
  m=sorted({p for p in paths if 'mcp' in p.lower()})
  print(m)
  print('has /api/mcp/tools:', '/api/mcp/tools' in m)
  PY
  ```

- 实际输出摘录：

  ```
  DEFAULT: mcp paths = ['/api/settings/mcp/config', '/api/settings/mcp/enabled',
                        '/api/settings/mcp/tools/{tool_name}/enabled']
  has /api/mcp/tools: False
  ```

- 判定：**成立**。默认出厂配置（TOML `mcp=false`）下，MCP 卡片的清单与状态两个 GET 端点未注册，
  `MCPSettingsCard` 拿到 `tools=[]` → 渲染「工具清单 · 0」、行级 switch 一个都不出现；且
  status 404 时 `enabled` 保持初始值 `true`，徽章显示「已启用」而实际什么都没加载——「已启用 + 0 工具」
  是误导性状态。PUT 启停端点本身 ungated 可达，但没有清单就没有可点的开关，FR-18 的
  「/settings MCP 卡 21 tools 清单+启停」（`docs/v0.11.0/V0.11.0_PRD.md:253`）在默认配置不可达，
  需先在 feature-gates 管理面开 `mcp` 闸并重启（该端点 note 已如实声明「路由注册…需重启后端」，
  `backend/api/settings_flags_api.py:79`）。链路不是写错，是**前置 gate 未在卡片文案中声明**：
  卡片副标题只说「启停变更重启后生效」，未说「清单本身需要 extensions.mcp 开启」。
  PRD FR-18 的「MCP 21 tools 已存在默认开」指 server 本体（`feature_mcp` 默认 true），但清单展示面
  挂在默认关的调试路由上，双开关契约把产品面劈成了两半。
- 修复方向（供实现侧参考，不代改）：卡片数据源迁 ungated 路由（如 `/api/settings/mcp/tools`），
  或在 `MCPSettingsCard` 对 404 给出「需先在能力开关启用 mcp 调试路由并重启」的如实引导；
  `enabled` 初始态改为 `null`（未知）而非 `true`。

### P2-1 `backend/api/mcp.py` 两处注释仍声称「当前 23」，与本批 21 口径直接冲突

- 位置：`backend/api/mcp.py:4`、`backend/api/mcp.py:59`
- 复现命令：`grep -n "当前 23" backend/api/mcp.py`
- 实际输出摘录：

  ```
  4:- GET  /api/mcp/tools                列出全部 tool 元数据 (数量以 MCP_TOOLS 为准, 当前 23)
  59:    """列出全部 tool 的元数据 (数量以 MCP_TOOLS 为准, 当前 23) (name / ...)。"""
  ```

- 判定：**成立**。`MCP_TOOLS` 实测 21（14 读 + 7 写，见 ②），seed prune 正是为收敛「23 行 vs 21 清单」
  而加（`mcp_tool_registry_repo.py:74-75` 自述先例）。V0.11.0_PLAN FR-18 验收明确要求
  「注释与 `MCP_TOOLS` 同源」（`docs/v0.11.0/V0.11.0_PLAN.md:58`），这两行是唯一未跟上的同源注释。
  generate_meta 门禁只反推 `mcp_tools` 数字（受管文档已全为 21），不覆盖源码 docstring，属守卫盲区。

### P2-2 活库 registry 实测仍 23 行，FR18_SPLIT_REVIEW「已由 seed prune 自动收敛」与现值不符（收敛只在未来重启后发生）

- 位置：`docs/v0.11.0/FR18_SPLIT_REVIEW.md:56-57`；`backend/main.py:125-127`（seed/prune 仅在 lifespan 执行）
- 复现命令：

  ```bash
  .venv/bin/python3 - <<'PY'
  import sqlite3
  con = sqlite3.connect("file:backend/hotspot.db?mode=ro", uri=True)
  print(len(con.execute("SELECT name FROM mcp_tool_registry").fetchall()))
  print([r[0] for r in con.execute(
      "SELECT name FROM mcp_tool_registry WHERE name LIKE 'dsh_%'")])
  PY
  ```

- 实际输出摘录：

  ```
  23
  ['dsh_analyze', 'dsh_session']
  ```

- 判定：**成立（时效性漂移，非代码 bug）**。prune 逻辑本身正确（test_seed_prunes_stale_on_startup 钉死），
  但送审文档用完成时态描述一个「重启后才发生」的状态；B5 收口若以 HEAD 不重启的活库为验收现场，
  `/api/mcp/tools` 会返回 23 行与「21 tools」宣称矛盾。建议文档措辞改「下次启动后收敛」，
  或收口前重启一次后端留痕。

### P3-1 双清单的**逐位配对**无机械守卫，错位只能靠注释人工核对

- 位置：`backend/services/mcp_registry_service.py:49-51`（`zip(tool_names, ids, strict=True)` 依赖顺序）；
  `backend/api/mcp_operations.py:14-42`（顺序即契约，仅行内注释标注）
- 复现/分析命令：

  ```bash
  .venv/bin/python3 -c "
  from backend.api.mcp_types import MCP_TOOLS
  from backend.api.mcp_operations import MCP_TOOL_OPERATION_IDS as O
  print(len(MCP_TOOLS), len(O))"
  grep -rn "MCP_TOOL_OPERATION_IDS" backend/tests/ | cut -d: -f1 | sort -u
  ```

- 实测：两清单当前 21/21 逐位对齐（我按 mcp_operations 注释声称的 handler 名逐一对照，21 对全部吻合）。
  既有测试覆盖：**长度**错位可被 `test_fr18_mcp_tools.py::test_enabled_operation_ids_filters_and_failopens`
  间接绊住（关第 1 个后期望 len=20，错位时全集=21 直接红）；但**等长换序**（如在 MCP_TOOLS 中部插入新工具
  而 OPS 对应条目加在尾部）无任何测试会红——`test_mcp_server.py:104` 只验 operation_id 在 OpenAPI
  可解析，不验位置；`test_new_read_tools_bound_to_real_routes` 只覆盖 4 个工具且只验 path/method。
  后果：启停会静默关错工具。
- 判定：**成立（低概率高后果，建议补守卫）**。MCP_TOOLS 条目自带 `fastapi_path`+`method`
  （`mcp_types.py:50-62`），一个「按 index 对 spec[paths][tool.path][tool.method].operationId == OPS[i]」
  的全量对齐测试可机械钉死配对，成本约 20 行。
- 备注：即便错位，`enabled_operation_ids` 行为与注释声称一致——实测长度错位时返回全集并
  warning「清单错位, 保守全集」（见 ② 探针 C），**不会**静默过滤出错误子集；风险仅在等长换序。

### P3-2 registry 部分行缺失时，disabled 状态被**无声**吞掉（fail-open 语义的边界内，但零告警）

- 位置：`backend/services/mcp_registry_service.py:44-52`
- 复现命令：monkeypatch `list_tools` 返回 10 行（全 enabled，含 `wiki_write` 行缺失且库中该 tool 已停用）：

  ```python
  # 探针（内存态，详见复核过程记录）
  partial = [Row(name=n, enabled=1) for n in names[:10]]
  # 期望：wiki_write 的 op 因行缺失被当作未停用 → 全集暴露
  ```

- 实际输出摘录：`F partial-rows(disabled row missing): wiki_write op present? -> True`
- 判定：**成立但属设计口径内**。docstring 明言「fail-open 全集」优先（D6/FR-18），行缺失按未停用处理
  方向正确；问题是**无任何 warning 日志**提示「rows 数 != len(tool_names)，可能有停用状态被吞」。
  对写类工具（wiki_write/update_knowledge_item）这是静默扩大攻击面。建议 rows 非空且
  `len(rows) != len(tool_names)` 时加一条 warning（一行改动，不改变 fail-open 结果）。
  同类小项：stale 清单外 disabled 行不影响 kept（探针 G 实测正确），但日志计数会把它算进
  「N tool(s) disabled via registry」——纯文案噪音。

### P3-3 双 PUT 端点的失败语义在前端丢失后端 detail（不阻塞）

- 位置：`backend/api/mcp_settings_api.py:87-89`（409 detail：「registry 未 seed…重启后自动补齐」）
  vs `frontend/src/components/settings/MCPSettingsCard.tsx:162-165`（toast 固定「启停失败, 已回滚」）
- 判定：**成立（体验项）**。回滚本身正确（见 ② 前端测试 11 passed）；仅提示语不区分 404/409/5xx，
  用户无从得知「重启后自动补齐」这条出路。apiFetch 已抛 `ApiError(status, msg)`（`lib/api.ts:100`），
  toast 可直接消费 `err.message`。

### P3-4 并发连点两个不同工具的乐观更新回滚基线可能过期（边缘，观察池）

- 位置：`MCPSettingsCard.tsx:154-171`。`busyTool` 只禁用当前行；A 在飞时 B 回滚恢复的是 B 点击瞬间的
  `prev`（含 A 的乐观值），若随后 A 失败再回滚、B 又成功，会出现短暂 UI≠DB。概率低（PUT 毫秒级本地
  回环），不单独成问题，登记观察。

## ② 关键数字独立复算 vs 文档记录

| 量 | 文档/注释记录 | 本轮独立实测 | 一致性 |
|---|---|---|---|
| MCP_TOOLS / MCP_TOOL_OPERATION_IDS | 21 / 21 | `len()` 双读 = 21 / 21，注释声称的 handler 配对 21/21 逐位吻合 | ✅（换序风险见 P3-1） |
| 读/写分类 | 14 读 + 7 写 | mcp_types.py category 统计 = 14/7 | ✅ |
| services 数 | CLAUDE.md:26 / ARCHITECTURE.md:7 = **156** | generate_meta 口径复算：`backend/services/*.py` 157 文件 − `__init__.py` = **156** | ✅（注：会话快照里 CLAUDE.md 旧值 155，磁盘现值已是 156，无漂移） |
| jobs/collectors/routers/core_routers/migrations/mcp_tools | 58/19/86/76/167/21 | `scripts/generate_meta.py --check` → `OK: ARCHITECTURE.md matches code`，exit 0（7/7 文档一致） | ✅ |
| 活库 registry 行数 | FR18_SPLIT_REVIEW:56「registry 实测 21 行」 | **23**（dsh_analyze/dsh_session 仍在，待重启收敛） | ❌ 见 P2-2 |
| backend 非测试 `# noqa: S110` 条数 | FR-14「65 处」（PROGRESS.md:16） | grep = **65**；ruff 去 S110 模拟绊线 = **65 条 RUF100**（一一对应） | ✅ |
| 后端受影响测试 | — | `test_fr18_mcp_tools(5) + test_api_layer_guard(4) + test_large_file_guard(3) + test_fr14_silent_pass(3)` = **15 passed**；`test_layering_guard + test_mcp_server` = **10 passed** | ✅ |
| 前端 | FR18_SPLIT_REVIEW:74「11 passed」 | `npx vitest run MCPSettingsCard.test.tsx` = **11 passed**；`npx tsc --noEmit` exit 0 | ✅ |
| S110 三件套 | PRD FR-14① | `ruff check backend/ scripts/` exit 0；`--select S110` exit 0；去 S110 → 65 RUF100 / 加回 S110 → 0（反向绊线双向验证） | ✅ |
| api→repo import 冻结 | `_REPO_IMPORT_FREEZE[mcp_config.py]=2` | AST 同口径复算：`mcp_config.py:132,164` = 2 处；`mcp_settings_api.py` = 0 处（未入清单，正确） | ✅ |
| fail-open 四态 | service docstring 声明 | monkeypatch 探针：空表→全集21 ✅；list_tools 抛异常→全集21+warning ✅；长度错位→全集21+warning ✅；全 enabled→全集21 ✅；关 2 个（index 3/13）→ 精准移除 `list_items_api_knowledge_items_get`/`wiki_write_api_wiki_write_post` ✅ | ✅（部分行缺失无告警见 P3-2） |

## ③ 结论与理由

**总体判定：核心链路代码面成立，「surfaced」声明不成立（默认配置下 UI 不可达）。**

1. **成立** — 双清单对齐、fail-open 四态语义、`enabled_operation_ids` 过滤精准性、
   启停端点 404/409/note、PUT 即时写库 + 启动期过滤的时序声明（后端 note、UI 副标题、
   switch title 三处口径一致）、前端乐观更新回滚（含 apiFetch 抛错前提）、`encodeURIComponent`、
   api 层纪律（mcp_config repo import=冻结值 2；mcp_settings_api 0；SQL 零直调；api→service→repo
   方向正确）、service 不 import api（`test_layering_guard` 机械守卫在位且绿）、
   S110 三件套（select 在位 / 清零实测 / RUF100 反向绊线双向验证 / 65 计数吻合 /
   抽检 5 处 noqa 原因全部真实：observability 日志防递归、settings provider 兜底、
   store 30s liveness、extract 非关键回写、retry_policy——末条原因为 coverage pragma 措辞偏弱但语义成立，
   无拿 noqa 掩盖真 bug）、架构数字（156/21/65 全部独立复算一致，generate_meta --check 绿）。
2. **不成立** — FR-18「MCP 产品化 surfaced」在**默认出厂配置**下不成立：清单数据源
   `/api/mcp/tools`、`/api/mcp/status` 挂默认关的 `extensions.mcp` 调试路由（P1-1，实测 404），
   卡片渲染空清单且徽章虚显「已启用」；PRD「默认开」话辞与双开关现实不符，卡片文案未声明前置。
3. **成立（时效性）** — 活库 23 行 vs 文档「已收敛 21」（P2-2）：prune 逻辑与测试正确，
   但送审文档把「重启后才发生」写成完成时态，B5 收口现场复跑会打脸。
4. **不成立→已排除** — 「清单错位时 enabled_operation_ids 是否如注释所说返回全集」：实测属实
   （warning + 全集），注释声称可信；唯等长换序无守卫（P3-1）属加固候选而非现状缺陷。

**复核建议（送实现侧裁决）**：P1-1 必须处置（迁 ungated 面或补如实引导，二者择一）才能宣称
FR-18 surfaced 收口；P2-1/P2-2 为同源注释/文档措辞修订，随收口 commit 一并做；
P3-1 补一个 ≤20 行全量对齐守卫；P3-2 加一行 partial warning；P3-3 toast 透传后端 detail。

## 附：本轮未覆盖/无法判定项

- 真实重启后 seed→prune→build 的进程级 e2e（复核约束不改活库/不启停服务），以代码路径 +
  lifespan 顺序（main.py:125-127 seed 先于 build）+ 单测间接判定为成立。
- `paid_locked()` 对 seed 的跳过（main.py:125）对启停链的影响属 B4 许可面，超出本视角。
- FastApiMCP `include_operations` 对不存在 id 的静默丢弃行为（fastapi-mcp 第三方内部），
  未做版本内核实测，依赖 `test_operation_ids_resolve_in_openapi` 兜底——该测试本轮绿。
