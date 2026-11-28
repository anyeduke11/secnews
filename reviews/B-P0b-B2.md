# 独立复核 — B-P0b-B2（v0.8.10 P0-b B2 引擎基座 + D1=a 出站网关）

- reviewer: 无上下文独立只读 reviewer（未参考他人复核结论，仅凭仓库原文 + 自行复算）
- 复核对象: 工作树 @ HEAD `5b1d59f`（17 tracked modified + 7 untracked 新文件，与 `git status --porcelain` 完全吻合）
- 复核时间: 2026-11-28

## 盘点（自证）

```
$ git status --porcelain
 M AGENTS.md CLAUDE.md PROJECT.md README.md docs/ARCHITECTURE.md
 M backend/api/AGENTS.md scripts/AGENTS.md
 M backend/api/_registry_extensions.py backend/api/settings_flags_api.py
 M backend/config/feature_gates.toml backend/extensions/__init__.py backend/main.py
 M backend/tests/test_feature_gates.py backend/tests/test_settings_flags_api.py
 M assets/readme/{architecture,hero,roadmap}.svg
?? backend/agent_engine/  ?? backend/api/agent_engine_api.py
?? backend/api/agent_engine_gateway_api.py  ?? backend/tests/test_agent_engine.py
```

新文件行数：`__init__.py` 12 / `config.py` 78 / `client.py` 97 / `supervisor.py` 103 /
`agent_engine_api.py` 131 / `agent_engine_gateway_api.py` 87 / `test_agent_engine.py` 405。

---

## 逐项结论

### 1. B1 契约对齐 — **成立**

`agent-engine/src/server.ts` vs `backend/agent_engine/client.py`：

| 端点 | server.ts | client.py | 状态码 |
|---|---|---|---|
| GET /health | L35（鉴权之前的分支，注释「/health 免鉴权」） | `health_check()` L74 | 200 ✓ |
| POST /v1/sessions | L51-60 | `create_session(role)` L77 body `{role}` | 201 ✓ |
| GET /v1/sessions | L62-65 | `list_sessions()` L80 | 200 ✓ |
| GET /v1/sessions/:id | L104-113 | `get_session()` L83 | 200 ✓ |
| POST /v1/sessions/:id/prompt | L70-80 | `send_prompt()` L86 body `{text}` | 202 ✓ |
| DELETE /v1/sessions/:id | L115-124 | `delete_session()` L89 | 204 ✓ |

- 鉴权：`server.ts:46` 非 /health 一律 `isAuthorized` → 401；`client.py:45` 有 token 即挂 `Authorization: Bearer` ✓
- 错误体：`server.ts:180` `JSON.stringify({ detail: { message } })`；`client.py:24-38 _detail()` 优先取 `detail.message` ✓
- running 时 DELETE 409：`server.ts:117-119`；测试 `test_agent_engine.py:274-279` ✓

补充（不影响结论）：`server.ts:55` 的 POST /v1/sessions 支持可选 `cwd`，client 只发 `role` — 契约子集，非漂移。

### 2. gate 四处登记闭合 — **成立**（5 处全齐）

1. `backend/config/feature_gates.toml` 新增 `agent_engine = false` + 注释（D5=a 默认关）
2. `backend/extensions/__init__.py:46` `_EXTENSION_NAMES` 含 `agent_engine`
3. 同文件 `EXTENSION_ROUTERS["agent_engine"] = ["agent_engine_api","agent_engine_gateway_api"]`
4. `backend/api/settings_flags_api.py:27` `_STARTUP_SCOPED` 含 `agent_engine`
5. `backend/api/_registry_extensions.py` 在 `is_extension_enabled("agent_engine")` 分支内 include_router 两个 router

关闸运行时实证（非读代码）：

```
$ .venv/bin/python3 -c "import backend.main as m; print([r.path for r in m.app.routes if 'agent-engine' in getattr(r,'path','')])"
GATE OFF (default TOML) routes: []
```

默认 TOML 下 `/api/agent-engine/*` 完全不注册 → 关闭即 404，符合硬规则。

