# advice_suppressions 归因报告（2026-12-26）

> 对象：`advice_suppressions` 全量 382 行（只读分析，不删不改历史行）。
>
> **结论先行**：382 行中 381 行产生于观察窗起点之前，是历史结构态产物；**当前 0 条构成阻断**；
> 另 1 条（id=382）由本轮验证性调用产生，已通过产品自带接口回滚。不需要清理数据。

## 1. 存量分布（实测）

- 总行数：**382**
- 时间范围：`2026-12-01T09:14:50` → `2026-12-26T03:17:31`
- `decision`：全部 `no_relevant_profile`（382/382）
- `reverted=1`：1 条（id=382，本轮验证后已通过 `POST /api/v1/advice/suppressions/382/revert` 回转）

| `judged_by` | 条数 |
|---|---|
| `ai` | 366 |
| `literal_fallback` | 16 |

## 2. 存量分成两个行为截然不同的时期

按「同一情报是否被重复抑制」切分，边界落在 **2026-12-02T09:48**：

| 时期 | 时段 | 行数 | 涉及情报 | 单条最大抑制次数 | 判定方式 |
|---|---|---|---|---|---|
| 重复期 | 2026-12-01T09:14 → 2026-12-02T09:48 | **352** | 23 | **28** | AI 语义 341 / 字面 11 |
| 无重复期 | 2026-12-02T09:48 → 2026-12-26T03:17 | **30** | 30 | **1** | AI 语义 25 / 字面 5 |

无重复期的 30 行是 **30 条不同情报各 1 次**，没有一条被重复判定。

### 2.1 重复期内部：抑制次数分布

| 被抑制次数 | 情报条数 |
|---|---|
| 2 次 | 3 |
| 6 次 | 1 |
| 8 次 | 1 |
| 9 次 | 1 |
| 10 次 | 3 |
| 14 次 | 2 |
| 15 次 | 1 |
| 17 次 | 1 |
| 19 次 | 1 |
| 21 次 | 1 |
| 22 次 | 2 |
| 23 次 | 3 |
| 25 次 | 1 |
| 27 次 | 1 |
| 28 次 | 1 |

重复抑制的时间戳间隔稳定在约 30 分钟（`advice_auto_tick` 的调度周期）。

## 3. 根因

### 3.1 重复期：抑制记录只写不读

重复期 352 条、单条最高 28 次，说明那时 **抑制记录写入后没有被回读**——tick 每轮重新判定、重新写一条，
直到情报退出 24h 候选窗。

这与代码演进记录吻合：`active_suppression()` 回读口由 commit `37786415`
（`feat(v0.9.0-V1): K3 学习回路真生效 — boost 桥 / suppression 回读 / draft 有界队列 + 背压`，2026-12-02 06:05 +0800 = 2026-12-01T22:05Z）引入。
函数注释原文：「修复前 `advice_suppressions` 在生成路径上只 INSERT 不回读」。

重复抑制在该 commit 后约 11.7 小时（2026-12-02T09:48Z）停止，与「代码合入 → 服务重启生效」的时序一致。
**此后 24 天零重复**，是回读已生效的直接证据。

### 3.2 长期主因：判定时只有 1 个 active 画像

382 行里有 381 行的 `candidate_profiles` 只含 **1 个**画像（当时唯一的 active 画像）。

这意味着判定语义不是「这条情报与多个画像都不相关」，而是「系统当时只有 1 个画像，而它不匹配」。

画像基数变化（`org_profiles` 实测）：

| 画像 | 状态 | 创建时间 |
|---|---|---|
| 某零售支付机构安全运营中心 | active | 2026-11-29T09:23:05 |
| 互联网 / 云服务企业（预置包） | active | 2026-12-12T14:48:22 |
| 离散制造企业（预置包） | active | 2026-12-12T14:48:22 |
| 金融 | active | 2026-12-13T01:18:03 |

2026-12-12 新增两个预置画像、12-13 再增一个，active 画像由 1 个变为 4 个。

被抑制情报的领域分布（52 条去重）：

| `intel_domain` | 条数 |
|---|---|
| `security_tech` | 40 |
| `compliance_regulatory` | 6 |
| `vulnerability` | 5 |
| `threat_intel` | 1 |

内容示例（情报 payload 摘要原文）：

- 「提出基于 Hodge 分解的框架，分别追踪特征归一化的上下 Hodge Rayleigh 商，解耦单纯复形神经网络中谱聚集与特征演化」——纯学术机器学习论文
- 「恶意供应商可借助模型与边缘加速器协同设计的位置，将后门拆分到模型权重与硬件设计中」——硬件供应链安全研究
- 「针对 LLM 水印中置换 Reed-Solomon 码（PRSC）给出无密钥区分器」——密码学论文

