# F5 独立复核 — 全站审计报告 2026-12-05

- **复核日期**： 2026-12-05
- **复核对象**： 仓库 @ `f239c26b`（main）+ 未跟踪文件 `docs/audit/FULLSITE_AUDIT_2026-12-05.md`（597 行）与 `docs/audit/FULLSITE_AUDIT_2026-12-05_WALKTHROUGH.md`（224 行）
- **复核方式**： 无上下文只读复现——只凭仓库原文逐条重跑报告给出的命令（sqlite3 -readonly 单条 SELECT、只读 Python 脚本、gh 只读、允许的两条 pytest），全部结论仅三态。

---

## 必查项逐条结论

### 1. P0-1（ai_hub provider 路由 + DB 数字）→ **成立**

报告主张： gate_detect/evaluate 按 `_resolve_provider()` 取 provider 与 key，但非 ollama 分支一律调 `_call_sensenova_*`，后者把 base_url/model 写死为 `"sensenova"`（约 :385/:420）；近 7 天 gate_detect 3,497 次 / 失败 3,490 / 401 计 1,838 次。

复现与输出：
- 代码： `backend/services/ai_hub/service.py` 行 259–260（evaluate 取 `p`/`key`）、行 314/328（gate_detect 取 `p`/`key`）、行 270–275 与 333–335（`if p == "ollama" … else _call_sensenova_*`）、行 385 `base_url = self._base_url("sensenova")`、行 418–426 `_call_sensenova_detect` 同样写死（`self._base_url("sensenova")` 在 **:421**，报告写 :420，偏 1 行，±5 行容差内）。
- `sqlite3 -readonly backend/hotspot.db "select count(*), sum(case when ok=0 then 1 else 0 end) from llm_usage_log where task='gate_detect' and occurred_at >= datetime('now','-7 days');"` → **`3497|3490`**（精确）。
- 401 复算（按实际 error 文本）→ **`1838`**（精确）。注： 我第一次用报告简写 `401 Unauthorized for url https://token.sensenova.cn` LIKE 未命中（0 条），实际文本是 `HTTPStatusError: Client error '401 Unauthorized' for url 'https://token.sensenova.cn/v1/ch…`；按文本分组 401=1,838 / rate_limited=1,472 / 429=180。
- `settings` 表： `llm.default_provider|"agnes"`（精确证实「默认已切 Agnes」；`config/llm.yaml` 本身仍是 `default_provider: pi`，报告口径「settings.kv 覆盖」正确）。

### 2. P0-2（CI 停摆）→ **成立**

- `.venv/bin/python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))"` → **`yaml.scanner.ScannerError … line 241, column 1`**（精确）。
- `sed -n '236,247p'` → 240 行 `echo "$AUDIT_OUT" | python3 -c "` 之后 `import json, sys` **顶格**（精确）。
- `git log -1 … -L240,245:.github/workflows/ci.yml` → **`32895a4c 2026-08-30 chore(security): 依赖漏洞清零 … weekly 全环境 pip-audit`**（精确）。
- `gh run list --limit 300 …` → **`{"failure":77,"success":3}`**（精确，共 80 次）。
- 附加： 最后一次成功 run 我独立查得 **`32212036147 2026-08-19T03:24:35Z`**（与 F-22 逐字一致）；「97 天」自 08-30 引入提交起算自洽。

### 3. P0-3（分类器正则 / threat_intel 假标签）→ **主结论成立；两个次级数字一漂一无法判定**

- 代码： `backend/services/intel_domain_service.py` **83–85 行** = TI 正则，含 `TTP`、带 `re.I`、无 `\b` 词边界（精确命中行号；`h+t+t+p` 子串 "ttp" 被 `TTP`+re.I 命中，机理证实）。
- `select intel_domain, count(*) from hotspots group by 1` → **`threat_intel|1015`**（精确）。
- 「含 http 且无真威胁词」： 报告 659 条（64.9%）。我用 TI 词表（83–85 行）去掉 TTP 作为「真威胁词」近似复算： **629 条（62.0%）**，差异 4.5% < 20% → 成立；仅「无真威胁词」口径为 957 条（94.3%），可见报告的 659 依赖其自有词清单定义（报告未列出该清单全文）。
- **无法判定**： 报告称「`TTP` 复算 3,960 次居首」。我以三种口径均未复现： threat_intel 内命中行数 665 / 全库命中行数 6,624 / findall 总次数（threat_intel 1,180 / 全库 17,469）。缺口： 报告未给出 3,960 的统计口径（该数字非 P0-3 结论的承重证据）。

