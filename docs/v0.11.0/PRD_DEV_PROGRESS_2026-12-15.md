# PRD 开发进度清单（2026-12-15 盘点）

> **盘点口径**：本文是**清单型快照**，不改变任何 PRD 契约、不构成发布授权。
> 数值分三类来源并逐一标注：**〔今日实测〕**＝本代理 2026-12-15 只读复算；**〔引验收〕**＝引用 `reviews/v0.11.0-spec-acceptance.md`（无上下文独立验收 @HEAD `e1afaeb6`，2026-12-13）；**〔无法判定〕**＝仓内/活库无可用证据。
> **未重跑**：后端全量 pytest（约 12 分钟）与 CI run，沿用验收报告的 5,238 passed / 5 skipped 口径。

---

## 1. PRD 总览

| PRD | 状态 | 进展 | 标记 |
|---|---|---|---|
| [`HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`](../HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md) | 唯一权威（v0.9.0 立项 + R0–R3 修复线） | 分期由 F0~F5 改为 V1~V5（三内核闭合） | ✅ 已交付，滚动更新中 |
| [`V0.9.0_FULLSITE_REMEDIATION_PLAN.md`](../v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md) | 开发面已收口 | R0 / R1 / R2 / R3 + B-4 + R0.5 + C-5 两批全部落地；G-V 验证层闭合 | ✅ **已完成**（tag `v0.9.0`），余 4 项 owner 侧 |
| [`V0.10.0_PRD.md`](../v0.10.0/V0.10.0_PRD.md) | 已发版 | 10 项 FR，经 R2–R10 十轮独立复核回改 | ✅ **已完成**（tag `v0.10.0` @2026-12-12） |
| [`V0.11.0_PRD.md`](V0.11.0_PRD.md) | **进行中（B6 发布收口）** | 18 项 FR；B0–B5 代码面收口，spec 验收**不通过** | 🟡 **唯一在开发的 PRD** |
| [`HOTSPOT_V0.8.6_AI_NATIVE_PRD.md`](../HOTSPOT_V0.8.6_AI_NATIVE_PRD.md) | 已定稿并回写主 PRD | 变化记录 v0.8.6-A 已入主 PRD | ✅ 已完成 |
| [`SECURITY_KNOWLEDGE_GRAPH_PRD.md`](../SECURITY_KNOWLEDGE_GRAPH_PRD.md) | v1.0.0 | 子系统已交付（`security_graph` gate 默认开，入口 `/knowledge/process`） | ✅ 已完成 |
| [`INTEREST_ENGINE_PRD_v1.0.md`](../INTEREST_ENGINE_PRD_v1.0.md) | 状态头仍写「R1 开发中」（2026-09-12） | 能力已由 `interest_engine` gate 承接并运行 | ⚠️ 功能已完成，**文档状态陈旧** |
| [`Observability_PRD_v1.0.md`](../Observability_PRD_v1.0.md) | 状态头仍写「design 待评审」（2026-08-30） | 能力已分批落地（`observability_llm_health.py` / `metric_registry`） | ⚠️ 功能已完成，**文档状态陈旧** |
| [`CodeGarden_PRD_v1.7.md`](../CodeGarden_PRD_v1.7.md) | 已退役（2026-11-19 四域整体删除） | 表由 migration 137 DROP，前端/后端/路由全清 | ⛔ 终止，仅存档 |

**tag 现状**〔今日实测〕：`v0.10.0` / `v0.9.0` / `v0.8.10` 已打；**`v0.11.0` 未打**（B6 进行中，符合流程状态）。

---

## 2. v0.11.0 逐 FR 清单（18 条）

### P0 · 9 条（PLAN §9 要求「全部成立」）