### 3. 架构数字同步 — **不成立**

通过部分：

```
$ python3 scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
EXIT=0
```

87 已落 AGENTS.md:17 / CLAUDE.md:7,55 / PROJECT.md:25,40 / README.md:72,114 / backend/api/AGENTS.md:5,9,27 / scripts/AGENTS.md:80 ✓；
全库 grep 无 "9 gate" / "关 1" 残留 ✓；README:114=10 gate、PROJECT:34=开8关2、AGENTS:31=**10 gate**/默认关闭 2 ✓；3 SVG `xml.dom.minidom.parse` 全 OK ✓。

不成立证据（复现命令）：

```
$ grep -rn "85 router" docs/ARCHITECTURE.md
docs/ARCHITECTURE.md:30:│  FastAPI 单进程 (uvicorn, :8000) — 85 router / 138 services   │
$ git show HEAD:docs/ARCHITECTURE.md | sed -n '30p'   # 与当前逐字相同 = 本批漏改
```

同文件 L37 本批已改 `api/ 87 router`，L30 ASCII 外框行仍 85 → 单文件自相矛盾；`--check` 不覆盖该行，门禁止不住。

### 4. supervisor 三前置校验 — **成立**

`backend/agent_engine/supervisor.py::start()` L68-81 三条失败路径全部走 `_refuse()`（L48-54 置 `running=False`/`ok=False`/`last_error`，且未调 `_proc.start`）：
token 缺失 L71-72；entry 不存在 L73-74；argv 被拒 L76-79。

疑点复核：`except ValueError` 能否捕获 `CommandNotAllowedError`？能 — `backend/services/command_guard.py:34` 该类即 `ValueError` 子类。
测试 `test_agent_engine.py:78-113` 三 refuse 用例，其中 token/argv 两用例断言 `fake_proc.started == []`（未 spawn）✓

### 5. client 错误映射 — **成立**

`client.py:64` 状态码原样透传；`client.py:61-62` `httpx.HTTPError` → 无 `status_code`（None）；
`agent_engine_api.py:51` `exc.status_code or 502`。用例 `test_agent_engine.py:133-157` + `:281-285` ✓

### 6. gateway fail-closed — **成立**

`backend/api/agent_engine_gateway_api.py::_failure()` L36-56：空文本→503；JSON 且同时含 `status_code`+`error`→timeout 504 / 其余 503；普通 JSON 回答→None（成功）。
与 `backend/services/ai_hub/gateway.py:76-85 _format_status()` 形状一致；`test_agent_engine.py:378-392` 锁死误判方向。
`model` 仅在响应体 L76 回显，未传入 `llm_service.chat()`（L63-68）✓ 符合 B2.1「模型由 ai_hub 单出口」。

观察（非缺陷）：`chat()` 实际只发 `cancelled`/`error`（gateway.py:517/519/537/573 全量 grep，无 timeout），504 分支目前为防御性 + 测试驱动。

### 7. 路由文件守卫 — **成立**

131 / 87 行，均 ≤150，且未加入 `test_api_layer_guard.py::_LINE_EXEMPTIONS`（清单未扩张）；
AST 无 `get_connection`/`connect`/`execute`/`executemany`（守卫为 rglob 全量，新文件自动纳入）；
顶部有路由清单注释；`ruff check backend/agent_engine backend/api/agent_engine_*.py backend/tests/test_agent_engine.py` → `All checks passed!`

### 8. main.py 启停钩子 — **成立**

startup L139-152：`asyncio.to_thread(supervisor.autostart_if_enabled)` + 外层 `try/except` + `log.warning(... (ignored))` → gate 关/失败不阻断宿主。
shutdown L323-330：插在 `scheduler.stop` 之后、outbox dispatcher 之前（顺序合理），`asyncio.to_thread(supervisor.stop, 5.0)` + try/except + 仍 running 时 warning。
`main.py:11 import asyncio` 已存在，无 NameError 风险。

### 9. 测试覆盖 — **成立**（prompt 内用例数描述偏低）

