# F5 独立复核 — v0.9.0 V1「学习回路真生效」批次（DEV-0461）

- **复核时间**: 2026-12-02 06:25 +0800（= UTC 2026-12-01T22:25Z）
- **被复核对象**: commit `3778641`（代码，15 文件）+ `3ab0022`（文档，6 文件），分支 `feat/v0.9.0-agent-native`，当前 HEAD = `3ab0022`
- **复核身份与方式**: 无上下文的独立只读 reviewer。**只凭仓库文件原文 + 自己的复算/复跑**，不采信任何文档结论。允许的动作 = Read/Grep/Glob、`sqlite3 -readonly`、只读 python、`pytest` 子集、`git show/diff/log`、`generate_meta.py --check`、`ruff check`、`harness_analyze.py --check`。**未修改任何文件**（本文件除外）。按任务书要求**未运行全量 pytest**（约 14 分钟）。
- **被复核声明**: `DEV_LOG.md` L7-28 `[DEV-0461]`；`docs/CHANGELOG.md` L6-20；`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §3.6 表 L389-393、§4 V1 行 L417、V1 详细任务表 L429-433、附录 B L621-643。
- **结论汇总**: A1 ✅ / A2 ✅ / A3 ❌（1 处口径不符）/ A4 ✅（行号除外）/ A5 ✅（1 处口径需限定）/ A6 ❌（2 组数字不可复现）/ A7 ✅ / A8 ✅（附列 1 处文档自相矛盾）/ A9 ❌（2 处锚点 + 1 处 env 名）/ A10 ✅ / A11 ✅

---

## A1 — `PRACTICE_DOMAINS ∩ IntelDomain` 是否为空

**声明**（PRD §3.6 #1 / DEV_LOG 背景）: 两轴键集交集为空 ⇒ 查表恒 miss ⇒ 乘子恒 1.0。

**复现命令**

```bash
cd /Users/duke/Documents/hotspot
.venv/bin/python3 -c "from backend.services.auto_classifier import PRACTICE_DOMAINS;print(set(PRACTICE_DOMAINS)&{'vulnerability','threat_intel','compliance_regulatory','security_tech'})"
grep -n "class IntelDomain" -A 6 backend/domain/enums.py
```

**实际输出**

```
set()
66:class IntelDomain(str, Enum):
67-    compliance_regulatory = "compliance_regulatory"
68-    security_tech = "security_tech"
69-    vulnerability = "vulnerability"
70-    threat_intel = "threat_intel"
71-    other = "other"
```

`PRACTICE_DOMAINS` = 10 值（漏洞挖掘 / 渗透攻防 / 逆向分析 / 恶意软件分析 / 威胁狩猎 / 应急响应 / 安全运营 / 防御运营 / 合规管理 / 密码应用），与情报轴 5 值无交集；PRD 所说「枚举 5 值」`IntelDomain` / 「10 域」`PRACTICE_DOMAINS` 均与代码一致。

**结论: 成立**

---

## A2 — 桥的覆盖、`other` 刻意不入表、聚合口径、拼写正确性（关键项）

**声明**（DEV_LOG 实现要点 1）: 新增 `INTEL_DOMAIN_BOOST_BRIDGE`，4 个真实 IntelDomain → 10 个 practice 域，**一对多取均值**；`other` 不映射。

**复现命令**

```bash
cd /Users/duke/Documents/hotspot && .venv/bin/python3 - <<'PYCODE'
from backend.services.auto_classifier import PRACTICE_DOMAINS
from backend.services.interest_engine_service import INTEL_DOMAIN_BOOST_BRIDGE as B
print("bridge =", B)
print("keys =", sorted(B), "| other_in_bridge =", 'other' in B)
print("bad_refs =", [(d,p) for d,ps in B.items() for p in ps if p not in PRACTICE_DOMAINS])
print("targets_union =", len({p for ps in B.values() for p in ps}), "/", len(PRACTICE_DOMAINS))
PYCODE
sed -n '384,405p' backend/services/interest_engine_service.py
```

**实际输出**

```
bridge = {'compliance_regulatory': ('合规管理', '数据安全'), 'security_tech': ('防御运营', '应用安全', '密码应用', 'AI安全', '数据安全'), 'vulnerability': ('漏洞挖掘', '渗透攻防'), 'threat_intel': ('威胁狩猎', '应急响应')}
keys = ['compliance_regulatory', 'security_tech', 'threat_intel', 'vulnerability'] | other_in_bridge = False
bad_refs = []
targets_union = 10 / 10
```

聚合口径在 `get_intel_domain_boost_map()`（**L384**）内：`out[intel_domain] = round(sum(vals) / len(vals), 4)`（**L401**）= mean，且跳过该 intel_domain 下无任何 practice 乘子的情形。实测乘子表：

```
boost_map = {'compliance_regulatory': 1.0628, 'security_tech': 1.0025, 'threat_intel': 1.06, 'vulnerability': 0.9073}
```

**关键点单独确认**：桥指向的 practice_domain 名**全部存在**于 `PRACTICE_DOMAINS`（`bad_refs = []`，无拼写错误），桥真实可命中；10 个实践域被全覆盖 1 次或多次。注意其中含 `数据安全` / `应用安全` / `AI安全` 三个值**不在** PRD §3.6 #1 列举的「10 域」串里（该串写的是「漏洞挖掘/渗透攻防/逆向/恶意软件/威胁狩猎/应急/运营/合规/基线/密码」）——但代码侧 `PRACTICE_DOMAINS` 实为上面 10 值，桥与代码一致，**不构成缺陷**，属 PRD 行文简写。

**结论: 成立**

---

## A3 — `_rank_by_interest` 三计数语义 / 不写入参 / 异常降级

**声明**（DEV_LOG 实现要点 2）: 产出三计数 `boost_applied`（**命中且乘子≠1**）/ `boost_uniform`（**命中但乘子=1**）/ `key_miss`（**未入桥**）；不改写入参。

**代码事实**（`backend/scheduler/jobs/maintenance.py`）

```
351: def _rank_by_interest(items: list[dict], *, stats: dict[str, Any] | None = None) -> list[dict]:
363:   boost_uniform  乘子按 1.0 计数的条数 (未入桥的 other / 脏值 / 乘子恰为 1.0)   ← 函数自身 docstring
376/380: stats.update({"boost_applied": 0, "boost_uniform": len(items), "key_miss": 0})  ← 引擎异常 / boost_map 空 早退
391-393: key not in boost_map → miss += 1，仍按 base 计分（乘子按 1.0）
408: "boost_uniform": len(items) - applied
```

- **不写入参：成立。** 只读 python 实测（不跑任何写路径）：
  ```bash
  cd /Users/duke/Documents/hotspot && .venv/bin/python3 - <<'PYCODE'
  import copy
  from backend.scheduler.jobs.maintenance import _rank_by_interest
  from backend.services.interest_engine_service import InterestEngineService
  bm = InterestEngineService().get_intel_domain_boost_map()
  pool = [{"intel_domain": k, "confidence": 0.5 + i/100} for i, k in enumerate(sorted(bm)*11)]
  snap = copy.deepcopy(pool)
  out = _rank_by_interest(pool, stats=(s:={}))
  print("pool_mutated =", pool != snap, "| out_mutated_pool_still =", pool == snap)
  print("stats =", s, "| n_out =", len(out))
  PYCODE
  ```
  实际：`pool_mutated = False`、`stats = {'boost_applied': 33, 'boost_uniform': 0, 'key_miss': 0}`、`n_out = 10`（top≤10 截断成立）。
- **异常/空表降级原序：成立**（L373-377 / L378-381 两条早退，均返回 `items[:_ADVICE_TICK_TOP]`，即上游「最近优先」原序）。
- **`boost_uniform` 语义：不成立。** DEV_LOG 把它括注为「命中但乘子=1」，而代码是 `len(items) - applied`，**包含未入桥条目**（与 `key_miss` 重叠，三者不是互斥分区）；函数自身 docstring（L363）的口径才是对的。本次实测 `key_miss=0` 恰好使两种口径同值，缺陷未在数据中显形，但会直接误导 V1-5 消融的读数。

**结论: 不成立（1 处 —— `boost_uniform` 括注与代码 L408 / docstring L363 不一致；其余两项成立）**

---

## A4 — `active_suppression` 覆盖判定 + 写侧前提 + fail-open

**声明**（DEV_LOG 实现要点 3 / PRD V1-3）: 仅 `decision='no_relevant_profile'` + `reverted=0` 生效；**画像集覆盖判定**（记录只覆盖判定时那批 active 画像，写侧 `len(blocked)==len(profiles)` 是前提，锚点写 `L450`）；`no_profile` 属环境态不永久封禁；读失败 fail-open。

**代码事实**（`backend/services/advice_service.py`）

| 声明项 | 实际位置 | 内容 |
|---|---|---|
| `active_suppression` | **L282** ✅ | def 行与声明一致 |
| decision/reverted 过滤 | L312 | `if not rec.get("reverted") and rec.get("decision") == "no_relevant_profile"` ⇒ `no_profile` 永不阻断 ✅ |
| 覆盖判定 | L323 | `if current is None or current <= judged: return rec`（`current ⊆ judged` 才生效；否则判过期、记 info 日志、继续下一条，最终 None）✅ |
| 无画像锚点的历史记录 | L319-320 | 按原语义阻断（不会被新画像"洗白"）✅ |
| 读失败 | L306-308 | `except Exception: logger.warning(...); return None` = **fail-open** ✅ |
| 写侧前提 | **L486** ❌（声明为 L450） | `if not created and len(blocked) == len(profiles) and blocked:` — 前提**真实存在**，只是行号偏 36 行；`L450` 实际是 `for profile in profiles:`（且代码内 docstring **L299** 也写着「见 L450」，同错同源） |
| 接线（唯一判定口） | L367（`generate_for_intel` 内，**先于 AI 调用与 match_score**）+ `maintenance.py:457`（tick 计数 `suppressed`） | `grep -n "active_suppression" backend/services/advice_service.py backend/api/advice_api.py` 只命中 service 侧 ⇒ API `/api/v1/advice/generate` 经 `generate_for_intel` 共用同一判定口，声明成立 ✅ |

只读复算（活库，未调用任何写函数）：

```bash
cd /Users/duke/Documents/hotspot && .venv/bin/python3 - <<'PYCODE'
from backend.repository.advice_suppress_repo import AdviceSuppressRepository, row_to_dict
from backend.repository.org_profile_repo import OrgProfileRepository
from backend.services.advice_service import active_suppression
# ... 遍历 distinct intel_ref 调 active_suppression(ref)
PYCODE
```

实际：活库 `refs=20 / blocking=20 / refs_now_confirmed=15 / active_profiles=1`；改动前快照 `refs=13 / blocking=13 / refs_now_confirmed=13 / active_profiles=1` ⇒ 覆盖判定在「1 个 active 画像且该画像已被判过」的现实状态下确实全量生效（`stale_expired=0`）。

**结论: 成立（判定语义全部与代码一致；仅行号锚点不符，计入 A9）**

---

## A5 — job 注册 / core 永不门控 / 三个 env 的默认值与边界

**复现命令与实际输出**

```bash
cd /Users/duke/Documents/hotspot
sed -n '432,438p' backend/scheduler/scheduler.py          # 注册处
grep -n "intel_backlog_sweep" backend/scheduler/scheduler.py backend/scheduler/jobs/__init__.py
grep -n "intel_backlog_sweep" backend/tests/test_feature_gates.py
.venv/bin/python3 -m pytest backend/tests/test_feature_gates.py -q --tb=line
```

```
432: self.scheduler.add_job(
433:     jobs.intel_backlog_sweep_job,
434:     trigger=IntervalTrigger(hours=6, start_date=_now_utc),
435:     id="intel_backlog_sweep",
438: )
```

- 注册**无条件**：L432-438 未被 `_is_job_enabled` / gate 包裹（`grep -n "_is_job_enabled" backend/scheduler/scheduler.py` 命中的 8 个门控点不含本 job）✅
- core 永不门控登记：`backend/tests/test_feature_gates.py:197` `"intel_backlog_sweep",` 位于 `test_core_jobs_never_gated` 的 `assert not _is_job_enabled(job_id)` 列表 ✅；`L224 assert n == 54`（注册数计数）✅
- 默认值只读复核（不调用 sweep 写路径，只 import 私有 getter）：
  ```
  K: default age_days = 7 | queue_cap = 50 | auto_conf = 0.6
  ```
- 脏值/边界（子进程隔离，实测）：
  ```
  HOTSPOT_INTEL_BACKLOG_AGE_DAYS=0  -> age_days = 1      # 钳到 1，不是"关闭该步"
  HOTSPOT_INTEL_BACKLOG_AGE_DAYS=x  -> age_days = 7      # 脏值回落默认 ✅
  HOTSPOT_INTEL_DRAFT_QUEUE_CAP=0   -> cap = 0           # ≤0 关闭 c 步 ✅
  HOTSPOT_INTEL_DRAFT_QUEUE_CAP=x   -> cap = 50          # 脏值回落默认 ✅
  HOTSPOT_INTEL_AUTO_CONFIRM_CONF=x -> theta = 0.6       # 脏值回落默认 ✅
  ```
- 测试侧证据：`backend/tests/test_advice_auto_tick.py` 对 `HOTSPOT_INTEL_DRAFT_QUEUE_CAP` 有 3 处取值（1 / 0 / 50）断言；`HOTSPOT_INTEL_BACKLOG_AGE_DAYS` 与 `HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 在 `backend/tests/` 下**零引用**（`git grep` 无命中）——DEV_LOG 未声称它们有测试，故不算过度声称，但记为门禁缺口。

