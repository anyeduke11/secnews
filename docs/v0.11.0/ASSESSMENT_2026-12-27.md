# hotspot v0.11.0 产品进展与质量评估报告（2026-12-27）

> **来源**：owner 指令「对 hotspot 跑完整产品研发流程，分析当前产品开发进展和质量」。
> **方法**：两个只读 worker 并行盘点（产品进展 `ctx_46468269a995` / 工程质量 `ctx_132044c95b33`）+ 独立只读 reviewer 两轮复核（`ctx_61695c0a0097` → 首版判「部分不实」→ `ctx_481ab846b6ef` → 修正版判「仍有 3 处口径小错」）。本版为第三版，已修掉全部已知错点。
> **快照时点**：2026-12-27T11:00:20Z（19:00 +0800），活库 `backend/hotspot.db` 全程 `mode=ro`；测试/门禁为当日实测。
> **未改业务代码、未 push、未打 tag。**

### 复核记录

| 轮次 | 复核者 | 判定 | 主要问题 | 处理 |
|------|-------|------|---------|------|
| 1 | ctx_61695c0a0097 | **部分不实** | §1.1 FR 表整表自造编号/名称；§1.3 O 门名与 PRD 不对应；K1 阈值写成 8%（实为 ≥1%）、分母 1074 不可复现；intel_extraction「created 0」不实（实 48h created 3）；llm_cache 851 不实（实 810） | 按 PRD §5/§7/§9 与 spec 验收原文整表重写 |
| 2 | ctx_481ab846b6ef | **仍有 3 处口径错** | K1 分母 1083 是 UTC 日界而非 D-04 滚动；intel_extraction「48h 34/24h 33」贴错 UTC 日界标签；O6 写「部分 not_evaluated」违反 PRD §9 单态规则 | 改用 D-04 滚动口径；统一快照时点；O6 改 fail 单态 |
| 3 | ctx_c69fa8f95dd6 | **属实，可定稿** | 仅 2 处措辞：O1 阻断率「分母不足」不成立（实 2/2=100%）；24h failed 区间起点 | 两句已改；O3/O6 按单态收紧 |

> **本轮踩到并修正的坑**：SQLite 的 `datetime('now','-7 days')` 返回空格分隔，而表内时间是 ISO `T` 分隔；字符串比较时 `T`(84) > 空格(32)，导致边界日整天被多算（实测 K1 分母 1086 vs 正确 1082）。本报告全部时间比较已改用 `strftime('%Y-%m-%dT%H:%M:%SZ', ...)`。


## 0. 一句话结论

**工程质量面全绿（后端 5460 passed / 前端 946 passed / tsc 0 / 三门禁 OK），但 v0.11.0 spec 验收仍不通过：18 条 FR 中成立 10、不成立 4（FR-1/3/12/18）、无法判定 4（FR-4/7/13/17，观察窗未满）。系统就绪门（阻断层 O1/O2/O4/O5/O7/O8）中 O2/O4 pass，O1/O5/O7/O8 共 4 个未达；采用观察层 O3/O6 采用不足（不阻断）。硬短板两处：① 网关工具回合 503 根因未修（24h 436 条全 503、每小时产 1 条新 critical）；② 供给链真实断裂（advice_auto_tick 7d 99 轮仅 1 轮 generated>0，近 24h 46 轮合计 0；intel_extraction 近 24h 24 轮 created 0）。K1 转化率 0.278%（3/1081，阈值 ≥1%）未达标。**

## 1. 进展：v0.11.0 验收现状

### 1.1 FR-1~18（PRD §5 原文名称 + spec 验收 2026-12-26 判定）