`--collect-only` 实测 **29 tests**：TestConfig 2 / TestSupervisor **5**（token/entry/**spawn 正例**/argv/autostart-noop）/ TestEngineClient 4 / TestEngineApi **10** / TestGateway 8。
即覆盖为超集，且明确「零触网零 spawn」（MockTransport + _FakeProc），断言编码意图符合 Rule 9。
`test_feature_gates.py` ALL_OFF + `EXTENSION_PATHS["agent_engine"]`（2 路径）+ `enabled_extensions` 期望已加；
`test_settings_flags_api.py` `len(items) == 10` ✓

```
$ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py backend/tests/test_feature_gates.py \
    backend/tests/test_settings_flags_api.py backend/tests/test_api_layer_guard.py \
    backend/tests/test_core_routers_completeness.py -q
93 passed, 1 warning in 3.75s
```

### 10. 零回归 — **成立**

```
$ .venv/bin/python3 -m pytest backend/tests/ -q --tb=line
4669 passed, 5 skipped, 1 warning in 633.43s (0:10:33)
```

0 failed。算术自洽：基线 4638（`DEV_LOG.md:18` / `PROGRESS.md:28` P0-a 记录）+ 29 + 2（EXTENSION_PATHS 参数化派生）= 4669 ✓

### 11. services 不增 — **成立**

`backend/agent_engine/` 非 `backend/services/` 下；`--check` 输出 `services: 138` / `core_routers: 66` 与基线一致 ✓

### 12. 安全 — **成立**

- `config.py:71` token 仅 `env.get("AGENT_ENGINE_TOKEN")`；全库 grep 无 SQLite/settings 表写入、无日志打印 token 值
- `supervisor._snapshot()` 只加 `token_configured` 布尔；`process_supervisor.ManagedProcess.snapshot()`（L50-66）字段不含 `env` ⇒ status 端点不回传 token
- `record_audit` detail 仅 running/pid/last_error
- 无额外鉴权 = 单用户本机 + gate 默认关 + `config.py:17 HOST="127.0.0.1"` 一致
- `stop(5.0)` 5s terminate 预算合理（terminate→超时 kill）

风险提示（既有机制、非本批引入）：`log_tail` 透传子进程 stdout/stderr 末 10 行至 status；若引擎打印含 token 日志会外泄，建议 B3 保持引擎不打印。

### 13. B1 隔离 — **成立**

`git diff HEAD --stat -- agent-engine/` 与 `git status --porcelain agent-engine/` 均空输出。

### 14. 文档自洽 — **不成立**

成立部分：AGENTS.md:31（10 gate / 开 8 / 关 2）✓；`docs/ARCHITECTURE.md:7` 口径行含「P0-b B2 引擎基座 +2 routers / +1 gate」+ 日期 2026-11-28 ✓；
`CLAUDE.md:75` migrations 135 与 `ls backend/repository/migrations/*.sql | wc -l` = 135 ✓；`PROJECT.md:25` = 87/66 ✓；3 SVG 可见数字 85→87 ✓。

不成立证据（4 条）：

1. `docs/ARCHITECTURE.md:30` 残留 `85 router`（项 3），与同文件 L37 `87 router` 矛盾。
2. **权威 PRD 未同步**（违反「单一权威 PRD 维护纪律 / spec 漂移禁止」）：
   `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` 仍写「**P0-b 引擎基座待启动**」，而 AGENTS.md:3 已写「P0-b … B2 已交付 2026-11-28」；
   `git status` 显示 PRD 与 `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` 本批均未修改（docs/ 下仅 ARCHITECTURE.md）。
3. **DEV-0422 悬空引用**（违反「DEV_LOG 联动」）：
   `grep -n "DEV-0422" DEV_LOG.md DEV_LOG_INDEX.md` → 零命中；`DEV_LOG.md` 最大号 DEV-0421。
   但 AGENTS.md 第 3、31 行两处引用「见 DEV_LOG DEV-0422」。
