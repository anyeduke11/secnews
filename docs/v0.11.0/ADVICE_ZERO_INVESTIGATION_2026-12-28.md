# hotspot v0.11.0 advice 生成 0 调查（2026-12-28，只读）

> **角色**：advice 生成 0 根因调查 worker（只读为主，仅新增本文件；活库全程 `mode=ro`）。
> **任务来源**：owner 2026-12-28 item 25「全按建议选项执行」派查 advice 生成 0。
> **工作区**：`/Users/duke/Documents/hotspot` 主工作区，branch main，HEAD `e16d81dd`。
> **取数锚点**：`job_runs`/`intel_items`/`hotspots` 等活库查询锚点为 `2026-12-28T08:40Z` 前后（本报告未做截点快照，库仍被并行 worker 写，故近 24h 计数以「报告生成时点」实测为准，非固定截点）。
> **未改业务代码 / 测试 / 既有文档；未写活库；未 ack；未 commit / push / tag；未重启进程；未打印密钥。** 复现在 `/tmp` 副本库上做（`sqlite3.backup` 已备份到 `/tmp/advice_zero_inv_copy.db` 后删除），未触碰 `backend/hotspot.db`。
> **口径纪律**：SQLite 时间比较一律 `strftime('%Y-%m-%dT%H:%M:%SZ', ...)`；推测标「推测」；查不出写「无法判定」。

---

## 1. 结论摘要（≤10 行）

1. **一句话根因**：advice 生成 0 不是相关性判定 bug，而是**上游供给质量问题**——近 24h/7 日 confirmed 情报本身几乎全是非安全内容（管理学论文 / 创业活动公关稿 / 伊斯兰金融采纳研究 / 手机系统更新），AI 相关性判定对它们判「全不相关」**完全正确**；真正让这些非安全内容进入 confirmed 的，是 **`intel_extraction` 的候选查询不过滤 `hotspots.gate_status='rejected'`**，配合**自动确认门槛 0.9 只比 confidence、不比安全相关性**，把 gate 已判 reject 的噪声也自动 confirm 了。
2. **复现判定（问题 1）**：对 3 条 confirmed 手工重跑 `ai_relevant_profile_ids`，3 次均返回**空集**（实测，非推测）；逐条人工对照 payload 与 4 画像，**确实无关，非误杀**。
3. **实现缺陷（问题 2）**：相关性判定本身无 bug（`payload` 是 dict 不是 str，`[:1500]` 截断对这 3 条无影响，解析未失败）。真实缺陷在**上游候选口径**：`intel_repo.list_hotspot_candidates` 的 SQL 只按 `intel_domain != 'other'` 过滤，**不含 `gate_status`**，于是 gate 判 reject 的热点照样进提取。
4. **永久阻断（问题 2）**：`active_suppression` 是「无画像锚点 / 画像集不增」即永久阻断，除非人工 `revert_suppression`（置 `reverted=1`）或新增 active 画像覆盖；无自动恢复路径。
5. **量级（问题 4）**：24h confirmed 3 条全部 `gate_status=rejected`；7d confirmed 5 条中 4 条 `auto` 且锚点全 `rejected`，唯一 `allowed` 的是人工确认（FreeBuf 等保备案，它贡献了 21 条 advice 中最多的一批 9 条）。
6. **对 K1 的含义**：v0.11.0 主链 K1 当前**几乎不可能靠自动链路推进**——近 24h/7 日 confirmed 供给被噪声占满，真正的 advice/知识/Case/Run 增量几乎全部来自**人工确认的那 1 条等保情报**（它贡献了 21 条 advice 中的 9 条、10 条 confirmed advice 中的 5 条、8 条「围绕情报」Case 中的 5 条；其余来自 `573c51ae` / `b8561c2f` 等更早的人工/API 来源）。

---

## 2. 逐题回答（含证据）

### 问题 1 · 复现判定：3 条 confirmed 重跑相关性判定

**实测**（在 `/tmp` 副本库上，用 `llm_pi_service.call` 真实调 pi，各 1 次调用）：

