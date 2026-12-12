# DEV_LOG 归档：DEV-0540 ~ DEV-0540

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 05:19 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0540] 2026-12-11 · v0.11.0「知行合一」下一代设计交付：产品设计方案 + PRD + 可交互原型三件套（含四轮独立复核回改）

- **时间**: 2026-12-11（草案 draft.1；复核 R1-R4 同日闭环）
- **类型**: 产品设计文档交付（本轮只写文档/原型，不改代码）
- **关联文件**: `docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md`（新增，323 行）, `docs/v0.11.0/V0.11.0_PRD.md`（新增，452 行）, `docs/v0.11.0/v0.11.0-frontend-demo.html`（新增，1238 行）, `reviews/v0.11.0-design-round3.md`（新增）, `reviews/v0.11.0-design-round4.md`（新增）, `DEV_LOG.md`, `DEV_LOG_INDEX.md`
- **问题描述**: v0.10.0 之后需下一代版本设计。owner 2026-12-10 四项裁决：①商业预期=独立开发者付费产品（显式推翻「单人内部工具」假设，登记 D9，单机单用户架构不变）；②主攻=四线并进大版本（行链供给 + Pi 扩面 + 学习回路 + 商业交付，拆小批次独立验收）；③命名=v0.11.0 开发版（v1.0.0 保留发布节点）；④v0.10.0 遗留（FR-2/3/4/8/9/10，B0/B2/B4/B5 未执行）并入新版重排。产品主张：证明「知能驱动行」+ 成为可售卖产品。
- **实现思路**（技术决策原因）:
  - 三件互相对齐：设计方案 11 章 → PRD 十二章 FR-1~FR-18（每条：问题/需求/可数验收/依赖）→ demo 6 视图；PRD §11.1 四线×FR 映射 + §11.2 来源→FR 映射保证双向追溯；设计 §3.0 FR-1/FR-2 为横切前置，其余 16 条全落四线内。
  - 事实底座 = 三份只读探索 + 活库实测（`backend/hotspot.db` 176MB；`data/hotspot.db` 与根 `hotspot.db` 为 0 字节占位）：知链 K1 7.53%（102/1,354）达标、溯源 99%、kl 队列排空，但 LLM 供应 12-08 后塌陷；行链断点在供给（org_profiles 1 条 → 381 条 advice 100% no_relevant_profile 阻断）、advice→run 8 个人工 API 跳、v1_runs 9 条全演练、adoption 仅 1 条 demo；Pi 缺口 C4-C12（fetch 3 端点/registry 禁写回/TLP 799 全 AMBER/llm_pi_service 旁路 C8/budget 未接线 C12）；商业线 MCP 21 tools 已存在默认开但零可见性 = 现成付费卖点。
  - 关键口径裁定：**生产 run（D15）= `trigger_source∈{system,user}` ∧ `idempotency_key` 非 `drill-*`/`v2-live-*`**（因 v1_runs 中无 `trigger_source='drill'` 行，演练标识只在 idempotency_key，v2-live 5 条 trigger_source 均为 system）；**AI 成功率三口径分列**（gateway chat 12-10 单日 7.6%=18/236；llm_usage_log 单日 pi 9.3%=17/183；7 日 pi 55.3%=757/1,369 / sensenova 42.7%=584/1,368）；回执率如实 5/9=55.6%（样本全演练）。以上口径在 PRD §7 唯一表、设计对应句、demo 展示三处一致。
  - demo 沿用 v0.10.0 壳（单文件/三态主题 token 对齐 `tokens.css`/232px NAV4 侧栏/toast 状态机/noscript 兜底），新增行链漏斗（画像解锁三态翻转）、六步审批 stepper（8 跳→1 屏）、学习回路面板、onboarding 5 步（可跳过可重入）、许可三态卡（trial/active/expired→只读降级）、MCP 卡（21 tools 与 `backend/api/mcp_types.py` MCP_TOOLS 逐一对应）。