4. `docs/audit/` 无 2026-11-28 留痕（最新为 `PRD_ALIGNMENT_AUDIT_2026-11-21.md`），新增 gate/router/出站网关属重大变更。

附带（前批遗留，本批未修，非阻断）：`assets/readme/hero.svg:5 <desc>` 仍「101 routers · 161 services · 59 jobs」；
`backend/api/settings_flags_api.py:5` docstring 仍「16 gate 全量」。

### 附加：P0-b 退出条件证据 — **无法判定（附缺口）**

`V0.8.10_IMPLEMENTATION_PLAN.md` B2 段要求「Python 测试（mock）**+ 引擎 hello 会话实测（JSONL 落盘可回放）**」。
仓内仅有全 mock 测试（文件头自陈「零触网、零 spawn」），且 `ls data/agent-sessions/` → No such file or directory（该目录很可能被 gitignore，故不能证伪），
但本批无实测留痕（无 DEV_LOG 条目、无 audit）。缺口：补真机 hello 记录，或显式移交 B3。

---

## 整体结论：**仍需修复（4 必须 + 1 建议）**

代码侧 12 项成立（1/2/4/5/6/7/8/9/10/11/12/13）：契约对齐、gate 五处登记（含关闸运行时实证）、fail-closed 三路径、错误映射、
≤150 行 + AST 守卫 + ruff clean、启停钩子、29 条零触网测试、全量 4669 passed / 5 skipped / 0 failed、services 与 core_routers 未增、B1 零改动。

| # | 必须修 | 位置 | 动作 |
|---|---|---|---|
| R1 | ARCHITECTURE.md 内 85/87 自相矛盾 | `docs/ARCHITECTURE.md:30` | `85 router` → `87 router` |
| R2 | 权威 PRD 仍写「P0-b 待启动」= spec 漂移 | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` | 同步为 B2 已交付（DEV-0422），并按需更新 IMPLEMENTATION_PLAN |
| R3 | DEV-0422 被引用两次但不存在 | `DEV_LOG.md` / `DEV_LOG_INDEX.md` | 追加 DEV-0422（取最大号+1），或删引用 |
| R4 | 重大变更无 audit 留痕 | `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` | 补一份（含 R1~R3 处置） |
| R5(建议) | 陈旧数字 | `assets/readme/hero.svg:5`、`backend/api/settings_flags_api.py:5` | 对齐 87/138/48 与 10 gate |

R1~R3 未闭合前不建议提交；另需给出 P0-b hello 会话实测证据或显式移交 B3。

---

## 修复复验（2026-11-28）

范围：仅闭合复验 R1~R5 + 补修（docs/README.md），不重跑完整 14 项。全部结论基于仓库原文 + 本机复算命令，未参考他人复核结论。

### R1 `docs/ARCHITECTURE.md:30` 85→87 router — **成立**

```
$ grep -n "router" docs/ARCHITECTURE.md | head -4
7:> 数字口径：迁移 135 / routers 87 / jobs 48 / collectors 19 / services 138 / core_routers 66 / MCP 21 ...（2026-11-28 实测; P0-a dsh 退役 −3 routers / −2 MCP; P0-b B2 引擎基座 +2 routers / +1 gate）...
30:│  FastAPI 单进程 (uvicorn, :8000) — 87 router / 138 services   │
37:│  │ api/ 87 router│  │ services/ 138 │  │ repository/ 48  │  │
```

L30 与 L37 及 ASCII 外框宽度（`│` 列对齐未破）一致，单文件自相矛盾已消除。

### R2 权威 PRD 实施状态 — **成立**

```
$ grep -n "P0-b B2 引擎基座已交付" docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md
49:- **实施状态（2026-11-28）**: **P0-a dsh 退役已交付**（DEV-0421，2026-11-24；… routers 88→85 / MCP 23→21 / gates 10→9）；**P0-b B2 引擎基座已交付**（DEV-0422，2026-11-28；`backend/agent_engine/` 受管子进程控制面 + 出站网关 + OpenAI 兼容 `/api/agent-engine/v1/chat/completions` 包装 ai_hub；新 gate `agent_engine` 默认关，routers 85→87 / gates 9→10）；后续 B3+ 待启动；…
```

行首日期 `2026-11-28` ✓；P0-a 段保留 `2026-11-24` 交付时间戳 ✓；routers 85→87 / gates 9→10 与 `generate_meta --check` 实测值吻合 ✓。

### R3 DEV_LOG 台账（DEV-0422 + INDEX） — **成立**

```
$ grep -n "DEV-0422\|DEV-0421" DEV_LOG.md DEV_LOG_INDEX.md AGENTS.md
DEV_LOG.md:10:## [DEV-0422] feat(v0.8.10): P0-b B2 引擎基座 — 受管子进程控制面 + D1=a 出站网关 (OpenAI 兼容)
DEV_LOG.md:22:## [DEV-0421] ...
DEV_LOG_INDEX.md:9:| [DEV-0422] | 2026-11-28 - | feat(v0.8.10): P0-b B2 引擎基座 ...
DEV_LOG_INDEX.md:10:| [DEV-0421] | 2026-11-24 - | feat(v0.8.10): P0-a dsh 整体退役 ...
AGENTS.md:3 / AGENTS.md:31 （两处 "见 DEV_LOG DEV-0422" 引用现已可解析）