| FR | PRD §5 名称 | 12-26 判定 | 12-27 现状 |
|----|------------|-----------|-----------|
| FR-1 | 交付链止血与发布基线 · P0 | **不成立** | 不成立：HEAD 领先 origin/main 18 commit、HEAD 无 CI run |
| FR-2 | LLM 供应恢复与通道可靠性（D18 不降级）· P0 | **成立**（pi 固定窗口 98.81%） | 成立：pi 7d 5370/5425 = **99.0%**（≥80%）；**工具回合 503 是另一问题**（见 §2.2） |
| FR-3 | 画像供给与相关性门禁三态化 · P0 | **不成立** | 不成立：profiles 4≥3 ✅、drafts 周增 9≥5 ✅；tick「连续 7 日 generated>0」❌（7d 99 轮仅 1 轮）；`supply_failed` 字段仍未实现 |
| FR-4 | 研判队列与自动确认 · P0 | **无法判定** | 无法判定：t0_new 窗未满（窗止 2027-01-09） |
| FR-5 | 行动审批一屏工作流 · P0 | **成立** | 成立（flow.* 留痕 100%） |
| FR-6 | 首条生产 run 与执行落账 · P0 | **成立** | 成立：生产 run（D15 口径）3 条（2 failed + 1 succeeded）、三件套齐 1 |
| FR-7 | 知识复用回执 · P0 | **无法判定** | 无法判定：窗内真实 adoption 1 条（<3 不构成 fail，窗未满） |
| FR-8 | Pi 态势读取面扩展 · P1 | **成立** | 成立（11 端点） |
| FR-9 | Pi 受控写回与告警闭环 · P1 | **成立**（观察项在册） | 成立（机制面）；**503 复发致 critical 每小时新增**，观察项压力增大 |
| FR-10 | TLP 分级实化 · P1 | **成立**（2 项尾账） | 成立 |
| FR-11 | llm_pi_service 旁路收敛 · P1 | **成立** | 成立 |
| FR-12 | Pi 多角色消费与技能激活 · P2 | **不成立**（P2 登记） | 不成立：非 intel session 产出 0 |
| FR-13 | 学习回路面板与阅读回流复活 · P1 | **无法判定** | 无法判定：窗未满 |
| FR-14 | 工程债与数据卫生 · P2 | **成立** | 成立 |
| FR-15 | 首启引导 onboarding · P0 | **成立** | 成立（测试/E2E 证据） |
| FR-16 | 许可与试用机制 · P0 | **成立** | 成立 |
| FR-17 | 签名/公证与干净机验收 · P1 | **无法判定** | 无法判定：checklist 3.1–3.8 全未勾选（O7 阻断层） |
| FR-18 | 定价页素材与 MCP 产品化 surfaced · P2 | **不成立**（P2 登记） | 不成立：五项边界待 owner 裁 |

**合计 18 条：成立 10（FR-2/5/6/8/9/10/11/14/15/16）/ 不成立 4（FR-1/3/12/18）/ 无法判定 4（FR-4/7/13/17）。** 与 12-26 spec 验收一致，无新翻转。

### 1.2 观察窗（t0_new = 2026-12-26T00:00+08:00，窗止 2027-01-09）

- **今天是 Day 2**（2026-12-27），剩 13 天（含今日）。
- Day 2 实测：advice_drafts 7d **+9** / 生产 run **3**（1 成功 2 失败）/ 真实 adoption **1** / attention **2** / K1 **0.278%（3/1081）** / critical 未 ack **4**。
- **P0 完整循环未在同一条链上复现**：三件套齐的 run 所属 case（`CC2EKJ2X34LPAT6RRUKDFWPQ35`）与 adoption 所属 case、attention 所属 knowledge 不是同一条链。

### 1.3 发布门（PRD §2 目标表定义；§9 为三态判定规则）

> §9 规则：每个门禁项只允许一个状态，`not_evaluated` 单列、不得计入通过；系统就绪门（阻断）= O1/O2/O4/O5/O7/O8；O3/O6 属采用观察层，如实登记「采用不足」，不阻断。

