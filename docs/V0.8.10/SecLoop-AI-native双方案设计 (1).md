# SecLoop AI Native 架构设计 · 双方案（DeepSeek Harness / Pi）

- **关联文档：** 《一个人的安全部安全工作助手 PRD》v2.1
- **文档版本：** v1.0（2026-11-20）
- **设计命题：** 一个合格的安全助手要能够**理解**（把四类资讯转化为情报与建议）并**跟踪**（跨天候盯住漏洞 SLA、案件处置、合规时限、例行任务直到闭环）。AI native 意味着 Agent 是产品的心脏而不是附加功能：业务对象是 Agent 的工具与记忆，工作流是 Agent 的循环与触发器，人是决策者与验收者。
- **交付内容：** 方案 A（基于 DeepSeek Harness 二次开发）与方案 B（基于 Pi 二次开发）两套完整设计 + 对比与推荐。
- **继承约束：** 免 Docker、数据本地、单进程优先、AI 可选本地模型（Ollama/OpenAI 兼容端点）、一切处置动作人工确认。

---

## 1. 底座调研事实（2026-11 检索核实）

### 1.1 DeepSeek Harness（dsh）

| 项 | 事实 |
| --- | --- |
| 出品/协议 | DeepSeek AI，MIT，2026-08-13 开源 v0.1 开发者预览版 |
| 定位 | Agent 运行时框架（"Model + Harness = Agent"），非成品应用 |
| 架构 | "一切皆插件"，基于 Cordis 元框架（论文《A Programming Paradigm for Spatiotemporal Composability》）；模型适配器、工具注册表、Agent 循环、会话日志、沙箱、存储、审批策略、Web UI 全部是插件，无特权内核，热插拔且卸载自动回滚副作用 |
| 技术栈 | Node.js/TypeScript；`npx @deepseek-ai/dsh web` 启动 Web UI（默认 127.0.0.1:3080）；源码 pnpm 构建；另有 Python SDK 与捆绑运行时、headless 模式、ACP（Agent Client Protocol）接口 |
| 运行模式 | 标准 / PTC（程序化工具调用，模型写代码合并多轮工具调用）/ 极简 / 创造（运行时内省与插件试验）四种预设，Profile/Bundle 配置组装 |
| 会话与审计 | Append-only 事件溯源日志（系统提示/推理/工具调用/审批全记录），支持 fork/resume/compaction/replay；内置 token 计量与工具耗时埋点 |
| 安全 | 工具执行管道含前置策略拦截、沙箱守卫、审批分级（read-only / workspace-write / danger-full-access）；POSIX bash 沙箱链，Windows ACL 受限令牌 |
| 多 Agent | 子代理 spawn/fork、后台任务；Super-agent 原型（Router/Worker 双层、事件 Trigger 两级过滤、Watchdog 外部控制环）已开源但**属实验探索非正式产品** |
| 模型 | 模型无关，官方适配 DeepSeek 系列，支持 OpenAI 兼容端点与约 40 家提供方 |
| 生态 | 插件生态爆发式增长（社区插件数以万计，官方筹建插件市场） |
| **关键风险** | 官方明示**开发者预览、将有破坏兼容性变更、会话格式不承诺兼容**，建议评估与内部试验用途 |

### 1.2 Pi（earendil-works/pi，原 badlogic/pi-mono）

| 项 | 事实 |
| --- | --- |
| 出品/协议 | Mario Zechner（badlogic，libGDX 作者）发起，earendil-works 组织维护，MIT |
| 定位 | "Tools for building AI agents"——极简 Agent 工具链，提供原语而非成品 |
| 架构 | TypeScript monorepo 分层包：**pi-ai**（统一 20+ 家 LLM API，token/成本追踪）、**pi-agent-core**（Agent 循环/状态/事件流/Steering 与 Follow-up 消息队列/工具前后钩子/上下文压缩）、**pi-coding-agent**（CLI 主产品，暴露 **SDK/RPC/print-JSON/interactive** 四种运行模式）、pi-tui（终端 UI）、**pi-web-ui**（框架无关 Web Components 聊天组件）、pi-chat（Slack 集成）、pi-pods（vLLM GPU 部署管理） |
| 极简哲学 | 核心仅 read/write/edit/bash 四工具，系统提示 <1000 token；**刻意不内置** MCP、子代理、权限弹窗、Plan 模式、内置 Todo——全部经 Extensions（TypeScript）/Skills（Markdown）/Prompt Templates/Pi Packages 按需装配 |
| 会话 | JSONL 树状会话（id/parentId），任意节点分叉，完整保留 |
| 扩展点 | ExtensionAPI 可注册自定义工具/命令/UI，`tool_call` 事件钩子可拦截审批（社区有危险命令确认示例）；可替换内置工具、新增 provider |
| 工程验证 | **OpenClaw 的核心运行时即基于 Pi SDK 构建**——SDK 嵌入做产品级应用有成熟先例；社区包生态数千计 |
| 模型 | pi-ai 统一接入 OpenAI/Anthropic/Google/DeepSeek 等，支持自定义 OpenAI 兼容端点（可指 Ollama） |
| **关键风险** | 内核极简意味着调度器、审批流、业务 UI、多 Agent 编排都要自建（或装社区包）；项目迭代快但核心抽象小、源码可审计（核心循环数百行级） |

