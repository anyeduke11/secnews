# v0.11.0 B5 回改复验 R4 — api 层纪律与 MCP 启停链路（R2 问题项三态复核）

- 复核人：同 R2（无上下文只读 reviewer，视角不变）
- 基线：HEAD=34ce78d5（回改 commit，区间 e6863248..34ce78d5）
- 复核日期：2026-12-13
- 约束遵守：除本文件外未改任何仓库文件；探针 DB 重定向至 /tmp（活库仅只读 SELECT）

## 0. 回归总览（本轮实测）

| 套件 | 结果 |
|---|---|
| `test_fr18_mcp_tools.py`（8 用例）+ `test_api_layer_guard` + `test_large_file_guard` + `test_fr14_silent_pass` + `test_layering_guard` + `test_mcp_server` + `test_feature_flags` | **41 passed** |
| `ruff check backend/ scripts/` | exit 0 |
| `scripts/generate_meta.py --check` | OK（services 156 / mcp_tools 21 / 7 文档一致） |
| `npx vitest run MCPSettingsCard.test.tsx` | **13 passed** |
| `npx tsc --noEmit` | exit 0 |

## 1. R2 问题项三态判定

### P1-1（清单读面断链）→ **已修复**（但派生新发现 N1，见 §2）

- 新端点 `GET /api/settings/mcp/tools`（`backend/api/mcp_settings_api.py:68-108`，ungated core 区注册）。
- 独立实测①（默认配置，`HOTSPOT_FEATURE_GATES` 移除 → TOML `mcp=false` 生效，
  `register_routers` 全量注册 + TestClient，DB 连接重定向 /tmp 临时库）：
  - 路由面：`has /api/settings/mcp/tools: True | has /api/mcp/tools: False` —— ungated 可达确认。
  - 空表：`200 count=21 note="registry 未 seed — 返回代码清单…" server_enabled=True`，全 enabled ✓
  - 已 seed（21 行，wiki_write enabled=0）：`200 count=21 disabled_visible=['wiki_write'] note=None` ✓
- 前端：`getMCPTools` 切新端点（`intelligence.ts:158-166`）；`enabled` 初值 `true→null` 三态，
  徽章「状态未知」（warn）；`server_enabled` 优先、gated status 兜底（`MCPSettingsCard.tsx:84,110-117`）。
  新增 2 用例真实覆盖「gated status 404 仍随 server_enabled 不虚显」与「全端点失败→状态未知」，13 passed。
- 判定：读面链路在默认配置下闭环成立。

### P2-1（「当前 23」注释）→ **已修复**
- `backend/api/mcp.py:4/:59`、`backend/mcp_stdio_main.py:53` 均改 21；
  复验：`grep -rn "当前 23" backend frontend/src` → 空。

### P2-2（送审文档完成时态失实）→ **已修复**
- `FR18_SPLIT_REVIEW.md` §3 改为「**活库实测仍 23 行（含 dsh_analyze/dsh_session，2026-12-13 复跑确认）**；
  seed prune 收敛 21 要等下次**非锁定态**后端启动」，§4 复跑命令补「收敛前 config 口径为 23」提示。
  与本轮只读实测（`file:backend/hotspot.db?mode=ro` rows=23）一致，措辞诚实。

### P3-1（等长换序无守卫）→ **已修复**
- 新测试 `test_operation_ids_pair_with_mcp_tools_order`（`test_fr18_mcp_tools.py:128-152`）：
  真实 app OpenAPI 把 OPS[i] 解析为 (path, method)，与 MCP_TOOLS[i].fastapi_path/method 逐位比对，
  路径模板参数名归一化、method 严格。
- 独立实测②（进程内 monkeypatch，不落盘）：
  - 基线（gate 开）：PASS；
  - **人为换序 OPS[0]/[1] → 绊红**：`清单换序嫌疑: MCP_TOOLS[search_hotspots] 声明 /api/hotspots GET 但 op get_hotspot_api_hotspots__item_id__get 解析为 ('/api/hotspots/{item_id}'…`；
  - 双清单**同步**换序（配对仍正确）→ PASS（符合设计——守卫绊的是错位而非顺序本身）；恢复后 PASS。
- 回改说明中「首跑抓到两处真实漂移」与 diff 相符：`mcp_types.py` get_hotspot 路径 `{hotspot_id}→{item_id}`、
  add_favorite `/api/favorites→/api/favorites/by-hotspot`（MCP 入口路由，mcp_operations.py:22 注释佐证），
  当前全绿即两处修复与真实路由对齐的证据。

### P3-2（partial rows 无告警）→ **已修复**
- `mcp_registry_service.py:46-52` 增 `len(rows)!=len(tool_names)` warning。
- 独立实测：monkeypatch list_tools 返回 10 行（tools=21）→ 捕获日志
  `mcp registry partial: rows=10 != tools=21 (缺行工具按启用暴露)` ✓（fail-open 结果不变，仅补声）。

### P3-3（409 detail 被吞）→ **已修复**
- `MCPSettingsCard.tsx:169-173` catch 内 `getApiErrorMessage(err)` 透传（helper 在
  `lib/api.ts:33-45`，优先扁平 message、兼容 FastAPI detail 嵌套——409 信封 `{detail:{message}}` 可解析）；
  失败用例仍绿（toast 含「启停失败」）。

