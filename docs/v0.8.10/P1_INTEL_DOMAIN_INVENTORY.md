# P1 四域定标 — 19 collectors 域归属盘点

> 权威枚举：`backend/domain/enums.py::IntelDomain`（`compliance_regulatory / security_tech / vulnerability / threat_intel / other`）。
> 归域规则实现在 `backend/services/intel_domain_service.py`（三级：①源属性 ②标题词表 ③LLM 兜底）。
> 本表为**实测盘点**（`classify_intel_domain(source_name, "")`，2026-11-28），不是设计意图表。
> 口径：采集器**类常量** `sources`（即 `crawler_sources` 表缺失时的 fallback 基线）；运行时实际源以 DB
> `crawler_sources` 启用行为准（`base.py::_load_sources_from_registry`），registry 新增源须另行核对本表。
> 复现：

```python
from backend.services.intel_domain_service import classify_intel_domain
d, tier = classify_intel_domain(source["name"], "")
```

## 结论

- 19 个 BaseCollector 子类；类常量源名条目 **100 个**，去重后 **95 个**（重复 5 次 = `安全内参` 3 次
  （SecurityCollector 2 + AISecurityCollector 1）+ `HackerNews` / `华尔街见闻` / `雪球` 各 2 次）。
- 源级命中分布：`security_tech` 39 / `compliance_regulatory` 3 / `vulnerability` 2 / `threat_intel` 4 /
  `other` 52（条目口径，含重复名）。
- 补表前残留盲区 6 个：`知道创宇`、`长亭科技`、`态势感知`、`攻击面管理`、`资产治理`、`应急响应`
  （均已补入精确表，回归用例 `test_source_table_covers_vendor_and_bucket_names` 锁定）。
- `KrebsOnSecurity` 虽在精确表中，但**不在任何采集器的源清单里**（且属黑名单源），不计入实际来源。

## 按采集器

| # | Collector | 源数 | 默认域分布 | 说明 / 盲区 |
|---|-----------|------|-----------|------------|
| 1 | `AICollector` | 13 | other×12 + ST×1 | AI 综合媒体（量子位 / 机器之心 / 新智元 / 36氪AI …）落 `other`；`HackerNews` 因族规则 `Hack` 命中，落 `security_tech`（已知副作用，见边界 4） |
| 2 | `SecurityCollector` | 27 | ST×20 / CR×3 / VU×1 / TI×3 | ST（安全客 / FreeBuf / 嘶吼 / 绿盟 / 深信服 / 腾讯安全 … 20 条，`安全内参` 重复 2 次）、CR（国家金融监督管理总局 / 等级保护网 / TC260 信安标委）、VU（CNNVD 国家漏洞库）、TI（奇安信威胁情报 / 微步在线 / 360威胁情报中心） |
| 3 | `AISecurityCollector` | 6 | ST×5 + other×1 | SecurityWeek AI Security / BleepingComputer AI / HN AI Security / 安全内参 / FreeBuf AI安全 → ST；`Lil'Log` 无族规则 → `other`（可后续补精确表） |
| 4 | `FinanceCollector` | 13 | other×13 | 财经媒体（华尔街见闻 / 雪球 各重复 2 次），非安全轴，`other` |
| 5 | `StartupCollector` | 7 | other×7 | 创投媒体，`other` |
| 6 | `TechCollector` | 6 | other×6 | 技术社区，`other` |
| 7 | `GitHubCollector` | 3 | other×3 | 代码热榜，`other` |
| 8 | `HNCollector` | 1 | ST×1 | 源名 `HackerNews` 命中族规则 → `security_tech`（非 `other`） |
| 9 | `RedditCollector` | 1 | other | `other` |
| 10 | `GDELTCollector` | 1 | other | 跨域新闻聚合，`other` |
| 11 | `OpenBBCollector` | 1 | other | 金融数据，`other` |
| 12 | `TelegramCollector` | 1 | other | `other` |
| 13 | `OSSInsightCollector` | 1 | other | 开源数据，`other` |
| 14 | `ArxivPaperCollector` | 14（领域桶名） | ST×11 / VU×1 / TI×1 / other×1 | `source["name"]` = arXiv 领域键：ST（AI安全 / 网络安全 / 数据安全 / 安全运营 / 态势感知 / 攻击面管理 / 应用安全 / 资产治理 / 信息安全 / 安全架构 / 应急响应）、VU（漏洞治理）、TI（威胁情报）、other（AI 通用桶） |
| 15 | `OpenAlexCollector` | 1 | other | 通用论文聚合，`other` |
| 16 | `SemanticScholarCollector` | 1 | other | 通用论文聚合，`other` |
| 17 | `CrossrefCollector` | 1 | other | 通用论文聚合，`other` |
| 18 | `HFDailyPapersCollector` | 1 | other | 通用论文聚合，`other` |
| 19 | `IACRCollector` | 1 | ST | 密码学论文库（安全相关），补入精确表 |

## 已知边界

1. **`other` 不等于失败**。四域轴是安全从业者视角的"情报域"，通用科技/财经/创投内容本就应落 `other`；`other` 存量由 6h 兜底 job + `scripts/backfill_intel_domain.py` 走 tier②/③ 再判，仍无解则保留 `other`。
2. **源名即契约**。新增采集器/源必须保证 `source["name"]` 与精确表或族规则可匹配，否则会静默落 `other`（本表就是检查手段）。
3. **无 crawler_sources 列依赖**。tier① 用代码内静态表 + 源名正则族规则，不改数据库 schema（D2=a 正交轴裁决下最小实现）。
4. **族规则的已知副作用**：`HackerNews` 因 `Hack` 命中安全族规则落 `security_tech`，但 AI/HN 综合源的正文多数非安全向——后续可在 tier②/③ 用标题再收敛；当前保留确定性优先（同源同名同域，不随内容抖动）。
5. **本表边界**：只覆盖采集器类常量；DB `crawler_sources` 新增/启停的源不在本表，需按同一函数补测。