### 1.3 对选型的核心判断

两者都是 MIT、Node/TS、模型无关、免 Docker 可原生运行，都满足硬约束。本质差异：

- **dsh = 全装修的 Agent 运行时**：UI/审批/沙箱/审计回放/子代理开箱即有，二次开发方式是**写插件组装**；代价是预览期兼容性风险与较重的概念体系（Profile/Bundle/Cordis）。
- **Pi = 毛坯 Agent 内核**：循环/工具/会话原语极干净，二次开发方式是**SDK 嵌入自己的产品**；代价是产品层（UI/调度/审批）全部自建，但这恰好是 SecLoop 作为"领域产品"本来就要做的部分。

---

## 2. 方案 A：基于 DeepSeek Harness 二次开发（插件组装路线）

### 2.1 总体架构

不 fork dsh 源码，以**自定义插件包 + 专属 Profile** 组装出 "SecLoop on dsh" 发行版。dsh 提供 Agent 运行时与通用 Web UI，SecLoop 业务全部实现为插件：

```
┌────────────────────────── SecLoop Profile（dsh 运行时）──────────────────────────┐
│                                                                                  │
│  dsh 原生插件（复用）                                                              │
│  ├ 模型适配器（DeepSeek / OpenAI 兼容端点→Ollama）                                  │
│  ├ Agent Loop / 子代理 spawn·fork / PTC 模式                                      │
│  ├ Append-only 会话日志 + Trajectory 回放（= 天然审计层）                           │
│  ├ 沙箱 + 审批策略（read-only / workspace-write 分级）                             │
│  └ 通用 Web UI（对话/轨迹/设置）                                                   │
│                                                                                  │
│  SecLoop 自研插件（本方案开发主体）                                                 │
│  ├ secloop-store     业务存储服务：SQLite(FTS5+sqlite-vec)+Markdown 卡片目录        │
│  │                   暴露服务接口：资产/资讯/知识卡/工单/案件/IOC/义务/例行任务 CRUD    │
│  ├ secloop-feeds     资讯接入：RSS 抓取器+去重+全文清洗；新文章以事件(Trigger)发布     │
│  ├ secloop-intel     理解管道工具：classify_article / extract_intel(分型模板) /      │
│  │                   match_assets / score_relevance / rag_search                  │
│  ├ secloop-advice    三类建议工具：gen_protection / gen_detection / gen_emergency   │
│  │                   （产出 draft，写回 store，等待人工确认事件）                    │
│  ├ secloop-track     跟踪引擎：状态机流转工具 + 内置调度器（SLA/义务/例行/IOC 到期）   │
│  │                   到期事件→Trigger→唤醒 Agent 生成提醒/催办                      │
│  ├ secloop-roles     五角色 Agent 预设（情报员/漏洞管理员/应急参谋/合规秘书/撰写人）   │
│  │                   = 五套 system-prompt 插件 + 子代理委托配置                     │
│  ├ secloop-privacy   出站脱敏策略插件：资产/案件/合规属性代号化后才可进云端模型上下文  │
│  └ secloop-ui        业务面板插件：资讯流/看板/案件页/仪表盘（挂入 dsh Web UI，       │
│                      或以 ACP/headless 驱动独立 React 前端）                        │
└──────────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 "理解"如何实现

- `secloop-feeds` 抓到新文章 → 发布事件 → 触发**情报员子代理**会话：调用 classify→extract→match→score 工具链，结果经 store 落库（draft 态）。
- 批量场景用 **PTC 模式**：模型生成一段编排脚本一次性处理当日全部新文章，减少 LLM 往返（dsh 原生能力，适合每日简报流水线）。
- 分型提取模板、ATT&CK 数据、四类资讯 SOP 以 **dsh skill/上下文注入插件**提供。
- 人工在 UI 确认/修正 → store 状态 draft→confirmed，确认事件本身进入 append-only 日志，**谁在何时确认了什么天然可审计**。

### 2.3 "跟踪"如何实现

- **状态机在 store 插件**（SQLite），不在会话里——会话可丢，业务状态不可丢。
- `secloop-track` 内置调度器（node-cron 级）：SLA 临期/逾期、义务截止、例行任务、IOC 有效期、案件报告倒计时（关基 1h/机关 2h/其他 4h）到点发布 Trigger。
- Trigger 唤醒对应角色子代理：生成催办/升级建议 → Webhook 通知插件外发 → 人处理 → 状态流转工具更新。
- **Watchdog 会话**（借鉴 Super-agent 外部控制环思路，用 dsh 定时消息自实现）：每日巡检队列积压、抓取失效源、逾期清单，产出每日简报。
- 演进路径：待 dsh Super-agent（Router/Worker）成熟后，把"多角色并行盯办"迁移到官方架构；当前不依赖实验特性。

### 2.4 UI 策略（两档）

- **A1 快速档**：直接用 dsh Web UI（对话+轨迹+审批），业务面板以 UI 插件挂入；开发量最小，但产品形态偏"Agent 工作台"而非"安全业务系统"。
- **A2 产品档**：dsh 以 headless/ACP 服务运行，独立 React 前端做完整业务 UI（PRD v2.1 的看板/案件页/仪表盘），对话组件嵌 ACP 流。开发量增加，产品形态完整。

### 2.5 部署与隐私

- Node.js ≥ 20 原生运行，`install.sh` 拉取锁定版本 dsh + SecLoop 插件包，systemd 用户服务；**无 Docker**。
- 模型：DeepSeek API / 任意 OpenAI 兼容端点 / 本地 Ollama；`secloop-privacy` 在工具管道前置拦截，敏感对象代号化。
- 业务数据全部在本地 SQLite + Markdown；dsh 会话日志亦本地。

### 2.6 工作量与风险

| 项 | 评估（粗估，供排期参考） |
| --- | --- |
| 自研插件 8 个 + Profile 组装 | 约 8~12 人周（A1 档）；A2 档另加前端 4~6 人周 |
| 复用收益 | UI/审批/沙箱/审计回放/子代理/PTC 全部免建，审计能力是两案中最强 |
| **风险 1：预览期破坏性变更** | 官方明示不承诺兼容。对策：锁定 dsh 版本+插件适配层隔离；业务数据独立于会话格式存储；升级前回放测试 |
| 风险 2：Cordis/Profile 概念学习成本 | 团队需掌握插件服务/事件/副作用回滚模型；对策：先做最小 Profile 验证 |
| 风险 3：业务 UI 受宿主框架约束 | A2 档可解，但等于维护两套 UI 集成 |
| 风险 4：生态快速演化带来的诱导性范围蔓延 | 坚持 PRD 非目标，插件市场能力按需引入 |

---

## 3. 方案 B：基于 Pi 二次开发（SDK 嵌入路线）

### 3.1 总体架构

走 **OpenClaw 同款路线**：SecLoop 是一个独立的 Node/TS 产品，把 `pi-agent-core`（或 `pi-coding-agent` SDK）作为内嵌 Agent 引擎；业务层、调度器、UI 全部自有，Agent 能力经 Extensions 注入。

```
┌────────────────────────── SecLoop 产品（自有 Node 服务）──────────────────────────┐
│                                                                                  │
│  业务层（自有，产品主体）                                                          │
│  ├ Fastify/Hono API + React 前端（完整业务 UI：资讯流/看板/案件/仪表盘）             │
│  ├ store：SQLite(FTS5+sqlite-vec) + Markdown 卡片目录（与 PRD v2.1 数据模型一致）   │
│  ├ feeds：RSS 抓取/去重/全文清洗（node-cron 调度）                                 │
│  ├ tracker：状态机 + 调度器（SLA/义务/例行/IOC/报告倒计时）→ 事件总线               │
│  └ notifier：Webhook（企微/钉钉/飞书）                                            │
│                                                                                  │
│  Agent 层（Pi SDK 嵌入）                                                          │
│  ├ createAgentSession（pi-coding-agent SDK）/ pi-agent-core Agent 实例池           │
│  ├ pi-ai：统一模型接入（DeepSeek/OpenAI 兼容/Ollama 本地端点），token 成本追踪       │
│  ├ Extensions（TypeScript，本方案开发主体）：                                      │
│  │   secloop-tools：classify/extract/match/score/rag_search/                      │
│  │                 gen_protection·detection·emergency/                            │
│  │                 card_create/task_create/case_update/ioc_import/obligation_add │
│  │                 （全部读写业务层 store，产出 draft）                            │
│  │   secloop-guard：tool_call 前置钩子——写操作一律 draft、危险命令拦截、            │
│  │                 云端模型出站脱敏（资产/案件/合规属性代号化）                     │
│  ├ Skills（Markdown 领域知识，零代码）：四类资讯处理 SOP / ATT&CK 速查 /            │
│  │   合规时限卡（含法规来源与"不构成法律意见"声明）/ 应急处置规程 / 检测规则写法      │
│  ├ Prompt Templates：五角色（/intel /vuln /ir /compliance /report）                │
│  └ 会话：JSONL 树状会话本地落盘（审计与分叉复盘）+ 业务事件另记 SQLite 审计表        │
│                                                                                  │
│  对话 UI：pi-web-ui 聊天组件嵌入 React 业务页（案件页内嵌应急参谋对话等）            │
└──────────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 "理解"如何实现