| intel | intel_domain | 返回 profile_ids | 人工判断 |
|---|---|---|---|
| `d9f140a0`（锚 `crossref:10.24891/telrut`） | vulnerability | **[]（空）** | 管理学论文（人力资本战略管理系统脆弱性），**确实无关** |
| `b6794c67`（锚 `a23a0fea96dc`） | compliance_regulatory | **[]（空）** | 36氪 Page0 创业线下活动公关稿，**确实无关** |
| `0f03fac4`（锚 `crossref:10.58764/j.im.2026.7.307`） | security_tech | **[]（空）** | 伊斯兰合规信任对 BSI 数字银行 BYOND 采纳研究，**确实无关** |

- 调用次数/耗时：3 次 pi 调用，分别约 3.8s / 3.6s / 6.9s。
- **实际发送的 prompt（已脱敏，prompt 内无密钥）**——以 `d9f140a0` 为例，模板 `workbench_pilot_service._RELEVANCE_TMPL`（`backend/services/workbench_pilot_service.py:125-131`）：

  ```
  你是安全运营决策助手。判断下列组织是否应针对该情报生成处置建议。
  情报:
  {"payload": {"summary": "该资讯实为人力资本在战略管理系统中脆弱性模式的诊断研究，属管理学论文，非信息安全漏洞情报，无可提炼的漏洞要素", "cve_ids": [], "affected_products": [], "vulnerability_types": [], "severity": "unknown", "exploitation_status": "unknown", "confidence": 0.9}, "item_type": "vulnerability"}
  候选组织画像:
  - id=GTF2IIL324DBA5QGIDGXM3GLZR 名称=金融 行业= 技术栈=[] 合规=[]
  - id=PRESETMANUFACTURINGPRF2222 名称=离散制造企业（预置包） 行业=制造业 技术栈=["工业控制系统", "SCADA", "PLC", "工控网络"] 合规=["等保2.0", "关基保护条例"]
  - id=PRESETCLOUDINTERNETPROF222 名称=互联网 / 云服务企业（预置包） 行业=互联网 技术栈=["Kubernetes", "AWS", "CDN", "Web 应用", "API 网关"] 合规=["等保2.0", "数据安全法", "个人信息保护法"]
  - id=BEH2ZJ343PMRATS7JIEKLLLZN5 名称=某零售支付机构安全运营中心 行业=金融 技术栈=["Windows 10", "POS终端", "日志文件系统"] 合规=["PCI DSS", "等保2.0"]
  判断标准: 技术栈/合规义务/行业与情报内容确有实质关联才相关; 仅新闻热度不算。
  只输出 JSON: {"profile_ids":["相关画像id"]}; 全不相关则输出空数组。
  ```

- **payload 结构核查**：`list_items` → `_to_dict`（`backend/services/intel_service.py:351-359`）把 `payload` 列 `json.loads` 成 **dict**；`ai_relevant_profile_ids` 里 `intel.get("payload") or {}` 拿到的是 dict，`json.dumps` 正常序列化。**不存在「str 被二次 encode + `[:1500]` 截断」的缺陷**——这 3 条 payload 长度 212–251 字符，远小于 1500，无截断。
- **解析失败排查**：`_extract_json_object`（`intel_service.py:111-142`）正常解析 LLM 返回的 `{"profile_ids":[]}`，未返回 None，故不是「解析失败 → 空集」的 fail-closed 路径。
- **结论**：判定正确，**非误杀**。prompt 里画像 1（`GTF2IIL324DBA5QGIDGXM3GLZR`「金融」）`industry=None / tech_stack=[] / compliance=[]` 是空画像，几乎无法命中——但这条即便命中也不改变「非安全情报本就不该生成建议」的结论。

### 问题 2 · 实现缺陷排查