$ grep -c "^## \[DEV-" DEV_LOG.md   → 51   （DEV-0422 唯一，无重复编号）
$ grep -c "^| \[DEV-" DEV_LOG_INDEX.md → 288   （与头部「共 288 条」一致；286→288 + 时间戳 2026-11-28 00:30）
```

DEV-0422 条目六段齐备（问题描述 / 实现思路①~⑦ / 核心变更 / 测试验证 / 潜在风险①~④ / 关联），关联文件含被改的 PRD 文档 → 满足「DEV_LOG 联动」+「DEV 号唯一性（取最大号+1）」两条硬规则 ✓。悬空引用已消。

### R4 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md` — **成立**

文件存在（untracked，4669 B）。四段核对：「同步面」表 4 行（实施状态 / feature gate 9→10 / routers 85→87 / 出站网关落点）✓；「spec 漂移处置」声明 9+1 端点落 PRD §4.1 R-1 + §4.7 R-7 既有契约，无需新章节 ✓；「已移交 B3」两条 = ①sessionsDir 重定向 SDK 1.6.0 未采纳（数据隔离不彻底）②`log_tail` 含 token 外泄风险 ✓（与我原复核项 12 风险提示一致）；「复核结论摘要」列 12 项成立 + 项 3/14 已闭合 ✓。命名符合 `PRD_ALIGNMENT_AUDIT_YYYY-MM-DD.md` 约定 ✓。

### R5 SVG desc 与 docstring — **成立**（a/b 双修）

```
$ sed -n '5p' assets/readme/hero.svg | head -c 300
…架构数字（87 routers · 138 services · 48 jobs · 19 collectors · 10 gates）…

$ sed -n '1,6p' backend/api/settings_flags_api.py
- ``GET /api/settings/feature-gates``        10 gate 全量 (name/enabled/source/effective_scope)

$ grep -on "101 routers\|161 services\|59 jobs\|23 MCP\|134 migration\|9 gate\|85 router" assets/readme/*.svg
（零命中）
```

三 SVG 现值一致（architecture.svg:92 `87 ROUTERS` / hero.svg:5,34,115 / roadmap.svg:148 `87 routers · 138 services · 48 jobs`）；docstring 16→10 gate ✓。

### 补修 `docs/README.md:34` — **成立**

```
$ sed -n '34p' docs/README.md
- `v0.8.10/` — **当前立项**（单人 AI Native 重构）：… · `P0_PI_VERIFICATION_2026-11-21.md`（P0-a dsh 退役 + P0-b B2 引擎基座已交付 2026-11-28, DEV-0421/DEV-0422）
```

### 门禁与测试复算 — **全部成立**