### 4. P1-1（知识库摘要桩）→ **成立**

`find llm-wiki-2.0/items -name '*.md' | wc -l` → **5,056**（精确）；Python 复算 → **median=574.0、lt1k=4,507（89.1%）、total=3,931,898B≈3.9MB**（三项全部精确）。

### 5. P1-10（COLLECT 24h 恒 0）→ **成立**

`backend/services/health_query_service.py` 184–189 行 SELECT 含 `AVG(duration_ms)`、197 行 `except → logger.warning`（精确）；温库 `collection_runs` 实际列为 `id category started_at finished_at status item_count fallback_count error_msg`（**无 duration_ms**）→ 行数 **48,051**（精确）。

### 6. P1-11（单测经 pi 真实出网）→ **成立（且以失败态复现机制）**

- `.venv/bin/python -m pytest backend/tests/test_t1_trigger.py … -q` → **`16 passed … in 21.62s`**（16 用例确认，精确）。
- 单测独跑 `test_score_fallback_when_ai_scores_empty` → **`1 failed … in 3.31s`**（我这次恰复现失败侧）。
- 临时库 `pytest-of-duke/pytest-273/test_score_fallback_when_ai_sc0/test_t1_trigger.db`（sqlite3 -readonly）：
  - `select provider,task,ok,count(*),avg(latency_ms) …` → **`pi|score|1|1|2664.19`** —— 单测经 pi 真实出网调模型，取证方法可复现；
  - `ai_scores` → **`no-score|0.5|llm_service`** —— 模型返回 0.5 → 断言 `score==0.0` 失败 → 测试失败，与报告「通过只因模型恰好返回 0.0」的机制描述互证（报告取证为 pytest-271 / 0.0 / 通过，我此次为 pytest-273 / 0.5 / 失败，同一机制）。
- 代码佐证： `backend/tests/conftest.py:149-158`（T01 守卫仅挂钩本进程 `socket.connect`）、`backend/services/triggers/t1_raw_to_refine.py:298-303`（`asyncio.run(llm_service.score(...))`）均精确命中。「模块级 13 次 2 败」未重跑 13 次验证（单次即复现失败态，判成立）。

### 7. 附录 A（生产指纹）→ **成立**

- `dev_data/audit_20261205/evidence/prod_manifest_{before,after}.json` 存在（before taken_at **2026-12-05 12:08:54**，与报告一致）。
- 我对磁盘现算 sha256 并与 manifest 比对： `.env` `bd59b7cbc491ed71…`、`backend/proxy_config.json` `604ffd583c9c2adb…` **两份一致且与当前磁盘一致**；`backend/hotspot.db` 前缀 `ae440b34`、warm `1b736d5b` 两份 manifest 一致（与报告附录 A 前缀一致）。
- after manifest `dirs.modified_since_snapshot` = **全部 0**（llm-wiki-2.0 / workspace / data / backend/config / backend/data / knowledge）。
- 附加验证 `python scripts/generate_meta.py --check` → **OK（56/19/92/147/72，AGENTS 7/7，版本一致）**，与附录 A 门禁基线一致。

### 8. §5 行号引用抽查（5 处指定类型 + 顺带 5 处 = 10 处）

| 引用 | 实测 | 结论 |
|---|---|---|
| `maintenance.py:864` | 864 行 = `[sys.executable, str(script), "--dry-run", "--json"]` | 成立（精确） |
| `item_builder.py:143` | 143 行 = `item_id = f"{self.name}_{source['name']}_{url_hash[:12]}"` | 成立（精确） |
| `frontend/src/shell/MenuNav.tsx:63` | 63 行 = `shouldShowSubTabs = … && pathname !== '/'` | 成立（精确） |
| `token_auth_middleware.py:59-61` | 59 `expected = os.getenv(API_TOKEN_ENV,"")` / 60 `if not expected: return await call_next` | 成立（精确） |
| `SettingsDashboard.tsx:67-89` | 67–89 正好覆盖「为什么需要这张仪表盘」整节 | 成立 |
| （顺带）`intel_domain_service.py:83-85` / `health_query_service.py:183-197` / `conftest.py:149-158` / `t1_raw_to_refine.py:298-303` | 均精确 | 成立 |
| （顺带）`ai_hub/service.py:420` | 实际 :421 | 成立（偏 1 行，容差内） |

