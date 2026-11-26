# B-P0b-B1 独立复核报告

- 复核对象：`agent-engine/`（hotspot 仓库，v0.8.10 P0-b B1 批次）
- 复核日期：2026-11-26
- 复核人角色：无上下文独立只读 reviewer（仅依据仓库文件原文 + 自跑命令复算）
- 硬约束遵守情况：除创建本报告文件外未修改任何文件；未把设计说明文档的结论作为依据（仅读代码与 SDK 类型定义）

## 一、复核范围

| 类别 | 文件 |
|------|------|
| 工程配置 | `agent-engine/package.json`、`tsconfig.json`、`vitest.config.ts`、`pnpm-lock.yaml` |
| 源码（7 个） | `src/config.ts`、`src/main.ts`、`src/guard.ts`、`src/server.ts`、`src/runtime.ts`、`src/sessionStore.ts`、`src/types.ts` |
| 测试（3 个） | `tests/config.test.ts`、`tests/server.test.ts`、`tests/persistence.test.ts` |
| 仓库侧 | 根 `.gitignore`（第 34-35、102 行）、`git status` |
| 外部依据（只读） | `node_modules/.pnpm/@earendil-works+pi-coding-agent@1.6.0*/…/dist/core/agent-session.d.ts`（SDK 事件联合类型） |

## 二、复核方式（实际执行过的命令）

```bash
# 结构与配置
ls -la agent-engine; find . -path ./node_modules -prune -o -path ./dist -prune -o -type f -print
# 类型检查（编译产物路径下）
cd agent-engine && pnpm exec tsc --noEmit; echo "TSC_EXIT=$?"          # → TSC_EXIT=0，无输出
# 测试
cd agent-engine && pnpm exec vitest run                                  # → 3 files / 21 tests passed
# 编译产物行为实测（不写盘、无外部网络）
node --input-type=module -e '... loadConfig 各 env 组合 ...'
node --input-type=module -e '... createServer + fetch 探针 ...'
env -u AGENT_ENGINE_TOKEN node dist/main.js; echo "EXIT=$?"              # → EXIT=1
# 默认落盘目录复算（src / dist 两条 import.meta.url 路径）
node -e 'new URL("../../data/agent-sessions/", pathToFileURL(<file>))'
# git 事实
git status --porcelain; git check-ignore -v agent-engine/dist/main.js data/agent-sessions/x.jsonl; git diff -- .gitignore
```

未执行 `git add/commit/reset`，未运行任何写操作。

## 三、逐项结论表

