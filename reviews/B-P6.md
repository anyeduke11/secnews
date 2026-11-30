# B-P6 — v0.8.10 P6 收口批 独立只读复核

> **复核人**: 无上下文独立 reviewer（F5 门禁）
> **日期**: 2026-11-30
> **方式**: 只凭仓库文件原文 + 自行复算/复跑；除本文件外未修改任何仓库文件；未 commit / tag / push。
> **结论先行**: **可收口**（详见 §5）。阻断项 0。

---

## 1. 复核范围与命令清单（实际执行 + 关键输出原文）

复核对象 = 本轮工作区未提交改动（5 个引擎 fail-closed 文件 + 版本族文档 + 3 个新增留档/脚本，见任务清单）。

实际执行的只读命令与关键输出：

| # | 命令 | 关键输出（原文摘录） |
|---|---|---|
| C1 | `python3 scripts/generate_meta.py --check` | `OK: ARCHITECTURE.md matches code ({"jobs": 52, "collectors": 19, "routers": 92, "services": 146, "core_routers": 71})` / `OK: AGENTS.md 数字一致性校验通过 (7/7 文档)` / `OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)` / `EXIT=0` |
| C2 | `.venv/bin/python3 -m pytest backend/tests/test_agent_engine.py -q` | `69 passed, 1 warning in 13.59s` |
| C3 | `.venv/bin/python3 scripts/drill_v0810_t3.py --only tools` | `T3-①: PASS — deny-all 下无执行; 白名单下 bash 生效(阳性对照成立)` |
| C4 | `.venv/bin/python3 scripts/drill_v0810_t3.py --only restart` | `supervisor %s exited rc=%s; restart %s/%s` … `T3-④: PASS — kill → 降级(health 不可达) → 自动重启 → 健康恢复` |
| C5 | `grep APP_VERSION backend/version.py` / `grep '"version"' frontend/package.json` / `grep 当前状态 AGENTS.md` | `155:APP_VERSION = "0.8.10"` / `4:  "version": "0.8.10",` / `3:> **当前状态 (2026-11-30, v0.8.10)** ...` |
| C6 | 读 SDK `.../pi-coding-agent/dist/core/sdk.js:145-321` | `const allowedToolNames = … : (options.tools ?? …)` / `const initialActiveToolNames = (selectedToolNames ?? defaultToolNames).filter(...)` / `usesDefaultTools: (options.tools === undefined …)` |
| C7 | `ls -la agent-engine/dist/{config,runtime,main}.js` 与 `cat dist/config.js` | 三产物 mtime `11月 30 09:37`（与 `src` 同）；`dist/config.js` 含 fail-closed 逻辑原文；`dist/runtime.js:32 tools: this.options.tools ?? []` |
| C8 | 读 `docs/CHANGELOG.md:1-35` | 行 5 `### v0.8.10 P6 收口`；行 14 `### v0.8.10 P5 跟踪与理解`；行 21 的「全量 pytest 4825 passed」隶属 **P5** 条目而非 P6 |

环境：`node v26.4.0`（`/opt/homebrew/bin/node`）；演练脚本纯本地回环，无外网调用。

---

## 2. 逐条主张判定表

### 主张 1 — fail-closed：引擎工具默认零暴露

| 判定 | **成立** |
|---|---|
| 证据 | ① `agent-engine/src/config.ts:78-79`：`rawTools = (env.AGENT_ENGINE_TOOLS ?? "").split(",").map(trim).filter(Boolean)`；`tools = rawTools.length===1 && rawTools[0].toLowerCase()==="none" ? [] : rawTools` → 未设置→`[]`、"none"→`[]`、`" , "`→`[]`。② `agent-engine/src/runtime.ts:65`：`createAgentSession({…, tools: this.options.tools ?? []})`（恒传）。③ `agent-engine/dist/main.js:19`：`tools: config.tools` 透传给 `SdkAgentRuntime`。④ `backend/agent_engine/supervisor.py:40`：`env.setdefault("AGENT_ENGINE_TOOLS","none")`。⑤ SDK 语义核实（C6）：`tools: []` 下 `toolModifiers` 未定义 → `selectedToolNames=[]` → `allowedToolNames=[]` → `initialActiveToolNames=[]`、`usesDefaultTools=false`，即零工具可用。⑥ 双侧单测：`config.test.ts` 断言三种空输入 `toEqual([])`、白名单 `["read","bash","grep"]`；`test_agent_engine.py:70-82` 断言 `delenv→"none"`、`setenv "read,grep"→保留`。⑦ 端到端：C3 演练 ① PASS（deny-all 无执行 + 白名单 bash 生效）。 |

> **非功能瑕疵（见 §4 S1）**：`agent-engine/src/runtime.ts:35` 接口注释仍写「未配置时不传, 沿用 SDK 默认工具集」，与同文件 line 64「tools 恒传 (fail-closed)」及实际 `?? []` 矛盾。属注释/spec 漂移，**不影响** fail-closed 行为（`options.tools` 为 undefined 时 `?? []` 仍得 `[]`，已在 C3 实测）。

### 主张 2 — 演练四项均取得真实运行证据，且 ① 有阳性对照（可失败）