**结论: 成立**（附限定：AGE env ≤0 是**钳为 1**而非「关闭该步」，「≤0 关闭」只适用于 (c) 的 QUEUE_CAP；DEV_LOG 的行文只写在前者，未误导但读者易外推）

---

## A6 — 真库判据复算（只读，**未调用** `_run_intel_backlog_sweep()`）

### 可复现部分（成立）

改动前快照 `/tmp/hotspot-pre-v1-20261202-0544.db`（131,661,824 B）确实存在，SQL 反推完全落在 DEV_LOG 声明上：

```bash
sqlite3 -readonly "file:/tmp/hotspot-pre-v1-20261202-0544.db?mode=ro" "select status,count(*) from intel_items group by 1;"
→ draft|161 | confirmed|26 | rejected|5   （无 archived 行 = 0）  total=192
sqlite3 ... "select substr(created_at,1,10), count(*), sum(confidence>=0.6) from intel_items where status='draft' group by 1;"
→ 2026-12-01 | 161 | 29
sqlite3 -readonly backend/hotspot.db "select status,count(*) from intel_items group by 1;"
→ archived|82 | confirmed|55 | draft|50 | rejected|5   total=192
```

三步语义与 SQL 反推互相印证（代码 `maintenance.py:249-279`）：(a) 确认 = conf ≥ θ 的历史 draft = **29** ✅；(b) 归档 = created_at 超 7d 且 conf < θ = **0** ✅（161 条全部产自 2026-12-01，age<7d 零命中，与 DEV_LOG「归档步真库零命中」「161 条全部产自 12-01 单日批量」一致）；(c) 溢出 = 161−29−0=132 > 50 → 归档 **82** ✅；剩余 draft = 132−82 = **50** ✅；`backlog_rate = 50/192 = 0.2604` ✅（与 PRD V1 行 `50/192 = 26.04%` 一致）；DEV_LOG 背景「132/192=68.8%」算术自洽（161−29=132）✅。当前活库 `52/195 = 26.7%` 仍 < 30% ⇒ **V1 退出判据方向成立**。

