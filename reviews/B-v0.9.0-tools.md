# B-v0.9.0-tools 独立复核（只读）

- 复核对象: `AGENT_ENGINE_TOOLS` 运行态开放（声明 DEV-0469）
- 复核时间: 2026-12-02
- 约束: 只读；未读取 `.env` 内容（仅检查键存在、值与权限元数据），未修改任何仓库文件（本报告除外）

## 0. 环境事实

| 项 | 实测 |
|---|---|
| 后端版本 | `0.8.12`（`/api/health`） |
| 引擎进程 | pid 15690，`started_at 2026-12-02T15:45:14Z`，`restarts=0` |
| `.env` | 存在，权限 `-rw-------`（0600）；`AGENT_ENGINE_TOOLS=` 键出现 1 次，值非 `none`、非空（仅打印标记，未打印值） |
| `.env.example` | 存在，`-rw-r--r--` |

## 1. 运行态生效

复现:

```
curl -s http://127.0.0.1:8000/api/health
curl -s http://127.0.0.1:8000/api/agent-engine/status
```

实际输出（节选）:

```
{"version":"0.8.12","status":"ok", ...}
{"name":"agent_engine","running":true,"pid":15690,"token_configured":true,"gate_enabled":true,
 "log_tail":["[agent-engine] listening on http://127.0.0.1:3211 (version 0.1.0, sessions .../data/agent-sessions, agentDir .../data/agent-engine/agent, tools read,write,edit,find,grep,ls,bash,builtin_fetch, fetch endpoints 3)",
             "[agent-engine] tool-guard policy=loaded allowedPaths=/Users/duke/Documents/hotspot/workspace,/Users/duke/Documents/hotspot/llm-wiki-2.0"]}
```

**结论: 成立** — `running=true`、`token_configured=true`、`/api/health status=ok`、监听行工具清单与声明逐字一致且 `fetch endpoints 3`。

## 2. 工具实名与 PI_SCOPE B3

复现:

```
ls agent-engine/node_modules/@earendil-works/pi-coding-agent/dist/core/tools/
grep -n "glob" .../dist/core/tools/index.js .../dist/core/tools/index.d.ts
sed -n '25p' docs/v0.9.0/V0.9.0_PI_SCOPE.md
```

实际输出:

- 目录内工具模块: `bash / edit / find / grep / ls / powershell / read / write`（另有 `edit-diff` / `output-accumulator` / `path-utils` / `truncate` / `render-utils` / `tool-definition-wrapper` 等支撑模块），**无 `glob.js`**
- `index.d.ts:23`: `export type ToolName = "read" | "bash" | "powershell" | "edit" | "write" | "grep" | "find" | "ls";` —— 无 `glob`
- `grep glob` 在 `index.js` / `index.d.ts` 中零命中
- PI_SCOPE §1 B3 现值: `部署环境写 AGENT_ENGINE_TOOLS（2026-12-02 owner 开放值 = read,write,edit,find,grep,ls,bash,builtin_fetch）... 实名修正：pi SDK 工具目录实测为 bash/edit/find/grep/ls/read/write（无 glob），早期示例中的 glob 已按实名改为 find/ls`

**结论: 成立**

## 3. 约束未放宽

复现: 直接读取两个 JSON（只读）

实际输出:

```
allowedPaths = ['/Users/duke/Documents/hotspot/workspace', '/Users/duke/Documents/hotspot/llm-wiki-2.0']
protectedPaths = ['/Users/duke/Documents/hotspot/backend', '/Users/duke/Documents/hotspot/agent-engine']
commandDeny keys = 12
endpoints = [('hotspots.list','GET'), ('interest.weights','GET'), ('knowledge.items','GET')]  count=3
```

**结论: 成立** — allowlist 仍为两条绝对路径（仅 workspace / llm-wiki-2.0），protectedPaths 含 backend 与 agent-engine，`commandDeny` 12 键齐备；registry 仅 3 个只读 GET 端点。

## 4. 文档同步