### 独立必查③（新端点 import 纪律）→ **合规，无违例**
- AST 同守卫口径复算：`mcp_settings_api.py` backend.repository import = **0**（逐行清单：
  config/version/feature_flag_service/api.mcp/api.mcp_config/api.mcp_types/services.mcp_registry_service）。
  新端点数据读取走 `mcp_config.list_mcp_tools_from_db`（api→api），repo 触点仍只有 mcp_config.py 的
  冻结值 2 处；`test_api_layer_guard`（4 用例含冻结绊线、SQL 直调、行数、死条目）与
  `test_layering_guard` 全绿。行数：mcp_settings_api 现 141 行 ≤150，未触豁免。

## 2. 新问题

### N1（P1 级，新发现——R2-P1-1 的镜像面：读面修好了，**暴露面**在默认配置仍缺 5 工具）

- 事实：MCP handler 路由 `mcp_adapters.router`（get_personal_profile、add_favorite 的
  by-hotspot 入口）与 `mcp_phase5_tools.kl_router`（kl_enqueue/kl_status/kl_retry）随
  `extensions.mcp`（默认 **false**）不注册（`_registry_flags.py:67-74`）。
  而 `build_mcp_server` 在同一 app 上按 21 个 operation_id 做 `include_operations`——
  fastapi-mcp 对不在 app 路由里的 id **静默丢弃**（`mcp_operations.py:3-6` 自述的失效模式）。
- 复现命令：

  ```bash
  .venv/bin/python3 - <<'PY'
  import os; os.environ.pop('HOTSPOT_FEATURE_GATES', None)
  from fastapi import FastAPI
  from backend.api import register_routers
  app = FastAPI(); register_routers(app)
  live = {op['operationId'] for pi in app.openapi()['paths'].values()
          for op in pi.values() if isinstance(op, dict) and op.get('operationId')}
  from backend.api.mcp_operations import MCP_TOOL_OPERATION_IDS as OPS
  print('resolvable:', len([o for o in OPS if o in live]), '/', len(OPS))
  print('missing:', [o for o in OPS if o not in live])
  PY
  ```

- 实际输出：`resolvable: 16 / 21`，missing = get_personal_profile / add_favorite(by-hotspot) /
  kl_enqueue / kl_status / kl_retry。
- 后果：默认出厂配置下真实 MCP 暴露面 = 16 tools，而新 ungated 卡片宣称 21 全启用
  （server_enabled=true）——「surfaced」的付费卖点数字在生产默认态不实。属存量问题（非本轮引入），
  但 FR-18 验收直接踩在上面；测试环境永远全开（conftest `HOTSPOT_FEATURE_GATES` setdefault mcp:true，
  autouse fixture 再强制全开），CI core-only job 的 env 也被 autouse fixture 覆盖，
  故新配对守卫与 resolve 守卫对这一态**双向失明**。
- 修复方向（供裁决）：(a) 把 mcp_adapters / mcp_phase5_tools 两 router 的注册从 extensions.mcp
  解绑（它们是 MCP 本体的 handler 依赖，不是「调试路由」——最语义正确）；(b) `build_mcp_server`
  启动时把 kept 与 app OpenAPI 实际可解析集求差，缺失即 `logger.error`（把静默丢弃变响）；
  (c) 卡片如实显示「启动期可解析 N/21」。建议 a+b。

### N2（P3 级，观察即可）：registry-first 在收敛前把 dsh_* 2 行也端给卡片

- 活库现 23 行 → 新端点重启前返回 `count=23`（含 dsh_analyze/dsh_session，enabled=1），
  卡片渲染 23 行；对这两行点开关 → PUT 404「unknown MCP tool」（name 不在 MCP_TOOLS），
  回滚+透传提示成立但用户困惑。非锁定态重启 seed prune 后自愈（§3 文档已如实声明时序）。
  可选加固：读面对 `list_mcp_tools_from_db` 结果按 MCP_TOOLS 名集过滤（一行）。

## 3. 结论

- R2 提出的 6 项：**P1-1/P2-1/P2-2/P3-1/P3-2/P3-3 全部修复成立**，本轮独立复算（换序绊线、
  partial 告警、ungated 端点默认态可达 + count=21、import 冻结 0、回归 41+13 passed、ruff/meta 绿）
  与回改声明一致；配对守卫首跑抓到 mcp_types 两处真实漂移的说法与 diff、现全绿状态相互印证。
- 新增：**N1 成立（P1，需处置或在收口口径中显式豁免）**——默认配置下 MCP 暴露面 16/21，
  卡片宣称与真实面矛盾，且现有测试体系对 gate-off 态失明；N2 入观察池（重启自愈，可选一行加固）。
- 判定：**修复轮通过，带一条 P1 新尾账（N1）**。

## 4. 复现命令索引

```bash
# ① ungated 可达 + count（见 §1 P1-1，探针要点）
# ② 换序绊线（见 §1 P3-1，进程内 monkeypatch）
# ③ repo-import 冻结（见 §1 必查③，AST 口径同守卫）
# N1 量化（见 §2，默认 gate resolvable 16/21）
# 回归: pytest 7 文件=41 passed · vitest 13 passed · tsc 0 · ruff 0 · generate_meta --check OK
```