对一个「零售支付机构安全运营中心」画像判为不相关，**判定本身是正确的**。问题在于系统把单画像的
「不匹配」当成了对全部画像的永久结论。

### 3.3 为什么这些旧记录现在不再阻断：画像集覆盖判定

`advice_service.active_suppression()`（`backend/services/advice_service.py:289`）的判定：

```python
judged = {记录里判定时的 active 画像集}
if current <= judged:   # 当前 active 集是 judged 的子集 → 记录仍有效
    return rec          #     → 阻断
# 否则：判定后新增了画像，旧结论对新画像无发言权 → 记录过期，不阻断
```

历史记录覆盖 `{1 个画像}`，当前 active 集是 `{4 个画像}`，`current <= judged` 为 **False** → 全部自动过期。
这是 V1-3 的设计预期（原文：「没有这一条，『先挡 13 条，后配新画像』会让这些情报永久静默」）。

## 4. 当前实际阻断状态（只读复算）

- 历史被抑制情报：**52** 条
- 当前仍构成阻断：**0** 条
- 已过期 / 不阻断：**52** 条

用服务层 `active_suppression()` 逐条复评（纯读，无写入）结果一致：

```
历史被抑制情报共 52 条：
  仍构成阻断: 0
  已过期/不阻断: 52
```

## 5. 恢复验证（不删不改历史行）

### 5.1 直接证据：抑制之后重新产出建议

| 情报 | 抑制次数 | 末次抑制 | 建议产出 | 抑制后是否恢复 |
|---|---|---|---|---|
| ...2df0bf58 | 1 | 2026-12-26T03:17:31 | 9 条（末 2026-12-26T03:21:56） | **是** |
| ...956d527f | 28 | 2026-12-02T09:47:37 | 3 条（末 2026-12-01T20:47:37） | 否（产出早于末次抑制） |
| ...d873c44a | 9 | 2026-12-01T20:48:41 | 3 条（末 2026-12-01T21:18:38） | **是** |
| ...5f9b078f | 1 | 2026-12-03T12:36:59 | 3 条（末 2026-12-03T10:45:24） | 否（产出早于末次抑制） |

`...2df0bf58` 是本轮验证：2026-12-26T03:17 被字面匹配抑制 → 03:21 tick 用 pi 通道重新判定并产出 **9 条建议**，
证明「抑制 → 恢复」链路在真实环境可用。该条记录已通过产品自带接口回转（`reverted=1`），未删未改。

### 5.2 观察窗内的新增（唯一一条）

观察窗起点（2026-12-26T00:00+08:00）之后只有 1 条新增，即上述验证性记录。
它的 `candidate_profiles` 含 **4 个**画像（编号 382，与历史行的单画像形态不同），
且已回转，不构成当前阻断。

## 6. 可执行恢复建议

**不需要清理数据**——381 条历史记录已自动失效，删除反而丢失审计链。

| # | 建议 | 落点 | 说明 |
|---|---|---|---|
| 1 | 保持 `advice_suppressions` 行不动 | 现状 | 记录是审计证据；`active_suppression` 已自动过期 |
| 2 | 观察窗内把「重复抑制」列为逐日检查项 | `reviews/v0.11.0-observation/` 逐日字段 | 若同一 intel 在 24h 内出现 >1 条抑制，说明回读回退 |
| 3 | 把「无重复抑制」写成守卫测试 | 后续批次验收 | 断言「同一 intel 在 active 画像集不变时，24h 内抑制记录 ≤1」 |
| 4 | 单画像配置下给出提示 | 后续批次 | 画像基数 <2 时，「无相关画像」语义退化，UI 可提示补充画像 |

## 7. 复现命令

```bash
# 两个时期的切分
python3 -c "import sqlite3;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);print(c.execute(\"select case when created_at<'2026-12-02T09:48' then 'repeated' else 'single' end k, count(*), count(distinct intel_ref) from advice_suppressions group by k\").fetchall())"

# 历史记录是否单画像
python3 -c "import sqlite3,json;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);print(sorted(set(len(json.loads(r[0] or '[]')) for r in c.execute('select candidate_profiles from advice_suppressions'))))"

# 当前阻断复评（只读）
.venv/bin/python3 -c "import sys;sys.path.insert(0,'.');from backend.services.advice_service import active_suppression;import sqlite3;c=sqlite3.connect('file:backend/hotspot.db?mode=ro',uri=True);refs=[r[0] for r in c.execute('select distinct intel_ref from advice_suppressions')];print('blocked=',sum(1 for r in refs if active_suppression(r)))"
```

## 8. 与观察窗的关系

382 行里 381 行产生于观察窗起点（t0_new = 2026-12-26T00:00+08:00）之前；1 行产生于窗内但已回转。
观察窗内的新增阻断按 `reviews/v0.11.0-observation/t0-new-2026-12-26.md` 的逐日字段单独统计，不与历史存量混算。
