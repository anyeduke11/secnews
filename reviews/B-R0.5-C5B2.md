# B-R0.5-C5B2 — 独立只读复核（v0.9.0 R0.5 量化验收 + C-5 第二批退役）

- 复核对象：`DEV-0519`（R0.5 金标 + 规则热修 + 生产库 re-tag）与 `DEV-0520`（C-5 第二批 15 端点 / 6 路由退役 + 410 垫片 5→12 + `tech_stack` gate 退场）的**登记文本 vs 仓库事实**，以及计划 `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` 对应出口（R0.5 / A-5 / P0-3 / C-5 / CR-1 / CR-3）的达成度。
- 证据来源：仓库源码、fixture、测试、`git` 历史、SQLite 现库、本会话只读命令输出。
- 基线：分支 `main`，HEAD `b18fd40f`（= `origin/main`）；工作树另有本批 docs 改动（`DEV_LOG.md` / `docs/CHANGELOG.md` / `docs/RUNBOOK.md` / `docs/SECURITY_AUDIT.md` / 计划文件），复核时未据其自述下结论。
- 方法：**不接受登记文本与 reviewer 结论**，每项由本代理给出可复算命令与实际输出。两位 reviewer 均存在引用缺陷（见 §0），故本报告以本代理复算为唯一背书来源。
- 结论口径：`成立` / `不成立（附复现命令 + 实际输出）` / `无法判定（附缺口）`。本报告只判定「登记是否属实、出口是否达成」，不代做实现。

## 总体判定

**R0.5 + C-5 第二批批次的 F5 门禁：成立（本文件落盘即闭合 Blocker-1）**。
但**批次出口本身**：R0.5 量化出口 **部分成立**（headline 88.5% 达成、严格口径未达成），C-5 出口 **不成立**（零消费 ≤60 实测 68）。二者按遗留挂账，不以本文件落盘冒充出口达成。

---

## 0. 复核流程披露（reviewer 引用可靠性）

AGENTS.md F5 纪律要求「无上下文只读 reviewer」。本批复用了两位 reviewer，**两者都产出过不可复现的引用**，故全部结论改由本代理复算背书：

| 来源 | 缺陷 | 本代理复算 | 处置 |
|---|---|---|---|
| 首派 reviewer **中间输出** | 引用 `backend/tests/test_intel_domain_retention.py`、`backend/tests/test_c5_retired_batch2_guard.py` 并给具体行号 | 两文件 `MISSING` | **不采信**（5 条结论失效） |
| 首派 reviewer 中间输出 | 称金标用例「只打印不断言」 | `test_intel_domain_golden.py` 实为 `assert acc >= THRESHOLD` | **不采信** |
| 首派 reviewer 中间输出 | 称前端残留 `fetch('/api/ops/kpi')` | `grep -rn 'ops/kpi' frontend/src/` → 0 命中 | **不采信** |
| 首派 reviewer **终版报告** F-01~F-14 | 引用与首跑中间输出不同，**不含**上述不存在文件 | 逐项复算（§1/§2） | **采信**（13 项成立、1 项子判定无法判定） |
| 重派 reviewer S1~S11 | 称 `test_intel_domain_golden.py:43` 有 `assert "retagged" not in it` | 实测 L43 位于 `for it in items:` 循环内，**全文件无该断言** | **引用剔除**；其实质结论（fixture 无 `predicted`/`retagged` 字段）复算成立 → 采结论 |
| 重派 reviewer S4「3.2% 数据不实」 | — | 3.2% 精确复现于脚本 `AFTER(simulated)`；现库实测 4.5% | **定性下调**：属**口径混用**，非造假 |

> 首派 reviewer 自评汇总为「总体不成立（本批不得按 F5 收口）；14 项中 成立 9（2 项口径受限）/ 不成立 4 / 无法判定 1」。该汇总**未提供与 F 编号的一一映射**，故本报告不转录其计数，只给本代理逐项判定。

---

## 1. F 系列逐项判定（本代理复算）