| 编号 | 主张 | 结论 | 证据 / 复现命令与实际输出 |
|------|------|------|----------------------------|
| 1 | 独立子工作区 + 三包精确锁 1.6.0 | **成立** | `agent-engine/` 同时存在 `package.json`、`tsconfig.json`、`vitest.config.ts`、`pnpm-lock.yaml`。`package.json`：`"type": "module"`，`"private": true`，dependencies 三项均为裸版本 `"@earendil-works/pi-agent-core": "1.6.0"` / `pi-ai: "1.6.0"` / `pi-coding-agent: "1.6.0"`（无 `^`/`~`）。`pnpm-lock.yaml` importers 段 `specifier: 1.6.0`、`version: 1.6.0(...)` 一致。另测 `loadConfig({AGENT_ENGINE_TOKEN:"x"}).sdkVersion === "1.6.0"`（版本值直接读 package.json，未硬编码）。 |
| 2 | 只监听 127.0.0.1，默认 3211，PORT 可覆盖并校验 1-65535 整数 | **成立** | `src/config.ts:4-6` `DEFAULT_PORT = 3211` / `HOST = "127.0.0.1"`；`loadConfig` 返回 `host: HOST`（无 env 覆盖口）。实测（编译产物）：`[default] OK host=127.0.0.1 port=3211`；`[port0] Error: ... got "0"`；`[port65535] OK ... port=65535`；`[port70000] Error`；`[port4000.5] Error`；`[portabc] Error`。 |
| 3 | 缺 token fail-closed，`main()` 捕获后 `process.exit(1)` | **成立** | `config.ts:48-52` 空/空白 token → `throw new MissingTokenError`；`main.ts:10-15` catch → `console.error` → `process.exit(1)`，`server.listen` 在其后才可能执行。实测：`env -u AGENT_ENGINE_TOKEN node dist/main.js` 输出 `[agent-engine] AGENT_ENGINE_TOKEN is required; refusing to start without auth (fail-closed)`，`EXIT=1`（未打印 listening 行）。`loadConfig({})` 与 `loadConfig({AGENT_ENGINE_TOKEN:"   "})` 均返回 `MissingTokenError`。 |
| 4 | token 比较用定长摘要 + `timingSafeEqual` | **成立** | `guard.ts:18-23`：`createHash("sha256").update("Bearer "+token).digest()` 与 `createHash("sha256").update(header ?? "").digest()` 后 `timingSafeEqual`，两摘要定长；无直接 `===` 字符串比较。实测 `isAuthorized("Bearer tok","tok")=true`、`isAuthorized("Bearer tok ","tok")=false`、`isAuthorized(undefined,"tok")=false`。 |
| 5 | 六端点语义 + 其余路径先鉴权 + 统一 `{detail:{message}}` | **成立** | 源码：`server.ts:35-43` GET /health 免鉴权；`:46-48` 其余路径先鉴权（含未知路径）；`:50-67` POST /v1/sessions→201、GET→200；`:69-99` prompt→202（running 时 409）；`:101-127` GET 详情→200 含 events、DELETE→204（running 409）、其余方法 404；错误统一经 `sendError` 输出 `{detail:{message}}`。编译产物实测：`[GET /health noauth] 200 {"status":"ok",...}`；`[GET /v1/nope noauth] 401 {"detail":{"message":"unauthorized"}}`；`[GET /v1/sessions noauth] 401`；`[POST /v1/sessions wrongtoken] 401`；`[GET /v1/sessions auth] 200 {"sessions":[]}`；`[PUT /v1/sessions auth] 404 {"detail":{"message":"not found"}}`；`[GET /v1/nope auth] 404`。201/202/204/409 由 `tests/server.test.ts:126-208` 断言且本次运行通过。 |
| 6 | 默认 `<repo>/data/agent-sessions/` + `.gitignore` 两条目 | **成立** | `config.ts:43-46` `new URL("../../data/agent-sessions/", import.meta.url)`；复算 src 与 dist 两条路径结果均为 `/Users/duke/Documents/hotspot/data/agent-sessions/`。`git check-ignore -v`：`agent-engine/dist/main.js` → `.gitignore:102:agent-engine/dist/`；`data/agent-sessions/x.jsonl` → `.gitignore:35:data/agent-sessions/`；`.gitignore` diff 为新增上述两行（第 34 行注释写明 B1 用途）。 |
| 7 | 未知事件不丢、原始名在 `payload.rawType`；`auto_retry_start/end` 为已知类型 | **成立** | `types.ts:12-24` `KNOWN_EVENT_TYPES` 含 `auto_retry_start`、`auto_retry_end`；`:30-34` 未知类型返回 `{ type:"unknown", payload:{ rawType: type, data: payload } }`。SDK 侧确认两事件真实存在且字段匹配：`pi-coding-agent/dist/core/agent-session.d.ts` 的 `AgentSessionEvent` 联合中有 `{type:"auto_retry_end"; success: boolean; attempt: number; finalError?: string}`。`tests/persistence.test.ts:55-63` 断言 `toSessionEvent("brand_new_event", {b:2})` → `{type:"unknown", payload:{rawType:"brand_new_event", data:{b:2}}}`。 |
| 8 | 失败 run 状态语义：`auto_retry_end.success===false` → `error`；否则 `idle` | **成立** | `server.ts:82-97`：回调中 `event.type==="auto_retry_end" && payload.success===false` 置 `retryFailed`，prompt resolve 后 `setStatus(retryFailed ? "error" : "idle")`。链路完整：`runtime.ts:66-69` 将 SDK 事件去 `type` 后经 `toSessionEvent` 保留 payload（`auto_retry_end` 为已知类型，`success` 不丢）。SDK 类型确认 `success` 字段存在（见第 7 项证据），非臆造字段。 |
| 9 | 测试真实覆盖 + 全绿 + tsc 0 错误 | **成立** | `pnpm exec vitest run` → `tests/config.test.ts (4)`、`tests/persistence.test.ts (4)`、`tests/server.test.ts (13)`，`Test Files 3 passed (3)` / `Tests 21 passed (21)`。`pnpm exec tsc --noEmit` → 无任何输出，`TSC_EXIT=0`。专门用例存在：`tests/server.test.ts:210-230`「SDK 重试耗尽（auto_retry_end success:false）后状态为 error 且事件保留」，通过 `waitForStatus(base, id, "error")` 断言状态（若实现置 idle 该用例会超时失败，可随业务逻辑变化而失败），并断言 `retryEnd.payload` match `{success:false}`。 |
| 10 | agent-engine 外改动仅作事实陈述 | **成立（事实已记录，见 Finding F2）** | `git status --porcelain` 共 19 行：`?? agent-engine/`（整目录未跟踪）、`M  .pre-commit-config.yaml`（已暂存 1 项）、其余 17 项为未暂存修改（`.gitignore`、`AGENTS.md`、`CLAUDE.md`、`PROJECT.md`、`README.md`、`assets/readme/*.svg`、`backend/api/{AGENTS.md,mcp_config.py,mcp_types.py}`、`backend/config/feature_gates.toml`、`docs/{ARCHITECTURE,README,RUNBOOK,mcp_integration}.md`、`docs/mcp_tools_schema.json`、`frontend/src/routes/ROUTE_REGISTRY.md`）。本批次产物本身仅在 `agent-engine/`（未跟踪）与根 `.gitignore`（第 6 项所需）范围内。 |