复现: `git diff -- .env.example docs/v0.9.0/V0.9.0_PI_SCOPE.md docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md docs/CHANGELOG.md DEV_LOG.md DEV_LOG_INDEX.md`

实际输出要点:

- `.env.example:48`: `# AGENT_ENGINE_TOOLS=read,write,edit,find,grep,ls,bash,builtin_fetch` —— 为注释行，无真实值；并附 SDK 实名与 `builtin_fetch` 双闸说明
- `docs/CHANGELOG.md` 顶部新增 `## [Unreleased] — v0.9.0 工具面开放：AGENT_ENGINE_TOOLS 生效（2026-12-02，DEV-0469，未发版）`（含 Changed / Verification / Known gaps）
- `DEV_LOG.md` 顶部新增 `## [DEV-0469] ...`；`DEV_LOG_INDEX.md:10` 有对应索引行
- PRD §4 V2 行（第 420 行）已改为「`AGENT_ENGINE_TOOLS` 已于 2026-12-02 由 owner 开放为 `read,write,edit,find,grep,ls,bash,builtin_fetch`（DEV-0469，引擎启动行实测生效），live 写快照证据仍来自隔离库演练 B4」

**结论: 成立**

观察（不计为不成立）: PRD 第 47/70/443 行仍写「`AGENT_ENGINE_TOOLS` 默认仍 `"none"`」。经比对语义，这三处描述的是**默认值/fail-closed 载体**（默认确为 none），并非声称当前运行值；与本次变更不冲突，但读者可能误读为「当前仍是 none」。属口径可优化项，非事实错误。

## 5. 无代码/配置默认值改动

复现:

```
git status --short
git diff --stat
git diff --stat -- backend agent-engine   # 空输出, exit=0
```

实际输出:

```
 M .env.example
 M DEV_LOG.md
 M DEV_LOG_INDEX.md
 M docs/CHANGELOG.md
 M docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md
 M docs/v0.9.0/V0.9.0_PI_SCOPE.md
?? _v9shots/ (17 张 png)
?? docs/SENTINEL_V9_产品设计PRD_实现版.md
?? docs/devlog/archive-DEV-0451_DEV-0451.md
?? docs/sentinel-v9-linked-demo.zip
```

`backend/` 与 `agent-engine/` 的 diff 为空（无代码/默认值改动）；`agent-engine/src/config.ts` 解析逻辑保持 fail-closed（unset/`"none"` → `tools: []`）。

**结论: 成立**

观察（不计为不成立）: 工作树存在与本变更无关的未跟踪产物 `_v9shots/`（17 张截图）、`docs/SENTINEL_V9_产品设计PRD_实现版.md`、`docs/sentinel-v9-linked-demo.zip`，其中 `_v9shots/` 不在任务允许清单（`.env.example / DEV_LOG*.md / docs/**`）内。它们不属 backend/agent-engine 代码或配置，不构成本声明 5 的反证，但提交前需 owner 确认是否纳入或忽略。

## 结论表

| # | 声明 | 结论 |
|---|---|---|
| 1 | `.env` 新增工具白名单且运行态生效（running/token/listening 行/health ok） | 成立 |
| 2 | 工具实名正确（SDK 无 glob，B3 已改 find/ls） | 成立 |
| 3 | 约束未放宽（allowlist 两条、protectedPaths、commandDeny、registry 3 端点） | 成立 |
| 4 | 文档同步（.env.example 注释、CHANGELOG/DEV_LOG/INDEX、PRD §4 V2） | 成立 |
| 5 | 无 code/默认值改动（backend/ agent-engine/ diff 为空） | 成立 |

不成立: 0 项。
无法判定: 0 项。

## 附: 本次未覆盖项（延续声明中的已知缺口）

- 未以真实 prompt 触发工具调用，故「工具实际可被 LLM 调起」仅有引擎启动行 + `/status` 证据，无端到端会话证据（与 DEV-0469 自述的 Known gaps 一致）。
- 未验证线上真实写操作的审计/快照落盘。