| # | 复核断言（登记文本） | 判定 | 关键证据 |
|---|---|---|---|
| F-01 | 批次收尾缺 `reviews/B-R0.5-C5B2.md` | **成立** | 复核启动时 `ls reviews/` 无该文件；本文件落盘即闭合 |
| F-02 | 「生产库执行一次，当次输出 **154 行转移矩阵**」+ 幂等 + apply 工件 | **成立**（apply 子项 → **无法判定**） | 复跑 dry-run 全文 **13 行**、聚合矩阵 **6 行**；154 在脚本口径下不可能（5 域 ≤20 组合）；apply 输出未落仓内档案 |
| F-03 | 「逐条带标题/摘要与**人工**判定域」 | **成立（不实）** | fixture `_meta.annotated_by` = `AI-annotated golden set + rubric（标注者：agent，非人工；见 DEV-0519）` |
| F-04 | 标注与规则「相互独立」即可视为独立金标 | **成立（残留）** | `_meta.rubric` 明写域定义取自 `intel_domain_service.py::_LLM_PROMPT` → 实现不同源、**域定义同源** |
| F-05 | 金标 88.5% 代表四域回归 | **成立** | 复算分域：`threat_intel 4/10=40.0%`、non-other `55/68=80.9% <85%`，headline 由 `other`（132/200=66%）主导 |
| F-06 | 「占比 99.2% → 3.2%」 | **成立** | 99.2% 为重标**前**实测；3.2% 为 `AFTER(simulated)` **模拟投影**；现库 `--measure` 实测 **4.5%** |
| F-07 | 「`@router.*` 398 → 383」 | **成立（口径错）** | 所有 git 口径下 398 不可复现；实测 `d2a492b3`=**422** → `5315d3e8`/HEAD=**383**；398 出处为 C-5 冻结清单「端点总数」 |
| F-08 | 「全量 4943 passed」挂三个时点、缺带时间戳取证 | **成立** | DEV-0520/0522/0523 三处同数；取证：同数两次全量（DEV-0523 批本代理亲跑 **766.81s**，2026-12-07 复核时点 **1077.49s**）+ CI `backend` job run `47765714514` **1020s success** 独立复验 |
| F-09 | CR-3 出口「路由数 36 → ≤30 + 静态守卫测试」判为「`<Route` 55 持平 ✓」 | **成立（原样无法判定）** | 实测 `<Route` **55**、unique `path="` **50**；36/≤30 为**页面口径**、无桥接定义；守卫测试**存在**（`nav4_shell.test.tsx`：一级 4 项 / path 唯一 / chip 3-3-5-3）但**不锁总数** —— 本文件原写「无守卫」已回改，见 §2.5 |
| F-10 | 「`tech_stack` 域连同 extension gate 键**整体退场**」 | **成立（表述过强）** | service / repo / 表仍在（见 §2.6）；本批只退路由面 + gate + 前端消费面 |
| F-11 | 验证段引用 `test_core_routers` | **成立（文件名失实）** | `ls backend/tests | grep core_router` 仅 `test_core_routers_completeness.py` |
| F-12 | 「4964 − 删除 HTTP/路由用例 **31** + 新增 10」归因 | **成立（估算未核）** | 未逐条核对删除用例数；总数一致性成立，归因分解为估算 |
| F-13 | 金标守卫锁定 200 条 | **成立（口径受限）** | `test_golden_set_size_and_schema` 仅 `assert len(items) >= 100` → 实际交付 200 未锁定；但 `_meta.acceptance` 原文即「A-5: **≥100 条**金标准确率 ≥85%」，故 `>=100` 与登记口径一致、非笔误 |
| F-14 | DEV-0520 声称同批清理 `ci.yml` 的 `tech_stack` 键 | **成立（时序错）** | 该键实际由 DEV-0522 的「core-only 门去失真」修正，非 DEV-0520 同 commit |
| F-15 | （重派 S5）「无词占比 <10%」有 CI 机械门 | **成立（无门）** | `test_intel_domain_retag.py` 只断言纯函数；占比须手工跑 `retag_intel_domain.py --measure` |

## 2. 复算证据（命令 + 实际输出）

### 2.1 F-02：retag 输出规模与幂等

```bash
.venv/bin/python3 scripts/retag_intel_domain.py > /tmp/retag_dryrun.txt; wc -l < /tmp/retag_dryrun.txt
```

实际输出（exit 0）：`13`；正文关键行：

```text
BEFORE: threat_intel=156 no_ti_keyword=7 ratio=4.5%
retag (dry-run): examined=10676 changed=13 unchanged=10663
security_tech->other: 6
threat_intel->other: 2
compliance_regulatory->other: 2
vulnerability->security_tech: 1
vulnerability->threat_intel: 1
vulnerability->other: 1
AFTER(simulated): threat_intel=155 no_ti_keyword=5 ratio=3.2%
```

