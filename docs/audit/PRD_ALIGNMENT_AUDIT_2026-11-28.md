# PRD 对齐审计 — 2026-11-28 · v0.8.10 P0-b B2 引擎基座

- **批次**: DEV-0422 (B2: `backend/agent_engine/` + 控制面 + 出站网关)
- **依据**: 根 AGENTS.md「单一权威 PRD 维护纪律」/「spec 漂移禁止」/「重大设计/计划变更须在 `docs/audit/` 留痕」
- **复核留痕**: `reviews/B-P0b-B2.md`（独立只读 reviewer，14 项）+ `reviews/B-neat-freak.md` + `reviews/B-neat-freak-fix.md`

## 同步面

| 项 | 旧值 | 新值 | 落点 |
|---|---|---|---|
| 实施状态 | 「P0-b 引擎基座待启动」 | 「P0-b B2 引擎基座已交付 (DEV-0422, 2026-11-28)」 | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` |
| feature gate | 9 键 / 关 1 | 10 键 / 关 2 | `feature_gates.toml` / `AGENTS.md:31` / `README.md:114` / `PROJECT.md:34` |
| routers | 85 | 87 | `ARCHITECTURE.md:7,30,37` / `AGENTS.md:17` / `CLAUDE.md:7,55` / `PROJECT.md:25,40` / `README.md:72,114` / `backend/api/AGENTS.md:5,9,27` / `scripts/AGENTS.md:80` / 3 SVG |
| 出站网关 | 无 | `POST /api/agent-engine/v1/chat/completions` (OpenAI 兼容) | PRD §4.7 R-7 GW-1~GW-4 既有契约 |

## spec 漂移处置

本批 9 端点（status/health/start/stop/sessions CRUD+prompt）+ 1 网关端点全部落 PRD §4.1 R-1（"受管子进程控制面"）+ §4.7 R-7（GW-1~GW-4 出站网关）既有契约；B2 引入字段命名 / 状态码 / 错误体（`detail.message`）严格对齐 B1 已交付 TS 端（`agent-engine/src/server.ts`，b1e796f）。**无需新建 PRD 章节，无 spec 漂移**。

`docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` B2 段「退出条件：引擎可被 hotspot 启停监控 + hello 会话 JSONL 落盘可回放」实测：启停 + 健康 + 建会话 + 列表 + 停机全通；**JSONL 路径** = `~/.pi/agent/sessions/<cwd-bucket>/`（pi SDK 1.6.0 未采纳 `sessionsDir` 重定向，详见下）。

> **〔B3 翻案 2026-11-28, DEV-0423〕** 上一行的 JSONL 路径结论**有误**。真实原因是 SDK 缓冲语义：`appendCustomEntry` 仅入缓冲，**首个 message 条目（prompt 回合）才 flush 创建文件**；B2 的 hello 实测只 create 未 prompt，故自定义目录为空，而 `~/.pi` 命中的是历史文件池（27k+ 文件）干扰。`agent-engine/tests/persistence.test.ts` 补「缓冲态 vs flush 态」用例后，1.6.0 与 1.7.0 均证实 `SessionManager.create(cwd, sessionsDir)` **重定向有效**；带 prompt 的端到端实测中 JSONL 落 `<repo>/data/agent-sessions/<timestamp>_<id>.jsonl` 且可回放（header + custom + model_change + thinking_level_change + message×3，assistant 回复「收到」）。**B2 退出条件「hello 会话 JSONL 落盘可回放」至此才算真正闭合。**

## 已移交 B3

1. **sessionsDir 重定向失效**〔**已关闭**, 见上方翻案段〕：pi SDK `@earendil-works/pi-coding-agent` 的 `SessionManager.create(cwd, sessionsDir)` 第二参**有效**（1.6.0 / 1.7.0 均实测）；B2 观察到的「空目录 + `~/.pi` 命中」是 hello 未发 prompt 的假象。DEV-0423 处置 = SDK 升 1.7.0 + 引擎 `sessionFile` 字段透传（创建/列表/详情三处）+ `runtime.ts` 注释按缓冲语义更正 + `backend/agent_engine/config.py` docstring 纠偏。
2. **log_tail 含 token 风险**：`process_supervisor` 透传子进程 stdout/stderr 末 10 行至 `/api/agent-engine/status`；若引擎后续打印含 token 行会外泄。DEV-0423 实测（随机 token）未出现 token 泄漏；引擎保持不打印 token（与 B1 已交付 `main.ts` 日志口径一致）。

## B4 引擎接出站网关 GW-1（DEV-0425, 2026-11-28）

- **同步面**: 权威 PRD §实施状态（line 49）追加 B4 段；实施计划插入 `### B4` 小节；`PROGRESS.md` 活跃段追加 B4 条；`AGENTS.md` DEV_LOG 层计数随拆分刷新（32 条 / 291 行 / 2 归档文件）；`.gitignore` 加 `data/agent-engine/`。**架构数字不变**（routers 87 / gates 10 / services 138 / core_routers 66 / jobs 48 / collectors 19 / MCP 21）。
- **spec 漂移处置**: GW-1 落 PRD §4.7 R-7「GW-1 引擎接线 + SSE」既有契约，无新增章节。关键事实须留痕：①pi-ai `openai-completions` 强制 `stream:true` 且默认带 `stream_options.include_usage`，缺 `finish_reason` 的流会被 pi 直接判错 → 网关必须出 SSE 三帧 + `[DONE]`；②上游 ai_hub 仅有非流式 `chat()`，故 B4 的 SSE 是**协议兼容层**（先取全文再分帧回放），真逐 token 流式待 ai_hub 出 `chat_stream`（P1 移交项）；③`usage` 不伪造（网关无 tokenizer，pi 缺省按 0 计）—— 与 B2 网关 B2.1 收拢口径一致，未引入新语义。
- **agentDir 契约**: 依 pi SDK 1.7.0 源码实测（`createAgentSession({agentDir})` → `modelsPath=<agentDir>/models.json` / `authPath=<agentDir>/auth.json` / `SettingsManager.create(cwd, agentDir)`）；`apiKey` 仅写占位符 `loopback` 满足 `hasConfiguredAuth`，**真实 provider 凭据仍只在 ai_hub env**（与 dev-secrets 退役后 env-only 红线一致）。
- **风险移交**: SSE 非真流式（P1）；手动 `pnpm start` 不物化 agentDir（仅 `supervisor.start()` 物化）；网关无鉴权（单用户 + 回环 + gate 默认关）；**工具调用链路未通**（网关丢弃 `tools`/`tool_choice`，ai_hub `chat()` 无 tools → pi 收不到 `tool_calls`；移交 P1 随 ai_hub tools 能力处理，不属 GW-2/3/4）；`status()` 自动重启路径绕过 agentDir 物化（低危）；`max_tokens` 与 `max_completion_tokens` 双给冲突（低危）。
- **复核**: `reviews/B-P0b-B4.md`（独立只读 reviewer）。

