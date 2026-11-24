# PRD 对齐审计：v0.8.10 立项 + 四路线材料清理（2026-11-21）

> **性质**: owner 指令「清理 v0.8.10 记录，我们在现有基础重新设计 v0.8.10」的审计留痕。纯文档批次，零代码变更。
> **裁决输入**: `docs/audit/V0810_MATERIAL_ANALYSIS_2026-11-21.md`（本日随材料一并清理退场，git 99edb17 可考）——其 D1~D5 裁决清单由本批 owner 指令闭合。

## 1. owner 裁决记录（2026-11-21 指令原文）

> 「清理v0.8.10记录，我们在现有基础重新设计v0.8.10,新的v0.8.10要求如下：整体系统适用于一个人的安全从业者助手，作为用户他需要从资讯中提取情报，然后进行执行，其中包括合规监管资讯，安全技术资讯，安全漏洞资讯，威胁情报资讯等各种类型的资讯，然后从资讯中提取知识，通过知识针对特定场景的企业提供相关的安全防护，检测，应急相关建议，hotspot能够理解并跟踪整个安全工作流，AI native设计我希望是基于Pi二次开发实现」

实现侧解读为四项方向裁决（新 PRD §1.3 A1~A4）:

| # | 裁决 | 对旧 D1~D5 的闭合 |
|---|---|---|
| A1 | 现有基础演进（hotspot 保持唯一宿主，不重启不迁移） | D1 = 混合路线中「hotspot 演进为主」；D4（非 S 路线时 hotspot 处置）= 继续演进 |
| A2 | AI native 基于 Pi 二次开发（SecLoop 方案 B 的 SDK 嵌入路线） | D5（SecLoop 材料归属）= 清理退场，其方案 B 架构被吸收 |
| A3 | 四类资讯为情报处理一级轴 | 新增需求域（P/Q 路线的资讯→知识→行动概念模型并入） |
| A4 | 防护/检测/应急三类建议，走既有执行链 | Sentinel 路线的「面板承载能力」思想以四菜单区块形态吸收，宿主迁移（C2 技术栈反转）不再发生 |

**二轮（同日，owner 指令「dsh 去掉，使用 pi 作为核心 AI 能力，其他需要更详细的信息才能决策」）**:

| # | 裁决 | 闭合 |
|---|---|---|
| B1 | **dsh 整体退役** | 原 D3 改判（一轮推荐「并行保留」被 owner 否决）→ 落 PRD P0-a；退役依据与范围 = `docs/v0.8.10/V0.8.10_DECISION_BRIEF.md` §2（真实 vendor 从未可运行 + 生成主路径已在 ai_hub） |
| B2 | **pi 作为核心 AI 能力** | 与 2026-09-27「pi 升主力」裁决同向收敛；token 层 + 会话层双层形态 = 简报 §3 |
| — | **D1/D2/D4/D5/B2.1 留白** | 详版决策材料（代码级事实/影响/工作量/风险/推荐项）= 简报 §4~§7，待 owner 回执，不代做 |

**三轮（同日，owner 指令「开始 P0 首项『复核锁版本』，然后裁决 D1/D2/D4/D5/B2.1」）**:

