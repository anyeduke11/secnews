# 双本体（v1_materials / v1_signals）KPI 口径迁移设计 — 2026-12-08

> **性质**: 架构债拆除的设计先行文档（先设计后实现）。本文件不含代码改动，只定"删什么、留什么、KPI 口径怎么迁、验收怎么算"。
> **触发**: `docs/audit/REPO_QUALITY_ANALYSIS_2026-12-07.md` D4「双本体拖累 KPI」判 P1，owner 指示"单独开一批、先做 KPI 口径迁移设计再做删表"。
> **事实基线**: 2026-12-08 对本机生产库 `backend/hotspot.db` 只读实测（命令见每节）。

---

## 1. 结论先行（与审计 D4 的差异）

审计把 `v1_materials` 9,411 / `v1_signals` 9,305 统称为"零飞轮消费者、应删"。**复核实测显示两表承重程度完全不同，不能一起删：**

| 表 | 真实承重 | 能否删除 | 处置 |
|---|---|---|---|
| **`v1_materials`** | **承重**：`source_kind='intel_item'` 107 行是 **K1 溯源链的真实锚点** —— `knowledge_intake` 写入、`v1_knowledge.source_intel_id`(107) 反查、`kernel_kpi_service` 用它算 `trace_rate`、`judgment_service`/`case_service`/`knowledge_common`/`knowledge_ai` 校验 material 存在 | **❌ 不能删** | **保留**；只清 `source_kind='url'` 9,306 行存量死重 |
| **`v1_signals`** | **近死表**：自动采集桥已删（V3-2），最后写入 2026-12-02；前端 `/api/v1/signals` 零调用（B-6 已下线）；仅剩 3 处 KPI/metric 计数 + `commit_intent` 显式路径 + `case_service` 立项绑定 | **⚠ 有残余写路径** | 见 §4，分步退 |
| `v1_subjects` | 投影 | 桥已停 | 随 signals 处置 |

**关键结论**: 这条债的真问题**不是"删两张表"**，而是**"KPI 把停写的只读投影当分母"**。删表之前必须先让 KPI 口径脱离 `v1_signals`，否则删表即 KPI 断。

---

## 2. 实测事实基线（可复跑）

```bash
# 行数与分化
sqlite3 -readonly backend/hotspot.db "
SELECT 'v1_materials total', COUNT(*) FROM v1_materials
UNION ALL SELECT '  source_kind=url', COUNT(*) FROM v1_materials WHERE source_kind='url'
UNION ALL SELECT '  source_kind=intel_item', COUNT(*) FROM v1_materials WHERE source_kind='intel_item'
UNION ALL SELECT 'v1_signals', COUNT(*) FROM v1_signals
UNION ALL SELECT 'v1_subjects', COUNT(*) FROM v1_subjects
UNION ALL SELECT 'v1_case_materials', COUNT(*) FROM v1_case_materials
UNION ALL SELECT 'v1_knowledge w/ source_intel_id', COUNT(*) FROM v1_knowledge WHERE source_intel_id IS NOT NULL;"
```

2026-12-08 实测：`v1_materials` 9,413（url 9,306 + intel_item **107**）/ `v1_signals` 9,305 / `v1_subjects` 40 / `v1_case_materials` **5** / `v1_knowledge` 带 `source_intel_id` **107**。
→ 107 intel_item material 与 107 条溯源知识**一一对应**，是 K1 承重核心。

```bash
# 剩余写路径活性：最后一条信号写入 & 桥是否还在
sqlite3 -readonly backend/hotspot.db "SELECT MAX(created_at) FROM v1_signals;"   # 2026-12-02T09:22:40Z
grep -rn "v1_signal_bridge\|v1_ingest_bridge\|v1_signal_intake_tick" backend/   # 0 命中（V3-2 已删）
```

---

## 3. 全部消费者清单（读/写 + 用途）

### 3.1 `v1_materials` —— 全部承重，无一处可删

