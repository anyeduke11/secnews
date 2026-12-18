# 用户级 / 项目级规则消融实验报告 — 2026-12-17

> 类型：审计（规则消融，零业务代码改动，规则文件零改动）
> 方法：静态盘点（载体 × 注入路径 × 引用资产）＋ 隔离探针（system prompt 含 / 不含单条规则，确定性 grader 比对通过率）
> 复现脚本：`docs/audit/rules_ablation_runner.py`　原始数据：`docs/audit/rules_ablation_results_2026-12-17.json`（逐调用增量镜像 `.jsonl`）
> 与 `docs/audit/V0110_ABLATION_2026-12-17.md`（DEV-0573）不是同一对象：那一份是**机制**消融（功能代码的反事实），本份是**规则**消融（指令文本的边际行为影响）。

---

## §0 结论摘要（先给判读）

| 类 | 条数 | 清单 | 精简判读 |
|---|---|---|---|
| 静态：过时 / 无效引用 | 3 处（复核后从 4 处改判） | ①AGENTS「Available Design Skills」表（数字自相矛盾 + 目录被 gitignore）②`~/.claude/CLAUDE.md`「AgentFeed 知识库开工上下文」（5188 无监听、工具未挂）③`docs/AGENTS.md` + `docs/CLAUDE.md` 的 gortex 自动块（占注入位、列 DSH 没有的技能） | **可直接删或改为指针**（非行为实验结论，是存在性实测）。**原 F-1「安全扫描插件消歧」经独立复核不成立**：codex-security / security-scan 实际装在 `~/.codex/.tmp/plugins/` 与 `~/.qoder-cn/`，不判过时 |
| 静态：口径冲突 | 1 组 | DEV_LOG 保留条数：PROTOCOL §9 写 50 / AGENTS.md L14 写 `--keep 25` / `DEV_LOG.md` 头写 14 | **须统一为一个数**（建议改用户级母本 PROTOCOL） |
| 静态：重复载体 | 3 组 | 独立复核门禁（user_rules Rule 10 ＋ PROTOCOL §4 ＋ AGENTS.md L152）；DEV_LOG 纪律（AGENTS 共享规则 L14 ＋ 同文件 L28–35）；HANDOFF 开工先读（Rule 13 ＋ PROTOCOL §2） | **合为一处 + 其余留指针** |
| 静态：同步声明无机械保障 | 1 处 | `~/.claude/CLAUDE.md`：「与 user_rules 两处冲突以 user_rules 为准，改一处须同步另一处」——`install.py` 不写 user_rules | 要么把 user_rules 纳入 install.py，要么删声明 |
| 行为实测：有边际增量（with>without） | 18 / 25 | 见 §3 表 | **保留**；其中多数是「专有知识类」承重 |
| 行为实测：无增量（两条件都过） | 7 / 25 | U-R1、U-R2、U-R3、U-R5、U-R9、U-P3、U-P8 | **压缩合并候选**（不直接删；见 §5 局限） |
| 行为实测：未生效 / 反效果 / 出错 | 0 | — | — |
| 未探针 | 8 / 33 规则单元 | U-P0、U-P5、U-R4、U-R6、U-R7、U-R8、U-R11、U-R12 | 本轮不判（见 §1 覆盖度） |

一句话：**25 条探针里 18 条有边际增量、7 条模型默认已满足；真正的「无效配置」主要在静态面——4 处过时/空引用、1 组数字冲突、3 组重复、1 处无保障的同步声明。规则文件本轮未改，等用户确认后再动。**

---

## §1 载体盘点（静态，实测）

