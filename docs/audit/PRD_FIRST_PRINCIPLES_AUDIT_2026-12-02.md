# 审计报告：`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` 能否支撑「AI 从资讯提取知识、通过行动成长的 Web AI 系统」

- 审计日期：2026-12-02　基线：HEAD `a634596` / 分支 `feat/v0.9.0-agent-native`
- 方法：deep-audit 五框架（F1 批判 / F2 第一性原理 / F3 消融 / F4 剃刀 / F5 SMART）
- 证据纪律：PRD 与既有审计文档**只当待验断言**。全部结论以 `文件:行号` 或可复跑命令 + 实测输出为准；本审计业务代码零改动（`git diff --stat` 空）。

## 摘要（3 条）

1. **飞轮只有第一环自动闭合**：`感知 → 知识` 由 kl_pipeline（4916 个 md）自动跑，但它**不是** PRD 主线（主线 `intel → v1_knowledge → wiki` 无调度注册）；「研判→行动」产出 100% 依赖词面分恰好压线（3/3 条 `match_score=0.5000`），「行动」无执行体（`v1_runs` 最新行 2026-11-15，停更 17 天），「复利」在建议节点是**键名轴错配导致的恒 1.0 空转**。
2. **PRD 的事实基线已失真 3 个数量级**：§2.2 行数表（Material 6 / Signal 5 / Run 0 / Artifact 0）与当前库实测（9208 / 9200 / 4 / 3）不符，且 PRD 自己在 L94 声明「行数未经复证，不能当作当前生产事实」——一份权威 PRD 同时携带不可信数字与免责条款，等于没有基线。
3. **结论**：作为**方向叙述**成立，作为**可执行契约不成立**。第一性原理下该目标只需三件承重物（可持续的知识转化、有回执的执行体、可观测的学习回路），当前系统在第一件上走的是旁路、第二件缺失、第三件输入枯竭且接线错误 → 必须在 v0.9.0 改写 PRD（见行动清单 P0-1~P0-4），而不是继续叠加版本族。

理想 vs 现实量化（全部可复跑）：

| 飞轮环节 | PRD 宣称 | 实测 | 差距 |
|---|---|---|---|
| 感知供给 | 19 collector 自动 | `hotspots` **10232** 行，最新 12-01 | ✅ 达成 |
| 情报研判 | AI 提取 + 人验收 | `intel_items` **155**（draft 129 / confirmed 21 / rejected 5） | 自动确认率 13.5%，验收积压 83% |
| 知识沉淀 | intel→v1_knowledge→wiki | `v1_knowledge` **6**（`knowledge_*.md` **3**）vs kl_pipeline md **4916** | 主线占比 0.06% |
| 行动执行 | 三类建议→Case→Run→Artifact | `advice_drafts` **3** / `v1_cases` 11 / `v1_runs` **4（≤11-15）** / `v1_artifacts` 3 | 11-15 后自动执行 **0** |
| 回流成长 | 行为信号自动回灌 | `interest_signals` **17** / `attention_events` **0** / `feedback_events` **0** / 采用回执 **1** | 信号/资讯 = **0.166%** |

取证命令（单条可复跑）：

```bash
DB=backend/hotspot.db
for t in hotspots intel_items v1_materials v1_signals v1_cases v1_judgments v1_actions \
         v1_runs v1_artifacts v1_knowledge advice_drafts advice_suppressions org_profiles \
         interest_signals attention_events feedback_events v1_knowledge_adoptions; do
  printf "%-24s %s\n" "$t" "$(sqlite3 -readonly $DB "select count(*) from $t")"; done
sqlite3 -readonly $DB "select status,count(*),max(created_at) from v1_runs group by 1"
sqlite3 -readonly $DB "select decision,judged_by,count(*) from advice_suppressions group by 1,2"
```

## F1 批判性审查