- feeds 抓到新文章 → 事件总线 → 后台以 SDK 起一个**情报员会话**（print/JSON 或 SDK 模式，无终端）：注入文章与画像上下文，Agent 依次调用 secloop-tools 完成分型→提取→资产匹配→评分→三类建议，全部 draft 落库。
- 每日简报：调度器定时起"撰写人"会话，输入当日统计与高优先情报，产出简报 Markdown。
- Skills 让领域知识**以 Markdown 维护**：安全运营者（非程序员）也能改 SOP——这是 Pi Skills 标准对安全团队的独特价值。
- 上下文成本优势：Pi 极简系统提示（<1000 token）+ 按需注入，批量处理资讯的 token 开销显著低于重提示框架（社区基准显示每轮上下文约为同类工具 1/3，具体以自测为准）。

### 3.3 "跟踪"如何实现

- **tracker 是自有业务模块**（不依赖 Agent 框架）：状态机+调度器到点发事件。
- 事件 → 起对应角色 Agent 会话生成催办/升级建议 → notifier 外发 + 站内提醒；人确认后经 secloop-tools 流转状态。
- **Watchdog 定时会话**：每日巡检逾期/积压/失效源；会话 JSONL 留痕可回放。
- 长任务（如全量资产影响面排查）用 SDK 后台会话 + Steering 消息中途纠偏（pi-agent-core 原生支持）。
- 多角色并行 = 多 Agent 实例（进程内池化管理）；无需等待框架的子代理特性。