| FR | 内容 | 判定 | 依据 |
|---|---|---|---|
| FR-1 | 交付链 + 三页 P95 基线 | ⚠️ **已补证，待复审翻正** | P95 缺失原为唯一缺口，已补采至 [`reviews/v0.11.0-observation/p95-baseline-2026-12-13.md`](../../reviews/v0.11.0-observation/p95-baseline-2026-12-13.md)〔今日实测：文件存在，含 `/` `/work` `/knowledge` 三页 nav/FCP/LCP P95〕 |
| FR-2 | LLM 供应恢复与 AI 降级模式 | ❌ **不成立** | 详见 §3 专项 |
| FR-3 | 画像供给与相关性门禁三态化 | ❌ **不成立** | 画像 4 ✅ / 三态 7 用例 ✅；但 `advice_drafts` 周增 **0**、可观测 tick `generated` **全 0**、阻断率 **100%**〔引验收〕 |
| FR-4 | 研判队列（积压 <30%、≥10 循环日） | ⏳ **无法判定** | 积压 38/541 = **7.0%** ✅〔引验收〕；观察窗自 B2 收口（≈12-13）起算，窗口未闭 |
| FR-5 | 审批一屏（≤2 跳、留痕 100%） | ✅ **成立** | 六步内联 + 组件 10 用例 + flow.stepN 双侧审计〔引验收〕 |
| FR-6 | 行动回执（≥1 生产 run、drill 25/25） | ❌ **不成立** | 生产 run = **0** 条（9 条全 `drill-*`/`v2-live-*` 前缀）〔引验收〕；drill 本机 24/25（B3 因 owner `.env` 放开工具） |
| FR-7 | 知识复用回执（≥3 真实 adoption） | ⏳ **无法判定** | 活库 adoption = 1 且为 `demo_user`（已标注✅）；真实 adoption = 0，窗未闭 |
| FR-15 | 首启 5 步向导 | ✅ **成立** | E2E 场景 1 全新空库五步全过 + 向导 6+4 用例〔引验收〕 |
| FR-16 | 许可与试用三态 | ✅ **成立** | `test_fr16_license.py` 20 passed（含 P95<100ms 与回拨容差）+ E2E 场景 4 全 HTTP 流转 |

### P1 · 6 条（允许 ≤1 项不成立且 owner 豁免登记）

| FR | 内容 | 判定 | 依据 |
|---|---|---|---|
| FR-8 | Pi 态势读取面（端点 ≥8） | ✅ **成立** | `tools_registry.endpoint_ids()` = **11**〔引验收〕；5 用例含 openapi 路径存在性 |
| FR-9 | Pi 受控写回 + 告警闭环 | ✅ **成立**（观察项在册） | 3 op 三闸默认关 + 17 用例；critical 存量 90→0（acked）〔引验收〕；新增 5 条未 ack 属观察窗口径 |
| FR-10 | 出站网关 TLP/脱敏 | ✅ **成立** | `gateway-audit.jsonl`：GREEN×3 + RED×5（全 blocked）；12-10 后 tlp 非空 **320/320 = 100%**〔引验收〕 |
| FR-11 | 出站旁路守卫 | ✅ **成立** | D13 已决 b（2026-12-12）；`test_fr11_bypass_guard.py` 5 用例；`llm_pi_service.py:42 BYPASS_EXEMPTION` 可查 |
| FR-13 | 学习回路面板与阅读回流 | ⏳ **无法判定** | `attention_events` = **0 行**〔引验收〕；埋点已接线（ReviewMode + DeepRead），活实例未载新码，重启后起计 |
| FR-17 | 干净机 3 步可装 | ⏳ **无法判定** | 交付物齐（豁免登记 + `SIGNING_RUNBOOK.md` + `INSTALL_UNNOTARIZED.md` + checklist 3.1-3.8）；owner 未执行走查 |

### P2 · 3 条（允许延后但须登记）

| FR | 内容 | 判定 | 依据 |
|---|---|---|---|
| FR-12 | advice 角色质检与角色×技能矩阵 | ❌ **不成立（延后已登记）** | `session-keys.json` 180 键全 `intel` 前缀 → 非 intel 真实产出 0；机制面 ✅（11 用例 + 矩阵文档 + 复跑命令在册） |
| FR-14 | 工程债与数据卫生 | ✅ **成立** | `dead_letters` **319/319 resolved**；semantic_filter 修复后 12-12/13 共 16 条全 ok〔引验收〕；migrations 169 = 157 up + 12 down |
| FR-18 | MCP 产品化 surfaced | ❌ **不成立（延后已登记）** | 默认面 **16/21** vs 卡片宣称 21（`extensions.mcp=false` 致 handler 不注册）；N1 决策卡（A 解绑 / B 豁免）待 owner 裁决 |

**汇总：✅ 成立 8 · ❌ 不成立 6 · ⏳ 无法判定 4**

---

## 3. FR-2 证据细节专项

### 3.1 验收条件原文（[`V0.11.0_PRD.md`](V0.11.0_PRD.md) §FR-2）

> **验收**：≥1 通道 7 日成功率 ≥80%（**或**降级模式显式注册且 owner 豁免）；降级横幅组件测试 ≥2；AI 输出 100% 带 provider 标注；不伪造成功率（审计可查）。

四条子项拆解如下。

### 3.2 子项 ①：≥1 通道 7 日成功率 ≥80% —— ❌ 不成立