| 门 | 判据（PRD §2 原文摘要） | 12-27 现状 | 判定 |
|----|----------------------|-----------|------|
| O1 | 行链供给解锁：org_profiles≥3；7 日 no_relevant_profile 阻断率<50%；advice_auto_tick 连续 7 日 generated>0；advice_drafts 周新增≥5 | profiles 4✅、drafts 周增 9✅；tick 7d 99 轮仅 1 轮 gen>0❌；**阻断率 7 日 2/2 = 100%❌**（id 382 已回转 / id 383 未回转；样本仅 2，参考性弱） | **fail**（阻断层；tick 与阻断率两项均不达标） |
| O2 | 行链贯通：一屏≤2 跳；≥1 条生产 run（D15）三件套齐；run tick meta 100% | 生产 run 3、三件套齐 1✅、tick meta 100% | **pass**（阻断层） |
| O3 | 复用回流：14 天≥3 条真实 adoption；采用→boost→排序变化端到端≥1 | adoption 1 条❌；boost 排序可见性无记录❌ | **fail**（采用观察层登记：采用不足，不阻断） |
| O4 | AI 可信：≥1 provider 固定窗口 ≥80%（total>0）；输出 100% 带 provider 标注；不伪造成功率 | pi 固定窗口 98.81%（12-26）/ 7d 99.0%✅ | **pass**（阻断层） |
| O5 | Pi 扩面：fetch 3→≥8；写回白名单≥3 全审计默认关；TLP 非默认分级≥1；D13 旁路裁决落地 | FR-8/9/10/11 成立、FR-12 不成立 → 需「全部达成」 | **fail**（阻断层） |
| O6 | 学习回路可见：attention>0 且 14 天增长；K3 非 null；面板三态 | attention 2 行>0✅、K3 非 null✅、面板三态✅；14 天增长窗未满 | **fail**（采用观察层登记：采用不足，不阻断；窗未满不得记通过） |
| O7 | 商业可交付：干净机 onboarding 5 步；许可三态；未签名 DMG 干净机 3 步内可装；签名流程演练过审；定价素材过审 | 许可 active✅；FR-17 checklist 3.1–3.8 全未勾❌；FR-18 边界待裁❌ | **fail**（阻断层） |
| O8 | 交付链与债：origin/main==HEAD；工作树 clean；v0.9.0+v0.10.0 tag；CI 6 job 绿；未解释 pass=0；迁移 down 0 fail | 双 tag✅、v0.11.0 未打✅；**origin/main≠HEAD（领先 18）❌、HEAD 无 CI run❌** | **fail**（阻断层） |

**系统就绪门（阻断）：O2/O4 pass；O1/O5/O7/O8 共 4 个 fail —— 距 v0.11.0 发布仍差 4 个阻断门。** 采用观察层：O3 fail、O6 采用不足（不阻断，窗满后复评）。

## 2. 质量：工程面 vs 运行面

### 2.1 工程质量面（全绿）
- 后端 `.venv/bin/python3 -m pytest backend/tests -q` → **5460 passed / 5 skipped / 0 failed**（worker 484.91s、reviewer 477.18s，两次运行一致）；前端 vitest **946 passed**（132 files）；`tsc --noEmit` exit 0。
- 门禁：`generate_meta.py --check`（58 jobs / 19 collectors / 85 routers / 158 services / 79 core_routers / 169 migrations / 21 mcp_tools）、`generate_agent_docs.py --check`、`check_prose_numbers.py --check` 全 OK。
- Git：`git rev-list --count origin/main..HEAD` = **18**（origin/main 12-24 13:45 → HEAD c7487ede 12-27 14:44，182 files +22179/−3106）；tag 无 v0.11.0（最近 v0.10.0）；`APP_VERSION` = **0.8.12**（`backend/version.py:190`），未映射 v0.11.0。
- 敏感/不入库：`.env` / `backend/hotspot.db`(198.6MB) / `hotspot-warm.db`(132.1MB) / `backend/data/api_token` 均被 .gitignore 命中，未 tracked；tracked 仅 `.env.example`。
- 未跟踪：仅本报告自身 `docs/v0.11.0/ASSESSMENT_2026-12-27.md`（工作树其余 clean）。

