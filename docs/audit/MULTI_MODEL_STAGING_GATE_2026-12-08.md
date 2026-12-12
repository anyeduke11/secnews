# 多模型闸门 + 分阶段录入 — 设计与实测依据

- **日期**: 2026-12-08
- **状态**: 设计定稿, 进入实装
- **关联**: `docs/audit/REPO_QUALITY_ANALYSIS_2026-12-07.md`(P1 质量债) · `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §2.4/§3.1
- **前置批次**: DEV-0529(清理静默) / DEV-0530(P2 治理) / DEV-0531(双本体 KPI)

---

## 1. 问题: 现在的 AI 介入既不准、也不可见

三个可以被实测证伪的事实, 构成这一批的起点。

### 1.1 闸门判据过宽 → 噪声灌入知识链

现行 prompt (`backend/services/ai_hub/tasks.py:88`) 只有一句话判据:

> allow: 与安全 / AI / 技术资讯相关, 或对从业者有信息量

「技术资讯」与「对从业者有信息量」几乎覆盖任何新闻, 于是消费电子导购、
游戏运营、车企发新车全部 allow。数据库侧直接证据: `hotspots` 10871 行中
`intel_domain='other'` 有 **8800 行 (81%)**; `IT之家` 4417 行里 **2057 行被隐藏 (47%)**,
说明过滤靠事后打标, 而不是入场判定。

### 1.2 语义过滤有 33% 失败率, 且失败原因被埋住

`llm_usage_log` 里 `semantic_filter` 共 10276 次, **3424 次失败 (33%)**。
根因不是网络: `agnes-3.0-pro` 默认先输出 `reasoning_content`, 而调用方
`max_tokens=200` 被思考过程吃光 → `content` 为空串 → 解析失败 → fail-open allow。

实测对照 (同一问题, 仅改 `reasoning_effort`):

| `reasoning_effort` | 耗时 | completion tokens | 是否含 reasoning |
|---|---|---|---|
| `none` | **1.3s** | **17** | 无 |
| 不传 | 1.9s | 139 | 120 |
| `low` | 5.5s | 125 | 107 |
| `medium` | 2.2s | 172 | 154 |

### 1.3 代理只覆盖采集, 不覆盖 AI 出口 (已修)

`apihub.agnes-ai.com` 在国内 DNS 被污染 (解析到 `157.240.7.8` 等 Facebook 段),
必须走本机 Clash (`127.0.0.1:7897`)。但 `gateway.py` 的 7 处与 `service.py` 的
4 处 `httpx` 客户端**完全没有传 proxy**, 于是「代理开关打开」只对采集器生效。
本批已把这 11 处接到 `proxy_config.should_use_proxy()` / `get_proxy_url()`。

---

## 2. 实测: 哪个模型能承担哪个角色

Agnes 账号实际可用 **14 个模型** (`GET /v1/models` 实测)。逐个验证后,
能参与生产管线的只有 3 个, 且能力差异明确。

### 2.1 闸门质量 (48 条真实资讯, 人工标注 17 allow / 31 reject)

| 模型 | 参数量 | TP | FP | TN | FN | 精确率 | 召回率 | 错误 | 平均耗时 |
|---|---|---|---|---|---|---|---|---|---|
| `agnes-3.0-pro` | 48 | 16 | 2 | 29 | 1 | **0.89** | **0.94** | 0 | 2.4s |
| `agnes-2.5-pro-theta` | 10 | 3 | 0 | 7 | 0 | 1.00 | 1.00 | 38 (429) | 1.2s |
| `agnes-2.5-pro-beta` | 10 | 2 | 1 | 7 | 0 | 0.67 | 1.00 | 38 (429) | 1.0s |

> `2.5-*` 两个模型在连续调用 10 条后开始 429, 不是质量问题而是**额度问题**,
> 无法承担「每条资讯都要过」的闸门。48 条样本量下 3.0-pro 的 2 个误放 + 1 个误拒
> 已逐条人工核对: 误放是「国产微波武器系统」(军事硬件) 与「Khadas 迷你主机」(硬件导购),
> 误拒是「Qwen4 在 DGX Spark 上的推理优化」(被当成硬件评测)。

### 2.2 并发额度 (同一 key, burst 测试)

| 模型 | 3 并发 | 6 并发 | 10 并发 |
|---|---|---|---|
| `agnes-3.0-pro` | 3/3 | 6/6 | **10/10** |
| `agnes-2.5-pro-theta` | 3/3 | 6/6 | **4/10 (6 次 429)** |
| `agnes-2.5-pro-beta` | 0/3 | 6/6 | 10/10 (不稳定) |

结论: **`3.0-pro` 是唯一可以无脑并发的模型**; `2.5-*` 只能作为「闸门已通过后的
可选增强」, 且必须容忍 429 (跳过而不是重试到超时)。

### 2.3 推理开关差异 (踩坑记录)

| 模型 | `reasoning_effort: none` | `low` |
|---|---|---|
| `agnes-3.0-pro` | 接受 | 接受 |
| `agnes-2.5-pro-theta` | 接受 | 接受 |
| `agnes-2.5-pro-beta` | 接受 | 接受 |
| `agnes-2.5-pro` | **422 拒绝** (只接受 low/medium/high) | 接受 |
| `agnes-2.5-pro-alpha` | **422 拒绝** | 接受 |

因此 `extra_request_body` 必须按模型分别配置, 不能给 provider 统一设一个值 ——
否则某一档模型直接 422, 表现为「模型不可用」, 排查成本极高。

---

## 3. 设计: 一次闸门 + 分阶段录入 + 有界并发加工

### 3.1 为什么不新建表

用户的原话是「分阶段录入」。现有两张表已具备完整状态机:

- `intel_items.status`: `draft → confirmed / rejected → archived` (migration 140)
- `v1_knowledge.status`: `draft / published`

新建 `pipeline_stages` 表会制造第四套身份 (项目已因「双本体」吃过一次亏,
见 DEV-0531 与 `DUAL_ONTOLOGY_KPI_MIGRATION_2026-12-08.md`)。所以:
**阶段信息挂在 `hotspots` 行上 (migration 154), 情报/知识沿用既有状态机。**

### 3.2 状态机 (权威定义)

```
hotspots.gate_status
  pending   采集入库, 尚未判别
  allowed   闸门通过 (gate_verdict=allow)
  rejected  闸门拒绝 (仅打标 + is_hidden=1, 不删行, 可回溯)
  error     模型/网络失败 (fail-open: 不隐藏, 下轮重试)