**〔今日实测〕逐通道 7 日成功率**（`sqlite3 -readonly backend/hotspot.db`，口径 = `llm_usage_log` 近 7 日 `SUM(ok)/COUNT(*)`）：

| provider | ok | total | 7 日成功率 | 判定 |
|---|---|---|---|---|
| **agnes** | 1,555 | 3,066 | **50.7%** | 距 80% 差 29.3pp |
| **sensenova** | 447 | 1,011 | **44.2%** | 距 80% 差 35.8pp |
| **pi** | 17 | 1,055 | **1.6%** | **已崩**（见下） |
| ollama | 0 | 363 | 0.0% | 未配置/不可用 |
| qwen | 0 | 304 | 0.0% | 未配置/不可用 |
| openai | 0 | 298 | 0.0% | 未配置/不可用 |

**最高 50.7% < 80% → 无一通道达标。**

**pi 通道的恶化曲线**（同一命令，两组窗口）：

| 窗口 | ok | total | 成功率 | 说明 |
|---|---|---|---|---|
| 近 14 日 | 3,349 | 4,588 | **73.0%** | 含 12-01~12-07 的良好期 |
| 近 7 日 | 17 | 1,055 | **1.6%** | 12-08 后崩塌 |

→ 与 PRD 问题描述「12-08 后供应崩塌（pi 9.3%）」完全吻合；**12-13 验收时记 30.5%（328/1076），今日再降至 1.6%（17/1055）**，两天内进一步恶化 → 通道问题**未自愈、且在恶化**。

**与验收报告数字的差异说明**（诚实口径）：验收报告 @12-13 记 agnes 49.1% / sensenova 43.0% / pi 30.5%；今日 12-15 实测为 50.7% / 44.2% / 1.6%。差异来自**时间窗口滑动**（12-13 的前 7 日 = 12-06~12-12；今日的前 7 日 = 12-08~12-15），非数据矛盾、非伪造。

### 3.3 子项 ②：降级模式显式注册且 owner 豁免 —— ❌ 未注册（替代路径亦不成立）

**〔今日实测〕** 实跑注册状态查询 CLI：

```bash
.venv/bin/python3 scripts/register_llm_degraded.py --status
```

```json
{
  "active": false,
  "available": true,
  "indeterminate": false,
  "usable_providers": ["pi"],
  "registered": null,
  "checked_at": "2026-12-15T00:14:39+00:00"
}
```

- `registered: null` → settings 键 `llm_degraded_mode` **从未写入**，owner 未签字。
- **〔今日实测〕** `settings` 表实有键（全量）：`license.machine_id` / `license.v1` / `llm.default_provider` / `quality.llm_enabled` / `quality.llm_provider` —— **无任何 `*degraded*` 键**。
- 机制面是**完备**的：SSOT = `backend/services/llm_degraded_mode.py:17` `DEGRADED_MODE_KEY = "llm_degraded_mode"`；注册 CLI 存在（`scripts/register_llm_degraded.py`，`--status` / `--reason + --basis` / `--revoke` 三态）；结论透出 health 响应顶层 `degraded_mode`（`observability_llm_health.py:100-103`）供全站横幅消费。**缺的不是代码，是 owner 的一次签字执行。**

**→ 两条路（成功率达标 / 注册豁免）均不成立。**

### 3.4 子项 ③：降级横幅组件测试 ≥2 —— ✅ 成立

**〔今日实测〕**：

```bash
cd frontend && npx vitest run src/shell/DegradedBanner.test.tsx
```

```
Test Files  1 passed (1)
     Tests  6 passed (6)
  Duration  831ms
```

6 用例 ≥ 2 ✅。实现 = `frontend/src/shell/DegradedBanner.tsx`。

### 3.5 子项 ④：AI 输出 100% 带 provider 标注 —— ⏳ 无法判定（非缺陷，属无新数据）

- **标注承接点存在**〔今日实测表结构〕：`advice_drafts` 含 `provider` 列；`llm_usage_log` 亦有 `provider` 列；`ai_hub/routing_writer.py:199/243`、`image_service.py:139/232`、`provider_health.py:291` 均在返回结构写 `provider`。
- **活库覆盖**〔今日实测〕：`advice_drafts` 共 **12 条，provider 标注 0 条（0/12）**，**最新一条 `created_at` = 2026-12-03**。
- **判定**：12-03 早于 B1 交付（12-12），即活库**没有任何 B1 之后的新 AI 产出样本**可用于检验标注覆盖率 → 按 F5 纪律记 **无法判定（缺口：无 B1 后新产出）**，不计入「不成立」。收口条件 = LLM 通道恢复后产出 1 条 advice 并复算标注率。