→ 聚合矩阵 **6 行**、全文 **13 行**；**154 行不可复现**。`changed=13` 而非 0 ⇒ 登记「复跑幂等 changed=0」在当前库不成立。
`grep -rln "转移矩阵"` 仅命中 `DEV_LOG.md` 叙述，无落盘工件 ⇒ 「已对生产库 apply 一次」**无法判定**。

### 2.2 F-05：金标分域准确率

```bash
.venv/bin/python3 - <<'PY'
import json, pathlib
from backend.services.intel_domain_service import classify_intel_domain
d = json.loads(pathlib.Path('backend/tests/fixtures/intel_domain_golden.json').read_text())
# 注意：classify_intel_domain 返回 (domain, tier) tuple，必须解包
PY
```

实际输出（exit 0，逐域命中/样本）：

```text
overall              177/200  88.5
compliance_regulatory 12/13   92.3
other                122/132  92.4
security_tech         30/36   83.3
threat_intel           4/10   40.0
vulnerability           9/9  100.0
non-other              55/68   80.9
```

→ 与重派 reviewer F-05 数值**逐项一致**（首轮本代理未解包 tuple 时全域 0.0%，属复算脚本缺陷，已修正后取上表）。

### 2.3 F-03 / F-04 / F-13：fixture 与守卫原文

`backend/tests/fixtures/intel_domain_golden.json::_meta`（实测）：

```text
annotated_by: AI-annotated golden set + rubric（标注者：agent，非人工；见 DEV-0519）
rubric: docs/audit/FULLSITE_AUDIT_2026-12-05.md A-5 + backend/services/intel_domain_service.py::_LLM_PROMPT 四域定义…
        每条按标题+摘要语义独立判定，未参照 classify_intel_domain 输出（防自证循环）。
sampling: threat_intel/vulnerability/compliance_regulatory/security_tech/other = 35/35/35/35/60, random.seed(20261207)
acceptance: A-5: ≥100 条金标准确率 ≥85%
count: 200
```

`backend/tests/test_intel_domain_golden.py`（实测 L20-50 摘要）：`THRESHOLD = 0.85`；
`test_golden_set_size_and_schema` → `assert len(items) >= 100`；
`test_golden_accuracy_meets_acceptance` → `domain, _tier = classify_intel_domain(...)` → `assert acc >= THRESHOLD`。
**全文件无 `"retagged" not in it` 断言**（重派 reviewer S2 的 golden:43 引用为假）。

### 2.4 F-07：`@router.*` 计数口径

```bash
for r in 219d29ec 41ae4918 d2a492b3 5315d3e8 HEAD; do
  printf "%s " "$r"; git grep -hoE "@router\.(get|post|put|patch|delete)" "$r" -- backend/api | wc -l
done
```

实际输出（exit 0）：

```text
219d29ec    430
41ae4918    422
d2a492b3    422
5315d3e8    383
HEAD        383
```

限定 `backend/api/*.py` 同为 422 → 383；unique 装饰路径字面量 `d2a492b3`=351、HEAD=328。
398 的出处：`docs/v0.9.0/V0.9.0_C5_ENDPOINT_FREEZE_2026-12-06.md:42`「端点总数 398」、`:48`「反事实 398+24=422」
⇒ 422 才是 git 可取证值，398 为冻结清单端点口径，两者不可混写。**CR-1 净 ≤0 判定不受影响。**

### 2.5 F-09：前端路由计数

```bash
grep -c "<Route" frontend/src/routes/index.tsx
grep -oE 'path="[^"]+"' frontend/src/routes/index.tsx | sort -u | wc -l
```

实际输出（exit 0）：`55` / `50`（55 含 5 个无 `path` 的嵌套容器 Route）。计划 §2 CR-3 行写「36 → ≤30，按卡 3 方案 A」
+「验收：路由静态守卫测试」。**本文件原判定「仓内无该守卫测试」为失实，已回改**：路由静态守卫**确实存在** ——
`frontend/src/routes/__tests__/nav4_shell.test.tsx`（L82 一级导航 `layer:` 恰 4 项、L109-115 `path=` 声明唯一性、L494 二级 chip 3/3/5/3），
且 `frontend/src/AGENTS.md` 硬规则 0 声明「违反即 CI 红」。但该守卫**不含路由总数阈值**
（L96 用例标题写「27 条路由归属」，正文只做 4 个 `startsWith` 断言、无计数）。
→ 结论仍是**无法按出口原样判定**，理由修正为「**口径未桥接 + 守卫不锁总数**」而非「无守卫」。

