# B-R0 复核报告（v0.9.0 整改计划 · 止血七项）

- 复核对象：R0 批次「止血八项」中的七项（A-2 owner 侧操作不在范围）
- 复核基线：工作区未提交改动（`git status` 显示 19 个 tracked 修改 + 1 个新测试文件未跟踪）
- 复核方式：仅凭仓库文件原文 + 本地只读复跑（pytest / yaml / sqlite3 -readonly / 审计钩子 / git diff），不引用设计说明结论
- 复核日期：2026-12-06

复跑命令（汇总）：
```
.venv/bin/python3 -m pytest backend/tests/test_t1_trigger.py backend/tests/test_health_query_service.py \
  backend/tests/test_knowledge_intake_tick.py backend/tests/test_intel_domain.py \
  backend/tests/test_ai_hub_provider_routing.py backend/tests/test_metric_registry.py \
  backend/tests/test_advice_auto_tick.py backend/tests/test_intel_extraction_job.py -q
# 实际输出：119 passed, 1 warning in 7.33s

.venv/bin/python3 -m ruff check <8 个 touched 文件>
# 实际输出：All checks passed!
```

---

## A-1 provider 路由 + 401 熔断 — **成立**

证据：
- `backend/services/ai_hub/service.py`
  - :62-64 `EVAL_SUPPORTED_PROVIDERS = {"sensenova","agnes","openai","qwen","ollama"}`；:59-61 注释明确「不再回退到 sensenova 端点（否则拿 A 家 key 打 B 家域名）」。
  - :85-92 `_base_url(provider)` 按 provider 取配置 base_url，兜底也只取该 provider。
  - :300-301 `p = provider or _resolve_provider()`；`key = _resolve_api_key(p)` —— key 与 provider 绑定。
  - :310-314 不支持的 provider 直接 `provider_unsupported`（不出站）。
  - :315-320 熔断态 `_auth_blocked(p)` → 返回 `auth_circuit_open`，**在调用 `_call_*` 之前 return**（无出站）。
  - :331-333 仅 `_is_auth_error`（httpx.HTTPStatusError 且 status in (401,403)，:225-230）才 `_note_auth_failure`。
  - :235-246 `AUTH_FAIL_THRESHOLD=3`（:66），第 3 次失败 `_auth_open_until = now+600s`；:315 第 4 次命中熔断。
  - :456-478 `_call_sensenova_eval` 用 `self._base_url(provider)` + `Authorization: Bearer {key}`（key 即该 provider 的 key），出站前过 `check_credential_egress(base_url)`。
- 测试 `backend/tests/test_ai_hub_provider_routing.py`（未跟踪新文件，7 个用例全过）：
  - `test_evaluate_routes_agnes_to_agnes_endpoint`：断言 url 以 `https://apihub.agnes-ai.com` 开头、**不含** `token.sensenova.cn`、model=`agnes-3.0-flash`、auth=`Bearer sk-agnes`。
  - `test_auth_circuit_opens_after_three_consecutive_401`：3 次 401 后第 4 次返回 `auth_circuit_open` 且 `calls["n"] == 3`（第 4 次不再触达 provider）。

结论：agnes key 不会打到 sensenova 域名；401/403 连续 3 次熔断、第 4 次不出站。**成立**。

---

## A-3 CI YAML 解析 + 内嵌脚本 compile — **成立**

证据：
- `python3 -c "yaml.safe_load(open('.github/workflows/ci.yml').read())"` → 成功，jobs = `{test, backend, frontend, weekly-m2-verify}`。
- 内嵌 Python 位于 `weekly-m2-verify` 的 `Dependency vulnerability audit` 步骤（pip-audit JSON 解析）。**以 yaml 解析后的 run 字符串**提取该块：
  - 首行 `repr` = `'import json, sys'`（YAML `|` 块标量已剥离文件侧缩进，执行时是顶格合法 Python）。
  - `compile(code, "<x>", "exec")` → OK。
  - 实际 `python3 -c code`（喂样本 JSON）→ `rc=0`，stdout `packages: 1, vulnerable: 0, total: 0`。
