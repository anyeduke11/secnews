# P0 首项交付：Pi 现状复核 + 版本锁定（2026-11-21）

> **性质**: v0.8.10 P0-b 首项交付物（owner 指令「开始 P0 首项『复核锁版本』，然后裁决 D1/D2/D4/D5/B2.1」）。本文 = 锁版本登记 + 实测证据 + SDK 形态核验 + 三轮裁决依据。零代码变更（llm.yaml 等 B2.1 执行留待 P0 实施批）。
> **复核方法**: 本机 pi CLI 真实调用 ×2（极简 flags，计时）+ npm registry 元数据 + 本机安装的 pi 官方文档（`/opt/homebrew/lib/node_modules/@earendil-works/pi-coding-agent/docs`，v1.5.2）+ 生产库/llm.yaml 现读。

---

## 1. 锁版本登记

| 构件 | 锁定版本 | 角色 | 说明 |
|---|---|---|---|
| **pi CLI（系统）** | **1.7.0**（`/opt/homebrew/bin/pi`；**2026-11-28 09:41 由 1.5.2 升至此版本** — 宿主环境 `npm install -g` 变更，仓库内零改动） | ai_hub pi provider 传输通道（`pi -p --mode json` 子进程） | §2 实测证据为 1.5.2 期；升级后已补 ai_hub pi 通道冒烟（PASS, 7.98s）；进一步升级须重跑 ai_hub pi 冒烟；agent_bridge `--mode rpc` 通道仍在 |
| **@earendil-works/pi-agent-core** | **1.7.0**（B1 交付时 1.6.0；B3 经 DEV-0423 升版，lockfile 重生 + vitest 回归 + 端到端实测通过） | agent-engine 内嵌 Agent 内核 | **引擎 SDK 与系统 CLI 相互独立**（各自 node_modules，lockfile 冻结） |
| **@earendil-works/pi-ai** | 1.7.0 | 统一模型接入 | pi-agent-core 1.7.0 直接依赖 |
| @earendil-works/pi-coding-agent | 1.7.0 | SDK 入口（createAgentSession / SessionManager / 资源加载） | 视引擎需要引入 |
| 运行时 | node v26.4.0 · pnpm 12.18.0 · npm 12.2.2（本机全在位） | D4 monorepo 前提 | — |

- 旧名 `@mariozechner/*` 停在 0.73.1（legacy）；裸名 `pi-ai` 0.0.1 是占位包——**勿装**。
- 升级纪律：lockfile 冻结 + 适配层隔离；上游 1.5.x→1.6.x 临近连跳（版本列表 1.0.2…1.6.0 密集），升级前以 SDK 示例回放测试。
- **〔B3 升版补记 2026-11-28, DEV-0423〕** 引擎 SDK 三包 **1.6.0 → 1.7.0**（owner 裁决，B3 一并本批）。升级依据 = 排查 B2 记录的「sessionsDir 重定向未生效」疑点时需可复现验证环境；升级后复测结论 = **重定向本就有效**（1.6.0/1.7.0 均可），B2 的空目录系 SDK 缓冲语义（首个 message flush 才落盘）。回归证据 = `pnpm build` / `pnpm typecheck` / `pnpm test`（24 vitest passed）+ 带 prompt 的端到端实测（JSONL 落 `data/agent-sessions/` 可回放）+ 干净克隆 `pnpm install --frozen-lockfile` exit 0（新增 `agent-engine/pnpm-workspace.yaml` 豁免表）。**系统 pi CLI 亦于同日 09:41 由 1.5.2 升至 1.7.0**（宿主环境 `npm install -g` 变更, 仓库零改动）—— 按本表「升级须重跑 ai_hub pi 冒烟」纪律, 已补跑: `backend.services.ai_hub.pi_transport.run_pi_print("只回复两个字：收到")` → **PASS**（7.98s, 输出「收到」）。
- 仓库内文档的 0.84.4 / 0.87.1 为历史协议对齐记录（ai_hub/agent_bridge 通道），不代表当前锁版本。

## 2. 实测证据（pi CLI 1.5.2，本机）

