# v0.11.0「知行合一」发布说明（草案）

> 版本语义：v0.11.0 为**开发版**节点（D1：v1.0.0 保留为正式发布节点，PRD §0）。
> 当前开发基线 version.py = 0.8.12。本草案随 B6 收口定稿，未定项如实标注。

## 这一版做了什么

从「知道很多」到「能驱动行动」：情报 → 研判 → 建议 → 审批 → 执行 → 回执 → 知识复用，
八跳人工链收敛为**一屏工作流**；同时按独立开发者付费产品（D9）补齐商业载体。

### 行链贯通（B2）
- **FR-4 研判队列**：批量 confirm/dismiss + 高置信自动确认留痕（`HOTSPOT_INTEL_AUTO_CONFIRM_CONF`，auto 0.9 可回退）。
- **FR-5 审批一屏**：adopt→case→judgment→action→plan→approve 六步收进同屏，每步三态 + 审计留痕。
- **FR-6 首条生产 run 与落账**：trigger_source 口径划界（D15，最小写面：情报回写/artifact 登记，不碰外部系统），run tick meta 100% 落账，budget 列接线。

### 复用与首印象（B3）
- **FR-7 知识复用回执**：adoption→boost→排序变化端到端打通；demo 数据单列不冒充实绩。
- **FR-8 Pi 态势读取面**：`builtin_fetch` 受控只读 GET 端点 3→11（intel/case/run/alert/advice/proposals 域），越权拒 100%。
- **FR-15 首启 onboarding**：5 步向导（诚实声明第一步），可跳过可重入，零新端点。

### 商业载体（B4）
- **FR-16 许可与试用**（D11=a + D12=a+b）：Ed25519 离线激活码 + 14 天全功能试用 → 过期只读降级（GET 放行、写面 403 不崩溃）；防时钟回拨（300s 宽限）；私钥永不入库。
- **FR-9 Pi 受控写回 + 告警闭环**：写回白名单默认关、逐操作审计；critical 告警 ack SLA job 上线，存量告警批量处置。
- **FR-17 签名/公证**（D10=b）：本版**未公证**，交付走 `docs/v0.11.0/INSTALL_UNNOTARIZED.md` 豁免路径 + `SIGNING_RUNBOOK.md` 留 v1.0.0 升级。

### 收敛与可见（B5）
- **FR-10 TLP 分级实化**：出站网关三级判定（AMBER 默认/RED 拒发留痕），非默认 tlp 生产记录可查。
- **FR-11 llm_pi_service 旁路收敛**（D13=b）：运行层出站过网关或豁免显式可查。
- **FR-12 Pi 多角色**：advice 角色质检面 + 角色×技能矩阵（≥1 非 intel 角色产出）。
- **FR-13 学习回路面板**：/knowledge 三态 K3 + attention 回流趋势（0 行时诚实空态）+ dead_letters 处置队列。
- **FR-14 工程债与数据卫生**：S110 吞异常入 CI 门禁；10 个迁移 down 补齐（156 up/11 down）；活库卫生（dead_letters 319/319 处置、ai_scores 孤儿 25,865 清理留 CSV 快照）；semantic_filter 看门狗改自预算温和收尾。
- **FR-18 MCP 产品化**：/settings MCP 卡（清单/启停/外部 agent 配置导出，ungated 读面）；registry 21 tools 收敛（重启 prune 自愈）。

## 诚实注记（与产品原则 9「商业诚实」一致）

1. **AI 降级是一等状态**：LLM 供应崩塌（R1 风险）期间，全站降级横幅 + AI 输出 100% provider 标注；本说明不引用任何未经实测的成功率。
2. **MCP 暴露面尾账（待 owner 裁决）**：默认配置下真实暴露 **16/21**（5 个 handler 端点随 `extensions.mcp` 调试门关闭），卡片与启动日志已如实化；「21 tools 全量默认暴露」在裁决前**不作为宣传口径**（决策卡见 `FR18_SPLIT_REVIEW.md` §6）。
3. **数据边界**：「本地运行」≠「数据不出域」——采集/出站网络行为由 feature gates 与网关白名单决定，onboarding 第一步展示原文声明。
4. **定价未定**（D16）：素材页 `PRICING_PAGE_DRAFT.html` 送审中，付费形态（买断或订阅）与价位均未拍板，本版验收只认「机制可用」不认收入。
5. **DMG 未签名公证**：干净机双击会被 Gatekeeper 拦截，按豁免文档操作；正式发布（v1.0.0）前须补。

## 工程数字（B5 收口时点实测）

- 后端 **5,238 passed / 5 skipped** · 前端 **931 passed** / tsc 0 错 · 引擎测试 91
- 红线演练 v0810 4/4 + v0811 6/6（CI 无 `.env` 覆盖语境）；`drill_v090_v2` 本机 24/25，唯一 FAIL 系 owner `.env` 显式放开 `AGENT_ENGINE_TOOLS` 的环境覆盖（非代码回归，B2 SUMMARY 更正段）
- 架构门禁 `generate_meta --check`：jobs 58 / collectors 19 / routers 86（core 76）/ services 156 / migrations 169（157 up + 12 down，含 161 活库 collection_runs 自愈）/ MCP tools 21
- 复核链：B2-B5 每批派无上下文只读 reviewer（`reviews/`），B5 三视角 R1-R4 全回、判定成立带尾账

## 升级注意

- 首次启动会跑 `mcp_tool_registry` seed（含 prune 至 21 行）；expired 态启动不跑 seed（设计使然）。
- 12-13 后未重启的实例不载 B5 新码：MCP 清单端点、学习回路面、semantic_filter 预算、attention 埋点均需**一次非锁定态重启**生效。
- 许可：`scripts/license_issue.py issue --machine <id>`（私钥 `~/.hotspot-license/` 离线保管，丢失需 `--force` 轮换并作废旧码）。

## 未含 / 明确不做

多用户、云同步、支付系统本体（D12 委托外部平台列 v1.0.0 后）、agent 治理控制面、BAS、通用化场景（锁安全研究员个人情报雷达垂直域）。

## 遗留清单（B6 进行中）

- [ ] 重启走查 + self_license 激活（12-27 trial 到期硬线）+ registry 23→21 收敛复验
- [ ] 观察窗复核五项（adoption≥3 / attention>0 14 天 / FR-14⑥ 7 日失败率<10% / FR-12 非 intel 产出 / FR-4 循环日）
- [ ] owner：N1 决策卡、FR-18 边界①-④、D16 定稿、register_llm_degraded 签字、id=716 告警、私钥离线备份
- [ ] E2E（`reviews/v0.11.0-e2e/E2E_REPORT.md`，进行中）→ spec 验收（PLAN §9）→ v0.11.0 tag

---
*起草：DEV-0565 后（2026-12-13）。定稿前须按 E2E/spec 验收结果修订「诚实注记」与「遗留清单」。*