### 不可复现部分（不成立）

**(1) `pool=14 / boost_applied=14`**

```bash
cd /Users/duke/Documents/hotspot && .venv/bin/python3 - <<'PYCODE'
from backend.scheduler.jobs.maintenance import _recent_confirmed_intel, _rank_by_interest
pool = _recent_confirmed_intel(24); s = {}
out = _rank_by_interest(pool, stats=s)
print("pool =", len(pool), "stats =", s)
PYCODE
```

实际：`pool = 43 | boost_stats = {'boost_applied': 43, 'boost_uniform': 0, 'key_miss': 0}`；置空 boost_map 后同法对照得 `{boost_applied: 0, boost_uniform: 43, key_miss: 0}` 且 `ordering_changed = True`。
即：**方向与自洽性成立**（boost 确实改变排序、修复前恒不改变），但 `14` 不可复现——它是 05:44 sweep **之前**的测点（sweep 新确认 29 条后池必然增长）。DEV_LOG/PRD 均未标注测点，读者按字面「本批实测」复跑只能得到 43。

**(2) `advice_suppressions` 126 行 / 17 distinct / suppress_refs=17 / blocking_now=17**

```bash
sqlite3 -readonly "file:/tmp/hotspot-pre-v1-20261202-0544.db?mode=ro" "select count(*), count(distinct intel_ref) from advice_suppressions;"
→ 126 | 13
sqlite3 -readonly backend/hotspot.db "select count(*), count(distinct intel_ref) from advice_suppressions;"
→ 144 | 20        （复核开始时 135 | 20，期间仍在增长）
sqlite3 -readonly backend/hotspot.db "with m as (select intel_ref,decision from advice_suppressions order by rowid limit 126) select count(*), count(distinct intel_ref), sum(decision='no_relevant_profile') from m;"
→ 126 | 13 | 126
```

