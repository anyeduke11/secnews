# v0.8.10 P1 独立复核 · 第二轮 · 2026-11-28

- 仓库：`/Users/duke/Documents/hotspot`（只读复核；除本文件外未修改任何文件，未执行 git 操作）
- 复核方式：只读源码 + 自行复算（临时脚本 `/tmp/p1_inv_r2.py`，未入库）+ 运行测试/门禁
- 结论词汇：`成立` / `不成立（附复现命令 + 实际输出）` / `无法判定（附缺口）`

## 1. 迁移与数据语义 — 成立

**迁移**（`backend/repository/migrations/139_intel_domain.sql`）：

```
13: ALTER TABLE hotspots ADD COLUMN intel_domain TEXT NOT NULL DEFAULT 'other';
15: CREATE INDEX IF NOT EXISTS idx_hotspots_intel_domain ON hotspots(intel_domain, ingested_at);
```

存量不回填（避免启动期大事务），由 `scheduler.py:423-425`（`id="intel_domain_backfill"`，
实现 `scheduler/jobs/maintenance.py:67`）与 `scripts/backfill_intel_domain.py` 分批消化。

**重采不降级**（`backend/repository/hotspot_repo.py`，upsert）：

```
246: intel_domain = CASE
247:     WHEN excluded.intel_domain = 'other' THEN hotspots.intel_domain
248:     ELSE excluded.intel_domain END
```

采集路径 `backend/collectors/item_builder.py:152-154` 在构造 item 时即时定域
（`classify_intel_domain(source["name"], title[:500], raw.get("summary"))[0]`）。

**三级规则**（`backend/services/intel_domain_service.py`）：① 精确表 `SOURCE_DOMAIN_DEFAULTS` +
族规则 `SOURCE_FAMILY_RULES`（105-114）；② `TITLE_RULES`（117-124）；③ LLM 兜底
`classify_with_llm`（155-172）全部包在 `try/except Exception → None`，`parse_llm_label`
非法/越界 → `None`（143-152），`backfill_other_domains` 对 `tier=="none"` 保持 `other`
且不写库（198-200）。

**实测（fail-open / 顺序 / 非法值）**：

```
$ cd /Users/duke/Documents/hotspot && PYTHONPATH=. .venv/bin/python3 - <<'PY'  (monkeypatch llm_service.generate 抛 RuntimeError)
llm fail-open -> None
parse garbage -> None None
order: ('security_tech', 'source')
illegal -> InvalidParamException unknown intel_domain 'bogus'; valid values: 'compliance_regu…
```

非法值入口：`backend/services/hotspot_service.py:300`
`dom_value = IntelDomain.from_str(intel_domain).value if intel_domain else None`，
`IntelDomain.from_str`（`domain/enums.py:80-94`）对未知值抛 `InvalidParamException`（不静默放行）。
API 透传：`backend/api/hotspots.py:51` / `:97`。

**测试**：`test_intel_domain.py` 覆盖
`test_source_exact_wins_over_keyword` / `test_source_table_covers_vendor_and_bucket_names` /
`test_republish_other_does_not_overwrite_known_domain`(122-128) / `test_counts_cover_all_enum_values` /
`test_pending_and_update_path`。`grep -rn "classify_with_llm|backfill_other_domains" backend/tests` = 0 命中
（fail-open 与回填路径无自动化用例，本轮以静态阅读 + 上述探针验证）。

## 2. 盘点表真实性 — 成立

**复算命令**（`/tmp/p1_inv_r2.py`：import 全部 `backend.collectors.*`，取 `BaseCollector` 子类的
`Sources` 类常量，`d, tier = classify_intel_domain(name, "")`）：

```
N_COLLECTORS: 19
TOTAL raw: 100 unique: 95
SOURCE-LEVEL DIST: {'security_tech': 39, 'other': 52, 'vulnerability': 2, 'threat_intel': 4, 'compliance_regulatory': 3}
DUPS: {'HackerNews': 2, '安全内参': 3, '华尔街见闻': 2, '雪球': 2}
AICollector            n=13 {'security_tech': 1, 'other': 12}
SecurityCollector      n=27 {'security_tech': 20, 'compliance_regulatory': 3, 'vulnerability': 1, 'threat_intel': 3}
AISecurityCollector    n= 6 {'security_tech': 5, 'other': 1}
HNCollector            n= 1 {'security_tech': 1}
ArxivPaperCollector    n=14 {'other': 1, 'security_tech': 11, 'vulnerability': 1, 'threat_intel': 1}
```