| 文件 | 读写 | 用途 | 处置 |
|---|---|---|---|
| `services/knowledge_intake_service.py:99` | 写 | INSERT intel_item 溯源素材（幂等） | **保留**（K1 溯源唯一自动写） |
| `services/kernel_kpi_service.py:55` | 读 | `SELECT id FROM v1_materials` → `trace_rate` 的 known 集合 | **保留**（K1 指标） |
| `services/judgment_service.py:92,172` | 读 | content_hash 映射 + material 存在性校验 | **保留**（证据校验） |
| `services/knowledge_common.py:103` | 读 | material content_hash 校验 | **保留** |
| `services/knowledge_ai.py:61` | 读 | material 存在性校验 | **保留** |
| `services/v1_evidence_service.py` / `v1_evidence_repo.py` | 写/读 | 显式 commit_intent + case 携带证据 JOIN | **保留**（低频显式路径，非自动增长） |

### 3.2 `v1_signals` —— 3 处 KPI/metric + 1 处 case 绑定 + 1 条显式写路径

| 文件 | 读写 | 用途 | 迁移方案 |
|---|---|---|---|
| `services/kpi_service.py:64` | 读 | case→signal 时延 KPI（`created_at` 取首 signal） | **改口径** → 见 §4.1 |
| `services/kpi_service.py:119` | 读 | `signals_ratio` = v1_signals 7d ÷ hotspots 7d（**已降级为参考值不设门**） | **退役该比率** → 见 §4.2 |
| `services/metric_service.py:39` | 读 | `signals_today` 计数（前端零消费位，仅注册表出口） | **退役 metric** → 见 §4.3 |
| `config/metric_registry.py:95` | 元数据 | `signals_today` 注册 | **删注册项** |
| `services/case_service.py:320` | 读 | 立项时 `related_signal_ids → signal.material_id → v1_case_materials` 绑定（实测 5 行已绑） | **保留只读**（历史数据契约，不再新增写入源） |
| `services/v1_evidence_service.py:204` | 写 | `commit_intent` 显式写 signal（低频人/判断驱动） | **保留**（不属自动增长，PRD §3.1 已定性） |
| `api/v1_signals_api.py`（core router） | 读 | `GET /api/v1/signals` 列表（前端零调用） | **随 C-5 死接口退役** → 见 §4.4 |

---

## 4. KPI / 口径迁移设计（本批核心）

迁移原则：**任何还在被 KPI/前端消费的 `v1_signals` 读点，要么改挂 `intel_items`/`v1_knowledge`，要么明确退役；无消费位的直接删。** 全程保留 `v1_signals` 表本体作只读投影（PRD §3.1 裁决），只动"读它的代码"。

### 4.1 case→signal 时延 KPI（`kpi_service.py:64`）

- **现状**: 读 `v1_signals.created_at` 算 case 从"首条信号"到"立项"的时延。
- **问题**: 信号已停写，这个时延对**新 case** 永远是 null（首条 signal 不存在或极旧）。
- **设计**: 改读 **`intel_items.created_at`**（工作轴真实起点）作为 case 上游时间戳。`v1_cases` 已有 `related_signal_ids_json`，新数据应以 intel 为锚。
- **验收**: 迁移后对含 `related_signal_ids` 的历史 case 时延结果与旧口径**逐条一致**（回归测试用固定 fixture）；对新 case（无 signal）改用 intel 起点。
- **风险**: 若 `related_signal_ids` 指的历史 signal 需要保留映射，需通过 `v1_case_materials`（已有 5 行）桥接，不删 signal 行。→ 本批**只改读口径，不动数据**。

### 4.2 `signals_ratio`（`kpi_service.py:119`）

- **现状**: `v1_signals` 7d ÷ `hotspots` 7d，PRD 已**降级为参考值、不设门**。
- **问题**: 分子是停写表，比率会随 hotspots 增长持续趋近 0，是**失真分母**。
- **设计**: **退役该比率**（不再出现在 KPI 面板/API 消费）。若需保留"信号产出率"语义，改用 **`intel_items` 7d ÷ hotspots 7d**（情报提取率，真实在工作轴上）。
- **验收**: 全仓 `signals_ratio` 消费点=0；若改挂 intel，新比率可对账。

### 4.3 `signals_today` metric（`metric_service.py:39` + `metric_registry.py:95`）