| 检查项 | 实测 | 结论 |
|---|---|---|
| `payload` str vs double-encode | `list_items` 返回 dict（`_to_dict` 已 `json.loads`） | **无此缺陷** |
| `[:1500]` 截断有损 | 3 条 payload 序列化后 255 字符左右，远低于 1500 | **无影响** |
| `_extract_json_object` 解析失败 → 空集 | 解析成功，返回空数组非 None | **非解析失败路径** |
| `match_score` 字面阈值 | `MATCH_THRESHOLD=0.5` / `TRIAL_THRESHOLD=0.3`（`advice_service.py:50-54`） | 3 条 `match_score=0.0`，低于 trial，字面也会阻断；但 AI 已先判无关（`judged=True`），走 `blocked.append` 分支（`advice_service.py:434-440`），trial 不触发 |
| `active_suppression` 阻断 / 回转 | `reverted=1` 才可恢复（`advice_service.py:320`）；无自动恢复路径 | **永久阻断**，除非人工 revert 或新增 active 画像覆盖 |
| 失败熔断 | 本场景 `drafts=[]`（成功无匹配）不是 `None`，`fail_count` 不增（`advice_tick.py:184-198`） | 未触发熔断，`generated=0` 纯因无匹配 |

**真正的实现缺陷在候选查询口径（问题 3 详述）**：`backend/repository/intel_repo.py:88-98` 的 `list_hotspot_candidates` SQL 为

```sql
SELECT h.id, h.title, h.summary, h.source, h.url, h.intel_domain
FROM hotspots h
WHERE h.intel_domain != 'other'
AND h.ingested_at >= ?
AND NOT EXISTS (SELECT 1 FROM intel_items i WHERE i.anchor_hotspot_id = h.id)
ORDER BY h.ingested_at DESC LIMIT ?
```

**没有 `AND h.gate_status != 'rejected'` 过滤**——gate 判 reject 的热点仍被当候选。`test_list_hotspot_candidates_filters_domain_and_anchored`（`backend/tests/test_intel_service.py:299`）只测 domain 与 anchored，**未覆盖 gate_status**，守卫缺失。

### 问题 3 · 上游：3 条 confirmed 的来源 / 质控

**`hotspots` 侧（3 条锚点）**：

| intel | source | category | quality_score | gate_status | gate_reason |
|---|---|---|---|---|---|
| `d9f140a0` | Crossref | paper | 77 | **rejected** | 人力资本管理论文,非网络安全 |
| `b6794c67` | 36氪 | startup | 55 | **rejected** | 创业社交活动公关稿，非安全或开发内容 |
| `0f03fac4` | Crossref | paper | 77 | **rejected** | 伊斯兰金融采纳研究，非安全议题 |

**`intel_items` 侧**：3 条均 `status='confirmed'`、`created_by='agent'`、`status_source='auto'`、`confidence` 0.90/0.95/0.90。

**四域判定在哪**：归域在采集/回填路径由 `intel_domain_service.classify_intel_domain`（`backend/services/intel_domain_service.py:159`）做**词表+源默认**两级判定（不查 gate）。Crossref 论文、36氪 startup 因标题命中漏洞/合规/技术词表被归入四域（`intel_domain != 'other'`），从而成为提取候选。

**为什么 gate rejected 仍被提取**：`intel_gate` job 每 10min 跑（`job_registration.py:129-137`），判 `gate_status='rejected'`；但 `intel_extraction` 的候选查询**不看 gate_status**（见问题 2 的 SQL）。时序实测：

- `d9f140a0`：ingested `03:17:40` → gate rejected `03:23:39` → intel created `03:37:36`（gate 在提取前已 reject，**提取仍照做**）。
- `b6794c67`：ingested `02:57:33` → gate rejected `03:03:41` → intel created `03:37:52`（同上）。
- `0f03fac4`：ingested `07:34:53` → intel created `07:37:36` → gate rejected `07:42:50`（这条提取先于 gate，属竞态窗口）。

