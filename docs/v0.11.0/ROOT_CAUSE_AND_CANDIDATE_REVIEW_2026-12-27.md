# hotspot v0.11.0 未完成项的第一性原理分析与准入裁定（2026-12-27）

> 输入：`docs/v0.11.0/ASSESSMENT_2026-12-27.md`（commit `335f808f`，经 3 轮独立复核定稿）。
> 本文回答两件事：① 未完成项为什么没完成（追到不可再问的因）；② 上轮 4 条候选的批判性审查与落地。
> 全部结论以 2026-12-27 19:00–20:20（+0800）实测为准。**本文推翻了上一版草稿里的一个关键误判，见 §1.1 的「自我推翻」。**

---

## 0. 结论摘要

**未完成项只有 2 个根因（不是 3 个），且它们其实是同一个：**

| 根因 | 是什么 | 下游 |
|------|--------|------|
| **R-A 引擎会话默认装配工具 → 工具回合无可用 provider → 503** | 引擎的 `tool-policy.json` 给每个会话装 8 个工具；带工具的回合只能走 openai/openai-compatible/ollama 类型 provider，而这三类全被 `route_gate` 按 7 日失败率排除；唯一放行的 pi 不支持 tool_calls 透传 → 网关 fail-closed 503 → 会话 `status=error` → 提取返回 None | **intel_extraction created 恒 0**（近 24h 24 轮）、advice_auto_tick generated 恒 0（近 24h 46 轮）、O1 fail、FR-3 不成立、完整循环 P0 跑不通、FR-9 口径每小时破、critical 每小时 +1 |
| **R-B 交付链从未收口** | 19 commit 未 push、HEAD 无 CI、APP_VERSION 停在 0.8.12、tag 未打 | FR-1 / O8 fail；O7 的干净机走查**没有构建可走** |

**最重要的修正**：上一版草稿把「供给断裂」和「503」写成两条独立根因，并断言 503 只打 `task=chat`、与 intel 无关。**这个判断是错的**，本文 §1.1 给出推翻它的实测。

**候选裁定**：上轮 4 条候选里 **2 条不成立**（MLT3 是已解释的缓存回放；PROGRESS 漂移无范围价值）、**1 条并入既有验收**（critical 续账）、**1 条降级观察池且不得单修**（孤儿 FK）。**本轮无新增候选**——因为原以为要新增的「采集源错配」经实测证伪（安全源其实在供，见 §2.5）。

---

## 1. 第一性原理：未完成项逐个追问

### 1.1 R-A —— 追到「工具装配 × provider 白名单 × 7 日排除 = 恒空集」

#### 自我推翻：先纠正我自己的错误判断

草稿版写的是：
> 「503 不是供给断裂的原因。gateway-audit 实测失败记录 task 字段全是 chat，intel 走引擎会话不经过网关工具回合。」

**推翻依据（实测）**：
1. `gateway-audit.jsonl` 全量 7,495 条，按 `(task, ok, 有无 tools)` 分组：`('chat', False, True) 580`、`(None, True, False) 1368`、`(None, False, False) 8`。**带工具的失败全部落在 `chat`**。
2. 但 `task` 字段是**引擎侧登记的任务名**，不是调用方。intel 提取通过 `use_session(...)` + `send_prompt(...)` 驱动引擎会话，会话内部一旦用工具，就记成 `chat`。
3. 决定性证据：`data/agent-engine/agent/tool-policy.json` 存在且启用（`allowedPaths` / `protectedPaths` / `commandDeny` 全配），说明**引擎默认给每个会话装配工具**；`tools-registry.json` 也有内容。
4. 直接复现：对真实候选 `4961f509a9aa`（compliance_regulatory，合法四域）调 `intel_service.extract_payload(...)`，得到
   ```
   WARNING:backend.services.intel_service:intel 会话 01a2b713-... 引擎报错, 本次不产情报
   payload type: NoneType
   ```
   即会话 `status=error` → `extract_payload` 返回 None。

**所以：不是「intel 不走网关」，而是「intel 走的会话在网关工具回合被 503 打断」。两条链是同一个根因。**