- **核心变更**: 三件新文档 + 两份复核报告；无代码改动、无迁移、无新依赖。
- **测试验证**:
  - Playwright 交互回归（`/tmp/v011demo/check.mjs`，Chromium）：**16 项 PASS、JS errors NONE**（修复前后各跑一次、均全绿）。覆盖：onboarding 5 步 / 漏斗解锁 / stepper 6 步→生产 run / K2 KPI 更新 / adoption 写入 / fetch 3→10 / knowledge 视图 / attention 趋势 / dead letters 处置 / settings 视图 / 许可过期锁定+激活 / 告警 ack / 主题轮换。
  - 独立复核四轮（无上下文只读 reviewer，实现与验证分离）：R1 不成立（4 阻塞+13 非阻塞）→ 修复 → R2 不成立（2 阻塞+13 非阻塞）→ 修复 → R3 不成立（2 阻塞+3 非阻塞；11 项已通过）→ 修复 → **R4 成立**（5 处修复逐项符合；附录 A 9 条命令全部 exit=0；`trigger≠drill` 口语简写 3 处已顺手清零）。报告落盘 `reviews/v0.11.0-design-round3.md` / `round4.md`。
  - 活库复算（`sqlite3 -readonly backend/hotspot.db`）：org_profiles=1；advice_suppressions `no_relevant_profile|381`；v1_runs=9（5 v2-live/system + 4 drill；生产 run=0）；receipt 5/9、artifact 8/9；adoptions=1（demo_user 2026-09-07）；attention_events=0；alerts 263/acked 0；llm_usage_log 7 日 pi 757/1369、sensenova 584/1368、agnes 1747/3954。
  - 三件行数：设计方案 323 行 / PRD 452 行 / demo 1,238 行。
- **潜在风险**:
  - 文档为草案（draft.1，待 owner 批准）；FR-1~FR-18 全部未实现，批次 B0-B6 未开工。
  - 决策台账 D9-D17 九项待 owner 拍板（D9/D15 已给建议值：独立开发者付费产品 / D15=b）。
  - PRD 附录 A 数字依赖活库时点，采集运行会造成漂移（K1 1,354→1,353 已实证），复跑须记录时点。
  - 旧任务遗留：v0.10.0 工作树 206/207 文件未 commit（用户未要求）；本轮同样未 commit。
- **追加（2026-12-12 · D9-D17 九项决策已决）**: owner 逐项拍板（决策卡含代价/风险），全部落 PRD §10.2 台账并标「已决」：
  - D10 = **b**（推翻初稿建议 a）：签名/公证维持留 v1.0.0，v0.11.0 按「未签名 DMG + 安装说明 + 豁免登记 + 流程演练文档」降级交付；FR-17/O7/B4/R3/v1.0.0 门预备清单连带修订。
  - D11 = **a**（本地 Ed25519+离线激活码，b 为售卖通道演进）；D12 = **a+b**（知免费/行付费 + 14 天试用→只读降级）；D13 = **b**（等效检查+豁免登记，c 列 v1.0.0 后）；D14 = **d**（预置画像包+引导+门禁三态化）；D15 = **b**（最小写面：情报回写/artifact 登记）；D16 = **本版只出素材**、价位观察窗后定；D17 = **a**（降级一等产品状态）。D9 已于 2026-12-10 裁决。
  - 文档回改：PRD 26 处（台账「建议」列改「决议」、FR-17/FR-11 需求与验收按已决重写、B4/B5/R3/v1.0.0 门预备/§11.2 映射、版本升 draft.2 + 附录 B draft.2 行）；设计方案 8 处（§6.4 按 D10=b 重写，D11-D17 表述改「已决」）；demo 5 处（D13/D10 状态卡改已决口径）。
  - 复验：三件 grep 无「待裁决」残留（仅 FR-12 业务含义的「建议」2 处，非决策项）；Playwright 16 项 PASS、JS errors NONE（决策回改后复跑）。
  - 决策落账独立复核两轮闭环：R1 判「不成立」（7 项：PRD §0/§2 旧签名口径、O7「双击可装」、demo 引用 draft.1、设计方案头部 draft.1 与「可签名 DMG」、§3.2「建议方案」、未决措辞残留、R6→R3 编号）→ 修复 13 处 → R2 判「成立」（7 项逐项符合、零残留、未引入新矛盾）。报告落盘 `reviews/v0.11.0-decisions-round1.md` / `round2.md`。