- 文件内缩进统一（`run: |` 块内容统一 10 空格，无顶格行），不触发历史 ScannerError。

关键注意事项（复现陷阱）：若从**原始文件字节**按行号切出该块（保留 YAML 块缩进），得到的字符串带 10 空格前导，`compile()` 会报 `IndentationError: unexpected indent`，且 `python3 -c` 仅在 py3.13+ 可疑地容忍——但这是**错误提取方式**，并非 CI 实际执行形态。CI 锁定 `python-version: "3.14"`，经 yaml 解析后的 run 字符串为顶格代码，行为与版本无关。

附带观察（非 A-3 断言范围，但同 commit 内出现，供 owner 知悉）：
- `git diff .github/workflows/ci.yml` 除修正上述缩进外，**同时删除了 `- name: Agent assets lint ... run: python scripts/harness_analyze.py --check` 这一步**（原 HEAD:110-111）。
- 该删除有意为之并已在 `.pre-commit-config.yaml`（注释「由 CI 移入 pre-commit，.agents/ 被 .gitignore 忽略，CI 跑必红」）与 `AGENTS.md`（同类改写）中同步说明；`.agents/skills` 确被 `.gitignore:50` 的 `.*/` 忽略（`git check-ignore .agents/skills` 命中）。
- 影响：该 lint 门从「CI 强制」降为「pre-commit（可 `--no-verify` 绕过）」。属**覆盖度收缩**，但不违反 A-3 的解析/编译断言，故不影响本条结论；建议 owner 明确知晓并在整改计划中单列。

结论：yaml.safe_load 可解析、内嵌脚本可 compile 且可执行、缩进统一。**成立**。

---

## A-4 CI 依赖 mcp 上界 + 锁文件未重生成 — **成立**

证据：
- `backend/requirements.txt`：
  - :22 `fastapi-mcp>=0.4.0,<0.5`
  - :26 `mcp>=1.12,<2`
  - :23-25 注释说明「fastapi-mcp 0.4.0 声明 mcp>=1.12（无上界），但 mcp 2.x 改变…」，与该上界口径一致。
- 锁文件：`backend/requirements.lock` 存在，mtime `8月 19 10:42`（早于本批），`git status --porcelain | grep -i lock` 无输出 → **未被重新生成/未纳入本批改动**，符合「不采纳新锁」决策。

结论：mcp 有 `<2` 上界；lock 未重生成。**成立**。

---

## A-5 分类器正则（ASCII 词边界 / 无误配）— **成立**

证据：
- `backend/services/intel_domain_service.py` 的 `TITLE_RULES` / `SOURCE_FAMILY_RULES` 经程序遍历：**无任何 pattern 含 `\b`**（脚本 `if r'\b' in rx.pattern` 未命中）；改用 `(?<![A-Za-z])…(?![A-Za-z])` 一类的 ASCII lookaround。
- 关键规则未误用 `re.I` 放大误配：TI 规则无 `re.I`；VU 规则虽 `re.I` 但对 CVE/RCE/CNVD/CNNVD 用 lookaround 限定。
- 经验证（真实编译 pattern 跑串）：
  - `http request smuggling` → 不命中 TI（修复前误配 TTP）。
  - `resource exhaustion` → 不命中 RCE（`resource` 非 `rce`）。
  - `social engineering` → 不命中 SOC（`social` 非 `soc`）。
  - `APT组织发起攻击`（CJK 紧邻）→ 命中 TI（`\b` 对 CJK 无效处由 lookaround 兜住）。
- `.venv/bin/python3 -m pytest backend/tests/test_intel_domain.py -q` → 通过（含新增用例）。

结论：使用 ASCII lookaround 而非 `\b`，未用 `re.I` 造成误配。**成立**。

---

## A-6 自证循环加闸 + 0.6→0.9 — **成立**（附 1 处非阻塞文档漂移）