- **现状**: 前端零消费位（`metric_registry` 注释已写明），仅 `GET /api/metrics/signals_today` 通用出口。
- **设计**: **删除 metric 注册项 + `metric_service` 分支**；`GET /api/metrics/signals_today` 走 410 垫片（随 C-5 死接口清单）。
- **验收**: `grep signals_today` 前端/后端消费点=0；端点返回 410。

### 4.4 `GET /api/v1/signals`（`v1_signals_api.py`，core router）

- **现状**: 前端零调用（`api/v1.ts:572` 注释已标注"随 C-5 死接口清单统一处理"）。
- **实测发现（2026-12-08）**: `scripts/audit_zero_consumption_endpoints.py` **未**把它判为零消费——因路径字面量出现在 `ROUTE_REGISTRY.md` / 测试描述串（`"B-6 受管信号面板已下线..."`）中被扫描器当作"消费"。真实前端生产代码 `fetch` 零调用（仅注释/测试名出现）。**这是审计脚本的假阳性，不是真消费。**
- **设计**: 本批**不强制退役**（避免与 C-5 节奏冲突 + 需先修脚本假阳性口径）。改为：登记入 C-5 冻结候选（第二批之后），并在 `v1_signals_api.py` 顶部加「待退役」标注。
- **验收**: `v1_signals_api.py` 标注退役意图；冻结文档新增候选行；不触碰路由注册（端点数不变）。

---

## 5. 分阶段实施（本批只做阶段 A，B/C 留后续批次）

| 阶段 | 动作 | 风险 | 本批 |
|---|---|---|---|
| **A（本批）** | ① 删 `signals_today` metric（注册+分支+410）；② 退役 `signals_ratio` 改为 intel 口径或删除；③ case 时延改读 `intel_items`；④ 登记 `/api/v1/signals` 入 C-5 冻结清单 | 低（只改读点，不动数据/表） | ✅ |
| B（后续） | 清 `v1_materials` 的 `url` 9,306 行存量（DELETE + 保留 intel_item 107） | 中（删数需备份验证） | ⏸ |
| C（后续） | `v1_signals`/`v1_subjects` 整表 DROP（前提：显式 commit 路径也退役 + case 绑定改走 material） | 高（需 owner 裁决 commit_intent 去留） | ⏸ |

**本批不做 B/C 的理由**: ① B 是删 9306 行真实数据，须备份+回滚演练，属数据迁移非代码迁移；② C 依赖"显式 commit_intent 是否退役"的 owner 裁决，且删表不可逆。阶段 A 已让 KPI 口径完全脱离停写表，达成"删表前先迁口径"的目标。

---

## 6. 验收（可数断言）

1. `grep -rn "v1_signals" backend/services/kpi_service.py` → 仅剩 `triage_latency` 1 处**有意保留**（历史只读投影，无替代路径；设计 §4.1 已如实登记）+ docstring 说明 1 处；`signals_ratio` 读点已删。
2. `grep -rn "signals_ratio" backend frontend` 消费点 → 0（或改挂 intel 并命名 `intel_ratio`）。
3. `grep -rn "signals_today"` 前端+后端消费点 → 0；`GET /api/metrics/signals_today` → 410。
4. 全量 `pytest backend/tests/` 全绿；`generate_meta.py --check` 数字不变（services 149 / routers 81 或随冻结微调后同步）。
5. `v1_materials` intel_item 107 行 + `v1_knowledge` source_intel_id 107 行**保持不动**，K1 trace_rate 仍可算出。

---

## 7. 遗留与需 owner 裁决

- **`commit_intent` 去留**: 它仍可显式写 `v1_subjects/materials/signals`。阶段 C 删表前必须裁决：要么退役该端点，要么保留三表为"仅显式低频写"的只读投影（PRD §3.1 现倾向后者）。
- **`v1_materials` url 9306 行**: 阶段 B 的删数动作需 owner 确认"url 旁路确无回溯价值"。
- **case→signal 历史映射**: 4/10 case 有 related_signal_ids、5 行 v1_case_materials 绑定。阶段 C 删 signals 前，须把这段历史绑定的可读性迁到 `v1_materials`（material 不删，故证据链不断）。