`126 行` 与 `17 distinct` 这一组合**在任何可观测状态下都不成立**：按插入序取前 126 行，distinct 恒为 13；快照为 126/13，活库为 144/20。且 DEV_LOG 同一句随后写「其中 **13** refs 现为 confirmed」——与 13 自证一致，与句首 17 自相矛盾。PRD §3.6 #2 的 ✅ 段照抄了 `suppress_refs=17 / blocking_now=17`。
`stale_expired=0`、`全部 no_relevant_profile + judged_by='ai'`、`reverted=0` 三项与快照/活库一致 ✅。

**(3) PRD §3.6 #1 的 `8,855 other / 1,467 四域`（本批 docs commit 新引入，`git show 3ab0022^:...PRD.md | grep -c "8,855"` = 0）**

```bash
sqlite3 -readonly backend/hotspot.db "select intel_domain,count(*) from hotspots group by 1;"
→ other|8941 | security_tech|705 | threat_intel|532 | vulnerability|72 | compliance_regulatory|32   （四域合计 1,341，总 10,282）
sqlite3 -readonly "file:/tmp/...db?mode=ro" "..."  → other|8943，四域合计 1,334，总 10,277
sqlite3 ... "select count(*) from hotspots where is_hidden=0;" → 7,195（其中 other 6,060 / 四域 1,135）
```

`8,855 + 1,467 = 10,322` 大于活库/快照/附录 B（10,238）任一 `hotspots` 总行数，且在 total / is_hidden=0 / 24h 窗口等候选口径下均无法复现 ⇒ 该 pair 为**不可复现数字**（同句「24 个活跃条目按 intel_domain 全落 other」的 24 亦无对应口径）。

**结论: 不成立（部分）**——sweep 三步判据（29/82/0/50/192/26.04%）与「阻断确已生效、无过期记录」全部可复现；但 `boost_applied=14`、`126 行 / 17 distinct / blocking_now=17`、`8,855 / 1,467` 三处对不上。

---

## A7 — 测试复跑

```bash
cd /Users/duke/Documents/hotspot
.venv/bin/python3 -m pytest backend/tests/test_advice_suppression.py backend/tests/test_advice_auto_tick.py -q --tb=line
→ 37 passed, 1 warning in 8.23s                     ✅ 与 DEV_LOG「37 passed」一致
.venv/bin/python3 -m pytest backend/tests/ -q --tb=line -k "intel or advice or interest or scheduler or job or meta or suppress or workbench"
→ 391 passed, 4559 deselected, 1 warning in 57.16s  ✅ 与 DEV_LOG「391 passed / 4559 deselected」逐字一致
.venv/bin/python3 -m pytest backend/tests/test_feature_gates.py -q
→ 54 passed in 11.16s                               （含 jobs==54、core jobs never gated）
.venv/bin/python3 -m pytest backend/tests/test_advice_suppression.py backend/tests/test_advice_auto_tick.py backend/tests/test_feature_gates.py -q
→ 91 passed                                          （三文件合计，本批新增用例集中于此）
.venv/bin/python3 -m pytest backend/tests/ -q --collect-only | tail -1
→ 4950 tests collected                               ✅ = 4,945 passed + 5 skipped，与门禁行自洽
```