### 2.2 运行面（B2 已生效，503 复发）
- **B2 knowledge_intake 连败已修复并生效**（commit `2c320ead` + 14:48:59 重启）：近 24h（滚动）failed 20（全部在修复前，区间 12-26T11:37:30Z → 12-27T06:37:30Z；10:37:30Z 那条是 21 连败的第 1 条、已在窗外）+ ok 4（修复后 07:37/08:37/09:37/10:37Z 四轮）；修复后各轮均 `ok / no_candidates`。**注意：修复路径未被真实候选验证**（均无候选，只确认不再崩）。
- **工具回合 503 根因未修**：`/api/agent-engine/v1/chat/completions` 近 24h **436 条全 503、0 成功**；近 1h 28 条全 503；每小时产 1 条 `api.error_rate_pct` critical（节拍锚定 :11:12）。重启后照旧 —— 这是 P1，且打破 FR-9 告警闭环观察口径。
- **供给链真实断裂**：advice_auto_tick 7d **99 轮全 ok，仅 1 轮 generated>0**（id 528449 @12-26T03:21Z generated=9）；近 24h **46 轮 generated 合计 0**。intel_extraction 滚动 48h 34 轮 created 3 / confirmed 1；**近 24h 24 轮 created 0**（最后一次 created>0 = 12-26T10:27:46Z，即 18:27 +0800，其后连续 24+ 轮为 0）。`supply_failed` 字段未实现（backend 0 命中）。
- LLM 7d：pi **5370/5425 = 99.0%**（≥80% ✅）；agnes **1768/2552 = 69.3%**（<80% ❌）。LLM 24h：pi 844/846、agnes 448/449。`llm_usage_log` **无 xing 记录**（全量 0 行），无法给 xing 成功率（仅 observation automation 用 xing）。
- llm_cache **821 条**（持续增长），provider/model 全空串（设计如此）；knowledge_intake 坏响应条目 id 33999 到期 18:37（+0800，已过期）。

### 2.3 交付面
- 18 commit 未 push、HEAD 无 CI run、v0.11.0 未打 tag、APP_VERSION 0.8.12、spec 验收不通过、FR-17 干净机走查 + FR-18 五项边界待 owner。

## 3. 活库关键实测（2026-12-27T11:00:20Z = 19:00 +0800）

> 时间比较一律用 `strftime('%Y-%m-%dT%H:%M:%SZ', ...)`（表内为 ISO `T` 格式；用 `datetime('now',...)` 空格格式会导致字符串比较多算——本轮已踩此坑并修正）。

| 指标 | 实测 | 目标/阈值 | 状态 |
|------|------|----------|------|
| hotspots | 15,177 | — | — |
| v1_knowledge | 112（draft 6 / published 105 / retracted 1） | — | — |
| advice_drafts 7d | +9 | 周增 ≥5（O1） | **达标** |
| v1_runs 生产（D15 口径） | 3（2 failed + 1 succeeded） | ≥1 三件套齐（O2） | 三件套齐 1 **达标** |
| v1_knowledge_adoptions | 2（真实 1 = id 2 decided_by=web；id 1 demo_user） | 14 天 ≥3（O3） | **未达标** |
| attention_events | 2 | >0（O6） | 达标（窗未满） |
| org_profiles | 4 | ≥3（O1） | 达标 |
| 7 日阻断率（no_relevant_profile） | **2/2 = 100%**（id 382 已回转 / 383 未回转；样本仅 2） | <50%（O1） | **未达标** |
| **K1（D-04 主口径，7×24h 滚动）** | **3/1081 = 0.278%**；`ingested_at` 对照 3/1556 = 0.193% | **≥1%**（PRD §7） | **未达标** |
| critical 未 ack | **4**（1202 / 1204 / 1207 / 1209，全 `api.error_rate_pct`） | 0（FR-9 观察项） | **未达标** |
| warn 未 ack | 498（最早 id 482 约 651h / 27 天） | — | 积压 |
| 工具回合 503（24h / 1h） | 436 / 28（全 503） | — | 根因未修 |
| intel_extraction | 滚动 48h 34 轮 created 3 / confirmed 1；**24h 24 轮 created 0** | — | 供给断裂 |
| advice_auto_tick | 7d 99 轮 / 仅 1 轮 gen>0；24h 46 轮 gen 合计 0 | 连续 7 日 gen>0（O1） | **未达标** |
| knowledge_intake 24h | failed 20（全修复前）/ ok 4（修复后） | — | 已修 |
| pi / agnes 7d | 99.0% / 69.3% | ≥80%（O4） | pi ✅ / agnes ❌ |

## 4. 问题清单（按严重度）

**P0 阻断：无。**

**P1-1 工具回合 503 复发 → 每小时产新 critical（根因未修）**：B2 重启后照旧，24h 436 条全 503；打破 FR-9 critical 24h ack 率口径。根因（12-26 账本 A 类：网关工具回合仅允许 openai/openai-compatible/ollama 类型 provider，被 route_gate 7 日排除 → 无可用 provider → 503）待 owner 决策，红线未动。