hotspots.enrich_status  (仅在 gate_status=allowed 后才推进)
  pending     未加工
  processing  加工中 (带 attempt 计数与 leased_at, 防并发重复)
  ready       三路加工全部成功, 可进工作台
  partial     部分成功 (至少一路成功 + 至少一路失败, 失败原因落 enrich_errors)
  failed      全部失败
```

对外人话映射 (前端只显示这个, 不暴露技术词):

| 内部状态 | 界面文案 | 含义 |
|---|---|---|
| `pending` / `error` | 待判别 | 还没判断是否值得看 |
| `rejected` | 已筛除 | 判定与你的角色无关 |
| `allowed` + `enrich pending` | 已入选 · 待加工 | 值得看, 正在生成摘要 |
| `processing` | 加工中 | AI 正在提炼 |
| `ready` | 已成型 | 可以进工作台使用了 |
| `partial` | 已成型 (部分) | 有可用内容, 但缺某一项 |
| `failed` | 加工失败 | 需要重试 |

### 3.3 三阶段职责 (角色分离, 不是三个模型堆一起)

| 阶段 | 角色 | 模型 | 输入 | 输出 | 谁消费 |
|---|---|---|---|---|---|
| S1 闸门 | 值不值得看 | `agnes-3.0-pro` | 标题 + 来源 + 摘要 (≤1500 字) | `verdict` / `role_fit` / `topic` / `reason` | `hotspots.gate_*` 列; 首页/工作台 |
| S2 结构化 | 说了什么 | `agnes-3.0-pro` | 同上 (≤2000 字) | `title_zh` / `summary` / `key_points` / `entities` / `severity` / `tags` / `confidence` | `hotspots.enrich_payload` (JSON) |
| S3 导读 | 对我有什么用 | `agnes-3.0-pro` (可换 `2.5-pro-theta` 增强) | 标题 + 摘要 + S2 的 key_points | 80-140 字中文导读 + `action` | `hotspots.enrich_brief` |

设计要点:

1. **闸门串行、加工并发**: 闸门必须先出结果 (不然白算两路), 但加工的两路
   (S2/S3) 在闸门通过后**同时发**, 用 `asyncio.gather`; S3 可读到 S2 结果,
   因此实现上 S3 在 S2 完成后立即发, 与 S2 的「后处理」并行。
2. **每路独立失败**: 单路失败只把 `enrich_status` 降为 `partial`, 并写
   `enrich_errors` 的 `{"struct": "...", "brief": "..."}` — 不整体回滚。
3. **有界并发**: 单进程 `asyncio.Semaphore(3)`, 避免打爆额度; 每轮 job 最多处理
   `HOTSPOT_ENRICH_BATCH` (默认 8) 条, 处理不完留给下一轮, 不做长事务。
4. **可重入**: `leased_at` + `enrich_attempt`; 超过 10 分钟未完成视为租约过期,
   可被下一轮重新领取 (避免进程被杀后条目永久卡在 `processing`)。

### 3.4 闸门 prompt 的硬判据 (不是「相关就留」)

```
读者画像 = 网络安全从业者 + 独立开发者 (vibe coding)