**自动确认门槛 0.9 与「安全相关性 gate」缺口**：自动确认逻辑 `maintenance.py:162-170` 只比 `confidence >= 0.9`，**不比 gate_status、不比安全相关性**。`confidence` 是提取 LLM 对自己「提炼质量」的自评分，与「是不是安全情报」无关——所以 gate 已判 reject、payload summary 自述「非安全情报」的条目，只要提取 LLM 给了 0.9+ 就自动 confirmed。**安全相关性判定（`intel_gate`）与自动确认之间缺一道硬闸**：gate reject 的信息没有回流到确认门槛。

### 问题 4 · 量级

**近 24h confirmed：3 条，全部 `gate_status=rejected`**（非安全）。

**近 7d confirmed：5 条**：

| intel | status_source | gate_status | gate_reason |
|---|---|---|---|
| `820498dd`（FreeBuf 等保备案） | **human** | allowed | 等保备案合规实操（安全治理相关） |
| `b6794c67` | auto | rejected | 创业社交活动公关稿 |
| `0f03fac4` | auto | rejected | 伊斯兰金融采纳研究 |
| `e057f407` | auto | rejected | 手机系统功能更新 |
| `d9f140a0` | auto | rejected | 人力资本管理论文 |

**「安全相关」占比**：7d confirmed 中安全相关 **1/5 = 20%**（且是人工确认）；24h 中安全相关 **0/3**。

**7d draft 中 conf≥0.9**：**0 条**。conf 分布 ≥0.8 的 draft 共 4 条，其中 3 条 `gate_status=allowed`（AI 模型安全/SIEM/木马，偏安全）、1 条 `rejected`（家用清洁机器人国标）。**draft 侧没有「高置信非安全」被误 confirm 的情况**——问题集中在 confirmed 侧的 3 条 auto。

**advice 历史 generated>0 轮次**：96 轮 `advice_auto_tick` 中**仅 1 轮** `generated>0`（`528449`，12-26T03:21Z，`generated=9`，来源情报 `820498dd` FreeBuf 等保备案）。其余 95 轮 generated=0。**v0.8.12 至今**唯一一次自动产出 advice 的轮次，就是那条人工确认的等保情报。（轮数「96」为取数时点值；并行 worker 仍在写库，复核时活库为 97 轮——时点漂移非错误，核心结论「仅 1 轮 generated>0」不变。其余 4 个来源的 12 条 advice 非 tick 产出，来自更早的手动/API 路径。）

### 问题 5 · 下游状态（advice 生成 0 持续时）

| 域 | 计数 | 最近活跃 | 状态 |
|---|---|---|---|
| `advice_drafts` | 21（confirmed 10 / draft 11），来自 **5 个 intel**：`820498dd` 9 / `c135fa5e` 3 / `b8561c2f` 3 / `9c86b26c` 3 / `573c51ae` 3 | `2026-12-26T03:21:56Z` | **自 12-26 后无新增**；confirmed 10 条跨 3 源（`820498dd` 5 / `b8561c2f` 3 / `573c51ae` 2） |
| `v1_knowledge` | 115（draft 9 / published 105 / retracted 1） | `2026-12-28T08:37:46Z`（`0f03fac4` 的 playbook draft） | 新增 3 条均 draft 且未 publish（knowledge_intake 04:37/08:37 轮把它们标 `skipped_non_security`） |
| `v1_cases` | 17 | `2026-12-27T14:08:59Z` | 12-27 后无新 case |
| `v1_judgments` | 12 | — | 12-27 后无新 judgment |
| `v1_actions` | 13 | — | 12-27 后无新 action |
| `v1_runs` | 12 | `2026-12-26T04:41Z`（succeeded） | 12-27 后无新 run |
| `v1_run_receipts` | 6 | 12-26 | 12-27 后无新回执 |
| `v1_knowledge_adoptions` | 2 | 12-26T03:56Z | 12-27 后无新 adoption |
| `advice_suppressions` | 386 | `2026-12-28T07:40Z`（id 386） | 持续增长，7d 窗 4 条中 3 条活跃未 revert（活跃率 75%） |