### 3.4 部署与隐私

- Node ≥ 20 原生运行；`install.sh` 装依赖+初始化数据目录+systemd 用户服务；前端构建产物由自有服务静态托管，可打包单可执行（Node SEA/pkg 类方案）；**无 Docker**。
- pi-ai 自定义端点指向本地 Ollama 即全离线；secloop-guard 钩子强制脱敏与 draft 规则，**安全边界写在自己的代码里**，不依赖上游框架行为。

### 3.5 工作量与风险

| 项 | 评估（粗估，供排期参考） |
| --- | --- |
| 业务层+UI（PRD 本来就要建） | 约 10~14 人周 |
| Agent 层（Extensions+Skills+角色模板+会话池） | 约 3~5 人周（内核与模型接入全复用） |
| 复用收益 | pi-ai 免建模型适配；agent-core 免建循环/压缩/事件流；pi-web-ui 免建聊天组件；SDK 嵌入有 OpenClaw 级先例 |
| 风险 1：审批/沙箱/调度全自建 | 本就是 PRD 需求（人工确认/不执行目标操作），自建反而边界清晰；危险命令拦截用 tool_call 钩子实现 |
| 风险 2：上游迭代与包名迁移 | 仓库已从 badlogic/pi-mono 迁至 earendil-works/pi，包名有 @mariozechner→@earendil-works 演变；对策：锁定版本+适配层，核心抽象小（数百行级）必要时可 vendor 冻结 |
| 风险 3：无内置多 Agent 编排 | 进程内实例池自管，复杂度可控；社区有 sub-agent 扩展可选 |
| 风险 4：团队需 TS 能力 | 与方案 A 相同；若团队只有 Python，可保留 Python 业务层+Pi RPC 子进程（混合栈，复杂度+） |