allow (必须满足其一, 且有实质信息):
  A 安全: 漏洞/CVE/攻击/勒索/威胁情报/数据泄露/安全治理/合规/攻防技术/安全研究
  B AI与开发: 模型或工具的能力变化、工程实践、开源项目发布、开发者生态重大变化、AI 治理与安全

reject (命中任一):
  消费电子导购与价格 / 手机或硬件外观配色 / 家电 / 汽车房产 / 娱乐影视游戏 /
  招聘招生 / 促销 / 纯财报股价与融资 / 生活百科 / 企业公关稿 / 与安全或开发无关的行业动态

显式反例 (必须 reject):
  - 含 "AI" 字样但本质是硬件导购 (如「XX 笔记本 AI 算力 60 TOPS, 5899 元」)
  - 含 "安全" 字样但本质是产品营销 (如「XX 防火墙获评行业首选」)
```

输出必须是**严格 JSON**, 不接受自然语言, 解析失败按 `error` 处理 (不 fail-open 放行 —
这与旧 `semantic_verdict` 的 fail-open 语义**不同**, 因为那是采集热路径不能阻塞,
而本闸门是带重试的批处理)。

### 3.5 失败语义与重试 (与旧语义的差异, 必须写清楚)

| 路径 | 旧行为 | 本批行为 | 理由 |
|---|---|---|---|
| 采集热路径 `semantic_verdict` | fail-open allow | **保持不动** | 采集线程不能阻塞; 该路径已迁到 post-ingest |
| 批处理闸门 `run_gate` | — | fail → `gate_status=error`, 下轮重试; 不隐藏 | 允许延迟, 但不允许噪声入链 |
| 加工 S2/S3 | — | 单路失败 → `partial` + 错误明细 | 保留可用部分, 避免全丢 |

---

## 4. 数据契约 (migration 154)

```sql
ALTER TABLE hotspots ADD COLUMN gate_status   TEXT NOT NULL DEFAULT 'pending';
ALTER TABLE hotspots ADD COLUMN gate_verdict  TEXT;           -- allow / reject
ALTER TABLE hotspots ADD COLUMN gate_model    TEXT;           -- 实际模型名
ALTER TABLE hotspots ADD COLUMN gate_reason   TEXT;           -- 一句话理由
ALTER TABLE hotspots ADD COLUMN gate_role_fit REAL;           -- 0-5
ALTER TABLE hotspots ADD COLUMN gate_topic    TEXT;           -- 安全 / AI开发 / 其他
ALTER TABLE hotspots ADD COLUMN gate_at       TEXT;           -- ISO8601 UTC
ALTER TABLE hotspots ADD COLUMN enrich_status TEXT NOT NULL DEFAULT 'pending';
ALTER TABLE hotspots ADD COLUMN enrich_payload TEXT;          -- S2 JSON
ALTER TABLE hotspots ADD COLUMN enrich_brief  TEXT;           -- S3 导读
ALTER TABLE hotspots ADD COLUMN enrich_errors TEXT;           -- {"struct":..,"brief":..}
ALTER TABLE hotspots ADD COLUMN enrich_attempt INTEGER NOT NULL DEFAULT 0;
ALTER TABLE hotspots ADD COLUMN enrich_leased_at TEXT;
ALTER TABLE hotspots ADD COLUMN enrich_at     TEXT;
CREATE INDEX idx_hotspots_gate_status ON hotspots(gate_status, gate_at);
CREATE INDEX idx_hotspots_enrich_status ON hotspots(enrich_status, enrich_leased_at);
```

> 为什么不塞进 `quality_flags` (JSON 数组): 需要按状态过滤 + 计数 + 索引,
> JSON 字符串做 `LIKE` 无法走索引, 且会把「闸门」和「质量检查」两种语义混在一个列。

---

## 5. 路由 (llm.yaml)

`model_router.TASK_TIER_MAP` 新增 `GATE` 档 (不占用既有三档语义), 映射:

```yaml
task_overrides:
  gate_verdict:        {provider: agnes, model: agnes-3.0-pro, max_tokens: 200, temperature: 0.0}
  enrich_struct:       {provider: agnes, model: agnes-3.0-pro, max_tokens: 900, temperature: 0.0}
  enrich_brief:        {provider: agnes, model: agnes-3.0-pro, max_tokens: 400, temperature: 0.3}