| # | 现象 | 根因 | 影响面 | 证据 | 严重度 |
|---|---|---|---|---|---|
| 1 | **回流成长在建议排序节点静默空转**：`boost_map` 恒返回 1.0 | boost 表按 `PRACTICE_DOMAINS`（10 个实践域）建键，消费点用 `intel_domain`（枚举 5 值 = 4 个真实情报域 + `other` 兜底）查键，**两轴交集为空** | 「复利」环节对 advice 完全无效，且无任何告警——静默失败 | `backend/scheduler/jobs/maintenance.py:201`；`backend/services/interest_engine_service.py:252,258`；`backend/services/intel_service.py:41-46`。复跑：`.venv/bin/python3 -c "from backend.services.auto_classifier import PRACTICE_DOMAINS;print(set(PRACTICE_DOMAINS)&{'vulnerability','threat_intel','compliance_regulatory','security_tech'})"` → `set()` | 高 |
| 2 | **`advice_suppressions` 只写不读**，被 PRD/DEV 叙述为「阻断/反馈」 | 生成路径内只有 `record()`，无查询回读 | 「已挡条目」是留痕不是学习；30 条 `no_relevant_profile` 不影响下一轮 | `backend/services/advice_service.py`（`generate_for_intel` 内 suppress 调用仅 `record`）；消费点仅 `backend/api/advice_api.py:137,156,182`（列表/回转展示） | 高 |
| 3 | **执行体默认关闭但 gate 默认开**，读者会误判「引擎可用」 | `agent_engine` gate 只管控制面；`pi_executor_enabled: bool = False` 独立；`.env` 无 `AGENT_ENGINE_TOKEN` → spawn fail-closed → 静默降级 ai_hub | 「行动」环无自动执行；`v1_runs` 停更 | `backend/config/__init__.py:135`；`backend/services/execution_runner/runner.py:219-221`；`backend/agent_engine/supervisor.py:81`；`sqlite3 -readonly backend/hotspot.db "select status,count(*),max(created_at) from v1_runs group by 1"` → 全部 `2026-11-15T23:23:22` | 高 |
| 4 | **双本体并行自动运行且互不相通**：`v1_signals` 9200 / `v1_materials` 9208 / `v1_evidence_receipts` 18624 由 `v1_signal_intake_tick` 自动写，与 `hotspots/intel_items` 飞轮无桥接 | v1.0 九对象与 v0.8.10 情报链两套模型并存，PRD §3.1 自问「双本体论是否收敛」但从未给结论 | 数据量最大的一块（2.8 万行）对飞轮无贡献；口径混乱使任何 KPI 失真 | `backend/scheduler/scheduler.py:209,213`；`backend/repository/v1_evidence_repo.py:241`；行数见上表 | 高 |
| 5 | **kl_pipeline 冒充「知识」节点**：4916 md 中 `knowledge_*.md` 仅 3 | 主线 intake 无调度（`grep -rn knowledge_intake backend/scheduler/` 零命中），只有人工 HTTP 端点；旁路 kl 由 job 自动写 | PRD G4「知识复利」的分子来源与宣称不同 | `backend/api/v1_knowledge_intake_api.py:43,77`；`backend/services/knowledge_service.py:149-154`；`ls llm-wiki-2.0/items/knowledge_*.md | wc -l` → 3 | 高 |
| 6 | 相关性判定仍是**词面阈值优先、AI 只兜底** | `:334-351` 先算 `match_score`，`<0.5` 才试 AI；现存 3 条草稿全部 `=0.5000` 压线通过 | 「AI 驱动」表述与实现相反；门实为省成本阀 | `backend/services/advice_service.py:48,83-116,334-351`；`sqlite3 -readonly $DB "select match_score,count(*) from advice_drafts group by 1"` | 中高 |
| 7 | **AI 语义门 100% 否决**：11-29 后零新建议 | `org_profiles` 仅 1 行，`no_relevant_profile` 30/30 全由 ai 判定 | 建议队列事实上停摆 | `sqlite3 -readonly $DB "select decision,judged_by,count(*),max(created_at) from advice_suppressions group by 1,2"` | 中高 |
| 8 | **文档与实现相反的残留**：PRD 文件内物理叠加已被取代的 v0.8.6 九章版 | 同一文件 L488 起是另一份文档 | 「唯一权威」名不副实；检索必得双结论 | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:488` | 中 |
| 9 | 前端存在**死接口**：`feedback_events` 有写路径与 router，前端零调用 | 域删除/重构后未回收 | 表 0 行，「反馈成长」无输入 | `grep -rn "/feedback" frontend/src` → 零命中；`backend/repository/feedback_repo.py:45`；表 0 行 | 中 |
| 10 | 已知缺陷在 PRD 里被写成非范围：`intel_domain` 误标率高「未修、不属 P2 范围」 | 分类器是全链第一跳（四域归域决定建议类型） | 上游误标下游全偏 | PRD P2 段 G1 行；`backend/services/intel_domain_service.py` 三级归域 | 中 |

## F2 第一性原理

**用户真正要的那个结果**（不是三菜单、不是九对象）：一个安全从业者每天打开时，系统已经替他读完资讯、给出可辩护的判断、做过能复盘的动作，并且比昨天更懂他。

拆解到不可再拆，只剩 3 条承重内核：

- **K1 知识转化率**：资讯→知识的转化由 AI 提议、人只做验收（验收成本随时间下降）。
- **K2 有回执的行动**：至少一类动作能自动执行并留下可验证产物，否则「通过行动成长」只是文案。
- **K3 可观测的学习回路**：人的验收/驳回与执行结果必须回灌下一次排序与判定，且回灌量级与数据量匹配。

| 分类 | 部件 |
|---|---|
| **承重件（去掉即塌）** | 19 collectors + `hotspots`（唯一自动供给）；`ai_hub` 单出口（唯一模型通道）；`llm-wiki-2.0/*.md`（唯一知识真源）；`scheduler`（唯一自动化引擎）；`interest_engine`（唯一真回灌通路，feed 侧有效）；`quality` 14 门禁（供给质量的唯一防线） |
| **装饰件（去掉不影响结果）** | `v1_signals` / `v1_materials` / `v1_evidence_receipts` 三套投影大表（2.8 万行无飞轮消费者）；`advice_suppressions`（只写不读）；`feedback_events` / `attention_events`（无写入方）；`workflow_briefs`（1 行，纯统计视图，被统计的链路本身没跑通）；`v1_runs`/`v1_artifacts` 的历史 4/3 行（人工 HTTP 产物）；PRD 内叠加的 v0.8.6 九章版 |
| **真约束（不可谈判）** | 单机 SQLite（thread-local、无 async DB、WORKERS=1）；单人无鉴权；LLM 有成本且会 429（实测 sensenova 429 需 fallback）；每轮 AI 调用必须有上限（现硬编码 ≤10/批）；「本地运行 ≠ 数据不出域」 |
| **假想约束（历史实现带来的，可推翻）** | 壳数量恒为 1、新能力只能以区块进入、每菜单 ≤2 区块、路由文件 ≤150 行、禁止新一级入口、版本族线性叠加（v0.8.10→11→12）——这些是**治理规则而非物理约束**，且正是飞轮无法成为主界面的直接原因：一条主流程被拆散进 3 个菜单的折叠区块里，无法作为工作台被验收 |

**若从零做，结论会变（明确不折中）**：不做「三菜单 + 区块」，而做**四屏 agent 工作台**——① 输入流（资讯，轮询）、② agent 会话（研判与执行同一处，能看到工具调用与降级）、③ 知识仓（唯一本体，md 真源 + 状态字段，不再有 v1_* 平行世界）、④ 记忆（画像/反馈/回执合一，即学习回路的可见面）。知识域与行动域是**同一对象的两个状态**，不是两套表；PRD 的九对象应降为 4 个聚合根 + 投影。

## F3 消融实验（实际执行，临时库 `tempfile.mkdtemp`，生产库仅只读）

| 机制 | 实验 | 实测结果（关键行） | 判定 |
|---|---|---|---|
| 词面相关性门（`MATCH_THRESHOLD=0.5`，`advice_service.py:48`） | monkeypatch `match_score` 恒 0.0 / 恒 1.0 / 真实分 × AI 恒真/恒假，六臂对比 | `A 门在+AI恒真 drafts=9`≡`C 词面0.0+AI恒真 drafts=9`；`B 门在+AI恒假 drafts=3` vs `D 词面0.0+AI恒假 drafts=0 [no_relevant_profile]`；`E 门全开 relevance_calls=0`；生产 3 条 stored=0.5 复算=0.5 | **必需但作用被说反**：不筛相关性，是唯一产出源 + AI 成本阀 |
| kl_pipeline 旁路 vs 主线知识链 | `grep -rn knowledge_intake backend/scheduler/`；读两套写路径 | 零命中；主线消费点仅 `api/v1_knowledge_intake_api.py:77` + `workbench_pilot_service.py:256`；旁路 `triggers/t4_structure_to_publish.py:136,232` → `ai_write_back.write_item` | kl_pipeline **必需**（占知识产物 99.9%）；主线 `intel→v1_knowledge→wiki` **未接线**，剔除后知识节点只剩 6 行表 + 3 md + 人工 API |
| interest 回灌 | 临时库：空 boost → `record_signal` ×6 → boost → 清空 → boost | 空态 10 域恒 0.754；记录后 `vuln_research 0.85`（delta +0.096）；清空回恒等。**另加静态证据**：`maintenance.py:201` 用 `intel_domain` 查 `PRACTICE_DOMAINS` 键表，交集 `set()` → 生产恒 1.0 | 机制本体**必需且可用**；在 advice 节点为**有害（空转接线缺陷）**；feed 侧有效但输入 17/10232=0.166%，12 条 like 已 47 天前，半衰 14d → 「复利」无可观测学习 |
| `advice_suppressions` 阻断 | 同一 seed：带 suppression vs 删除后各跑一轮生成 | 两次结果完全相同 `drafts=9 ai_calls=3 rel_calls=2`；`generate_for_intel` 内 suppress 方法调用仅 `['record']`；`reverted` 置位不删 | **冗余**（作为阻断/学习机制不成立；作为审计留痕可保留，但叙事须改） |

## F4 奥卡姆剃刀

当前复杂度（命令：`sqlite3 -readonly backend/hotspot.db "select count(*) from sqlite_master where type='table'"` / `ls backend/repository/migrations/*.sql | wc -l` / `grep -cE '^    [a-z_]+: ' backend/config/__init__.py`）：

**123 张表 / 142 迁移 / 94 routers / 151 services / 53 jobs / 19 collectors / 10 feature gates / 44 settings 字段 / 4916 知识 md / 3 菜单壳**。写路径统计（raw→real）：`CREATE TABLE` 捕获 raw **165** → `discard("IF")` → real **164**；main 库实际 123 表（warm 库另有 37）；有生产写路径 **116**；main 库零写入 **6 张真死表**（`compliance_controls` 建后零引用零读者、`compliance_event_map`、`favorites_snapshot` 只删不写、`proxy_health_log`、`security_taxonomy` **被读但永不填充**、`_migration_056_placeholder` 脚手架残留）+ `alert_rule_definitions`/`event_types` 仅迁移 seed；warm 库孤儿 2 张（`weekly_reports` 3 行、`trend_daily_snapshots` 175 行，代码零引用却有历史数据）。注意「无生产写路径」≠「运行时为空」，两类已分开计数。

**最小方案**（同样满足 K1~K3）：1 条供给（collectors→hotspots，保留）+ 1 个判定聚合根（把 `intel_items` 与 `v1_*` 合一：一条资讯→一个 agent 会话→一个结论）+ 1 个执行体（`agent_engine` + P1-0 executor，产出 artifact/receipt）+ 1 个知识仓（md 真源 + 状态字段）+ 1 个记忆（interest/feedback/adoptions 合一）。

逐部件去留（仅列有争议的）：

- `v1_signals`/`v1_materials`/`v1_evidence_receipts` → **降级为投影视图或删除**：无消费者，只为「对象齐全」而存在。
- `workflow_slas`/`workflow_briefs` → **暂缓**：统计的是尚未跑通的链路，先有 run 再谈 SLA。
- `advice_suppressions` → **保留但改叙事**（审计留痕），或接入真阻断后保留。
- `feedback_events`/`attention_events` → **二选一**：接前端采集，否则删表删 router（当前是最坏组合：有接口无输入）。
- `security_taxonomy` → 删除或补种子：被读却永不填充即潜在静默。
- 三套相关性闸（词面 + AI 兜底 + suppress）→ **收敛为一层 AI 判定 + 一层预算阀**：现在三层里没有一层在做它们被叙述的事。
- 142 迁移 / 123 表 对单人单机 → **重建为 ≤30 表的新库**（v0.9.0 允许破坏性），历史留 SQL 文件即可。

## F5 SMART（对 PRD §1.2 五目标）

| 需求 | S | M | A | R | T | 问题 / 改写建议 |
|---|---|---|---|---|---|---|
| G1 感知效率 | ✓ | ◐ | ✓ | ✓ | ✗ | 「更快」无基准 → 「资讯到首条可验收 intel 的 P50 ≤ 2h，7 天窗口，由 job 时间戳可算」 |
| G2 研判可辩护性 | ✓ | ✗ | ✓ | ✓ | ✗ | 「可辩护」不可测 → 「每条 confirmed 情报 100% 带 evidence_ref；抽检 20 条 100% 可溯源到 md 原文行」 |
| G3 行动可执行性 | ◐ | ✗ | ✗ | ✓ | ✗ | 「可执行」→ 替代：「`run→artifact→receipt` 三元组自动闭合率 ≥70%，且 ≥5 条/周为自动产生（非人工 HTTP）」；**当前自动产生 = 0**，故 A（可实现性）在目标期限内不成立 |
| G4 知识复利 | ✓ | ◐ | ✗ | ✓ | ✗ | 「第二个同类 Case 自动浮现知识 + 1 条真实采用回执」写得最接近可测，但「自动浮现」无实现主体（`knowledge_reuse.py:79` 只统计）→ 「同类 Case 打开时展示引用 ≥1 条历史知识且被点击/采用可埋点」 |
| G5 系统可信度（零静默失败） | ◐ | ✗ | ✗ | ✓ | ✗ | 「零静默失败」无验收线且已证伪（F1 #1/#3/#5/#9 四处静默）→ 「所有降级/skip/兜底分支必须落 `observability` 记录且 UI 可见；随机抽 20 次降级 100% 可追」 |

### 需求空白（隐含未写，无法验收）

1. **单人验收时长预算**——决定自动化阈值该设多松（现 0.6/0.5 阈值无来源，draft 积压 129 条即后果）。
2. **「复用」的判定口径**——adopt / cite / rerank 未区分，`v1_knowledge_adoptions` 只有 1 行。
3. **AI 成本预算**——无日成本上限与降级策略，只有 ≤10 条/批硬编码。
4. **draft 积压回收策略**——129 条无人验收的 intel 无过期/降级/清除规则。
5. **飞轮是否变好的评测基线**——无金标集、无 A/B、无回归对比（AC-13 n=30 消融仍「暂缓」）。
6. **数据不出域与云端 LLM 的边界机制**——1.1 有免责声明但无控制点（`agent_engine` 出站网关有 TLP/脱敏，主线 ai_hub 调用无）。
7. **降级可见性责任方**——R2「降级可见」写在 v0.8.11 计划但前端无标识（F1 #3 的成因）。

## 行动清单（优先级 × 收益/成本）

| 优先级 | 动作 | 收益 | 成本 | 验收标准（可数） | 依赖 |
|---|---|---|---|---|---|
| P0-0 | 用本报告结论**改写** PRD：作废 §2.2 行数表与 L94 免责条款，把飞轮五环改为 K1~K3 三内核 + 每环「唯一写入者/唯一消费者/自动化程度」三列 | 权威文档重新可信 | 低 | 新 PRD 内每个数字附一条可复跑命令；`grep -c "未经本轮复证"` → 0 | 本审计 |
| P0-1 | 修 boost 轴错配（`maintenance.py:201`）：或按 `intel_domain` 重建权重表，或显式改为不消费并删除该调用 | 「复利」从恒 1.0 变为真生效；或至少不再自欺 | 低 | 单测断言 `set(boost_map) ∩ set(candidate keys) ≠ ∅`；生产一轮 tick 后 `advice_drafts` 排序权重项出现 ≠1.0 的值 | K3 |
| P0-2 | 接执行体：按 `docs/v0.9.0/V0.9.0_PI_SCOPE.md` B1~B4 落 `AGENT_ENGINE_TOKEN` + `AGENT_ENGINE_TOOLS` + allowlist，把 `escalate→run` 自动化 | 打开 G3（当前 0） | 中 | 7 天内 `v1_runs` 出现 ≥5 条 `created_at` 非人工 HTTP 产生；每条有 artifact 与 receipt | pi 二次开发 |
| P0-3 | 知识链调度化：`knowledge_intake` 挂 job（或正式放弃该节点，把 kl_pipeline 承认为知识主路并补 intel 溯源） | 知识节点从 0.06% 变主体 | 中 | 周增量 `items/knowledge_*.md` > 0 且 `source_intel_id` 非空率 100%；或 PRD 明确改写节点定义 | P0-0 |
| P0-4 | 收敛双本体：`v1_signals/v1_materials/v1_evidence_receipts` 定为只读投影或删除 | 2.8 万行噪声退场，KPI 口径统一 | 中 | 每个对象在 PRD 有唯一「写入者/消费者」行；无消费者的表从库中消失 | P0-0 |
| P1-1 | suppress 改真阻断或改叙事；`advice_drafts` 词面门降级为纯预算阀并在 UI 标注 | 「AI 驱动」表述与实现一致 | 低 | 消融复跑：删除 suppression 后产出条数**发生变化**（现为不变） | — |
| P1-2 | 静默失败清单化（F1 #1/#3/#5/#9/#10）+ 降级可见性（R2 欠账） | G5 有起点 | 中 | 抽 20 次降级/兜底路径，100% 可在 UI 或 `observability` 追到 | — |
| P1-3 | 建金标集与回归基线（替代暂缓的 AC-13） | 让「成长」可证 | 中 | n≥30 标注集入库，每次改动跑对比脚本出 diff | P0-3 |
| P2-1 | 删/接死接口：`feedback_events`（前端零调用）、`attention_events`（0 写入）、`security_taxonomy`（读而不填） | 部件数下降、假象消除 | 低 | 三表状态均为「有写有读」或已从库中删除 | 库重建策略 |
| P2-2 | PRD 文件拆分：把 L488 起的 v0.8.6 九章版移入 `docs/archived/` 并加废止横幅 | 「唯一权威」成立 | 低 | `grep -n "^# v0.8.6" docs/HOTSPOT_..._PRD.md` 零命中 | 文档纪律 |
| P2-3 | 三页职责重构（资讯轮询 / 工作台知识+行动 / 设置能力补齐）与 Mac DMG | 呈现与内核匹配 | 高 | 工作台一屏内可完成「验收 intel → 生成建议 → 查看 run → 记录采用」全链路 | P0-2/P0-3 |

## 独立复核结论

无上下文只读 reviewer 独立复核（基线 HEAD `a634596`，全程只读命令 + `sqlite3 -readonly` 实测，未采信任何文档结论）：

| 断言 | 结论 | 复核依据（要点） |
|---|---|---|
| A1 `advice_suppressions` 生成阶段不读回 | **成立** | `generate_for_intel()` 体内对 `AdviceSuppressRepository` 仅调 `.record()`；读方法只出现在 API 层 `list_suppressions`（展示）与 `revert_suppression`（回转前 `.get()`），不进生成路径 → 无学习回路 |
| A2 boost 轴错配恒 1.0 | **成立** | 实测 `set(PRACTICE_DOMAINS) ∩ {IntelDomain 全值} = set()`；`boost_map.get(intel_domain, 1.0)` 恒落默认值 |
| A3 执行体关闭 + `v1_runs` 停写 | **成立** | `pi_executor_enabled: bool = False`（`backend/config/__init__.py:135`）；`runner.py:219-221` 未启用即 `raise ExecutorDisabledError`；`v1_runs` 实测 4 行、`max(created_at)=2026-11-15` |
| A4 知识主线无调度 | **成立（附旁路界定）** | `grep knowledge_intake backend/scheduler/` 空；无任何 job 调 `generate_from_intel` 或向 `v1_knowledge` 插入；调度器仅借用 pilot 的 `ai_relevant_profile_ids`。旁路须分开计：`kl_trigger_t1..t4` / `wiki_archiver` / `auto_intake` 驱动的是 LLM-wiki `knowledge_repo` 谱系（不建 `v1_knowledge`），`legacy_promote_due` 只晋升既有行 |
| A5 PRD §2.2 行数基线失真 | **成立** | 八表实测 vs 宣称：Material 9212/6、Signal 9204/5、Case 11/5、Judgment 5/1、Action 5/1、Run 4/0、Artifact 3/0、Knowledge 6/1 —— 逐项全不符；Run/Artifact 宣称 0 实测非零，与 A3 互证 |

**5/5 成立，报告结论无需回撤。** 两处口径细化（不影响结论，已回写正文）：

1. **`intel_domain` 枚举是 5 值不是 4 值** —— `backend/domain/enums.py:66-78` 含兜底位 `OTHER = "other"`；`backend/services/intel_service.py:41-46` 的 `_INTEL_DOMAINS` 才只取 4 个真实域（注释「other 域不产情报」）。F1 #1 原写「4 个情报域」已更正为「枚举 5 值 = 4 真实域 + `other` 兜底」，与 `PRACTICE_DOMAINS` 交集仍为空集。
2. **A5 行数存在采集漂移** —— 本报告表格用首次取证快照（Material 9208 / Signal 9200），reviewer 复核时同一库为 9212 / 9204，差值来自采集器持续写入。偏离量级（约 3 个数量级）与结论不受影响；引用本报告数字复跑时须预期 ±10 行级抖动。

完整证据（逐条命令 + 关键输出 + `file:line`）见 `reviews/A-2026-12-02-断言复核.md`。

## 未证实项

1. `advice_drafts` 停在 11-29 的**直接原因**归因（AI 全否决 vs `org_profiles` 只有 1 行 vs advice job 未被触发）——需一轮带日志的实跑 tick 才能区分。
2. `v1_signal_intake_tick` 9200 行是否与 `hotspots` 一对一投影（未做 join 比对），故 F1 #4 只证「有数据无消费者」，不证「完全无用」。
3. kl_pipeline 产物是否可被 `source_intel_id` 反向溯源到 intel（字段存在于 migration 141，旁路是否填充未测）。
4. 前端 E2E 层面「工作台能否走完全链路」未做浏览器验收（本次为静态 + 运行时只读取证）。
5. `interest_engine` 半衰常数（`ALPHA=0.6/BETA_MAX=0.4/EVIDENCE_C=30`）在真实信号量下的收敛效果——未做 30 天回放。

## 纪律披露（Rule 12）

- 本审计业务代码零改动（`git diff --stat` 空，`md5 backend/services/advice_service.py` == `git show HEAD:...` == `270dc33a3d852deee4e6286749fcfd02`）。
- 执行 F3 的只读子代理自报在探索期对该文件发过 2 次 Edit（改注释后改回）；我独立核验 md5 与 HEAD 一致、`git diff` 空 → **内容零变更**，但动作层面违反了「子代理不得写仓库」约束，如实记录。子代理自报的文件 md5（`8c3e...`）与实际（`270d...`）不符，其数字断言我已逐条复算后才采纳（键错配、boost 六臂、suppress 对称性均自行复现）。
- 本仓不存在 `tests/test_doc_sync.py`（已核实），故按 hotspot 实际约定落盘 `docs/audit/` + 本文件，不虚构门禁。
- deep-audit skill §9 要求的「README 文档索引一行」**本仓无对应机制**，已核实后跳过（非静默）：`grep -n "文档索引\|docs/audit/" README.md` 与 `grep -n "audit" docs/README.md` **均零命中**；`docs/audit/` 下无 `README.md` / `INDEX.md`（35 个文件平铺，靠日期文件名 + 根 `AGENTS.md`「审计留痕须在 `docs/audit/`」约定定位）。故本次交付不新增索引行，避免为单份报告新建一套仓内不存在的索引体系。
- 独立复核由无上下文只读 reviewer 完成（A1~A5 全「成立」，见上表与 `reviews/A-2026-12-02-断言复核.md`）；其两处口径细化（`IntelDomain` 枚举 5 值、A5 行数采集漂移）已回写正文，未做任何结论回撤。