| 项 | 结果 |
|---|---|
| **短调用** | `pi -p --mode json --no-session --no-context-files --no-extensions --no-skills --no-mcp --no-tools` → **1.64s wall**，input 452 / output 29 tokens，答案正确 |
| **长输出（B2.1 数据）** | 约 900 字《高危漏洞应急处置简报》（概述/排查清单/遏制/修复结构）→ **11.75s wall**，output **1766 tokens**（含 reasoning 1066），`stopReason=stop` 干净收尾；对照 llm.yaml 注释：sensenova 关推理后同类负载实测 ~11s——**同量级** |
| **NDJSON 事件流** | session(version 3) → agent_start → turn_start → message_start/end → message_update（thinking_delta / text_delta）→ turn_end → agent_end → **agent_settled** 全链可订阅；usage（input/output/reasoning/totalTokens/cost）逐级计量 |
| **默认上游** | provider=`agnes`，model=`agnes-3.0-flash`（openai-completions API），认证自管 `~/.pi/agent/auth.json`；本调用 cost=0（该 provider 未计费/免费额度） |
| **上下文成本** | 极简 flags 下 input 仅 ~450 tokens——llm.yaml 旧注「pi 默认注入 ~29K 上下文」是全量默认态；引擎侧以最小 flags / SDK 受控注入，成本可控 |
| **兼容性** | ai_hub pi transport（历史 0.84.4 协议对齐）在 1.5.2 下实测通过；`--mode rpc`（agent_bridge 通道）仍在 CLI 选项中 |

## 3. SDK 形态核验（本机 docs v1.5.2 + npm 1.6.0 元数据）

- **`createAgentSession()`**（`@earendil-works/pi-coding-agent`）：in-process 嵌入；可注入 `sessionManager`（`SessionManager.inMemory()` 免落盘 / 持久化 JSONL）、`settingsManager`、`resourceLoader`、`tools / noTools / excludeTools / **customTools**`、`model`、`thinkingLevel`、`cwd`——引擎可完全托管资源发现、系统提示与工具集（14 个 typechecked 示例 01~14 在本机 `examples/sdk/`）。
- **事件与纠偏**: `session.subscribe` → message_update/text_delta · agent_end · agent_settled；`steer()` / `followUp()` / `abort()` / `waitForIdle()`——SecLoop 设计依赖的中途纠偏原语 SDK 原生具备。
- **Extensions**: `pi.registerTool()` 注册自定义工具；**`pi.on("tool_call")` 可拦截/改写输入**（hotspot-guard 钩子落点证实）；`before_provider_headers` 等请求路径钩子存在（消息级 DLP 的 SDK 侧可能性，P0-b 深查 body 可改性）；`session_*` 全生命周期钩子齐备。
- **会话**: JSONL 树格式（`id`/`parentId` 分叉），默认落 `~/.pi/agent/sessions/--<path>--/<timestamp>_<session-id>.jsonl`；CLI `--session-dir` / SDK cwd 可重定向到 hotspot 数据目录（`data/agent-sessions/`）。
- **MCP**: `@earendil-works/pi-mcp` 包 + `pi mcp` 内建——hotspot 既有 MCP server 未来可直挂 pi 引擎（backlog，非本期）。
- **安全注记**: CLI 存在 `pi auth print-api-key`——hotspot 任何代码**不得调用**（密钥不外借，gw 侧凭据仍走 env-only 纪律）。

## 4. 三轮裁决（owner 指令按推荐项定稿，证据 = 本文 §2/§3）

| # | 裁决 | 决定性证据 |
|---|---|---|
| **D1 = a** | 引擎→hotspot 出站网关（新建 OpenAI 兼容端点包装 ai_hub；网关不可用 → fail-closed 拒绝出站任务） | TLP/脱敏/成本须请求级单点强制；SDK 侧 `before_provider_headers` 钩子存在但不替代跨任务统一口径（R-7 GW-1 即此拓扑） |
| **D2 = a** | intel_domain 正交新轴（hotspots 加列） | hotspots 无 domain 列（仅 category 6 值 CHECK）、实践域为分类器派生轴——零历史迁移风险 |
| **D4 = a** | 仓库顶层 `agent-engine/` monorepo（pnpm 仅限子目录 workspace） | pnpm 12.18.0 在位；工具协议跨栈改动单 PR 契约锁定 |
| **D5 = a** | gate `agent_engine` 默认关 + 试点开启清单 | `pi_executor_enabled` 先例；新链路质量未经生产观测 |
| **B2.1 = 收拢 pi** | llm.yaml `task_overrides`（t1_score/t3_summary/t3_chunk_summary）→ `provider: pi`（model 留空走默认上游） | 长输出实测 11.75s / 1766 tokens / 干净收尾 ≈ sensenova 同量级；与「pi 核心」裁决一致。**执行门**: P0 改配置须过管线冒烟（score/summary/NER/verdict 四任务实测），不稳则回退 sensenova 并留痕 |

## 5. 未决/移交（P0 后续项）

1. `agnes-3.0-flash` 对 score/NER/verdict 结构化任务的质量未测——由 P0 管线冒烟覆盖（B2.1 执行门）。
2. SDK `before_provider_headers` 是否支持 body 改写（消息级 DLP 引擎侧落点）——P0-b 深查。
3. pi CLI 是否升 1.6.0（与 SDK 对齐）——须 ai_hub pi transport 回归后决定，P0-b 处理。
4. P0-a（dsh 退役）/ P0-b（引擎基座）实现待 owner 启动指令；实施计划按 v0.8.9 先例另立。