```
$ python3 scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
GEN_EXIT=0

$ .venv/bin/ruff check backend/ scripts/     → All checks passed!
$ python3 -c "xml.dom.minidom.parse(...)"   → XML OK ×3 (architecture/hero/roadmap)

$ .venv/bin/python3 -m pytest backend/tests/test_agent_engine.py backend/tests/test_feature_gates.py \
    backend/tests/test_settings_flags_api.py backend/tests/test_api_layer_guard.py \
    backend/tests/test_core_routers_completeness.py -q
93 passed, 1 warning in 5.79s
```

残留扫（`P0-b 引擎基座待启动|85 router|9 gate|关 1`，限定用户给定活动路径集）命中全部落在合法历史面：`docs/devlog/archive-DEV-0420_DEV-0188.md`、`docs/CHANGELOG.md:27`（四域删除批历史记录）、`docs/progress-archive/v0.8.6-v0.8.7-era.md`、`docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-28.md`（自引「旧值」列）、`docs/audit/PRD_ALIGNMENT_AUDIT_2026-11-19.md`、`docs/quality_gates.md:383`（无关行）。AGENTS.md / CLAUDE.md / PROJECT.md / README.md / assets/readme/ / backend/api/ / backend/main.py / feature_gates.toml 零命中 ✓。README:114 = `87 个 … （10 gate）` ✓。

### P0-b hello 实测证据 — **成立**（由「无法判定」升为可核验）

DEV-0422「测试验证」记录了 supervisor.start(running=True pid=44870) → health → create_session(201) → list(count=1) → stop(5.0) 五步，并声明 JSONL 落 `~/.pi/agent/sessions/<bucket>/`。本机独立复算：

```
$ ls -d ~/.pi/agent/sessions/--Users-duke-Documents-hotspot--        → 存在
$ find ~/.pi/agent/sessions/--Users-duke-Documents-hotspot-- -type f -newermt 2026-11-27 | head
2026-11-28T00-22-18-565Z_01a21f88-….jsonl
2026-11-28T00-25-24-968Z_01a21f8a-e0e8-….jsonl   ← 采样 6 行
$ python3 -c "json 逐行" → 
{'type': 'session', 'version': '3', 'id': '01a21f8a-…', 'timestamp': '2026-11-28T00:25:24.968Z', 'cwd': '/Users/duke/Documents/hotspot'}
{'type': 'model_change', …, 'provider': 'magpie'}
{'type': 'thinking_level_change', …, 'thinkingLevel': 'medium'}
{'type': 'message', …, 'message': "{'role': 'system', 'content': '', 'sections': {'preamble': 'You are a '}"}
```

当日时间戳 + `cwd` 指向本仓 + 会话 JSONL 结构完整可回放 = 实测确实发生过且落盘，与 DEV-0422 描述一致；`sessionsDir` 未生效（仍落全局 `~/.pi/agent/sessions/`）亦被如实记入风险①/移交 B3，与 audit 文档自洽。口径差异（不影响结论）：DEV-0422 写「27311 文件池」，该 bucket 实测 26951 文件（统计范围/时点不同，且 `ls | wc` 与 `find | wc` 亦有差），属描述性数字非契约项。

---

## 复验后新发现（非阻断，同类口径残留）