**结论**：advice 生成 0 已使整条下游（advice → Case → judgment → action → run → adoption）自 12-26/12-27 起**实质停摆**。`v1_knowledge` 名义上还有 draft 新增，但均因 `skipped_non_security` 未 publish，不进入 wiki 主链。

### 问题 6 · 根因综合链

```
采集归域（词表+源默认，不查 gate）
  → 四域热点（含 gate 后续会判 reject 的论文/公关稿）
  → intel_gate job 判 rejected（10min 一轮）
  → intel_extraction 候选查询【不过滤 gate_status】 ← 缺陷①
  → 提取 LLM 提炼出「自述非安全」的 payload + 自评分 0.9+
  → 自动确认【只比 confidence≥0.9，不比 gate_status / 安全相关性】 ← 缺陷②
  → 非安全情报 confirmed
  → advice_auto_tick：AI 相关性判定（正确）判 4 画像全无关
  → 生成 0 + advice_suppressions 永久阻断
  → 下游全链停摆
```

**两个缺陷、一个正确但救不了的判定**：
- 缺陷①：候选查询缺 `gate_status != 'rejected'` 过滤（含竞态窗口——提取先于 gate 的那 1 条）。
- 缺陷②：自动确认门槛缺「安全相关性 / gate_status」硬闸。
- AI 相关性判定本身正确，但它只能拦「已 confirmed 的非安全情报」，无法阻止非安全情报被 confirmed。

---

## 3. 建议决策卡（2–3 选项）

### 选项 A（推荐）· 修上游候选口径 + 自动确认硬闸

- **内容**：① `intel_repo.list_hotspot_candidates` SQL 加 `AND h.gate_status != 'rejected'`（含 `error` 是否排除需定）；② `maintenance.intel_extraction_job` 自动确认处加判 `gate_status='rejected' → 不自动确认（留 draft 或 reject）`；③ 补 `test_list_hotspot_candidates` 覆盖 gate_status + 自动确认对 rejected 的处理。
- **收益**：从根上切断「非安全情报 confirmed」，advice 供给质量回升；是 K1 主链能自动推进的前提。
- **代价**：改 2 处代码 + 2 处测试；需 owner 拍板 `error` 态（gate 失败）是否也拦（推测：`error` 应保留可提取，避免引擎/闸门故障时丢数据，倾向只拦 `rejected`）。
- **风险**：可能误拦「gate 误判 reject 的真实安全情报」（gate 本身有假阳性）——需保留人工确认/回转通道兜底。
- **验收（可数）**：① `list_hotspot_candidates` 测试新增「gate_status=rejected 不入候选」断言通过；② 自动确认测试新增「gate rejected 即使 conf≥0.9 也不 confirm」断言通过；③ 复跑后 7d confirmed 中 `gate_status=rejected` 计数 = 0。

### 选项 B · 先人工验证链路（不改代码，快速证伪）

- **内容**：对当前 3 条 confirmed 中任一条做 `revert_suppression`（如 `0f03fac4` 的 suppression 386）或人工新增一个能命中的画像，验证「非阻断后 advice 能否生成」；或对 1 条**真实安全** draft 人工 confirm，看 tick 是否产出 advice。
- **收益**：不改代码即可证「链路本身通、只是供给差」；为后续选项 A 提供对照基线。
- **代价**：需人工写操作（revert/confirm），本次只读未授权，留作后续批次。
- **风险**：无。
- **验收（可数）**：revert 后下一轮 tick 该 intel `attempted>0` 且（若情报真安全）`generated>0`；或人工 confirm 真实安全 draft 后 `generated>0`。

### 选项 C · 放宽 AI 相关性判定（不推荐）

- **内容**：降低 trial 阈值 / 放宽 prompt 让非安全情报也生成建议。
- **收益**：表面上 `generated` 短期转正。
- **代价 / 风险**：**方向错误**——问题是供给质量不是判定严格度；放宽会让非安全情报继续产出噪声建议，污染下游（Case/judgment/action）。**不建议**。
- **验收**：不适用。