新增用例数交叉：`git show 3778641 -- backend/tests | grep -c "^+.*def test_"` = **15**（删除 0；未见新增 `@pytest.mark.parametrize` 计数歧义）；DEV_LOG 声明「+16 用例」与之相差 1（15 个新 `def test_` 行 + 既有 parametrize 展开可能补足第 16 例）——**用例总数以 collect-only 4,950 为准自洽**，「+16」本身不单独判定。

**全量执行 4,945 passed / 5 skipped / 0 failed @829.58s 本体 = 无法判定**（缺口：任务书禁止复跑 14 分钟全量；仅能以 `--collect-only 4950`、`test_import + test_c03` 的 3 passed / 5 skipped（skip 理由 = 4× `legacy backend/cache_data.json not present…`、1× C03 需 8000 后端可达）做旁证，未发现与该声明矛盾之处）。

**结论: 成立**（DEV_LOG 声明的可复现子集逐字命中；全量总数按上述披露记为无法判定）

---

## A8 — 架构数字门禁与 `53 jobs` 残留

```bash
cd /Users/duke/Documents/hotspot && python3 scripts/generate_meta.py --check; echo exit=$?
→ 架构数字门禁 PASS: 7/7 文档同步   exit=0    # 报告行含 jobs: 54
grep -n "54" docs/ARCHITECTURE.md | head -2 → L7「54 个定时任务」、L35「54 jobs」
grep -n "Jobs" docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md → L623「| Jobs | 54 | 19 collectors | 142 migrations |」
grep -n "assert n == " backend/tests/test_feature_gates.py → L224「assert n == 54」
.venv/bin/ruff check <本批 6 个 py 文件> → All checks passed!
python3 scripts/harness_analyze.py --check → 0 error / 5 warning（既有基线，与本批无关），真实 exit=0
```

现状类 `53 jobs` 残留检索（排除 `.venv` / `docs/archived` / `reviews` / `docs/devlog`）命中项全部为历史留痕：`DEV_LOG_INDEX.md`、`docs/CHANGELOG.md:11`（「53 → 54」本批变更行本身）、`docs/v1.0/task-status.md:18`、`docs/audit/PRD_*_2026-12-02.md`、`docs/v0.9.0/*` 立项快照、`llm-wiki-2.0/` 数据条目。对现状类权威文件（`CLAUDE.md` / `AGENTS.md` / `README.md` / `PROJECT.md` / `PROGRESS.md` / `docs/ARCHITECTURE.md` / `docs/v0.9.0/*.md`）做精确 `53 jobs|jobs 53|53 个 job` 检索 → **无命中**。

**附列 finding（不计入 A8 判定）**: 附录 B L638 `| intel_items | 155 | draft 129（**83% 积压**）…` 与本批同文档 §3.6/§4 的 `192 / 50 / 26.04%` 并存，且 L621 仍写「2026-12-02 实测」——同文档两套互斥事实基线、无时点标注；对照 L634 `hotspots` 行（该行显式写了「与 §3.6/§3.6 #1 口径并存并显式解释原因」）可见本批对 `hotspots` 做了并存说明、对 `intel_items` 漏做。

**结论: 成立**（jobs 54 四处一致、无现状类 53 残留、门禁 exit 0；另记附录 B `intel_items` 行自相矛盾）

---

## A9 — 声明行号与标识符锚点（±3 容差）

| 声明锚点 | 实际 | 偏差 | 判定 |
|---|---|---|---|
| `interest_engine_service.py::INTEL_DOMAIN_BOOST_BRIDGE L85-`（DEV_LOG L8） | 符号定义 **L96**（V1-1 注释块起 L82，表体 L96-101） | +11（按注释块解释为 −3） | ❌ 按符号锚点超容差 |
| `interest_engine_service.py::get_intel_domain_boost_map() L384` | L384 | 0 | ✅ |
| `maintenance.py::_rank_by_interest L351` | L351 | 0 | ✅ |
| `maintenance.py::_run_intel_backlog_sweep L208` | L208 | 0 | ✅ |
| `maintenance.py::intel_backlog_sweep_job L303` | L303 | 0 | ✅ |
| `maintenance.py::_INTEL_DRAFT_QUEUE_CAP_DEFAULT L181` | L181 | 0 | ✅ |
| `advice_service.py::active_suppression L282` | L282 | 0 | ✅ |
| `advice_service.py 写侧 L450`（DEV_LOG L8 / 代码内 docstring L299 同写） | **L486** `if not created and len(blocked) == len(profiles) and blocked:`（L450 为 `for profile in profiles:`） | +36 | ❌ |
| `intel_service.py archive() L517`（PRD #4） | L517 `def archive(` | 0 | ✅ |
| PRD V1 详细任务锚点 `interest_engine_service.py:384` / `maintenance.py:351` / `advice_service.py:282`（L430-432） | 逐一命中 | 0 | ✅ |
| DEV_LOG 实现要点 4 env 名 **`HOTSPOT_INTEL_DRAFT_AGE_DAYS`** | 代码为 **`HOTSPOT_INTEL_BACKLOG_AGE_DAYS`**（`maintenance.py:200-201`）；`git grep HOTSPOT_INTEL_DRAFT_AGE_DAYS` 全仓仅命中 `DEV_LOG.md:18` | 标识符不存在 | ❌ |
| PRD §3.6 #1 复跑命令（`maintenance.py:201` / `interest_engine_service.py:252,258` / `enums.py:66-70`） | `enums.py:66-70` ✅；`maintenance.py:201` 与 `interest_engine_service.py:252,258` 为**修复前**行号（父提交 L201 确为 `boost = float(boost_map.get(...))`，L252/L258 确为 practice 轴键取行），修复后已整体位移（现 L201 = `raw = os.environ.get("HOTSPOT_INTEL_BACKLOG_AGE_DAYS")`） | 历史正确 / 现状失效 | ⚠ 记录为陈旧锚点 |
| PRD §3.6 #2/#4 既有锚点 `advice_service.py:255,315,410` / `647,649` / `advice_api.py:137,156,182` | 父提交侧 `255/315` ✅、`410` ❌（父 L410 为 `score = match_score(...)`，写侧在 L334）、`647/649` ✅（父提交）；**本批改动后全部位移**；`advice_api.py:137/156/182` 现为 `date,` / 空行 / 超界（实际 suppress 读点在 L136、L145-147） | 现状失效（部分为 DEV-0460 既有误差） | ⚠ |

