# B-P0b-B4 独立复核 — 引擎接出站网关 GW-1

**复核视角（单一）**：只凭仓库原文与自跑命令，复算「spawn 前物化 agentDir 的失败闭环」与「SSE 帧序/失败在开流前返回」两条链路是否真如主张所述落地；不采信任何设计文档的结论性陈述。

**基线**：`40ed03a`；全部改动未提交。`git status --short` 显示 `?? backend/agent_engine/agentdir.py`（新增）+ 12 个 `M`（含 `.gitignore`/`AGENTS.md`/`DEV_LOG*`/`PROGRESS.md`/PRD/审计/实施计划），`git diff 40ed03a --stat` = 16 files changed, 317 insertions(+), 65 deletions(-)。

---

## 逐项判定

| # | 待验证主张 | 结论 | 证据 |
|---|---|---|---|
| 1 | `ensure_agent_dir(cfg)` 幂等写 `models.json`（provider `hotspot`→`cfg.gateway_url`，`api=openai-completions`，model `hotspot-chat`）与 `settings.json`（锁 defaultProvider/defaultModel），且不写真实凭据 | **成立** | `backend/agent_engine/agentdir.py:31-50`（`baseUrl=cfg.gateway_url` :37、`"api":"openai-completions"` :38、`apiKey=API_KEY_PLACEHOLDER` :39、`id=MODEL_ID` :42）；`:53-55` settings 仅 `{defaultProvider,defaultModel}`；`:58-63` `_write_if_changed` 文本比对后 `write_text`；`:67` `ensure_agent_dir`。全文件无 token/密钥写入，文件头注释声明 token 只走 env（:13）。 |
| 2 | `config.py` 新增 `agent_dir`（`AGENT_ENGINE_AGENT_DIR`，默认 `<repo>/data/agent-engine/agent`）与 `gateway_url`（`AGENT_ENGINE_GATEWAY_URL`，默认 `http://127.0.0.1:8000/api/agent-engine/v1`） | **成立** | `config.py:25-28`（两个 env 常量 + DEFAULT_GATEWAY_URL 字面量完全一致）；`:46-47` 字段；`:77-79` env 覆盖优先、否则默认 `repo_root()/data/agent-engine/agent`。测试 `TestConfig::test_agent_dir_and_gateway_defaults` 断言 `agent_dir.parts[-2:]==("agent-engine","agent")` 与默认 URL 相等，并测 env 覆盖。 |
| 3 | `supervisor.start()` 在 spawn 前调 `ensure_agent_dir`，`OSError` fail-closed 且不 spawn；`_env()` 注入 `AGENT_ENGINE_AGENT_DIR` | **成立** | `supervisor.py:78-81` `try: ensure_agent_dir(cfg) except OSError: return _refuse(...)`，位于 `:88` `_proc.start(...)` 之前；`_refuse` 不触碰 `_proc`（:51-57）。`_env()` 于 `:38` 注入 `AGENT_ENGINE_AGENT_DIR`。测试 `test_start_refuses_when_agent_dir_unwritable` 用「文件当目录」构造 `NotADirectoryError`(⊂OSError)，断言 `running is False` 且 `proc.calls==[]`（未 spawn）；`test_start_materializes_agent_dir_and_injects_env` 断言两文件落 tmp_path 且子进程 env 含该键。 |
| 4 | 网关 `stream=true`→SSE；帧序 role→content→`finish_reason:"stop"`→`[DONE]`；失败态在开流前返回 504/503；`max_completion_tokens` 与 `max_tokens` 等价透传；不伪造 usage | **成立** | `agent_engine_gateway_api.py:85-92` `_sse_body` 依次 yield role 帧、content 帧、finish 帧、`data: [DONE]\n\n`；`:97-103` 先 `await llm_service.chat(...)`，`:100` 传 `max_tokens=req.max_tokens or req.max_completion_tokens`，`:103-105` `_failure` 判定后再抛（此时**尚未**构造 StreamingResponse），`:109-115` 才返回 `StreamingResponse(media_type="text/event-stream")`。usage：代码全文无 usage 字段，未伪造。测试 `test_stream_true_emits_sse_frame_order` 逐帧断言 object 类型、`delta.content=="hello"`、`finish_reason=="stop"`、末帧 `data: [DONE]`；`test_stream_failure_still_fails_closed` 断言 503；`test_max_completion_tokens_forwarded` 断言下游收到 `max_tokens==64`。另核对 SDK 侧 `pi-ai/dist/api/openai-completions.js:293` `if (chunk.usage)` 为可选、`:307` finish_reason 为必需，故「不发 usage」与「发 finish_reason」两端兼容，claim 自洽。 |
| 5 | 引擎侧 `config.ts`/`runtime.ts`/`main.ts` 把 agentDir 传到 `createAgentSession` 与 `DefaultResourceLoader`，不再用 SDK `getAgentDir()` 默认值 | **成立** | `grep -rn "getAgentDir\|agentDir" agent-engine/src` 无 `getAgentDir` 命中；`runtime.ts` 在 `options.agentDir` 处同时传给 `new DefaultResourceLoader({agentDir})` 与 `createAgentSession({agentDir})`（diff 中 `agentDir: this.options.agentDir` 两处）；`main.ts` 构造 runtime/agent 时透传；`config.ts` 新增 `agentDir` 字段。`npx tsc --noEmit` exit 0（类型层面 agentDir 必填已贯通）。 |
| 6 | 架构数字未变：48 jobs / 19 collectors / 87 routers / 138 services / 66 core_routers | **成立** | `python3 scripts/generate_meta.py --check` 实际输出：`OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})`，并附 AGENTS.md 数字 7/7、版本一致性通过。 |
| 7 | `backend/tests/test_agent_engine.py` 与 `agent-engine/tests/config.test.ts` 新增用例是真实断言，且不污染真实 `data/agent-engine/` | **成立** | 后端：`.venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q` → `42 passed, 1 warning in 2.65s`；新增用例断言见上（models.json baseUrl/api enrolled、settings 精确 dict、无 secret 子串、二次调用 `stat().st_mtime_ns` 不变即幂等、SSE 帧序、503、max_completion_tokens、env 注入、OSError 拒绝）。污染：跑测试前后 `ls data/agent-engine` 均为 `No such file or directory`；所有物化用例均用 `tmp_path`；`git check-ignore -v data/agent-engine/agent/models.json` 命中 `.gitignore:37:data/agent-engine/`。前端：`npx vitest run` → `Test Files 3 passed / Tests 26 passed`。 |
| 8 | （额外）网关对 pi 的 `tools`/`tool_choice` 透传能力 | **成立（缺陷存在）** | `ChatCompletionRequest.model_fields` 仅含 messages/model/max_tokens/max_completion_tokens/temperature/stream/stream_options，实测构造 `ChatCompletionRequest(..., tools=[...], tool_choice="auto")` 后 `model_dump()` 中 `tools`/`tool_choice` 均为 `None`（pydantic 默认 `extra=ignore` 静默丢弃）；`ai_hub/gateway.py` 的 `chat()` 签名亦无 tools 参数。而 `pi-ai .../openai-completions.js` 会把 `tools` 放进请求体。⇒ 经本网关时 pi 只能拿到纯文本答复、永远收不到 `tool_calls`，工具链在接线层即失效。该点不属 7 项主张，但会影响 B4「引擎可用」的实际达成，须显式登记（若属后续批次范围，需在 B4 交付说明中点明未覆盖）。 |
| 9 | （额外）`status()` 崩溃自动重启路径是否同样 fail-closed 物化 agentDir | **成立（缺口存在）** | `supervisor.py:63-67` `status()` 在 token 已配置时调 `_proc.poll(... env=_env(cfg))`；`process_supervisor.poll` 在探测到意外退出时会**自动重启**（直接 `Popen`，不经过 `supervisor.start()`），因此该路径既不调 `ensure_agent_dir` 也无 `OSError` 拒绝。正常情形下文件已在首次 start 落盘可复用，故危害低；但若运行期 agentDir 被移除，重启后引擎仍会被拉起而非 fail-closed。 |
| 10 | （额外）`max_tokens` 与 `max_completion_tokens` 同时出现时的语义 | **成立（低危偏差）** | `agent_engine_gateway_api.py:100` `req.max_tokens or req.max_completion_tokens`：两者同时给出时后者被静默忽略，并未合并/校验冲突。pi 正常只发 `max_completion_tokens`，实际不触发；但「等价透传」在双字段场景非严格成立，现有测试未覆盖该组合。 |
| 11 | （额外）端到端实跑：真实 pi 子进程经网关命中 ai_hub 的完整链路 | **无法判定** | 单测全部 mock（`monkeypatch` 掉 supervisor/`llm_service`/`_proc`），未启动真实 pi 进程；仓库内无真 provider 凭据，`agent_engine` gate 默认关。缺一次真实「start → 子进程 → 网关 → ai_hub → 回 SSE」的联通验证。 |

---

## 不成立项复现

无（0 项）。

---

## 无法判定项缺口

- **#11 端到端联通未验证**：需在具备真实 provider（或本地假 provider）与 `agent_engine` gate 打开的环境下，`supervisor.start()` 拉起真实 pi 子进程并完成一次 `chat.completions` 往返；本次受「只读、无真凭据/gate 默认关」限制未执行。缺口不影响第 1–7 项之代码级成立性，但 B4「引擎真正接上」的运行时结论仍待补证（并与 #8 tools 缺失叠加——即便联通，工具调用仍不通）。

---

总计: 成立 10 / 不成立 0 / 无法判定 1