#### 完整因果链

```
O1 fail / FR-3 不成立 / 完整循环 P0 跑不通
└─ advice_auto_tick 近 24h 46 轮 generated 全 0
   └─ 无 confirmed 情报可研判
      └─ intel_items 近 24h +0（最新一条 12-26T10:27Z）
         └─ intel_extraction 日志：`0/7 drafts created`、`0/3 drafts created`（job_outguard：连续 8 轮零产出 → alert #1215）
            └─ created += 1 只在 item is not None 时执行，而 item 恒为 None
               └─ create_draft_from_hotspot 返回 None
                  └─ 候选本身合法（实测 3 条候选 domain 均在 _INTEL_DOMAINS 内、且未被 anchor 去重）
                     └─ extract_payload 返回 None
                        └─ 引擎会话 status=error（实测复现）
                           └─ 会话带工具 → 工具回合调网关
                              └─ 网关工具回合白名单 = {openai, openai_compatible, ollama}
                                 而这三类全被 route_gate 按 7 日失败率排除
                                 └─ 唯一 allowed 的 pi 不支持 tool_calls 透传
                                    └─ 【不可再问】两条规则各自合理，组合起来恒空集
```

**证据清单**
- `hotspots` 近 24h 新增 271 条；`intel_items` 近 24h 新增 **0**。
- 候选确实存在且合法：近 2h 有 3 条四域候选未被 anchor 去重（`2b291596464b` compliance、`4961f509a9aa` compliance、`3707bc6a17d7` security_tech）。
- `_INTEL_DOMAINS` = {vulnerability, threat_intel, compliance_regulatory, ...}；近 24h 落在四域的候选共 76 条。
- `intel_extraction` 日志：`0/7 drafts created, 0 auto-confirmed`、`0/3 drafts created`。
- `job_outguard`：`intel_extraction 连续 8 轮零产出 → alert #1215`。
- `gateway-audit.jsonl`：`('chat', False, True) 580`；最近一条 `2026-12-27T20:17:25+0800 chat RuntimeError 8`。
- 12-26 账本 §4.1 已记录该根因链（逐跳可查），本轮把它与供给断裂接通。

#### 这条因的分量

它是**规则互斥**，不是配置错误、不是源质量问题。两条规则单独看都对（白名单因为 anthropic/pi 无法透传 tool_calls；route_gate 因为要防坏 provider），所以修复必须由 owner 定取舍，不能由我选一条绕过另一条。

### 1.2 R-B 交付链 —— 追到「从未授权收口」

```
FR-1 / O8 fail
└─ origin/main ≠ HEAD（领先 19）、HEAD 无 CI run
   └─ 19 commit 从未 push
      └─ push 是外向操作，需 owner 授权
         └─ 【不可再问】授权边界，不是能力问题
```

**为什么它连带卡住别的**：O7 需要「有一个可安装的构建」作为证据载体；APP_VERSION 还是 0.8.12、tag 未打，干净机走查就没有对象可走。R-B 不解决，O7 的 owner 动作即使想做也没东西可做。

### 1.3 其余未完成项：都是下游

| 未完成项 | 上游因 | 判断 |
|---------|-------|------|
| FR-17 干净机走查 | R-B（无构建可走） | 下游 |
| FR-18 五项边界①-④ | owner 内容判定 | 独立，非阻断 |
| R2/R3/R4 剃刀尾账 | 文档未定义范围 | 独立，低优先 |
| 零消费数 CI 守卫 | 无 | 独立，下批 |
| critical 未 ack 4 条 | R-A（每小时新增） | 下游；治标 ack，治本 R-A |
| warn 498 积压 | FR-9 账本只处理 critical | 独立，口径缺口 |

**这解释了上轮报告的问题**：8 项阻塞被平铺成清单，掩盖了「1 个根因 + 1 个授权 + 6 个下游」的层级。按根因排，优先级完全不同。

---

## 2. 候选的批判性审查

### 2.1 C1「MLT3 草稿来源未留痕」→ **改判：不成立**