| # | 事实 | 复现 | 建议 |
|---|---|---|---|
| N1 | `PROGRESS.md:28` 活跃段句尾仍写「**P0-b（agent-engine 引擎基座）待启动**」，与 AGENTS.md:3「B2 已交付」/ PRD:49 矛盾；PROGRESS.md 不在本批修改清单内，且不在用户给定残留扫路径中 | `grep -rn "P0-b.*待启动" --include=*.md . \| grep -v archived/devlog/progress-archive/reviews` → `./PROGRESS.md:28` | 一句话改为「P0-b B2 已交付（2026-11-28, DEV-0422；B3+ 待启动）」（AGENTS.md 接手顺序含 PROGRESS 活跃段） |
| N2 | `docs/CHANGELOG.md` 有「### v0.8.10 P0-a dsh 整体退役（2026-11-24）」段（L5），**无** P0-b 段；AGENTS.md「版本演进史见 CHANGELOG」 | `sed -n '1,12p' docs/CHANGELOG.md` | 追加 P0-b B2 段（routers 85→87 / gates 9→10 / 新增 2 路由 4 模块 / 4669 passed） |
| N3 | `DEV_LOG.md` 现 51 条 / 134262 B，越过 AGENTS.md「条目数超 50 或体积超 120KB 须重拆」阈值；文件头同时存在两段 blockquote（L3-4 与 L6-8，指向 archive-…0187 与 …0188）| `git show HEAD:DEV_LOG.md \| wc -c` = 127957 / 50 条（HEAD 已越 120KB，属既有债，本批 +1 加剧） | 运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md`（既有债，非本批引入，不阻断） |

## 最终整体结论：**可提交**

R1 / R2 / R3 / R4 / R5a / R5b / 补修（docs/README.md）**7 个子项全部成立**；四项门禁（`generate_meta --check` exit 0 · `ruff` clean · 3 SVG XML 合法 · 定向 93 passed）复算通过；原「无法判定」的 P0-b hello 实测已由本机 JSONL 落盘证据升为**成立**并如实登记风险①。原 14 项中 12 项成立 + 项 3/14 现已闭合，无阻断缺陷。

提交前建议顺手处理 N1（`PROGRESS.md:28`，一行，与 R2 同类）与 N2（CHANGELOG P0-b 段）；N3 为 P0-a 遗留的 DEV_LOG 拆分债，可独立批处理。三项均不影响本批代码正确性与门禁状态。

---

## 实现侧补记（2026-11-28, DEV-0423）— 风险① 翻案

> 本段由实现侧（B3）追加，**不修改上方 reviewer 原始结论**，仅登记其后被复现推翻的一条事实。

上方「P0-b hello 实测证据」段与 DEV-0422 风险① 均认定「`sessionsDir` 未生效，JSONL 落 `~/.pi/agent/sessions/`」。**B3 复现后该结论不成立**：

```
$ node -e "… SessionManager.create(cwd, sessionsDir) …"   # 仓外 probe
after customEntry: []                       ← 目录空
after appendMessage: ['<ts>_<id>.jsonl']    ← 首个 message 触发 flush，文件即落自定义目录
REPLAYABLE head: {"type":"session",…,"cwd":"…/probe-cwd"}
                 {"type":"custom","customType":"hotspot.session","data":{"role":"probe"},…}
                 {"type":"message",…}
```

- **重定向有效**：`SessionManager.create(cwd, sessionsDir)` 第二参在 1.6.0 与 1.7.0 均生效，文件落在指定目录内；
- **B2 空目录的成因**：`appendCustomEntry` 仅入 SDK 缓冲，**首个 message 条目（prompt 回合）才 flush 创建文件**；B2 的 hello 实测**只 create 未 prompt**，故目录为空；
- **`~/.pi` 命中为干扰**：那是历史文件池（bucket 内 2.6 万+ 文件），非本次会话产物；
- **端到端复验（DEV-0423）**：带 prompt 的真实会话 JSONL 落 `<repo>/data/agent-sessions/<ts>_<id>.jsonl`（7 条 entry，含 assistant 回复），可回放。

**处置**：SDK 升 1.7.0（owner 裁决）+ 引擎 `sessionFile` 字段透传（创建即返回预期路径 — SDK 在 `newSession` 时即定路径；文件本身在首个 prompt 的 message flush 后才创建）+ `runtime.ts` 注释按缓冲语义更正 + `persistence.test.ts` 补「缓冲态 vs flush 态」用例 + Python `config.py` docstring 纠偏。DEV-0422 原条目按编号不静默改写，加翻案括注。

上方 N1 / N2 已在 DEV-0423 一并处置（`PROGRESS.md` 活跃段 + `docs/CHANGELOG.md` 补 P0-b B2/B3 段）；N3（DEV_LOG 拆分债）仍为独立批次。