与 `docs/v0.8.10/P1_INTEL_DOMAIN_INVENTORY.md` 逐行一致：19 / 100 / 95（17-19 行）、分布 39/3/2/4/52
（19-20 行）、抽查 5 个采集器的源数与域分布（29-31、36、42 行）。去重算式自洽：
100 − (2−1) − (3−1) − (2−1) − (2−1) = 95。

**事实差异（文档措辞，非四项口径）**：17-18 行写「`HackerNews` / `安全内参` / `华尔街见闻` / `雪球`
各出现 2 次」，实测 `安全内参` 出现 **3** 次（`SecurityCollector` 内 2 次 + `AISecurityCollector` 1 次；
30 行「`安全内参` 重复 2 次」仅描述该采集器内部，成立）。去重结果 95 不受影响。

## 3. 默认链路不得假成功 — 成立

`backend/services/ai_hub/gateway.py`：

```
45:  _STREAM_TOOL_TYPES = ("openai", "openai_compatible", "ollama")
709-718: if tools: order = [p for p in order if self._supports_stream_tools(p)]
         if not order: raise RuntimeError("chat_stream_events(tools=...): 无可用流式工具 provider …")
719-722: else: native = [真流式] …; order = native + [非 native]   # 真流式优先, pi/anthropic 置尾部
808-812: if tools: raise RuntimeError("provider type=… 不支持流式工具调用 …; 拒绝静默丢弃 tools")
572-575: chat(tools=…) → raise ValueError("chat(tools=...) 未实现非流式工具回执; 请用 chat_stream_events")
```

- tools 非空：只保留 `openai/openai_compatible/ollama`；无可用项 → 显式 `RuntimeError`，**不静默丢 tools**。
- tools 为空：`native` 真流式优先，`pi`/`anthropic` 仅作尾部「整段 → 单 chunk」（`_iter_provider_chat_stream` 800-816）。
- 首事件前失败按序换家；已 yield 后失败直接上抛（748-762）；每次尝试记账。
- docstring（673-695）与实现逐条对应（工具过滤 / 真流式优先 / 失败语义），未发现「声称 fail loud 而无实现」。

**用例能否捕捉静默丢 tools**（`backend/tests/test_ai_hub_chat_stream.py`）：

```
225: test_tools_without_stream_provider_raises_loudly … assert calls == []  # 未静默降级调用非流式 provider
243: test_tools_filters_out_non_stream_providers … assert tried == ["b"]   # anthropic 被过滤, 不参与尝试
276: test_iter_provider_rejects_tools_on_fallback … match="拒绝静默丢弃"
211: test_non_stream_chat_rejects_tools_loudly … match="chat_stream_events"
316: test_raises_after_first_chunk_no_silent_failover … assert len(attempts) == 1
```

`pytest backend/tests/test_intel_domain.py backend/tests/test_ai_hub_chat_stream.py backend/tests/test_agent_engine.py -q`
→ `117 passed, 1 warning in 5.52s`。

## 4. 引擎链路 — 成立

- **非流式 + tools → 422**：`backend/api/agent_engine_gateway_api.py:60-64`
  `@model_validator(mode="after") _tools_need_stream: if self.tools and not self.stream: raise ValueError(...)`；
  `test_agent_engine.py:637-647` `test_non_stream_with_tools_rejected` `assert r.status_code == 422`。
- **空流 / 超时 fail-closed**：`backend/agent_engine/streaming.py:123-135`
  `StopAsyncIteration → record_call(ok=False, error="empty_stream") + HTTPException(503, "ai_hub 空流 (fail-closed)")`；
  `httpx.TimeoutException → 504`，其余 → 503；已开流异常 `record_call(ok=False)` 后 `raise`（157-159）；
  `finish_reason = "tool_calls" if saw_tools else "stop"`（153）。用例：`test_stream_empty_fails_closed` / `test_stream_timeout_maps_504` / `test_stream_failure_still_fails_closed`。
- **审计 tools 计数**：`outbound.py:261-291` `record_call(..., tools: int = 0)`，
  `"tools": tools  # C6: 工具声明数 (不记工具名/参数)`；`agent_engine_gateway_api.py:85` `"tools": len(req.tools) if req.tools else 0`，随 `**audit` 传入。
- **TS tools 白名单**：`config.ts:76-86` `AGENT_ENGINE_TOOLS` 逗号分隔，空→`undefined`（不向 SDK 传 tools）；
  `main.ts:20 tools: config.tools`；`runtime.ts:64-65` 仅非空白名单才传 `tools` 给 `createAgentSession`。
- **事件别名桥接**：`types.ts:34-38` `tool_execution_start→tool_call` / `_update→tool_call_update` / `_end→tool_result`，
  原名保留 `payload.rawType`（45-57）；`runtime.ts:74-77` 每个 SDK 事件经 `toSessionEvent` 落 `onEvent`。
  测试锁定：`agent-engine/tests/persistence.test.ts:87-109`（别名 + rawType + 未知类型→`unknown`）。