**质疑**：我原写成「来源无法判定」，但复核第 3 轮已给出完整解释链——`llm_cache` id 33999 命中坏响应、缓存命中不写 `llm_usage_log`、`api_events` 成功请求 10% 采样。**这不是缺口，是三条既知机制叠加的正常结果**。
**裁定**：**不成立**。若要留，只能作为「溯源可观测性不足」，但那条与 FR-9 观察项重合。
**落点**：并入既有批次验收（FR-9 观察项）。

### 2.2 C2「孤儿 adoption FK 违反 1 条」→ **降级观察池，且不得单修**

**质疑**：修 FK 违反最直接的做法是删那行 adoption，但这会**掩盖「删 case 时没联动删 adoption」的真实缺陷**（DEV-0478）。修果不修因，下次删 case 还会再产生孤儿。
**裁定**：**进观察池**，必须与「case 删除时的级联清理」一起做，不接受单独删除孤儿行。
**落点**：观察池；触发条件是下次数据卫生批次时成对处理。

### 2.3 C3「观察窗新增 critical 续账」→ **维持：并入既有验收**

**质疑**：是不是重复劳动？每天 ack 一遍，根因不修就无限续。
**裁定**：维持并入 FR-9。但验收标准须写明「**ack 是止血不是治愈**；R-A 修好后本条应自然归零」，否则会变成永久手工活。
**落点**：既有批次验收（FR-9）。

### 2.4 C4「PROGRESS 5,455→5,460 漂移」→ **维持：不成立**

数字差异 5 条属正常波动，`check_prose_numbers.py --check` 已 OK。
**裁定**：**不成立**。文档校准批已覆盖同类。

### 2.5 草稿里的 C5「采集源与产品定位错配」→ **实测证伪，撤回**

草稿断言「采集源供的不是安全情报」，并据此提出补安全源。**实测推翻**：

- `crawler_sources` 里安全源齐备：CNNVD 国家漏洞库、360 威胁情报中心、Check Point Blog/Research、FreeBuf、安全内参、绿盟科技博客、HackRead、IACR ePrint。
- 近 7 日采集量：IT之家 519（33.1%）、HackerNews 388（24.7%）、GitHub 121（7.7%）；安全类源合计 **215 条**（约 13.7%）。
- 安全源**确实产过情报**：按 source 关联 `intel_items`，FreeBuf/安全内参/网络安全/信息安全/绿盟 合计 confirmed 44、archived 23、draft 2。
- 安全源今天仍在入库：FreeBuf `2026-12-27T09:31Z`、安全内参 `02:54Z`。

**所以：源没问题、闸门也没拒安全源。断点在提取（§1.1）。**

**裁定：撤回，不成立**。它没过「证据」这条准入测试——我把「rejected 占多数」当成了源的问题，实际 rejected 的正是 IT之家那类消费科技新闻，而这是闸门在**正确工作**。

**唯一值得留下的观察项**：安全源只占 13.7% 采集量，IT之家+HackerNews 占 57.8%。这不是缺陷，是权重取舍，属**观察池**（不是候选）：若 R-A 修好后供给仍不足，再谈调权。

---

## 3. 整合：一个根因 + 一个授权

```
R-A 工具回合 503（修了它，供给链自愈）
  ├─ intel_extraction created 恢复 → intel_items 增长
  ├─ advice_auto_tick generated 恢复 → O1 可转 pass、完整循环可复现
  ├─ critical 不再每小时新增 → FR-9 口径稳定
  └─ 不需要改采集源、不需要改闸门、不需要补 K1 分母

R-B 交付链（授权类，当天可完成）
  ├─ push 19 commit → CI 跑起来 → O8 pass、FR-1 转成立
  └─ 打 tag + APP_VERSION 映射 → O7 有构建可走查
```

**优先级反转**：草稿说「先 R-C 再 R-A，先修 503 是本末倒置」。**现在这个判断也反了**——因为 503 是供给断裂的因，不是并列的另一件事。**R-A 必须最先修**，它一天不修，观察窗剩余 12 天就一天天在零供给上空转；R-B 可与之并行（互不依赖）。

