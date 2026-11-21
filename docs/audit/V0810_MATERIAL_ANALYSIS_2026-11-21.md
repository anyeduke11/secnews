# v0.8.10 立项材料对比分析与路线裁决清单（2026-11-21）

> **性质**: owner 指令「入库转向 v0.8.10」的实现侧响应。本文件是**裁决输入**，不是裁决结果——四条候选路线的取舍属 owner 战略裁决，实现侧只做材料定性、连续性评估与冲突检查（实现与验证分离纪律）。
> **材料入库**: commit a36033c（4 件，重复副本已删）；本分析 commit 留痕同日。
> **上游状态**: v0.8.9 已 tag 关闭（2026-11-20，后迁 e544273）；四域整体删除已落地（架构 48/19/88/138）；前端重构 B0~B15 交付（G7 应替换口径清零）。

## 1. 材料定性（4 件）

| 材料 | 产品/形态 | 与 hotspot 现状的关系 |
|---|---|---|
| **Sentinel_PRD_v1.pdf**（544 KB，冻结 v1.0，2026-11-20） | **DSH 单插件**（四面板 React + Cordis worker + 6 skills + 19 tools + better-sqlite3），§3.1「架构反转：从『应用管 Agent』到『插件即应用』」 | **唯一锚定现状**——基线自称 SecNews v0.8.7，功能覆盖矩阵 35 项逐项标注 M0–M4（8 周里程碑），NAV4 四面板一一对应 |
| **PRD-DeepSeek-v0.8.10.md**（35.7 KB） | **Praxis**——fresh restart **桌面应用**（Tauri 壳 + Python sidecar，macOS/Windows 安装包，SQLite FTS5 + sqlite-vec，API 网关 DLP/脱敏/TLP 硬路由） | 独立产品；理念（资讯→知识→行动闭环）与 hotspot 同构，但代码库无连续性 |
| **知行合一 PRD（qwen 版）**（30.4 KB） | **SecLoop/知行合一**——fresh restart **本地网站**（2 核 4G 无 Docker，Web 响应式） | 同上；概念模型（FeedSource→Article→KnowledgeCard→ActionTask→Reflection 回流）与 hotspot v1.0 九领域对象高度同构 |
| **SecLoop-AI-native 双方案设计.md**（21.9 KB） | **合规运营产品**的 Agent 架构选型（方案 A = dsh 二开插件组装 / 方案 B = Pi SDK 嵌入，推荐 B，Node/TS 栈） | **另一条产品线**——其业务对象（资产/工单/案件/义务/合规追踪）不在 hotspot 范围；文内引用的「PRD v2.1」非上述两份 PRD |

## 2. 连续性评估

- **路线 S（Sentinel PRD 主导）**：**演进路线**。hotspot 的能力矩阵（19 采集器/质量门禁/管线/知识沉淀/行动面板/安全图谱/证据账本）逐项映射到 dsh 插件形态；Web 壳（NAV4 前端 210+ 组件）由 DSH 工作台承接，Sentinel 只做侧边栏面板。**与前端重构 B0~B15 的产出兼容性存疑**——Web 壳被 DSH 工作台承接意味着 React 侧边栏面板是新建，但领域词汇（tokens / primitives / ed-* 词汇表）可复用。
- **路线 P / Q（Praxis / 知行合一主导）**：**重启路线**。hotspot 代码库降为参考实现；两份 PRD 互为对照（部署形态桌面 vs Web；AI 能力矩阵 API-only vs 本地 Ollama 可选）。
- **路线 L（SecLoop 主导）**：**新产品线**。与 hotspot 正交；若 owner 意图是「用 AI-native 架构重做安全运营工具」，则 hotspot 现状同样降为参考。

## 3. 冲突检查（若走路线 S，须先解决的口径问题）