### 9. 一致性抽查 → **成立**

- §3 走查表数据行 = **36**（与标题「36 页」一致）。
- §7 批次 A–D 共 **29 项**（A8/B7/C8/D6），逐条目检验收列均为可数断言（`≥6 passed`、`= 0`、`<20%`、`36/36` 等）；仅 D-2「不再白壳」后半句偏定性，但同格前半「乱序竞态用例通过」可数，不构成违例。
- 附录 C = **11 项未证实**，如实列出（含「其他单测是否出网未穷举」「900px 档未目视」「3,960 同类的运行态缺口」等），与 §2.2 诚实披露互相印证。

---

## 你独立算出的数字 vs 报告数字

| 数字 | 报告 | 我复算 | 判定 |
|---|---|---|---|
| gate_detect 7 天总数 / 失败 | 3,497 / 3,490 | 3,497 / 3,490 | 精确 |
| 401 次数 | 1,838 | 1,838 | 精确 |
| CI 运行 成功/失败 | 3 / 77 | 3 / 77 | 精确 |
| 引入提交 / 最后成功 | 32895a4c 08-30 / #32212036147 08-19 | 同 | 精确 |
| threat_intel 条数 | 1,015 | 1,015 | 精确 |
| 无真威胁词+含 http | 659（64.9%） | 629（62.0%，口径近似） | 量级一致（差 4.5%） |
| TTP 命中 3,960 | 3,960 | 665/6,624/1,180/17,469 均不匹配 | 无法判定（口径缺口） |
| wiki items / 中位 / <1KB | 5,056 / 574 / 89.1% | 5,056 / 574.0 / 89.1%（4,507） | 精确 |
| warm collection_runs 行数 | 48,051 | 48,051 | 精确 |
| test_t1_trigger 用例数 | 16 | 16 passed | 精确 |
| generate_meta 基线 | OK 56/19/92/147/72 | OK 同 | 精确 |

## 抽查的 5 处行号引用结论

5 处指定抽查（maintenance.py:864 / item_builder.py:143 / MenuNav.tsx:63 / token_auth_middleware.py:59-61 / SettingsDashboard.tsx:67-89）**全部成立**，其中 4 处逐字精确、1 处区间精确；加顺带 5 处共 10 处，9 处精确、1 处偏 1 行。

## 总判定

**报告可信度： 成立。** 9 项必查中 8 项的命令、行号、数字全部精确复现（含 5 项零漂移的精确命中），P1-11 以失败态复现了报告描述的出网机制与取证路径；唯一不能复现的是 P0-3 的次级数字「3,960 次」（主结论不受影响）。

**需报告侧修正/补充清单**：
1. P0-3「`TTP` 复算 3,960 次居首」——注明统计口径或更正（复核者以行数/findall/域内三口径均得不同值）。
2. P0-3「659 条（64.9%）」——附录应列出「真威胁词」清单定义（按 TI 词表减 TTP 近似复算为 629 条 / 62.0%，差异可接受但口径需固化）。
3. `ai_hub/service.py:420` 应为 `:421`（1 行偏移，顺手更正即可，不影响结论）。

复核过程零写入： 未修改/创建/删除任何仓库文件，未执行任何 git 写操作，未启动服务，DB 全程 `sqlite3 -readonly` 单条 SELECT（或 `mode=ro` URI 只读连接），未读取或打印任何密钥值（.env 仅计算哈希）。

---

**报告侧回改记录（主会话，2026-12-05）**：上述 3 条已全部回改 —— ① 正文移除「3,960 次」改用复核口径（threat_intel 内 665 行 / 全库 6,624 行）并固化口径缺口进附录 C 第 12 条；② P0-3 的 659 条加口径注记（F5 近似复算 629 条 / 62.0%）；③ `service.py:420` → `:421`。