**一个必须说清的坑**：直觉上「放行被排除的 provider」是最快修法，但实测证明那些 provider 全是 0% 成功率的死通道（见卡 A）。**所以这不是「打开开关」的事，是要让引擎别在不需要工具的场景装工具。**

---

## 4. 落地：要你拍板的两件事

### 卡 A：工具回合 provider 取舍（决定供给链与 FR-9）

- **A1 把 openai-compatible 类移出 route_gate 的 7 日排除**
  收益：若这些 provider 健康，503 根治；代价：坏 provider 被重新放行；**风险：高——实测否掉前提**。
  > **实测（拍板前必读）**：近 7 日各 provider 成功率 = pi **98.99%**（5454 次）、agnes 69.58%（2577 次）、cloud 66.67%（6 次）、ollama **0%**（2 次）、openai **0%**（2 次）、qwen **0%**（2 次）、qiniu **0%**（1 次）、sensenova **0%**（1 次）。**白名单里的那几类全是 1-2 条样本、0% 成功**——它们不是「被误排除的健康通道」，是**根本没在正常用**。放行它们等于让工具回合去撞一堆坏 provider。
- **A2 给引擎会话默认不装配工具（intel 这类纯文本提取不需要工具）**
  收益：绕开规则互斥、语义正确、不重新放行坏 provider；代价：**实测 `create_session`/`use_session` 无 tools 参数（`client.py:86-135`），需改引擎侧装配逻辑**；风险：中——改动面比预估大，但方向正确。
- **A3 先修通道再放行**：给白名单补一个**实测健康的** openai-compatible 通道（而不是放行现有那些 0% 的）。
  收益：既根治又安全；代价：需接入新通道并验证；风险：低，但需要时间。
- **A4 工具回合改 fail-open + 显式降级标注**
  收益：链路不断；代价：可能产出无工具证据的结果；风险：违反 D18「不降级」精神。

**建议 A2**，理由：A1 的前提已被实测否掉（放行 0% 通道无意义）；A2 不碰两条规则的任何一条、不重新放行坏 provider、也不违反 D18——只是让**不需要工具的会话别装工具**。代价是要改引擎侧装配点，比 A1 大，但这是唯一方向正确的修法。A3 作为并行项（补健康通道）。

### 卡 B：交付授权（决定 FR-1 / O8 / O7）

- **B1 授权 push 19 commit + 打 v0.11.0 tag + APP_VERSION 映射**：一次收口。风险：CI 可能红，需准备好修。
- **B2 先只 push，CI 绿了再打 tag**：风险最低，O8 的 tag 项延后。
- **B3 继续不 push**：保持现状。

**建议 B2 → B1**，分两步走，避免 tag 打在 CI 红的 commit 上。

---

## 5. 如果两张卡都按建议执行，之后的预期状态

| 指标 | 现在 | A2 后（预计） | B2 后 |
|------|------|--------------|-------|
| intel_extraction created | 0（连续 8+ 轮） | **>0，恢复供给** | 不变 |
| advice_auto_tick generated | 0（近 24h 46 轮） | **>0** | 不变 |
| O1 | fail | **可转 pass** | 不变 |
| 完整循环 P0 | 未复现 | **可复现** | 不变 |
| critical 未 ack | 4 且每小时 +1 | **停增，可清零** | 不变 |
| FR-1 / O8 | fail | fail | **pass** |
| O7 | fail（无构建） | fail（无构建） | 走查可开始 |

**诚实声明**：A2 后的「可转 pass」是**推测**，依赖两个未验证前提：① 引擎支持按会话禁用工具；② 禁用后 pi 纯文本通道能产出合格 payload。落地第一步应是**用 1 条真实候选实测 A2**（如候选 `4961f509a9aa`），通过再改全部。

---

## 6. 本文未做的事

- 未改任何业务代码、未 push、未打 tag（等卡 A/B 拍板）。
- 未 ack 那 4 条 critical（属 FR-9 既有批次）。
- **已实测 provider 健康度并据此否掉 A1**（见卡 A 实测栏）。
- 未验证引擎侧工具装配点的具体位置（A2 落地第一步）。