| 项 | 内容 |
|---|---|
| P0 首项交付 | `docs/v0.8.10/P0_PI_VERIFICATION_2026-11-21.md`（锁版本登记：pi CLI 1.5.2 实测 + SDK @earendil-works/* 1.6.0；短调用 1.64s / 长输出 11.75s·1766 tokens 实测；SDK 形态核验含 tool_call 拦截钩子与 steer/followUp 原语） |
| 裁决定稿 | **D1=a** 网关拓扑 / **D2=a** 正交域轴 / **D4=a** monorepo / **D5=a** gate 默认关 / **B2.1=收拢 pi**（执行门 = P0 管线冒烟，不稳回退 sensenova 留痕）——全部按推荐项定稿，owner 指令裁决（v0.8.9 D1~D8 同款先例） |
| 边界 | 零代码/配置变更（B2.1 的 llm.yaml 改动属 P0 实施批）；P0-a/P0-b 实现待 owner 启动指令 |

## 2. 清理清单（commit `61d9a8a`）

| 文件 | 状态 | 可考性 |
|---|---|---|
| `docs/V0.8.10/PRD-DeepSeek-v0.8.10.md` | 删除 | a36033c（入库）/ 99edb17（分析） |
| `docs/V0.8.10/SecLoop-AI-native双方案设计.md` | 删除 | 同上；其 Pi/dsh 调研事实（§1 底座调研）由新 PRD R-1 承接 |
| `docs/V0.8.10/Sentinel_PRD_v1.pdf` | 删除 | 同上 |
| `docs/V0.8.10/知行合一安全知识平台PRD-v0.8.10-qwen.md` | 删除 | 同上 |
| `docs/audit/V0810_MATERIAL_ANALYSIS_2026-11-21.md` | 删除 | 裁决输入使命完成；本文 §1 记录其闭合方式 |
| `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` §21.6 ② | 改判终结 | 指向新立项 `docs/v0.8.10/V0.8.10_PRD.md` |

## 3. 概念资产吸收清单（被删材料 → 新 PRD 落点）

| 来源 | 概念 | 新 PRD 落点 |
|---|---|---|
| SecLoop 双方案 · 方案 B | Pi SDK 嵌入（pi-agent-core / pi-ai / Extensions / Skills / JSONL 会话树）| R-1 引擎嵌入 |
| SecLoop 双方案 · 方案 B | 「跟踪确定性」——状态机/SLA 在自有代码，Agent 只生成建议 | §3.2 业务层设计铁律 + R-6 |
| SecLoop 双方案 · 方案 B | guard tool_call 前置钩子（写操作强制 draft / 危险命令拦截 / 出站脱敏） | R-1 guard + R-7 |
| qwen 知行合一 | 知识卡溯源必填（≥1 资讯/情报来源） | R-4 溯源强制 |
| qwen 知行合一 | 行动必须关联知识源（无来源纯待办不入看板） | R-5 建议升格走 Case（advice 必须挂 intel/knowledge refs） |
| qwen 知行合一 | 知行度量漏斗（资讯→知识→行动转化率） | R-6 `/api/workflow/funnel`（口径降级为参考指标） |
| qwen 知行合一 | 复盘回流 Reflection | 已由 v0.8.9 P6 C6-2 实现（v1_case_closed→提案→知识 draft），不重复建 |
| DeepSeek Praxis | 统一 API 网关 + Agent 不直连外部（G-01） | R-7 GW-1 |
| DeepSeek Praxis | DLP 脱敏令牌化 + 重水合（G-02） | R-7 GW-2 |
| DeepSeek Praxis | TLP 硬路由（G-03） | R-7 GW-3 |
| DeepSeek Praxis | 调用日志脱敏（G-06）/ 成本可见（G-05） | R-7 GW-4/GW-5 |
| Sentinel PRD | 四面板承载能力 → 四菜单区块形态（**未采纳**其 Node/TS 宿主迁移与 dsh 即应用架构反转） | §3.2 前端区块 |

## 4. 纪律符合性检查

| 纪律 | 检查结果 |
|---|---|
| 四菜单壳纪律（禁止新一级入口/新壳） | ✅ 每菜单新增 ≤2 区块（PRD §3.2 / 风险 R-6） |
| ai_hub 红线（`_try_order` / `_resolve_provider` 不动） | ✅ R-1 明确红线不动；Pi 引擎是新增消费面，不改造既有调用链 |
| v1 执行链唯一性 | ✅ 三类建议升格唯一通道 = create_case_draft→既有审批/Run/Artifact；不建并行执行通道 |
| feature gate 随消费点登记 | ✅ 新 gate `agent_engine` 默认关（对齐 pi_executor_enabled 先例），jobs 归属登记于 PRD §5 |
| 实现与验证分离 | ✅ D1~D5 待 owner（PRD §9）；G1~G5 观测窗满窗判定；T3 演练实现侧不得自评 PASS |
| 架构数字门禁 | ✅ PRD §5 只登记预期增量区间，实现时 `generate_meta.py --fix` 维护 |
| 单一权威 PRD | ✅ 权威 PRD 增「阅读前提：2026-11-21 v0.8.10 立项」；本文为版本族设计，冲突时权威 PRD 优先 |

## 5. 文档联动清单（本批）

| 文件 | 变更 |
|---|---|
| `docs/v0.8.10/V0.8.10_PRD.md` | **新建**（v0.8.10 版本族设计） |
| `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` | 新增阅读前提（v0.8.10 立项） |
| `DEV_LOG.md` | DEV-0418（清理 + 立项；DEV-0417 为材料入库批留痕） |
| `PROGRESS.md` | 活跃段新增 2026-11-21 立项小节 + 下一版本指针改指 v0.8.10 |
| `AGENTS.md` | 当前状态块追加 v0.8.10 立项说明 |
| `docs/CHANGELOG.md` | Unreleased 增 v0.8.10 立项小节 |
| `docs/audit/FRONTEND_REWRITE_VERIFY_2026-11-17.md` | §21.6 ② 改判终结 |

## 5.1 P0-a 实施落地（2026-11-24 · DEV-0421）

owner A5 裁决（dsh 去掉）已实施落地。本批**实现侧不自评 PASS**，门禁数字见 DEV_LOG DEV-0421：

| # | 落地项 | 证据 |
|---|---|---|
| 1 | 生成路径收拢 | judgment/action/knowledge 三条 `_call_dsh`→`_call_ai`（ai_hub 直调） |
| 2 | argv 守卫迁出 | `backend/services/command_guard.py`（新）+ enforcer 改引 |
| 3 | dsh 运行时全删 | services/dsh 8 模块 + adapter + 2 个 API 文件 + 10 测试 + 3 脚本 + PORT_SPEC |
| 4 | MCP 工具面 | 23→21（2 个 dsh read 工具删除） |
| 5 | gate 面 | 10→9（feature_gates.toml + extensions + settings_flags + conftest 双快照） |
| 6 | 进程管理 | main.py autostart/stop 钩子删除（受管子进程能力随 P0-b 重建） |
| 7 | 数据 | migration 138 删 `settings` 表 `dsh.*`（实测 3 条） |
| 8 | 前端 | DshControlCard 三件套删除 + gates/i18n 键清理 + protocol `dsh`→`pi`（功能修复） |
| 9 | 架构数字 | routers 88→85 / services 138 / core_routers 65→66 / MCP 23→21 / gates 10→9（`generate_meta.py --check` 管辖） |

**未随本批处理**（如实登记）：`/api/dsh/legacy/*` 迁移 API 的 URL 前缀（T16/T18 历史契约，功能与 dsh 运行时无关）· `quality_gate_map.py` 的 "dsh-SecNews" 对照标签（TS 移植项目名，非运行时网关）· `v1_0_models.RunProtocol.dsh` 枚举（历史行可读，新建封禁）。

## 6. 遗留与留白

- **裁决状态**: D1~D5 + B2.1 已全部定稿（三轮，按推荐项；回执 = 简报 §9），D3 已由二轮 B1（dsh 去掉）闭合；无待裁决项。
- **移交 P0 后续**（复核记录 §5）: agnes-3.0-flash 结构化任务质量（管线冒烟覆盖）/ SDK before_provider_headers body 可改性（消息级 DLP 落点）/ pi CLI 升 1.6.0 与否（须 ai_hub transport 回归）/ P0-a dsh 退役与 P0-b 引擎基座实现（待 owner 启动指令）。
- **实施计划**待 P0 启动时按 v0.8.9 先例另立（文件级拆解 + commit 预算）。
- **Pi 事实复核**: Pi 调研事实（earendil-works/pi 包结构/协议）以 2026-11-20 SecLoop 材料调研为底 + 2026-11-21 快速核验；P0 首项任务 = 实施前复核并锁版本留档。
- **v0.8.9 观测窗**（t0=2026-11-14 → 2026-12-14）继续独立走 V089_RELEASE_GATE 流程，不受本立项影响。