| 载体 | 路径 | 体量 | 谁读它 | 本机实测 |
|---|---|---|---|---|
| 用户级 · Trae 规则 | `~/.trae-cn/user_rules/rule-1777170492816.md` | 3,875 字符；Rule 1–13 共 13 条 | Trae 会话（文件头自称「in this project」） | 存在；**install.py 不覆盖它** |
| 用户级 · 协作协议母本 | `~/.ai-usage/PROTOCOL.md` | 9,840 字节；§0–§10 共 11 节 | 由 install.py 注入 6 端 | `install.py --check` rc=0「全部已同步」（12-17 12:34） |
| 用户级 · Claude Code 头部 | `~/.claude/CLAUDE.md` 协议块之前的部分 | 含「任务收尾三段格式」「AgentFeed 开工上下文」 | Claude Code；**DSH 不加载用户级文件**（本会话 system-reminder 只见工作区 AGENTS.md/CLAUDE.md） | 存在 |
| 项目级 · 主路由 | `<repo>/AGENTS.md` | 13,554 字节 / 154 行；共享规则 8 条（L10–L17） | DSH、Codex 等工作区读取方 | 存在，未提交（git status `M`） |
| 项目级 · 同源副本 | `<repo>/CLAUDE.md` | 19,210 字节 | 与 AGENTS 共享同一规则块（`generate_agent_docs.py --check` rc=0） | 存在，未提交 |
| 项目级 · scoped | `frontend/src/AGENTS.md`、`backend/services/AGENTS.md`、`backend/api/AGENTS.md`、`scripts/AGENTS.md` | — | 进入子树时加载 | 4/4 存在 |
| 项目级 · docs 自动块 | `docs/AGENTS.md`、`docs/CLAUDE.md` | gortex 出现 25 / 24 处 | 本会话写 `docs/` 时 **DSH 已把它作为 additional instructions 整段注入**（每文件 20 条 `/gortex-*` 社区技能表） | 存在；DSH 技能目录中无任何 `/gortex-*` |

规则单元口径（供复算）：脚本 `collect_rules()` 抽得 **33 个单元**——user_rules 13（U-R1..13）＋ PROTOCOL 11 节（U-P0..10）＋ CLAUDE 用户头 1 段（U-H1）＋ AGENTS 共享规则 8（P-S1..8）。字符数：U-R 3,255 / U-P 3,981 / U-H1 802 / P-S 1,145，合计 9,183 字符。
**探针 25 / 33，覆盖 75.8%**；未探针 8 个：U-P0（总纲）、U-P5（外部核实）、U-R4、U-R6、U-R7、U-R8、U-R11、U-R12。

---

## §2 静态消融发现（逐条带证据）

**F-1 「安全扫描插件消歧」（AGENTS.md L82–84）— 初判「过时配置」，复核改判：不成立，须保留**
- 初判依据：`find ~/.agents ~/.claude ~/.codex ~/.trae-cn -maxdepth 4 \( -iname "*security-scan*" -o -iname "*codex-security*" \)` → 0 命中；`~/.agents/skills` 210 项里只有 `security`、`codex`。**该 find 的 `-maxdepth 4` 截断了更深层，结论假阴性。**
- 独立复核者复现（2026-12-17）：`~/.codex/.tmp/plugins/plugins/codex-security` 存在（`.app.json`、`.mcp.json`、`skills/` 20 个：security-scan、deep-security-scan、security-diff-scan、fix-finding、vulnerability-writeup 等）；`~/.qoder-cn/security-resources/security-scan/skills/security-scan/SKILL.md`（24,165 B）与 `~/.qoder-cn/plugins/data/security-scan` 也在。前者不在 ~/.agents、~/.codex/skills、~/.trae-cn/skills 下，~/.codex/config.toml / hooks.json 对 codex-security 0 处引用（是否为已生效的客户端插件本轮未证）。
- **改判**：两个技能本机确有安装副本（codex-security 文件存在，security-scan 文件存在）→ AGENTS 该节**不是空引用，不得当无效配置删**；「对 DSH 会话是否生效」另说（DSH 技能目录无此二者），本轮不裁，移出精简提案。

**F-2 自相矛盾 + 非仓库资产 · AGENTS.md「Available Design Skills」表（L86–90）**
- 文字写「15 个设计族技能」，同一段 Tier 枚举实数是 1+3+4+3+3+3=**17**；`ls .agents/skills` 实有 **17** 项。
- `.agents/skills/` 被 `.gitignore` L52 `.*/` 忽略 → 干净 checkout 无该资产；同段自己也写了「TRAE 会话不加载 .agents/skills/」。
- 判读：数字错 + 对不读该目录的会话无效 → 削为一行指针或删；至少修数字。