证据：
- 发布闸：`backend/services/knowledge_intake_service.py`
  - :488-493 `if not publish: continue` 后 `if not _source_is_security(anchor_hotspot_id): stats["skipped_non_security"] += 1; continue`，仅安全来源进入 `svc.publish(...)`（:494-497）。
  - :402-414 `_source_is_security` → `hotspot.category in _SECURITY_CATEGORIES`；:399 `_SECURITY_CATEGORIES = (Category.SECURITY, Category.AI_SECURITY)`；无锚点/查不到一律 False（保守留 draft）。
  - :444 `stats` 初始化含 `"skipped_non_security": 0`。
- 阈值三处口径（默认 0.9）：
  - `backend/scheduler/jobs/maintenance.py:84` `_INTEL_AUTO_CONFIRM_DEFAULT = 0.9`；消费点 :128（intel_extraction_job）与 :271（backlog sweep）均读 `_intel_auto_confirm_conf()`（:99-111）。
  - `scripts/backfill_intel_extraction.py:29` `_AUTO_CONFIRM_DEFAULT = 0.9`；消费点 :79 读 `_auto_confirm_conf()`（:35-41）。
  - 功能默认值三处均为 0.9，env `HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 仍可覆盖。
- 测试：`test_knowledge_intake_tick` / `test_advice_auto_tick` / `test_intel_extraction_job` 全过（含于 119 passed）。

未覆盖缺口（非阻塞，文档漂移）：
- `scripts/backfill_intel_extraction.py:6` docstring 仍写「与 job 相同的置信门槛…默认 **0.6**」，与代码实际默认 0.9（:29）不符。功能无误，仅注释陈述过期，建议顺手修正以免后续误读。

结论：publish 前类目闸生效、非安全来源计入 `skipped_non_security` 并留 draft；自动确认阈值实际代码三处均 0.9。**成立**（仅 backfill 顶部 docstring 残留 0.6 陈述）。

---

## A-7 测试密闭（禁 pi 子进程出网）+ patch 类级 — **成立**（附 1 处非阻塞观察）

证据：
- `backend/tests/conftest.py:366-385` autouse fixture `_disable_pi_transport_in_tests`：`monkeypatch.setattr(pi_transport, "run_pi_print", _blocked)`，`_blocked` 抛错；patch 模块属性（消费方按模块属性调用，全消费点生效）；需要真实/伪 pi 的用例在测试体内显式覆盖（fixture 先跑）。
- 20×复跑：`for i in $(seq 1 20); do pytest backend/tests/test_t1_trigger.py -q; done` → **20/20 = 16 passed**（循环计数 pass=20 fail=0，逐次 `16 passed`）。
- subprocess 出网自证（等价审计钩子）：`sys.addaudithook` 记录 `subprocess.Popen` → 多次运行均 `POPEN 0`。pi 通道走子进程，钩子能计数子进程创建，确为 0。
- patch 层级：`test_ai_hub_provider_routing.py:29-42` 的 fixture 对方法 `available/_cache_get/_cache_set/_record` 用 `svc_cls = type(svc_mod.ai_service)` 的**类级** patch；`_call_sensenova_eval` 亦 `type(...)` 类级 patch（:157/:184）。仅 `_auth_fail`/`_auth_open_until` 为 dict 数据属性按实例 set，monkeypatch 会还原原对象，不存在 bound-method 写回实例遮蔽后续测试的残留问题。

未覆盖缺口（非阻塞观察，属既有 T01 层面，非本批子进程命题）：
- 审计钩子同时记录到外部 `socket.connect` **尝试**：每次运行稳定 8（loopback ollama:11434）+ 8×6 远端主机（`104.18.19.62/.18.62`、`180.184.249.196`、`8.152.159.24`、`8.140.217.18`、`199.96.58.15`）。调用栈定位：`test_t1_trigger.py:170 → t1_raw_to_refine.py:300 _score_with_llm → llm_service.score → ai_hub`。
- 这些尝试被 conftest 既有 T01 socket 审计钩子拦截（非 loopback 即抛 AssertionError），随后被 `_score_with_llm` 的 `except Exception: pass`（t1_raw_to_refine.py:314-316）吞掉降级为 DB 分。即：**pi 子进程出网 = 0（已堵死）**，但 ai_hub 直连 provider 的 TCP 连接**尝试**（及 DNS 解析）仍会发生、再被兜底拒绝。不影响 A-7 的字面断言（无 subprocess.Popen 出网），但「密闭=零网络活动」不成立，属既有行为。

结论：autouse fixture 已禁 pi 子进程出网；20/20 均 16 passed；subprocess.Popen 计数为 0；provider_routing 的 patch 为类级。**成立**。

---

## A-8 COLLECT 24h 口径 — **成立**

证据：
- `backend/services/health_query_service.py:184-202` `collect_stats_24h`：**不再查 `duration_ms`**，改 `AVG(CASE WHEN finished_at IS NOT NULL AND finished_at != '' THEN (julianday(finished_at)-julianday(started_at))*86400000.0 END)`，未完成 run 不计；`round(row["avg_dur"])`（四舍五入，:201-202），`WHERE started_at >= ?`（cutoff = `now(utc)-24h` ISO）。
- 生产温库结构：`sqlite3 -readonly backend/hotspot-warm.db "PRAGMA table_info(collection_runs);"` → 列含 `started_at TEXT NOT NULL`、`finished_at TEXT`、`status`、`fallback_count` 等，**确认无 `duration_ms` 列**（旧 `AVG(duration_ms)` 必抛错被吞成 0）。
- 测试温库 schema 对齐：`backend/tests/test_health_query_service.py:21-40` `CREATE TABLE ... collection_runs(... started_at TEXT NOT NULL, finished_at TEXT ...)`，**无 `duration_ms` 列**；`_insert_run` 用 `started + timedelta(ms=duration_ms)` 派生 `finished_at` 写库（:33-40）。
- 只读复算（与 service 同式，cutoff 用 Python 同款 UTC ISO 对齐字符串比较）：
  ```
  cutoff=2026-12-04T17:23:25.288438+00:00
  n=380  ok=380  avg_dur≈1168.74ms  rounded=1169
  ```
  得到非零均值（1169ms），证明修复后口径可用真实库复算且与 service 公式一致（旧实现会因缺列报错 → 面板恒 0）。

结论：`collect_stats_24h` 改用 `finished_at - started_at` 计算并四舍五入；测试 schema 与生产一致（无 `duration_ms`）；面板值可只读 SQL 复算一致。**成立**。

---

## 总判定

**R0 可收口。**

七项命题逐条结论：
| 项 | 结论 |
|---|---|
| A-1 provider 路由 + 401 熔断 | 成立 |
| A-3 CI YAML 解析 + 内嵌 compile | 成立 |
| A-4 mcp `<2` 上界 + lock 未重生成 | 成立 |
| A-5 分类器 ASCII 词边界 | 成立 |
| A-6 自证循环加闸 + 0.9 | 成立（仅 backfill 顶部 docstring 残留 0.6 陈述） |
| A-7 测试密闭 + patch 类级 | 成立（附：ai_hub 直连尝试仍在，被 T01 兜底拦截，属既有） |
| A-8 COLLECT 24h 口径 | 成立 |

无功能性阻塞项。以下为**非阻塞**待跟进（不影响收口，建议记录/顺手修）：
1. `scripts/backfill_intel_extraction.py:6` docstring 仍写「默认 0.6」，实际代码默认 0.9（:29）——文档漂移。
2. 本批 `ci.yml` 除 A-3 缩进修正外，**一并将 `harness_analyze.py --check` 从 CI 移入 pre-commit**（已在 `.pre-commit-config.yaml`/`AGENTS.md` 同步说明，`.agents/` 确被 gitignore）。属覆盖度收缩（pre-commit 可 `--no-verify` 绕过），超出 A-3 字面范围，请 owner 明确认可。
3. A-7：`test_t1_trigger` 运行期存在到真实 provider 的 socket.connect **尝试**（8 次×6 主机），被 conftest 既有 T01 钩子拦截并降级；pi 子进程出网确为 0，但「完全无出网尝试」不成立（既有行为，非本批引入）。