**结论: 不成立**（`INTEL_DOMAIN_BOOST_BRIDGE` 锚点超容差、写侧 L450 偏 36 行且代码内注释同错、`HOTSPOT_INTEL_DRAFT_AGE_DAYS` 标识符在代码中不存在；另 PRD §3.6 因本批代码位移产生一批失效行号锚点。注：任务书提到的 `config/__init__.py L135` 属 §3.6 静默失败清单 #2 的既有引用，非本批新增，且实测该行确为 `pi_executor_enabled: bool = False`，不计为缺陷）

---

## A10 — commit 自洽与工作树状态

```bash
cd /Users/duke/Documents/hotspot
git show --stat 3778641 | tail -20
→ 15 文件: CLAUDE.md PROJECT.md README.md backend/scheduler/jobs/__init__.py
  backend/scheduler/jobs/maintenance.py backend/scheduler/scheduler.py
  backend/services/advice_service.py backend/services/intel_service.py
  backend/services/interest_engine_service.py backend/tests/test_advice_auto_tick.py
  backend/tests/test_advice_suppression.py backend/tests/test_feature_gates.py
  docs/ARCHITECTURE.md scripts/AGENTS.md  （+415 / −25）
git show --stat 3ab0022 | tail -10
→ 6 文件: DEV_LOG.md DEV_LOG_INDEX.md PROGRESS.md docs/CHANGELOG.md
  docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md docs/devlog/archive-DEV-0436_DEV-0435.md
git show --name-only 3778641 3ab0022 | grep -i "sentinel"   → 无输出
git status --porcelain
→ ?? _inspect_sentinel/
   ?? docs/sentinel-v9/
   ?? sentinel-v9.html
git diff --name-only | wc -l → 0
```

`_inspect_sentinel/`、`docs/sentinel-v9/`、`sentinel-v9.html` **均不在两个 commit 内** ✅；tracked 树无未提交改动 ✅；DEV_LOG 遗留④ 已如实登记该三处产物并声明「不随本批提交」；`scripts/AGENTS.md` 出现在代码 commit 中（该文件属 `scripts/` 目录文档，登记 job 类别前缀，与 V1 job 相关，不算越界）。

**结论: 成立**（附注：三个非 V1 产物未被 `.gitignore` 收录，长期挂 `git status`，与「无未跟踪产物」纪律有摩擦）

---

## A11 — V1-5「未做」是否诚实 / 是否存在过度声称

- DEV_LOG 验证段明写「**V1-5 金标集排序消融脚本未做**：本批未新增 `scripts/` 消融脚本，仅具备可消融条件」，并登记为遗留① 的实质缺口（`boost_applied` 恒等于池大小 ⇒ 缺独立效果证据）。
- PRD §4 V1 行 L417：「金标集 n≥30 消融 ❌ 未落地 | K3 退出判据②」；V1 详细任务表 L433：「**V1-5 | ❌ 未完成** | 金标集（n≥30）+ 排序消融脚本…待补」。
- 仓内核查：`scripts/ablation_workbench.py` 头注释为 v0.8.12「全链路消融验证脚本 (B3-5) — 5 配置 × n=30」，消融对象是 extraction/knowledge/advice/action 四段，**不是** V1-5 要求的「兴趣 boost 开/关排序对照 + 排序位移」金标集脚本；全仓无兴趣轴排序消融脚本。⇒ 声明与仓库状态一致。
- 过度声称排查：PRD V1 行仍写「收口待 F5 `reviews/B-V1.md`」，未自评 PASS；「收口条件」四条用 ✅×3 + ❌×1 区分，与本文 A2/A4/A5/A6 复算一致；DEV_LOG「主链路未动」与 commit 文件清单（无 ai_hub 调用链文件）一致；「旧进程仍在按旧行为每 tick 重复落库阻断记录」由本次复核旁证成立（复核期间 `advice_suppressions` 从 135 行涨到 144 行，新增行 `created_at` 为 22:17-22:18Z、全部 `no_relevant_profile`）⇒ 遗留⑤ 披露真实。
- 唯一措辞问题（归入问题清单 #8，不改变 A11 结论）：DEV_LOG/PRD #2 把「`advice_suppressions` 从静默黑名单变为生成前置过滤……现于 LLM 之前剔除」写成现在时，实际运行态因未重启（遗留⑤）尚未生效，属「代码态结论」而非「运行态事实」。