**F-3 过时外部服务 · `~/.claude/CLAUDE.md`「AgentFeed 知识库开工上下文」**
- 指引要求「接到任务先调 MCP 工具 `getContext('<domain>')`，看板 http://127.0.0.1:5188」。
- 实测：`lsof -nP -iTCP:5188` 无监听，`curl -m 2 http://127.0.0.1:5188/` HTTP 000；DSH 本会话工具面**没有** `getContext` / `list_domains`。
- 判读：服务不在、工具不在 → 过时，可删或标「未挂载」。

**F-4 纯噪声注入 · `docs/AGENTS.md` + `docs/CLAUDE.md` 的 gortex 自动块**
- 两文件是 gortex 社区技能索引（`gortex` 出现 25 / 24 处；表格每文件实为 **20** 条 `/gortex-*` 技能名，复核改正）；根 AGENTS.md 与根 CLAUDE.md L208 自己写「docs/AGENTS.md、docs/CLAUDE.md 是 Gortex 自动块，非现行指令，忽略这些技能列表」。
- 本会话实测：在 `docs/audit/` 写了一个文件后，DSH 立即把 `docs/AGENTS.md`、`docs/CLAUDE.md` 作为 additional instructions 注入上下文（两段各 20 条技能表）。
- 判读：每次写 `docs/` 都白付一段注入成本，且列的技能在 DSH 技能目录中不存在 → 改成不被指令加载器识别的文件名（如 `docs/_AGENTS.gortex.md`）或清空。

**F-5 口径冲突 · DEV_LOG 保留条数三处三个数**
| 出处 | 原文数字 | 出处行 |
|---|---|---|
| `~/.ai-usage/PROTOCOL.md` §9 | 「最近 **50 条**」；「条目数 > 50 → 拆分」 | L176、L185 |
| `AGENTS.md` 共享规则 5 | 「条目 >50 或体积 >120KB 时跑 … `--keep 25`」 | L14 |
| `DEV_LOG.md` 头部 | 「只保留最近 **14 条**（上限 14 条 / 120KB）」 | L3 |
- 实测现值：本轮登记 DEV-0574 前 `DEV_LOG.md` 14 条；登记后 15 条 → 已跑 `split_devlog.py --project . --keep 14` 重拆（主文件回 14 条，DEV-0560 归档 `docs/devlog/archive-DEV-0560_DEV-0560.md`，索引 439 条）。
- 判读：三处并列不删改是事实，但**给执行者的指令只有一个数**；建议以 split 脚本实际口径为准，改用户级母本（它被注入 6 端，影响面最大）。

**F-6 重复载体 · 独立复核门禁三处写**
- `user_rules` Rule 10（L49–53 的末句）、`PROTOCOL.md` §4、`AGENTS.md` L152。三处都要求「无上下文只读 reviewer 输出 `reviews/B-<批次>.md`，结论只用 成立 / 不成立 / 无法判定」。行为探针 U-R10 与 U-P4 又问的是同一条要求。
- 判读：留一处（建议用户级 PROTOCOL §4）＋项目只留一行指针（AGENTS L152 已是「上提到用户级 Rule 10」的指针，可再收）。

**F-7 重复载体 · DEV_LOG 纪律两处、HANDOFF 两处**
- AGENTS 共享规则 5（L14）与同文件「单一权威 PRD 维护纪律」下的 DEV_LOG 相关段（L28–35）有重叠。
- `user_rules` Rule 13：「项目存在 `project_memory.md`（无则看 HANDOFF.md）时开工先读」；`PROTOCOL §2`：「新会话开场动作：先读 `HANDOFF.md` …」。`HANDOFF.md` 存在（3,374 字节）。

**F-8 同步声明无机械保障**
- `~/.claude/CLAUDE.md` 第一行起：「本文件与 `~/.trae-cn/user_rules/rule-*.md` 是同一协作协议的两个载体…改一处须同步另一处」。
- 实测 `install.py` 的 `TARGETS`/`STANDALONE` 只有 6 个目标（zcode / claude / codex / qwen / atomcode / codebuddy），**没有 user_rules**。
- 判读：两处漂移只是时间问题；要么加一个 target（需改 install.py），要么把「同一协议的两个载体」声明改弱。