**建议：A（治本）为首选，B（验证）作为 A 落地前的对照实验；C 否决。**

---

## 4. 新发现候选（按四条准入测试）

| # | 候选 | 来源 | 准入判定 | 落点 | 未通过哪条 |
|---|---|---|---|---|---|
| 1 | `list_hotspot_candidates` 缺 `gate_status` 过滤 | 实测 SQL + 3 条 rejected confirmed | **通过** | 既有批次验收标准（选项 A 验收①） | — |
| 2 | 自动确认门槛（conf≥0.9）缺安全相关性/gate 硬闸 | `maintenance.py:162-170` | **通过** | 决策台账（选项 A 验收②） | — |
| 3 | `test_list_hotspot_candidates` 未覆盖 gate_status | `test_intel_service.py:299` | **并入 #1 验收** | #1 验收③ | 去重（与 #1 同一处修法） |
| 4 | 画像 1（`GTF2IIL324DBA5QGIDGXM3GLZR`「金融」）`industry/tech_stack/compliance` 全空 | org_profiles 实测 | **进观察池** | 观察池（空画像几乎无法命中，但不影响本结论） | 证据（无复现失败链路） |
| 5 | `0f03fac4` 提取先于 gate（竞态） | 时序实测（gate `07:42:50` > created `07:37:36`） | **并入 #1**（候选查询加 gate 过滤即可覆盖，含 error 态待定） | 选项 A | 去重 |

---

## 5. 诚实声明（未验证 / 无法判定项）

- **未验证**：后端全量测试基线（未重跑；引用 `DEV_LOG.md` DEV-0606 的 5,464）。
- **未实际写活库 / 未触发真实 tick**：根因判定基于代码 + 活库只读数据 + `/tmp` 副本库复现相关性判定；未在生产 tick 上验证「修候选查询后 confirmed 供给质量回升」（留待选项 A 落地）。
- **无法判定**：`intel_gate` 为何对 Crossref 论文 / 36氪 startup 也判了 domain 归入四域（归域词表命中属规则设计，未逐条核对命中规则）；gate 误判 reject 真实安全情报的比例（无金标对照）。
- **口径说明**：advice 历史仅 1 轮 generated>0 系基于 `job_runs.meta_json` 全量扫描（96 轮）；近 24h/7d 计数以报告生成时点实测为准（并行 worker 仍在写库，非固定截点快照）。

---

## 6. 文件路径与行数索引

| 文件:行 | 内容 |
|---|---|
| `backend/repository/intel_repo.py:88-98` | `list_hotspot_candidates` SQL（**缺 gate_status 过滤**） |
| `backend/scheduler/jobs/maintenance.py:82-109` | 自动确认门槛 `_INTEL_AUTO_CONFIRM_DEFAULT=0.9` |
| `backend/scheduler/jobs/maintenance.py:162-170` | 自动确认逻辑（**只比 confidence，不比 gate**） |
| `backend/services/workbench_pilot_service.py:125-159` | `_RELEVANCE_TMPL` + `ai_relevant_profile_ids` |
| `backend/services/intel_service.py:351-359` | `_to_dict`（payload `json.loads` → dict） |
| `backend/services/intel_service.py:111-142` | `_extract_json_object` |
| `backend/services/advice_service.py:50-54` | `MATCH_THRESHOLD=0.5` / `TRIAL_THRESHOLD=0.3` |
| `backend/services/advice_service.py:289-338` | `active_suppression`（永久阻断判定） |
| `backend/services/advice_service.py:341-533` | `generate_for_intel`（relevance_caller 分支） |
| `backend/services/advice_service.py:751-770` | `revert_suppression`（唯一恢复路径） |
| `backend/scheduler/jobs/advice_tick.py:110-206` | `run_advice_tick`（attempted/generated/suppressed 计数） |
| `backend/services/intel_domain_service.py:159-182` | `classify_intel_domain`（归域两级规则） |
| `backend/tests/test_intel_service.py:299-318` | `test_list_hotspot_candidates`（**未覆盖 gate_status**） |