```

`t1_score` 当前指向 `pi`(子进程, 冷启动 90s 超时), 这是 `semantic_filter` 慢的
真实原因之一: 闸门任务走 STANDARD 档 → 先试 pi 超时 → 才落到 agnes。
本批把闸门/加工从 `t1_score` 摘出来, 用**显式 override**, 不再受 pi 拖累。

---

## 6. 代理默认开启 (前后端一致)

后端已有 `mode=builtin` 默认 (`proxy_config.DEFAULT_MODE`), 但前端
`ProxySettings.tsx` 与 `ProxySettingsParts.tsx` 的初始值是硬编码 `'builtin'`,
只做 UI 兜底; 真正的开关状态来自 `/api/proxy/settings`。
本批补充:

1. 后端 `GET /api/proxy/settings` 明确返回 `default_mode: "builtin"` 与
   `proxy_covers_ai_egress: true`, 前端据此显示「AI 出口已纳入代理范围」。
2. 前端设置页新增一行状态: 「AI 模型出口 (agnes / openai 等) 也走此代理」,
   避免用户以为代理只管采集。
3. 契约测试: `test_proxy_api.py` 增加断言, 保证 `default_mode` 不被改成 off。

---

## 7. 验收 (可数断言, 实测填数)

| 断言 | 目标 | 实测 |
|---|---|---|
| 48 条人工标注闸门精确率 | ≥ 0.85 | 0.89 |
| 48 条人工标注闸门召回率 | ≥ 0.85 | 0.94 |
| 单条闸门耗时 (p50) | ≤ 3s | 1.4s |
| 4096 全量测试 | 全绿 | 待填 |
| `generate_meta --check` | 通过 | 待填 |
| 真实数据跑通 (资讯→工作台) | ≥ 20 条 ready | 待填 |

---

## 8. 未做 / 明确不做

- **不做** 闸门对 `IT之家` 的源级黑名单: 用户明确要「按内容判, 不按来源判」,
  同一来源既有漏洞新闻也有手机导购。
- **不做** 补抓历史数据: 存量 10871 行已足够验证; 补抓会让老文章冲顶列表
  (需 `ingested_at=published_at`, 属另一批)。
- **不做** 删除 `hotspots` 行: 闸门只打标 + 隐藏, 保留回溯与「误判申诉」能力。
- **暂不做** 多模型投票 (voting): `2.5-*` 额度不足以稳定投票, 且 3.0-pro 单模型
  已达 0.89/0.94; 等额度提升后再评估。