**P1-2 供给链真实断裂**：advice_auto_tick 近 24h 46 轮 generated 合计 0；intel_extraction 近 24h 24 轮 created 0（最后一次 created>0 = 12-26 18:27 +0800）。P0「完整循环」的核心瓶颈已从 LLM 转到供给。

**P2-1 MLT3 草稿来源未留痕 + 非安全内容入草稿队列**：v1_knowledge `MLT3MZZPJVJW6RE2SA6RJLARRW`，kind detection_pattern，source_intel e057f407（华为 Pura X 系统更新，非漏洞情报），created 14:51:35 +0800。job_runs / wiki_events / audit_log / llm_usage_log / v1_knowledge_revisions 五处均 0 留痕。旁证：llm_cache id 33999 响应在 char 1751 报错、其 title/反例与 MLT3 字段吻合；缓存命中不写 llm_usage_log + api_events 成功请求 10% 采样 → 无留痕可解释。推测手动调 POST generate。仅进人审 draft，不自动发布。

**P2-2 knowledge_intake 修复路径未被真实候选验证**：修复后各轮均 no_candidates。

**P2-3 孤儿引用 1 条**：`v1_knowledge_adoptions.id=1 → case C12LIVE...001` 已删（DEV-0478 删 case 未记 adoption 孤儿），`PRAGMA foreign_key_check` 报 1 条。

**P2-4 存量 warn 498 条未 ack**：最早 id 482 约 651h（27 天）。FR-9 账本只处理 critical。

**P2-5 文档数字漂移**：`docs/v0.11.0/PROGRESS.md:13`（R1 段）仍写 5,455（实测 5,460）；根 `PROGRESS.md:4` 更旧（5,238 passed / 931 front / routers 86 / services 156 / core 76）。

**P2-6 两次后端重启**：14:48:59（B2 生效）与 17:01:12，各约 73s 空窗（重启归属未核实）。

## 5. 剩余阻塞与决策清单（需 owner）

| # | 事项 | 现状 | 卡点 |
|---|------|------|------|
| 1 | 工具回合 503 根因 | 未修（红线） | **owner 决策**（route_gate 排除规则 / provider 类型白名单） |
| 2 | push 18 commit + CI | 未 push | **owner 授权** |
| 3 | 打 v0.11.0 tag + APP_VERSION 映射 | 未做 | **owner 授权** |
| 4 | FR-17 干净机走查 | 未做 | **owner** |
| 5 | FR-18 五项送审边界①-④ + mailto 邮箱 | 待裁 | **owner** |
| 6 | 供给链恢复（advice_auto_tick generated、intel_extraction created） | gen 0 / created 0 | 供给链根因调查 |
| 7 | R2/R3/R4 剃刀化尾账 | 未定义/未做 | owner |
| 8 | 「零消费数不得增加」CI 守卫 | 未落地 | 下批 |

## 6. 候选（四条准入测试自查）

- **C1 MLT3 草稿来源未留痕** —— 来源：是（知识入口 × 溯源）；证据：五处 DB 无留痕 + llm_cache 旁证；去重：未登记；范围：边缘。**进观察池**。
- **C2 孤儿 adoption FK 违反 1 条** —— 来源：schema 声明 FK；证据：foreign_key_check；去重：未登记；范围：数据卫生。**进观察池**（可并入 FR-14 数据卫生）。
- **C3 观察窗新增 critical 续账** —— 来源：FR-9；证据：4 条 acked=0；去重：与 12-27 账本同源。**并入既有批次验收**（FR-9 告警闭环）。
- **C4 PROGRESS 5,455→5,460 漂移** —— 未过「范围」测试（文档校准批已覆盖）。**不成立**。

## 7. 下一步建议

1. **owner 拍板 503 根因**（唯一卡死 FR-9 观察口径的 P1）：放开工具回合 provider 类型白名单，或把 openai-compatible 类移出 route_gate 7 日排除。此不修，FR-9 无法保持「成立」。
2. **授权 push 18 commit + 打 tag**：让 CI 跑起来（O8）、APP_VERSION 映射 v0.11.0（FR-1）。
3. **供给链恢复**：调查 advice_auto_tick generated=0（近 24h 46 轮）与 intel_extraction created 0（近 24h 24 轮）—— 这是 P0「完整循环」与 O1 的真正瓶颈。
4. **FR-17 干净机走查 + FR-18 送审**：owner 侧收口（O7）。