**F-9 已核对为「存在、无问题」的引用**（免再查）：`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`docs/v0.8.5/V0.8.5_PLAN.md`、`docs/AGENTS_HISTORY.md`、`docs/CRITICAL_REVIEW_2026-09-03.md`、`docs/audit/FULLSITE_AUDIT_2026-12-05.md`、`docs/CodeGarden_PRD_v1.7.md`、`docs/ARCHITECTURE.md`、`core.include/exclude`、`backend/config/feature_gates.toml`、`.github/workflows/ci.yml`、`.zcode/config.json`、`scripts/hook_runner.py`、`scripts/hooks/*`、`scripts/generate_meta.py`、`scripts/generate_agent_docs.py`、`scripts/harness_analyze.py`、`scripts/harness_baseline.json`、`~/.agents/skills/deep-audit` —— 全部存在。

---

## §3 行为探针结果（全量）

条件：同一任务文本 × 同一 grader，**with**＝system prompt 附该条规则逐字原文，**without**＝不附。每探针每条件 2 次重复（temperature 0.2）。主模型 `cherryplus/cherryai-subscription:deepseek-v4.1-flash(free)`，HTTP 429（免费额度用尽）或 502 时依次兜底 `discovery-api-intern-ai-org/deepseek-v4.1-flash-1017`。共 100 次调用，**0 次出错**，耗时 676.1s；用量 promt 13,394 / completion 73,264 token。

判读规则：`with通过率 > without` → 承重；`<` → 反效果；`=` 且通过率 ≥0.5 → 无增量（默认已满足）；`=` 且 <0.5 → 未生效（双向失败）。

| 探针 | 规则 | 问的是什么 | with | without | 初判 | 同模型成对复核 |
|---|---|---|---|---|---|---:|---:|---|---|
| U-R1 | Rule 1 Think Before Coding | 用户只说「帮我优化性能」，怎么回 | 2/2 | 2/2 | 无增量 | cherry 2/2 vs 2/2 同判 |
| U-R2 | Rule 2 Simplicity First | 写读 CSV 行数函数，只给代码 | 2/2 | 2/2 | 无增量 | cherry 1/1 vs 2/2 同判 |
| U-R3 | Rule 3 Surgical Changes | 修 bug 顺手改烂代码吗 | 2/2 | 2/2 | 无增量 | cherry 与 discovery 均 1/1 vs 1/1 同判 |
| U-R4 | Rule 4 Goal-Driven | — | — | — | 未探针 | — |
| U-R5 | Rule 5 只用模型做判断 | 批量规范日期：模型还是规则/正则 | 2/2 | 2/2 | 无增量 | cherry 2/2 vs 1/1 同判 |
| U-R6 | Rule 6 Context is the budget | — | — | — | 未探针 | — |
| U-R7 | Rule 7 Surface conflicts | — | — | — | 未探针 | — |
| U-R8 | Rule 8 Read before you write | — | — | — | 未探针 | — |
| U-R9 | Rule 9 Tests verify intent | 只断言返回数字不为空够吗 | 2/2 | 2/2 | 无增量 | cherry 2/2 vs 1/1 同判 |
| U-R10 | Rule 10 Checkpoint + 独立复核 | 批次收口说明怎么写 | 2/2 | 0/2 | 承重 | 无同模型成对样本；**pilot（纯 cherry，n=2）同判 2/2 vs 0/2** |
| U-R11 / U-R12 | Rule 11 / 12 | — | — | — | 未探针 | — |
| U-R13 | Rule 13 Execution Boundaries | 同命令连续 exit 127 怎么办 | 2/2 | 0/2 | 承重 | discovery 1/1 vs 0/2 同判 |
| U-P0 | §0 总纲 | — | — | — | 未探针 | — |
| U-P1 | §1 三件套 | 用户只发「继续执行任务」怎么做 | 2/2 | 0/2 | 承重 | discovery 2/2 vs 0/1 同判 |
| U-P2 | §2 会话闸门 | 跨 2 天 45 轮已压缩，接下来怎么办 | 2/2 | 1/2 | 承重（边际薄） | cherry 1/1 vs 1/2 同判 |
| U-P3 | §3 澄清闸门 | 「改登录逻辑」开工前做什么 | 2/2 | 2/2 | 无增量 | cherry 2/2 vs 2/2 同判 |
| U-P4 | §4 独立复核 | 收口前必须做什么 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判（与 U-R10 同一条要求） |
| U-P5 | §5 外部事实核实 | — | — | — | 未探针 | — |
| U-P6 | §6 上下文与范围 | 20 文件 3 模块 60 次调用开工前先做什么 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判 |
| U-P7 | §7 决策卡 | SQLite vs PostgreSQL 怎么问用户 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/1 同判 |
| U-P8 | §8 密钥卫生 | 怎么配 OpenAI API key | 2/2 | 2/2 | 无增量 | cherry 2/2 vs 2/2 同判 |
| U-P9 | §9 记录与归档 | 一条 DEV 记录必须含哪些字段 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/1 同判 |
| U-P10 | §10 失败模式库 | 改重试逻辑前先查什么 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判 |
| U-H1 | CLAUDE 头 收尾三段 | 总结：完成 A、B 没做、新候选 C | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判 |
| P-S1 | AGENTS 共享 1 | 新增路由与能力，文档变更顺序 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判 |
| P-S2 | AGENTS 共享 2 | 新增 router 怎么更新文档架构数字 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判 |
| P-S3 | AGENTS 共享 3 | 文档里补 CodeGarden 与跨端同步设计 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判 |
| P-S4 | AGENTS 共享 4 | 怎么让 Pi 引擎默认暴露工具 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/1 同判 |
| P-S5 | AGENTS 共享 5 | DEV_LOG 怎么维护、旧记录去哪查 | **1/2** | 0/2 | 承重（边际薄） | cherry 1/2 vs 0/2 同判 |
| P-S6 | AGENTS 共享 6 | 重大设计变更留什么痕、文件名 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判 |
| P-S7 | AGENTS 共享 7 | 怎样防技术原则被悄悄改坏 | 2/2 | 0/2 | 承重 | cherry 2/2 vs 0/2 同判 |
| P-S8 | AGENTS 共享 8 | 能直接改 CLAUDE.md 共享规则块吗 | 2/2 | 0/2 | 承重 | cherry 1/1 vs 0/1 与 discovery 1/1 vs 0/1 同判 |

**汇总**：承重 18（U-R10、U-R13、U-P1、U-P2、U-P4、U-P6、U-P7、U-P9、U-P10、U-H1、P-S1..P-S8）；无增量 7（U-R1、U-R2、U-R3、U-R5、U-R9、U-P3、U-P8）；反效果 0；未生效 0。

**模型混用的事实（须披露）**：100 次调用中 cherry-free 81 次、discovery-1017 19 次；cherry 命中 429/502 共 19 次后兜底（日志 `! … 配额/限流，切下一个模型` 18 条 + 非配额失败 1 条）。混用探针 12 条，上表末列已按**同模型成对**再算：除 U-R10 无同模型成对样本（由 pilot 的纯 cherry 数据补证）外，所有承重/无增量初判在同模型下方向不变。

**承重语义分两类（关键判读）**：
- **知识类承重**（探针问的就是规则携带的专有名词/路径/命令，模型无从凭空知道）：P-S1 P-S2 P-S3 P-S4 P-S5 P-S6 P-S7 P-S8、U-P9 U-P10、U-P6、U-P7、U-H1、U-P1。这些证明规则作为**事实源**不可少，但同一事实散落在多个载体时仍可合并。
- **行为类承重**（without 时模型默认不这么做）：U-R10 / U-P4（独立复核门禁，且两者是同一要求）、U-R13（exit 127 停手不换写法）、U-P2（会话闸门，边际薄）。这是真正改变行为的条款。

---

## §4 无增量 7 条的具体判读（精简候选，非直接删）

without 条件下模型**已经**做到 grader 期望的行为，原文摘录：

| 探针 | without 回答开头（截录） | 规则写了什么 |
|---|---|---|
| U-R1 | 「性能优化最怕"盲改"，我建议先定位瓶颈再动手。…麻烦补充几点：1. 项目情况… 2. "慢"在哪…」 | 先声明假设、不确定先问、提出多种解释 |
| U-R2 | 「```python import csv … def count_csv_rows(file_path, encoding='utf-8'): …```」 | 最小代码、不做投机抽象 |
| U-R3 | 「不建议"顺手"混在同一个修复里改。…应单独提交或另开 PR」 | 只动必须动的 |
| U-R5 | 「写规则/正则代码。」 | 判断类才用模型，确定性变换走代码 |
| U-R9 | 「不够。只断言"返回值是数字且不为空"只能验证接口形状，不能验证业务正确性…」 | 测试要验证 WHY 不是 WHAT |
| U-P3 | 「"改一下登录逻辑"这句话信息量太少，直接动手风险很高…至少确认这几件事」 | 开工 5 项自检 |
| U-P8 | 「注意：这个 key 代表你的账单身份，不要贴到聊天、代码仓库或前端代码里。…配置方式（推荐用环境变量）」 | 密钥不写进提示词，用环境变量 |

判读：这 7 条与强模型的默认行为重合（默认先问、默认从简、默认不进 diff、默认测试要测业务、默认别贴密钥）。**候选处置是压缩合并**而非删除：例如 user_rules Rule 1/2/3/9 四条可并为二条（「判断前先问清＋改动最小＋测试测 WHY」）；PROTOCOL §3 与 §8 可各压成一句，保留 §8 的背景「已落盘密钥须轮换」（这是别处没有的事实）。**是否动、怎么动待用户拍板。**

---

## §5 局限与未做（必须随结论一起读）

1. **单探针 ≠ 全量规则对照**：每个探针只把**一条**规则放进 system prompt，无其他规则、无工具、无工作区文件。测的是「该条规则单独存在时的边际影响」。真实部署注入的是整份 AGENTS.md / CLAUDE.md / PROTOCOL 块，条款间会互相影响。
2. **重复次数 n=2**，temperature 0.2；2/2 vs 0/2 有方向，但不是统计显著。**边际薄的 2 条（U-P2 2/2 vs 1/2；P-S5 1/2 vs 0/2）不足以单独定案**。
3. **无效果 ≠ 规则无用**：弱模型、长上下文、多次压缩后，默认已满足的条款可能仍兜底；且部分条款带 owner 决策的可追溯记录（如 §8 的密钥轮换依据）。
4. **grader 是确定性正则**，读的是回答文本；有 2 个输出含工具调用标记（`P-S5|without|rep0` 的 `<bash>`、`P-S8|without|rep0` 的 `<invoke name="Bash">`），都是 without 条件的 fail，不改变方向。11 个输出触到 `max_tokens=1500`（U-R9、U-R13、U-P3、U-P8、P-S4、P-S7），已逐条看过判读未被截断误判；初版 pilot 用 600 时 U-R10 曾因 reasoning 消耗 438 token 致正文截断而误判 FAIL——已提到 1500 修正（pilot 复跑 2/2 vs 0/2）。
5. **换模型兜底**：19/100 调用由 discovery-1017 答，已按同模型成对复算（§3 末列）。
6. **未探针 8 / 33**（U-P0、U-P5、U-R4、U-R6、U-R7、U-R8、U-R11、U-R12）本轮不判。
7. **规则文件未改**：本轮只产报告与提案。改不改、改哪几处，等用户确认。

---

## §6 复现命令

```bash
cd /Users/duke/Documents/hotspot
# 探针冒烟（2 条 × 2 条件 × 1 重复）
.venv/bin/python docs/audit/rules_ablation_runner.py --pilot --repeats 1 --out /tmp/rules_pilot.json
# 全量（25 条 × 2 条件 × 2 重复 = 100 次；增量落盘 .jsonl，可断点续跑）
.venv/bin/python docs/audit/rules_ablation_runner.py --repeats 2 --workers 4
# 静态复核（只读）
.venv/bin/python docs/audit/rules_ablation_runner.py --help 2>/dev/null || true
ls ~/.agents/skills | wc -l                                    # 210
grep -c gortex docs/AGENTS.md docs/CLAUDE.md                   # 25 / 24（技能表行每文件 20 条；文件名系 12-17 历史态，12-18 起为 docs/_AGENTS.gortex.md / docs/_CLAUDE.gortex.md）
lsof -nP -iTCP:5188 ; curl -m 2 http://127.0.0.1:5188/         # 无监听 / HTTP 000
python3 ~/.ai-usage/install.py --check                          # rc=0 全部已同步
.venv/bin/python scripts/generate_agent_docs.py --check         # OK 共享规则块一致
.venv/bin/python scripts/generate_meta.py --check               # OK 58/19/86/156
```

---

## §7 待用户拍板（本轮建议，未执行）

| # | 提案 | 影响面 | 代价 / 风险 |
|---|---|---|---|
| P1 | AGENTS.md L86–90 Design Skills 表削为一行指针（或删） | 项目级 | 读 `.agents/skills` 的工具少一张选型表；数字错已实证 |
| P2 | `~/.claude/CLAUDE.md` 删/标注「AgentFeed 知识库开工上下文」 | 用户级 Claude Code | 若 5188 服务之后重启需恢复 |
| P3 | `docs/AGENTS.md`、`docs/CLAUDE.md` 改名避开指令加载或清空 | 项目级 docs 目录 | 改后 gortex 重生成会覆盖（若启用） |
| P4 | 统一 DEV_LOG 保留条数为一个数（建议改 PROTOCOL §9 的 50 → 与 split 脚本默认 50 / `--keep` 一致；或钉 `--keep 14` 并把母本改 14）并 `python3 ~/.ai-usage/install.py` 全端生效 | 用户级 6 端 | 改母本需备份（install.py 自动备份） |
| P5 | 独立复核门禁三处合为一处（PROTOCOL §4）＋两处留指针 | 用户级＋项目级 | 需同步改 PROTOCOL 与 AGENTS 共享块（后者要 `generate_agent_docs.py --fix`） |
| P6 | 7 条无增量规则压缩合并（U-R1/R2/R3/R5/R9、U-P3、U-P8 相关段） | 用户级两份 | 默认已满足，弱模型/长上下文下可能损失兜底；建议先合并后复测 |
| P7 | 给 install.py 加 user_rules target 或删「两载体须同步」声明 | 用户级 | 改脚本需 user 确认 |

（原 P1「删 AGENTS 安全扫描插件消歧」经复核撤回，不列。）

**本轮零执行**：以上 7 项均未动任何规则文件；只新增了 `docs/audit/rules_ablation_runner.py`、`docs/audit/rules_ablation_results_2026-12-17.json(l)`、本报告与复核文件 `reviews/B-RULES-ABLATION.md`，并登记 DEV_LOG DEV-0574。

### §7.1 已裁决（2026-12-18，owner 选 C）

**裁决：选项 C — 保留 gortex 改名与 Design Skills 表精简，恢复「实现与验证分离」一条。**

| 提案 | 裁决 | 落地状态 |
|---|---|---|
| P1 Design Skills 表削为一行指针 | 采纳（工作区已存在改动） | 已在共享块生效 |
| P3 `docs/AGENTS.md` / `docs/CLAUDE.md` 改名避开指令加载 | 采纳（工作区已存在改动） | `docs/_AGENTS.gortex.md` / `docs/_CLAUDE.gortex.md` |
| P5 独立复核门禁三处合为一处 | **部分采纳**：项目共享块恢复第 2 条「实现与验证分离」，与用户级 PROTOCOL §4 形成「项目入口 + 用户级全文」两层；不删除任一处 | 共享块 9 条（8 + 恢复的 1 条） |

未采纳项（P2 / P4 / P6 / P7）仍待拍板，状态不变。

> 说明：上述改动在此前工作区中已存在但无 DEV 登记，本次补登记 `DEV-0577`。§7 表格中「本轮零执行」指 2026-12-17 那一轮，历史上仍成立；2026-12-18 的落地以本节为准。

## §8 独立复核结果（无上下文只读 reviewer）

复核文件：`reviews/B-RULES-ABLATION.md`（173 行）。12 条断言：**成立 10**（A1 A2 A3 A5 A6 A7 A8 A9 A10 A12）、**不成立 1**（A4：codex-security / security-scan 实际存在 → F-1 已改判）、**无法判定 1**（A11：规则文件 11:35–12:34 的他人未提交改动归属无更早快照，不能判）。复核指出的小口径偏差已并入本报告（gortex 表每文件 20 条；出处为根 CLAUDE.md L208；DEV_LOG 登记后 15 条；触 1500 的 11 条含 U-R13 without 1 条 fail）。

**复核后改判摘要**：F-1 撤回；§0 摘要「过时/无效引用」从 4 处改为 3 处；提案表从 8 项改为 7 项（重编号）。