## 四、总体结论

**成立**（10/10 主张成立）。批次实现与其声明的规格一致；未发现阻断级缺陷。

### Findings（按严重度排序）

**F1（LOW，可维护性）— 测试文件不参与 `tsc --noEmit` 类型检查**
- 证据：`tsconfig.json` `"include": ["src"]`，而 `vitest.config.ts` 的 `include` 为 `tests/**/*.test.ts`。vitest 用 esbuild 转译、不做类型检查，因此 `tests/` 的类型错误不会被 `tsc --noEmit` 捕获。
- 影响：第 9 项主张仍成立（tsc 0 错误属实），但测试代码的类型安全缺口存在。
- 复现：`cd agent-engine && pnpm exec tsc --noEmit`（仅覆盖 `src/`，无 `tests/` 输出）。

**F2（LOW，操作风险）— 工作树在 `agent-engine/` 之外有 18 项无关状态**
- 证据：见第 10 项；其中 `.pre-commit-config.yaml` 处于**已暂存**（`M `）状态。
- 影响：本批次若用 `git add -A`/`git commit -a` 收口，会把无关 staged/未暂存改动一并带入。`agent-engine/` 当前为整目录未跟踪，需显式 `git add agent-engine` 才可控。

**F3（INFO，宽松解析）— 端口解析接受非十进制整数字符面量**
- 实测：`AGENT_ENGINE_PORT` 取 `"1e3"→1000`、`"0x10"→16`、`"+80"→80`、`" 3000 "→3000` 均被接受（范围/整数校验仍生效，`0`/`70000`/`4000.5`/`abc` 被拒）。
- 影响：不违反「1-65535 整数校验」主张，但格式校验偏宽松；如需严格十进制可加 `/^\d+$/` 前置判断。属建议，非缺陷。

**F4（INFO，契约注记）— `POST /prompt` 在 202 后异步产生事件**
- 实现先 `sendJson(202,{status:"running"})` 再异步订阅事件（`server.ts:79-97`）。运行中 `GET /v1/sessions/:id` 可能看到不完整 events 列表，规格未禁止，仅作事实记录。