### 2.6 F-10：`tech_stack` 域遗留

```bash
grep -rn "tech_stack_service\|TechStackService" backend scripts --include="*.py"
```

实际输出：仅命中 `backend/services/tech_stack_service.py` 自身（零外部引用）；
`backend/repository/tech_stack_repo.py` 仅被该 service 引用；
现库 `sqlite_master` 仍命中 `tech_stack` 表（**0 行**）；migration `137` 只 disable `tech_stack_cve` 告警规则，未 DROP 该表；
`generate_meta.py --check` 仍报 `services: 149`。→ 「整体退场」不成立，须列 C-5 第三批。

### 2.7 F-08 / F-11 / F-14：其余事实点

- `docs/ARCHITECTURE.md` L5-9「数字口径」行记 pytest **4,928 + 5 skip**（2026-12-06 R2 收口 899.51s，coverage TOTAL 89%；上一基线 2026-12-02 V1 为 4,945），并显式声明「pytest/vitest 非 AST 反推口径，行内叙述保持人工维护」→ 与 4943 并存可解释，但**须登记时点口径**（本批已补）。
- `ls backend/tests | grep core_router` → 仅 `test_core_routers_completeness.py`。
- `ci.yml` 的 `tech_stack` 键在 DEV-0520 之后仍存在，实际由 DEV-0522「core-only 门去失真」清除（时序失实）。

### 2.8 C-5 出口 ≤60（不粉饰）

```bash
.venv/bin/python3 scripts/audit_zero_consumption_endpoints.py
```

实测：端点 **383**、零消费 strict **80** / baseline **91**；扣外部 agent 面 12（agent-engine 7 / agents 2 / wiki 3）= **68 > 60**
→ 计划 C-5 出口「零消费 ≤60」**不成立**（两批后仍未达成）。剩余大头：未点名域 `sources` 17 / `observability` 11 / `kl` 9 / `knowledge` 9。

---

## 3. 证据缺口（G 系列）处置