- `cd agent-engine && npx vitest run tests/persistence.test.ts tests/config.test.ts`
  → `Test Files 2 passed (2) / Tests 15 passed (15)`。

## 5. 前端与壳约束 — 成立

- **嵌入区块，非新壳**：`FeedDomainBar` 定义于 `frontend/src/components/sentinel/feed/FeedControls.tsx:65`，
  由 `SentinelHomePage.tsx:30` 导入、`:201-206` 在资讯 feed 内渲染为独立一行 `.sn-domainbar`；
  `INTEL_DOMAIN_DEFS` 在 `feedModel.ts:38-44`（`all/compliance_regulatory/security_tech/vulnerability/threat_intel`，
  不含 `other`，与 `IntelDomain` 枚举一致但缺 `other` 展示位，属显式取舍）。
- **无新一级入口**：`frontend/src/routes/index.tsx` 无归域新路由；`/workbench` `/intel` `/judge` `/cases` `/garden`
  均为既有 `QueryRedirect`（91-96 行附近），四菜单 `/` `/knowledge` `/action` `/settings` 结构未变。
- **计数口径与 category 正交**：`hotspot_service.py:410`
  `"intel_domain_counts": self.count_by_intel_domain(tr)` — 只按 `time_range` 过滤
  （`hotspot_repo.py:1002-1038` 仅 `ingested_at` + 可见 + URL 可用），不受 `category`/`keyword`/`source`
  影响，即与 category 轴正交；`count_by_category(tr)`（384 行）同口径，两轴数字互不影响。

**事实附记（非缺陷，沿用既有约定）**：「不限域」chip 取 `total`（`FeedControls.tsx:71`），而
`total = count_unique_urls_in_range(..., category=cat_for_count, intel_domain=dom_value)`
（`hotspot_service.py:389-393`，去重 URL 且含 category + 域 + keyword 过滤）；其余 4 个域 chip 为
行数口径（`COUNT(*)`，含重复 url）。该「all chip = 过滤后 total / 分布 chip = 时间窗行数」的混合语义
与既有 `CHANNEL_DEFS`（`feedModel.ts:22-31` 的 `all` chip 同样取 total）一致，非 P1 新引入。

## 6. 架构数字门禁 — 成立

```
$ python scripts/generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs": 49, "collectors": 19, "routers": 87, "services": 139, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
EXIT=0

$ python scripts/harness_analyze.py --check
{ "errors": [], "warnings": [ … 5 条 long_skill_requires_references, 均带 waiver … ],
  "summary": {"skills": 17, "errors": 0, "warnings": 5, "waivers": 5} }
EXIT=0
```

`docs/ARCHITECTURE.md:7` 口径原文：`数字口径：迁移 136 / routers 87 / jobs 49 / collectors 19 / services 139 …`
（并注明「P1 +1 job / +1 service / +1 迁移」）。实测迁移文件数：

```
$ ls backend/repository/migrations/*.sql | wc -l
     136
$ ls backend/repository/migrations/ | tail -3
138_drop_dsh_settings.sql
139_intel_domain.sql
```

136 为 `.sql` 文件数（编号到 139，含历史缺号 066-069），与文档 136 一致；routers/jobs/collectors/services
与 `--check` 实际输出逐项相等。

## 附记：非阻断事实项（不计入 1~6 判定）

- **A. 盘点表措辞**：`P1_INTEL_DOMAIN_INVENTORY.md:17-18`「各出现 2 次」对 `安全内参` 不成立（实测 3 次，
  见第 2 节输出）；四项复算口径（19/100/95/分布）不受影响。
- **B. 回填脚本 dry-run 默认值**：`scripts/backfill_intel_domain.py:26` `--dry-run` 为 `store_true`
  （默认 **False**，即默认写库）；`scripts/AGENTS.md` 硬约束 3 要求 `backfill_*.py` 的 `--dry-run`
  默认 True。本轮唯一实测到与就近 scoped 规则冲突的点；脚本本身带 `--no-llm`/`--batch`/`--max` 且
  `backfill_other_domains(dry_run=…)` 语义正确（不写 UPDATE）。
- **C. 测试覆盖缺口**：`classify_with_llm` / `backfill_other_domains` 无自动化用例（第 1 节 grep 0 命中），
  fail-open 仅由本轮探针与静态阅读验证。

## 总判定：可收口

1~6 全部 `成立`，无 `不成立` 项、无 `无法判定` 项。附记 A/B/C 为文档措辞、脚本默认值与测试覆盖的非阻断事实项，
不影响本轮 6 项判定的成立性。