---

## 4. 两案对比与推荐

| 维度 | 方案 A：DeepSeek Harness | 方案 B：Pi |
| --- | --- | --- |
| 二次开发形态 | 写插件组装 Profile，宿主是 dsh | SDK 嵌入自有产品，宿主是 SecLoop |
| 产品主导权 | 受宿主框架与预览期变更约束 | 完全自有，内核可审计可冻结 |
| 开箱即得 | Web UI/审批/沙箱/审计回放/子代理/PTC | Agent 循环/模型接入/会话树/聊天组件 |
| 需要自建 | 8 个业务插件（+产品档独立前端） | 业务层+UI+调度+审批钩子（PRD 本就要建） |
| 审计能力 | 最强（append-only 全轨迹+replay 原生） | 良好（JSONL 会话树+自有审计表） |
| 理解管道批量效率 | PTC 模式原生优势 | 极简上下文+SDK 批处理，token 成本低 |
| 跟踪机制 | Trigger+子代理+Watchdog（Super-agent 为实验性演进） | 自有 tracker+会话池+Watchdog，全部确定性代码 |
| 领域知识维护 | skill/上下文注入插件 | **Skills=Markdown，安全运营者可直接维护 SOP** |
| 成熟度风险 | 高（官方明示预览期破坏性变更、会话格式不兼容） | 中低（核心极简稳定，OpenClaw 生产验证；包名迁移需锁版本） |
| 生态 | 插件市场爆发期，可借力的通用能力多 | 包生态数千计，偏编码场景 |
| 与 PRD v2.1 契合 | 需把"网站产品"装进"Agent 工作台" | 天然就是"网站产品内嵌 Agent" |
| 粗估总工作量 | A1 档 8~12 人周 / A2 档 12~18 人周 | 13~19 人周（业务 UI 完整） |
| 适合谁 | 想快速得到可审计 Agent 工作台、能容忍预览期折腾、深度绑定 DeepSeek 生态 | 要做长期维护的领域产品、要完全掌控 UI 与安全边界、单人/小团队维护 |

**推荐：方案 B（Pi）为主方案。** 理由：
1. SecLoop 的本质是**有 Agent 心脏的业务产品**，不是 Agent 工作台——看板/案件页/合规追踪这些确定性功能不该依赖预览期框架的 UI 与兼容性。
2. "跟踪"要求**确定性**：SLA 倒计时、法定报告时限这类合规红线必须跑在自己写的调度器与状态机上，Agent 只负责生成建议；方案 B 的边界天然如此，方案 A 也能做到但要把关键逻辑从宿主生态里隔离出来。
3. Pi 的 SDK 嵌入有 OpenClaw 级生产先例，MIT+极简内核意味着最坏情况可 vendor 冻结，长期维护风险最低。
4. Skills=Markdown 让安全 SOP 由安全人自己维护，契合"一个人的安全部"自我演进。

**方案 A 的合理用途**：作为**快速验证原型**——先用 dsh 标准模式+两三个最小插件（store/intel/track）一周内跑通"理解+跟踪"闭环验证产品假设，再决定是否投入方案 B 的产品化；或团队明确要深度绑定 DeepSeek 模型与插件生态时选 A2 档。

---

## 5. 对 PRD v2.1 的影响（选定后合并）

1. **技术栈章节替换**：Python/FastAPI 建议改为 Node/TS 栈（两案皆是）；SQLite+FTS5+sqlite-vec、Markdown 卡片、免 Docker、隐私开关等约束不变。若坚持 Python 业务层，方案 A 有官方 Python SDK、方案 B 可走 RPC 子进程，但均增加混合栈复杂度，不推荐。
2. **用户故事调整**：US-007（Provider 配置）改为复用 pi-ai/dsh 模型适配；US-013/027（建议引擎）实现为 Agent 工具+角色会话；新增"Agent 会话审计页""Skills/SOP 管理页"两个故事；其余业务故事（资产/工单/案件/义务/仪表盘）不受影响。
3. **新增非功能需求**：Agent 写操作一律 draft 的钩子级强制；模型出站脱敏在工具管道前置拦截；会话日志本地留存与业务审计表双轨。

## 6. 待确认

1. 选定主方案（推荐 B）？是否先用方案 A 做一周期原型验证？
2. 团队技术栈是否接受 Node/TypeScript（两案共同前提）？
3. 模型默认接 DeepSeek API 还是本地 Ollama 优先（影响默认配置与成本测算）？

---

内容由 AI 生成