| # | 冲突 | 详情 | 建议处置 |
|---|---|---|---|
| C1 | **基线漂移**：Sentinel PRD 基线自称 **v0.8.7** | 现状已是 v0.8.9 + 四域删除（2026-11-19）；PRD 覆盖矩阵含「CodeGarden 项目生命周期（M3 简化三轨捏合）」与「WebDAV 同步策略（v2 特性）」——**两者恰是已删除的域** | 立项前须重写覆盖矩阵：CodeGarden/WebDAV 行删除或改判「不适用（域已退役）」 |
| C2 | **技术栈反转**：Sentinel PRD = Node/TS 全栈（Cordis worker + better-sqlite3），hotspot = Python/FastAPI | 这不是增量重构而是**宿主迁移**（FastAPI 服务退场，DSH 成为唯一宿主）；19 采集器 / 调度 / 管线的 Python 实现需全部重写为 TS | 须 owner 确认接受「Python 层退役」的范围与节奏（8 周里程碑的可信度依赖此判断） |
| C3 | **收件面重建**：NAV4 Web 壳 210+ 组件由 DSH 工作台承接 | B0~B15 前端重构刚完成词汇统一（tokens/primitives/.ed-*），这些产出在 DSH 工作台内的可复用度未评估 | 若走路线 S，前端重构产出按「领域词汇可迁移 / 壳层退役」两级登记 |
| C4 | **双 tag 状态**：v0.8.9 tag 已打（e544273），hotspot 主分支仍是活跃产品 | 路线 S 下 hotspot 进入维护态还是立即冻结？生产实例（tmux hotspot-prod）的处置？ | 立项时明确 |

## 4. owner 裁决清单（不代做）

| # | 决策 | 选项 | 影响面 |
|---|---|---|---|
| **D1** | **v0.8.10 主路线** | S = Sentinel 插件化（演进，唯一锚定现状）/ P = Praxis 桌面重启 / Q = 知行合一 Web 重启 / L = SecLoop 新产品线 / 混合（如 S 为主吸收 Q 的概念模型） | 决定 hotspot 代码库的地位（宿主 → 插件 / 参考实现 / 正交产品线） |
| **D2** | 若走 S：C1 冲突的处置 | 覆盖矩阵按四域删除后现状重写（CodeGarden/WebDAV 行改判）vs 保留 PRD 原文另发修订版 | Sentinel PRD 是否需要 owner 签发 v1.1 |
| **D3** | 若走 S：C2 技术栈反转的确认 | 接受 Python 层退役（8 周里程碑含重写成本）vs 重新评估里程碑 | 直接决定立项计划可信度 |
| **D4** | 非 S 路线时 hotspot 的处置 | 维护态（主干流量已在 v0.8.9 收口）/ 冻结归档 / 继续并行（如四态族 B16 继续） | 前端重构线 B16 与孤儿原语 4 件的裁决可挂靠此项 |
| **D5** | SecLoop 材料的归属 | 保留在本目录（历史材料）/ 移出为独立产品线立项材料 | 目录语义纯净度 |

## 5. 实现侧建议（供参考，非裁决）

- 若 owner 的意图是「hotspot 的下一个版本」，**路线 S 是唯一保持连续性的选项**，但 C1/C2 两个口径问题必须在立项前解决——尤其 C2：Sentinel PRD 的 8 周里程碑把「19 采集器 + 16 表 + 19 tools」全部按 TS 重写估算，若实际保留 Python 业务层（RPC 子进程，SecLoop §5 提过此路径），里程碑需要重排。
- 两份 fresh-restart PRD 的**概念资产**（qwen 的 Reflection 回流 / 知行转化率度量；DeepSeek 版的 API 网关 DLP/TLP 硬路由）无论走哪条路线都值得吸收进权威 PRD 的 backlog。
- 本文件不触发任何代码变更；立项方向确认后，按单一权威 PRD 纪律先改 `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`，再建 `docs/v0.8.10/` 实施计划（v0.8.9 先例）。