## 复核结论摘要（reviews/B-P0b-B2.md）

- 项 1/2/4/5/6/7/8/9/10/11/12/13 共 12 项 = **成立**（契约对齐 / gate 五处登记 / supervisor 三前置 / client 映射 / gateway fail-closed / ≤150 行守卫 / main 钩子 / 测试覆盖 / 全量零回归 4669 passed / services·core_routers 未增 / 安全 / B1 零改动）。
- 项 3（架构数字同步） + 项 14（文档自洽）= 复核时 **不成立**，已按 R1/R2/R3/R4/R5 五条全部修复闭合（见上「同步面」+ DEV-0422 + 本文件）。
- 附加（hello 实测）= 启停 + health + create_session + list + stop 五步通过；JSONL 路径当时记入风险 ① 并移交 B3 —— **该风险①已由 DEV-0423 翻案关闭**（重定向有效，误因是未发 prompt）。

## B5 出站边界 GW-2/3/4 + B2.1 收拢 pi（DEV-0426, 2026-11-28）

- **同步面**: 权威 PRD §实施状态（line 49）把「后续 B5 待启动」回写为已交付并附 GW-2/3/4 + B2.1 口径；`V0.8.10_IMPLEMENTATION_PLAN.md` 增 `### B5` 小节 + 退出条件补「GW-1~GW-4 齐备 / B2.1 冒烟 PASS」+ 移交项更新（SDK 1.7.0 已定；P1 移交 SSE 真流式 / tools 链路）；`V0.8.10_PRD.md:249` B2.1 行加落地状态；`PROGRESS.md` 活跃段追加 B5 条；`config/llm.yaml` t1_score 注释按 B2.1 更新。**架构数字不变**（routers 87 / gates 10 / services 138 / core_routers 66 / jobs 48 / collectors 19 / MCP 21）。
- **spec 漂移处置**: GW-2/3/4 落 PRD §4.7 R-7 既有契约（脱敏令牌化 / TLP 硬路由 / 审计脱敏），B2.1 落 V0.8.10_PRD §7 裁决行 —— 无新增章节、无语义变更。需要留痕的判定：
  ①**脱敏只动 `messages[].content`**（str 与 list-of-parts 的 `text`），不改 headers/其它字段 —— 与 R-7「消息文本出站」范围一致；
  ②**凭据类不还原**（`bearer_token` 标 `rehydrate=false`，占位符不回填）—— 比「回显还原」更强的约束，已在 TOML 注释与模块 docstring 声明；
  ③**TLP 五档** = RED/AMBER/GREEN/CLEAR/WHITE（大小写不敏感），RED 拒绝、缺省 AMBER、未知 422；P0 标签仅调用方自报，真实标注在 P1/P2 情报层（DEV 口径「P0 机制 / P1 数据」）；
  ④**审计字段集固定**为 hash / 类别 / 元数据，不含原文；`prompt_sha256` 用规范化 JSON（sorted keys + ensure_ascii=False）计算，跨进程稳定。
- **执行门证据（B2.1）**: `llm_usage_log` —— score / ner / semantic_filter `provider=pi ok=1`（2.2~2.5s）；summary 首轮 `sensenova ok=1`（1151ms），复跑 `sensenova 429 Too Many Requests` → 自动兜底 `pi ok=1`（4044ms）；四任务输出均为合法 JSON/文本 → **PASS，未触发回退**。
- **风险登记**: ①sensenova 上游偶发 429（pi 兜底生效；t3 是否一并收拢 pi 属 P1/P2 决策）；②占位符还原依赖模型原样回显；③TLP 标签 P0 仅自报；④脱敏只覆盖 content 文本、`tools` 仍未声明（P1 移交）；⑤规则加载 fail-closed，损坏即全量 422。
- **复核**: `reviews/B-P0b-B5.md`（独立只读 reviewer）。

## 关联

- `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` 实施状态
- `docs/v0.8.10/V0.8.10_PRD.md` §4.1 R-1 / §4.7 R-7 / §9.2 D1=a / §11 实施
- `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` B2
- `agent-engine/` B1 @ b1e796f（14 文件 / +3184 行）+ `reviews/B-P0b-B1.md`
- `reviews/B-P0b-B4.md`（B4 独立复核）
- `reviews/B-P0b-B5.md`（B5 独立复核）
- `DEV_LOG.md` DEV-0421 / DEV-0422 / DEV-0425 / DEV-0426