### 3.6 子项 ⑤：不伪造成功率（审计可查） —— ✅ 成立

- 成功率来自 `llm_usage_log` 逐次调用明细（`ok` 布尔列），可任意窗口复算；本文所有百分比均由原始计数算出（见 §3.2 表格 ok/total 两列）。
- 无任何聚合缓存或人工填报值参与判定。

### 3.7 FR-2 判定汇总

| 子项 | 判定 | 关键缺口 |
|---|---|---|
| ① ≥1 通道 7 日 ≥80% | ❌ 不成立 | 最高 50.7%（agnes）；pi 已降至 1.6% |
| ② 降级注册 + owner 豁免 | ❌ 不成立 | `registered: null`，settings 无 `llm_degraded_mode` 键 |
| ③ 横幅组件测试 ≥2 | ✅ 成立 | — |
| ④ provider 标注 100% | ⏳ 无法判定 | 活库无 B1 后新产出（最新 12-03） |
| ⑤ 不伪造成功率 | ✅ 成立 | — |

**FR-2 总判定：不成立**（依赖项①与②双双未达成；②是 owner 一行命令即可闭环的最短路径）。

### 3.8 FR-2 附带发现（观察项，建议登记）

1. **`usable_providers: ["pi"]` 与实测 1.6% 成功率矛盾** —— 降级判定把 pi 视为「可用」，但 7 日成功率仅 1.6%。二者口径不同（前者应为熔断器短窗状态，后者为 7 日聚合），但在「通道全断」语境下会误导运维判断，建议在 health 响应里并列表出「熔断态」与「7 日成功率」两个口径，避免单一口径被误读。
2. **pi 崩塌根因未定位** —— PRD 需求句要求「诊断 pi 崩塌根因（凭据/配额/上游）」，仓内未见根因结论落档。该诊断不依赖网络恢复，属可独立推进项。

---

## 4. 剩余阻断的性质

6 条「不成立」中，仅 FR-1 属文档/采集缺口且**已补采**。其余 5 条根因高度集中：

1. **LLM 通道全断（且恶化）** → FR-2 / FR-3 / FR-6 / FR-12 同源。最高 50.7%，pi 已 1.6%。
2. **owner 未执行的 3 个动作** → FR-2 降级签字（一行 CLI）、FR-17 干净机走查、FR-18 N1 裁决。
3. **观察窗未满** → FR-4 / FR-7 / FR-13（窗自 ≈12-13 起算，今日为第 3 天）。

**结论**：机制面（B0–B5 代码、测试、守卫、复核链）证据充分且与文档声称逐项吻合（5,238 passed / meta 169 项全绿 / 定向守卫 82+33+11 全绿）；**阻断全部集中在「运行事实层」**，不属开发欠交付。

---

## 5. 下一步（顺序固定，源自 PROGRESS B6 段与验收报告 §2）

1. owner 重启走查 + `self_license` 激活（**12-27 trial 到期硬线**，顺带验收 registry 收敛与 migration 161 活库生效）
2. **FR-2 最短闭环**：`register_llm_degraded.py --reason ... --basis ...` 签字 → 机器可读豁免即成立
3. 观察窗满复核（FR-3/6 供给窗、FR-7 adoption、FR-13 attention、FR-14⑥ 失败率）
4. FR-17 干净机走查 + FR-18 N1 裁决
5. 按验收报告 §2 逐条收口后复审翻正 → `v0.11.0` tag + 发布说明定稿 + 收口终轮独立 reviewer

---

## 6. 复算命令（本文所有「今日实测」项可复跑）

```bash
git tag --sort=-creatordate | head -5

# 7 / 14 日逐通道成功率
sqlite3 -readonly backend/hotspot.db "SELECT provider, SUM(ok), COUNT(*), \
  ROUND(100.0*SUM(ok)/COUNT(*),1)||'%' FROM llm_usage_log \
  WHERE occurred_at > datetime('now','-7 days') GROUP BY provider ORDER BY COUNT(*) DESC;"

# 降级注册状态
.venv/bin/python3 scripts/register_llm_degraded.py --status

# settings 键全量
sqlite3 -readonly backend/hotspot.db "SELECT key FROM settings ORDER BY key;"

# provider 标注覆盖
sqlite3 -readonly backend/hotspot.db "SELECT COUNT(*), \
  SUM(CASE WHEN provider IS NOT NULL AND provider<>'' THEN 1 ELSE 0 END), \
  MAX(created_at) FROM advice_drafts;"

# 降级横幅组件测试
cd frontend && npx vitest run src/shell/DegradedBanner.test.tsx
```