| 缺口 | 本批处置 |
|---|---|
| 复核文件缺失 | 本文件落盘（Blocker 闭合） |
| 未跑全量 pytest | 本代理于 tip commit `589a244e` 工作树**亲自复跑全量**：`4943 passed / 5 skipped / 0 failed` · **480.42s** · exit 0（2026-12-07，`.venv/bin/python3 -m pytest backend/tests/ -q --tb=line -p no:cacheprovider`）。同数第三方复验：CI `backend` job（run `47765714514`，**1020s** completed/success）；历史两次 766.81s（DEV-0523 本代理）／1077.49s（复核时点会话输出）三时点同数（用例集合未变），耗时 480s～1077s 的**差异本批未归因**（不臆测原因，仅登记数字）。 |
| 99.2% 无快照 | 改为可复算：`retag_intel_domain.py --measure` → `CURRENT: threat_intel=156 no_ti_keyword=7 ratio=4.5%` |
| 398 口径未定义 | 定位为 C-5 冻结清单端点口径，并在 DEV-0520 / CHANGELOG 写明与 `@router.*`（422）不同源 |
| CI 六 job 完整终态 | **成立**（本文件落盘后取得）：run `47765714514` · headSha `b18fd40f8882936c7cfb787485932cf939903052` · `status=completed conclusion=success`；6 job = `e2e-smoke` **success** / `frontend` **success** / `backend-core-only` **success** / `agent-engine` **success** / `backend` **success** / `weekly-m2-verify` **skipped**。复算命令 `gh run view 47765714514 --json status,conclusion,headSha,jobs`。观测过程中的 backend job `in_progress` 已终结为 success。**job 级耗时已取得**（`jobs[]` 含 `startedAt/completedAt`；此前本文件写「未取得」系误用 `--jq` 投影所致，已回改）：`backend` **1020s** / `e2e-smoke` 89s / `frontend` 71s / `backend-core-only` 29s / `agent-engine` 27s / `weekly-m2-verify` skipped —— `backend` 跑满 1020s 直接证明「真实执行」，与 DEV-0522 修复前 **0 秒即红**形成对照。 |
| apply 落库工件 | 无 → 判 **无法判定**，已补 RUNBOOK 操作序（§4）替代口头声称 |
| 本批 docs 交付面的 CI | 两次 docs-only push 触发 run `47782261754`（`c46714b6`）与 tip run（`589a244e`）。`47782261754` 被 `concurrency.cancel-in-progress: true`（`ci.yml:15-17`，DEV-0510 引入）在新 push 时**取消** —— 属**配置预期行为**、非失败。CI 绿灯证据链以 run `47765714514` @ `b18fd40f`（含 backend job 1020s 的完整门禁 run）为准，docs 批终态记于 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-07.md` §3。 |

---

## 4. 回改清单（已在本批 docs 落盘）

1. `DEV_LOG.md` DEV-0519：删「154 行转移矩阵」→ 6 行/13 行 + apply **无法判定**；验证段补分域 40%/80.9%、rubric 同源、金标数量守卫不足。
2. `DEV_LOG.md` DEV-0520：标题改「路由面/gate 退场」；`test_core_routers` → `test_core_routers_completeness`；`398 → 383` → `422 → 383` + 398 出处；CR-3 由「55 持平 ✓」改「无法判定」；补 4943 取证点与时点说明；遗留 ④ tech_stack 孤儿。
3. `DEV_LOG.md` DEV-0524：「首派整体作废」→「中间输出不采信、**终版报告复算后采信**」；披露重派 reviewer 的 golden:43 假引用。
4. `docs/CHANGELOG.md`：DEV-0519 / 0520 / 0524 三节同步上述口径。
5. `docs/RUNBOOK.md`：新增「intel_domain 分类规则热修与存量重标」条目（改规则 → 重启后端 → `--apply` → `--measure`），兑现 DEV-0519「已补登 RUNBOOK」的声称。

## 5. 遗留处置（不在本批修）

| 项 | 处置 |
|---|---|
| 零消费端点 68 > 60 | 待 owner 裁决是否开 C-5 第三批（`sources`/`observability`/`kl`/`knowledge`） |
| `tech_stack` service / repo / 表孤儿 | C-5 第三批同批候选（需 DROP TABLE migration + services 数字 AST 同步） |
| 金标为 AI 替代口径、无 owner 抽检 | 待 owner 侧抽检后才算 A-5 原样闭合 |
| 占比 <10% 无 CI 机械门 | 建议加 `--measure` 断言守卫（本批未做，Rule 2） |
| 金标数量只锁 `>=100` | 若须锁 200，改 `== _meta.count` + 分域下限断言（本批未做，Rule 2/3；CI 已绿灯，改动须另批重跑） |
| CR-3 36→≤30 页面口径未桥接 + 守卫不锁总数 | 待 owner 明确口径（一级入口 4 / 全部 `path=` 50 / 去 redirect 后可达页面数），再把总数阈值补进 `nav4_shell.test.tsx` |
| `time.monotonic()` 同族哨兵 `config/llm_schema.py:130/150`、`ai_hub/provider_health.py:114/158` | 登记后续项（DEV-0523 只修已致红一处） |
| 410 垫片 `sunset_date=0.9.0` 物理摘除 | 版本发布窗口处理 |

---

## 6. F5 门禁结论

- 复核文件已产出并含可复算命令与实际输出 → **F5 程序门禁：成立**。
- R0.5 出口：headline `88.5% ≥ 85%` **成立**；「人工金标」「非 other 域 ≥85%」「占比下降已落库」**不成立 / 无法判定**（见 F-03/F-05/F-02）。
- C-5 出口：`≤60` **不成立**（实测 68）；`tech_stack` 整体退场 **不成立**（F-10）。
- CR-1：净 −15 ≤ 0 **成立**（按 422→383 取证口径）。CR-3：**无法判定**（口径未桥接）。
- CI「全绿」：**成立** — run `47765714514` @ headSha `b18fd40f`（= 本批复核基线 HEAD）`conclusion=success`，含 `backend` job success；`weekly-m2-verify` 为 weekly 触发 skipped，非红灯。超时门由 `scripts/check_ci_workflows.py` C3 断言（凡含 steps 的 job 必须有 `timeout-minutes`）机械保证，pre-commit `ci-workflows-parse` 钩执行。