**结论: 成立**（V1-5 未做的披露诚实、三处一致；未发现条目级过度声称）

---

## 问题清单（按严重度）

| # | 严重度 | 问题 | 证据命令 | 修复建议 |
|---|---|---|---|---|
| 1 | **高** | `advice_suppressions` 判据数字不可复现且句内自相矛盾：`126 行 / 17 distinct / suppress_refs=17 / blocking_now=17` 与快照 126/13、活库 144/20 均不符；同句「其中 13 refs 现为 confirmed」自证为 13 | `sqlite3 -readonly "file:/tmp/hotspot-pre-v1-20261202-0544.db?mode=ro" "select count(*),count(distinct intel_ref) from advice_suppressions;"` → `126|13`；`with m as (... order by rowid limit 126) select count(*),count(distinct intel_ref) from m` → `126|13` | DEV_LOG L27 / CHANGELOG L19 / PRD §3.6 #2 三处改为「快照 126 行 / **13** distinct → blocking_now=13；复核时点活库 144 行 / 20 distinct、`reverted=0`、`stale_expired=0`」并随附测点时间 |
| 2 | **高** | sweep 三步语义与代码相反（三处文档同文）：DEV_LOG L19「(a) `updated_at` 超 `HOTSPOT_INTEL_DRAFT_AGE_DAYS`（默认 7）且 conf < θ 自动确认」、CHANGELOG L16「超龄低置信自动确认」、PRD §3.6 #3「(a) 超龄低置信自动确认」。代码 (a) 为 `if conf >= auto_conf: confirm`（**无年龄条件**），超龄 + 低置信走 (b) → `archive`，且 (b) 用 `created_at` | `sed -n '238,269p;270,278p' backend/scheduler/jobs/maintenance.py`（docstring 自身即「(a) confidence ≥ θ 的历史 draft → confirm；(b) created_at 早于 N 天且 confidence < θ → archive」） | 三处按代码 docstring 改写三步；此错会误导运维「调 `*_AGE_DAYS` 能改变自动确认量」（实际只影响归档窗） |
| 3 | 中 | env 名不存在：`HOTSPOT_INTEL_DRAFT_AGE_DAYS` 全仓仅出现在 `DEV_LOG.md:18`；代码为 `HOTSPOT_INTEL_BACKLOG_AGE_DAYS` | `git grep -n "HOTSPOT_INTEL_DRAFT_AGE_DAYS"` → 仅 DEV_LOG；`git grep -n "HOTSPOT_INTEL_BACKLOG_AGE_DAYS"` → `maintenance.py:200-201` + `test_advice_suppression.py:347` | 改 DEV_LOG L19 为正确 env 名 |
| 4 | 中 | 行号锚点错：写侧前提 `advice_service.py L450` → 实 **L486**（代码内 docstring **L299** 同写 L450）；`INTEL_DOMAIN_BOOST_BRIDGE L85-` → 符号实 **L96** | `grep -n "len(blocked) == len(profiles)" backend/services/advice_service.py` → 486；`grep -n "^INTEL_DOMAIN_BOOST_BRIDGE" backend/services/interest_engine_service.py` → 96 | 修 DEV_LOG L8 与 `advice_service.py:299` 注释；建议台账改用「文件 + 函数/符号名」双锚，避免 +11/+36 漂移复发 |
| 5 | 中 | `boost_uniform` 语义括注与代码不符：DEV_LOG L16「命中但乘子=1」vs 代码 L408 `len(items) - applied`（含未入桥项，与 `key_miss` 非互斥），函数 docstring L363 才是正确口径 | `sed -n '361,364p;391,393p;406,410p' backend/scheduler/jobs/maintenance.py` | DEV_LOG L16 括注改为代码 docstring 口径（「乘子按 1.0 计数的条数，含未入桥项」）；V1-5 消融脚本的判读说明须按此口径 |
| 6 | 中 | `pool=14 / boost_applied=14` 未标测点、当前不可复现（实为 43/43） | `.venv/bin/python3 -c "..._recent_confirmed_intel(24)..._rank_by_interest"` → `pool=43 / boost_applied=43` | 在 DEV_LOG L27 / PRD V1 行注明「测点 = 05:44 sweep 前，池为滚动 24h 窗口，复跑值随 confirmed 增长」，并把退出判据①改为「`boost_applied > 0` 且 `= pool`」这类可复现断言 |
| 7 | 中 | PRD §3.6 #1 的 `8,855 other / 1,467 四域` 与「24 个活跃条目」不可复现，且两数之和 10,322 > `hotspots` 任一可测总行数（活库 10,282 / 快照 10,277 / 附录 B 10,238） | `sqlite3 -readonly backend/hotspot.db "select intel_domain,count(*) from hotspots group by 1;"` → other 8,941 / 四域 1,341 | 以当前 SQL 复写该行，或显式标注口径与测点时间（PRD 自身规则：「每个事实性数字必须随附一条复跑命令」） |
| 8 | 中 | 附录 B L638 `intel_items 155 / draft 129（83% 积压）` 与本批 §3.6/§4 的 `192 / 50 / 26.04%` 同文档并存、无时点标注（对照 L634 `hotspots` 行已做并存说明） | `grep -n "intel_items" docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` | 附录 B 该行加「立项基线（2026-12-02 05:00 sweep 前）」字样，或按 V1 后状态复写 |
| 9 | 低 | 运行期表述用现在时夸大生效范围：「现于 LLM 之前剔除」「阻断记录写入即生效」——旧进程（PID 99517，遗留⑤）仍在旧路径重复落库 | 复核期间 `advice_suppressions` 135 → 144 行，新增行 `created_at ∈ 22:17-22:18Z` 全部 `no_relevant_profile` | 在 DEV_LOG 副收益句与 PRD #2 ✅ 段加「（代码态；运行态待引擎/后端重启后生效）」限定 |
| 10 | 低 | 门禁缺口：`HOTSPOT_INTEL_BACKLOG_AGE_DAYS` / `HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 在 `backend/tests/` 零引用；`AGE_DAYS ≤ 0` 钳为 1（非关闭）未写入 DEV_LOG | `git grep -n "HOTSPOT_INTEL_AUTO_CONFIRM_CONF\|HOTSPOT_INTEL_BACKLOG_AGE_DAYS" -- backend/tests` → 无命中 | 补 2 例 env 断言（对齐 QUEUE_CAP 已有 3 例），并在 DEV_LOG/CHANGELOG 注明 (b) 的 `≤0` 语义与 (c) 不同 |
| 11 | 低 | 本批代码位移使 PRD §3.6 既有修复前锚点整体失效（`maintenance.py:201`、`interest_engine_service.py:252,258`、`advice_service.py:255,315,410/647,649`、`advice_api.py:137,156,182`）；其中 `advice_api.py` 三行与 `410`/`334` 互换属 DEV-0460 既有误差 | 见 A9 表末两行 | 按 AGENTS.md「spec 漂移禁止：实现与 spec 冲突时同 commit 修正文档」补齐；或统一改为符号锚点 |
| 12 | 低 | `_inspect_sentinel/`、`docs/sentinel-v9/`、`sentinel-v9.html` 未纳入 `.gitignore`，长期污染 `git status`（非本批引入，遗留④ 已登记） | `git status --porcelain` | 加 `.gitignore` 条目或迁出仓根 |

---

## 总体判定

**V1 批次是否可以收口：否（仅文档修正即可收口，无需改代码）。**

理由：

1. **代码交付为真，四把锁都在。** V1-1/V1-2 桥（键轴交集确为空、桥 4 键全覆盖真实 IntelDomain、10 个 practice 目标名零拼写错误、mean 聚合、`other` 刻意不入表）、V1-3 回读（覆盖判定 / `reverted` / `no_profile` / fail-open 逐条与代码一致，且 `active_suppression` 确为 `generate_for_intel` 内唯一判定口、先于 AI 与 match_score）、V1-4 job（无条件注册 + `test_core_jobs_never_gated` 登记 + 默认 7/50/0.6 + ≤0 关闭 + 脏值回落 + 创建侧背压接线）——A1/A2/A4/A5/A10/A11 全部成立；`generate_meta --check` exit 0（jobs 54 四处一致）、`ruff` 干净、`harness_analyze --check` 0 error、定向子集 37/391/91/54 passed 逐字复现。
2. **但本批的核心交付证据链有对不上的数字。** A6 判不成立：`suppress_refs=17 / blocking_now=17`（实为快照 13、活库 20，且「前 126 行 distinct」恒 13，任何状态都凑不出 17）、`boost_applied=14`（现 43、未标测点）、PRD 新增的 `8,855 / 1,467`（两数之和超过表总行数）。PRD 自己规定「每个事实性数字必须随附一条复跑命令」，而这三个数字给不出复跑命令。
3. **A9 判不成立。** 写侧前提 `L450`（实 L486，代码内注释同错）、`INTEL_DOMAIN_BOOST_BRIDGE L85-`（实 L96）、`HOTSPOT_INTEL_DRAFT_AGE_DAYS`（代码里不存在）——台账锚点与 env 名是后续接手人的唯一定位入口，错了比没有更坏。
4. **A3 判不成立。** `boost_uniform` 的口径写反会直接污染 V1-5 消融（该缺口本身就是本批唯一未落地项，判读口径必须先正确）。
5. **sweep (a) 步文档与代码语义相反**（问题 #2）属可致误运维的实质偏差，按 AGENTS.md「不允许静默漂移」必须同批修正。

**收口最小动作（全部为文档/注释改动，预估 20 行内）**：修 #1 #2 #3 #4 #5 #6 六条（DEV_LOG L16/L18-19/L27、CHANGELOG L16/L19、PRD §3.6 #1/#2/#3 + V1 行 L417、`advice_service.py:299` 注释），并把 #7 #8 的时点标注补齐。修完即可按 F5 收口，**无需重新全量取证**；V1-5 金标集消融仍按 PRD L417「代码未达」留在 V1 出口条件内，不得因本次收口而视为达成。