| 判定 | **成立** |
|---|---|
| 证据 | ①（C3 实跑）：`scripts/drill_v0810_t3.py::drill_tools` 设计 = 负向 `tools=None`（→supervisor setdefault "none"）断言 `neg_marker` **不存在**，正向 `tools="bash"` 断言 `pos_marker` **存在**；仅 `neg_ok and pos_ok` 才 PASS，任一失败分别落 `FAIL`（假阴性：无工具仍执行）/`无法判定`（阳性对照未触发）。实跑输出 `T3-①: PASS — deny-all 下无执行; 白名单下 bash 生效(阳性对照成立)`。② ③：`drill_gateway`/`drill_redaction` 复用 pytest 节点 `TestGatewayOutbound::test_tlp_red_rejected_without_model_call`、`TestOutboundRedaction::test_tokenize_and_rehydrate_roundtrip`、`TestGatewayOutbound::test_messages_tokenized_before_upstream` / `test_response_placeholders_rehydrated`——这些节点在 C2 全文件跑中 **69 passed** 覆盖，且 `:863` 节点断言 `r.status_code==403` + `called == []`（零 ai_hub 调用）。④（C4 实跑）：`drill_restart` kill 后断言 `health_after_kill is False` + `restarts>=1` + `health_recovered True` + `pid_after!=pid_before`；实跑输出 `T3-④: PASS …`（日志见 `exited rc; restart`）。`dist` 产物新鲜（C7，mtime 09:37 与 src 同、内容含 fail-closed），故演练跑在当前源码构建物上。演练①「可失败」设计经本人复算成立（对照法会在业务回退时变红）。 |

### 主张 3 — 版本单一真源 = 0.8.10 且全链一致，generate_meta 通过

| 判定 | **成立** |
|---|---|
| 证据 | `backend/version.py:155 APP_VERSION = "0.8.10"`；`frontend/package.json:4 "version": "0.8.10"`；`AGENTS.md:3 「当前状态 (2026-11-30, v0.8.10)」`。C1 `generate_meta.py --check` exit 0 且明示「AGENTS.md 版本一致性校验通过 (version.py 单一真源)」。三者一致、门通过。 |

### 主张 4 — 诚实性：未把未完成写成 PASS

| 判定 | **成立** |
|---|---|
| 证据 | ① 发布门留档 `docs/audit/V0810_RELEASE_GATE_2026-11-30.md` 门 1「全量 pytest 0 failed」标 **`⏳ 实跑中 / 待填`**，并列入「tag 授权前置」第 1 项「实跑结果回填后确认」——**未**写成通过。② 演练留档 `docs/audit/V0810_PILOT_DRILL_2026-11-30.md:106-117` 如实披露「首轮 ④ 未过（health_recovered=false，未判 PASS）」，并列「三条已知限制」。③ 演练留档 §结论明言「实现侧判定四项 PASS；依 F5 门禁，最终结论以无上下文独立复核 `reviews/B-P6.md` 为准」——未自我封 PASS。④ C8 核实：CHANGELOG 的「全量 pytest 4825 passed」隶属 **P5** 条目，P6 收口条目（行 5-12）未声称全量 pytest，与发布门门 1「待填」不矛盾。 |

---

## 3. 阻断项

**无。** 四条主张均「成立」，无功能性 fail-closed 缺口，演练四项均由本人现场复跑或经整文件 pytest 覆盖并通过。

---

## 4. 建议项（非阻断）

- **S1（注释/spec 漂移）**：`agent-engine/src/runtime.ts:35` 接口字段注释「工具白名单; 未配置时不传, 沿用 SDK 默认工具集」与同文件 line 64 注释「tools 恒传 (fail-closed)」及代码 `?? []` 自相矛盾（同文件内两处注释打架）。行为已实测 fail-closed，**非功能缺陷**；但本项目有「spec 漂移禁止」纪律，建议同批把 line 35 注释改为「工具白名单; 未配置视为 `[]` = 不暴露任何工具（fail-closed）」，避免后续维护者被旧注释误导为"不传即默认全工具"。
- **S2（措辞略乐观）**：`docs/audit/V0810_RELEASE_GATE_2026-11-30.md:5` 首句结论「发布门主体已绿」与门 1 `⏳ 待填` 并存。诚实性未被破坏（门 1 已如实标待填且在 tag 前置清单里），但建议措辞收紧为「除门 1（全量 pytest，实跑回填中）外已绿」，与下方逐项表口径完全一致。

---

## 5. 总结论

**可收口。**

一句话理由：四条主张全部成立——引擎工具默认 fail-closed 已由「源码 + SDK `tools:[]` 语义 + 双侧单测 + 现场演练①(含阳性对照)」四重证据链证实，T3 四项经本人现场复跑（① `--only tools`、④ `--only restart`）与整文件 pytest（②③ 69 passed）真实验证通过，版本单一真源 0.8.10 与全链一致且 `generate_meta.py --check` 通过，留档未把门 1「待填」写成 PASS；无阻断项，仅 2 条非阻断建议（同文件注释漂移 + 发布门措辞）。
