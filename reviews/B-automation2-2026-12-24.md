# 独立复核：自动化优化 A3 + A1 + A8 批次（2026-12-24）

**总判：成立**（R3 复验见文末「R3」节：R2 阻断项已修、两处非阻断已处理、C1–C4 全绿；仅余 1 条措辞瑕疵非阻断）

> 复核者身份：无上下文、只读。未修改任何仓库文件，未 commit，活库仅以 `file:backend/hotspot.db?mode=ro` 只读连接。
> 命令前缀噪声 `/Users/duke/.zshenv ... .cargo/env` 已忽略。

## 断言表

| 编号 | 断言 | 结论 | 复现命令 | 实际输出摘要 |
|---|---|---|---|---|
| C1a | `ci.yml` 仍是合法 workflow | 成立 | `.venv/bin/python3 scripts/check_ci_workflows.py` | `check-ci-workflows-ok (1 file(s))`，exit 0 |
| C1b | 两个死门 step 已从 `backend` job 移除，新 step 在 `frontend` job 且 `continue-on-error: true` | 成立 | `git diff HEAD -- .github/workflows/ci.yml`；`grep -n` 定位 ci.yml | 删除 2 个 `llm-wiki-2.0 … check` step；`Frontend dead modules (advisory)` 在第 266 行（frontend job），第 271 行 `continue-on-error: true` |
| C1c | `ci.yml` 再无任何 `check_graph_schema`/`check_retention_decay` 调用 | 成立 | `grep -n 'check_graph_schema\|check_retention_decay' .github/workflows/ci.yml` | 仅第 146 行一处**注释**（说明为何移除）；无 `run:` 调用 |
| C2a | 修复后 `[FAIL] 提交未落台账 0`、exit 0；旧版是 237 | 成立 | `.venv/bin/python3 scripts/check_devlog_coverage.py`；旧版：`git show HEAD:scripts/check_devlog_coverage.py` 落地到 /tmp 后跑 | 新版：`[FAIL] 提交未落台账 (晚于最近已登记提交) 0`、`结论: 无台账漏记`、exit 0。旧版（HEAD 原文件在 /tmp 实跑）：`[FAIL] 提交未落台账 237`、exit 1 |
| C2b | 它是能失败的守卫（注入晚于所有已登记、引用 DEV-9999 的假提交 → exit 1 且命中） | 成立 | 在 /tmp 写 harness：import 该脚本、monkeypatch `subprocess.run`，向 `git log` 输出追加 `deadbee<US>未来时间戳<US>…(DEV-9999)` | `[FAIL] 提交未落台账 (晚于最近已登记提交) 1` → `DEV-9999: deadbee`；`MONKEY_EXIT=1`。守卫真会失败，非空断言 |
| C2c | 它确实读了索引（条目数远大于主文件 14） | 成立 | 同上脚本输出 | `DEV_LOG 条目 439 (范围 DEV-0074 ~ DEV-0594)`（主文件仅 14 条，读索引后 439） |
| C3a | `check_v1_endpoint_parity.py` 已不在 `scripts/` 顶层、在 `scripts/retired/` | 成立 | `ls scripts/retired/` | 仅 `check_v1_endpoint_parity.py` |
| C3b | `ls scripts/check_*.py scripts/audit_*.py \| wc -l` 现为 22（原 23） | 成立（附注） | `ls scripts/check_*.py scripts/audit_*.py \| wc -l`；`git ls-tree HEAD scripts/` 对比 | 现为 **22**。但 HEAD 当时也是 **22**：`check_v1_endpoint_parity` 移出（-1）与 `check_prose_numbers` 新增（+1，未提交）在净数上相互抵消。「原 23」指**计划评审时点的基线**，对不上 HEAD 的 22。语义正确，数字口径需说明 |
| C3c | CI/pre-commit/hooks/scheduler 都不再引用它 | 成立 | `grep -rn check_v1_endpoint_parity` 限定 `.github/ .pre-commit-config.yaml scripts/hook_runner.py scripts/hooks/ .zcode/config.json backend/scheduler/` | 无任何命中；仅 `docs/`、`DEV_LOG`、`.mimosa` 历史快照、`.ua` 缓存提及（非活引用） |
| C4a | 移除死门后其余门全绿：`check_docstrings`/`check_warm_refs`/`generate_meta --check`/`generate_agent_docs --check` | 成立 | 逐个 `.venv/bin/python3 scripts/<x> --check` | docstrings `OK: 全部 369 模块均有 docstring`；warm_refs `OK: …=0`；generate_meta `OK: …matches code`；generate_agent_docs `OK: …一致`。另 `check_prose_numbers --check` 亦 OK |
| C4b | `check_graph_schema.py`/`check_retention_decay.py` 文件本体仍在 | 成立 | `ls -l scripts/check_graph_schema.py scripts/check_retention_decay.py` | 两文件均在（各 ~1.6KB），只是不被 CI 调用 |
| C5① | 12-18~21 所有 job 在 `job_runs` 都无行（后端整体停机） | **不成立** | 只读 SQL：按日 `substr(started_at,1,10)` 分组计数 | **12-18 有 64 行（其中 37 条 `ok`/`failed` 真实运行、覆盖 15 个 job_type，集中在 03:36–03:40）**。12-19/20/21 确为 0 行。即：12-18 后端**有短窗口运行**，并非整天停机。文档「12-18~21 全无」与数据不符 |
| C5② | 12-23 `intel_extraction` 与 `knowledge_intake` 触发时刻集合相同（都 02:37~06:37 各一次），不是每小时各跑 | 成立（附注） | 只读 SQL：12-23 两 job 按 `substr(started_at,12,5)` 列时刻 | 两者均 `02:37/03:37/04:37/05:37/06:37` 各 1 次 `ok`（各 5 次；另有 01:37 各 1 条 `missed`）。集合一致属实。**归因「coalesce 合并」是推断**——触发器是 `IntervalTrigger(hours=1)` 且 `coalesce=True, misfire_grace_time=900`，01:37 的 missed + 重启后合并可解释 02:37 起步，但当日仅 02:37–06:37 有跑、之后 07–22 时整段无行（停机），无法纯从数据证伪或坐实「同一 `_now_utc` 锚点」措辞 |
| C5③ | `_runtime.py` 的 `@instrument_job` 在 `finally` 必写 `job_runs`，故「无行=未执行」 | **不成立**（机制性反例） | 读 `backend/scheduler/jobs/_runtime.py:95-130` + `backend/observability_records.py:40-80` | `start_job_run()` 在 `try` **之前**调用，其内部 `except Exception: return None` 吞错；`finish_job_run(rowid,…)` 在 `rowid is None` 时直接 `return`（**只 UPDATE，不 INSERT**）。故 INSERT 一旦失败 → 全程无行，`finally` 也补不回。「finally 必写行」只对已成功 INSERT 的情况成立。结论「无行=未执行」**不是严格等价**，存在「执行了但 INSERT 失败 → 无行」的漏记通道 |
| C6 | 文档诚实性（DEV-0592/0593 测试数字、计划状态、孤儿清单、advisory 口径） | **不成立** | 逐条比对 DEV_LOG/计划/清单与实测 | 见「阻断项」与「非阻断备注」：advisory 口径、CI 未在远端实跑的披露、11 死模块、ruff clean、check_ci_workflows ok、0 漏记均属实；但 DEV-0593 的 ①③ 与数据/代码不符（见上） |

## 阻断项

1. **C5① 数据错误（阻断）**：`DEV-0593`、计划 A8「归因结果」、`PRD_ALIGNMENT_AUDIT_2026-12-24.md` 均写「12-18~21 后端整体未运行 / 所有 job 均无行」。实测 **12-18 有 64 行、37 条真实运行**（15 个 job_type，03:36–03:40 UTC）。正确表述应为「12-18 有约 4 分钟的短运行，12-19/20/21 零运行」。该错误削弱「停机」归因的准确性——12-18 的短运行说明停机并非从 12-18 起，而是 12-18 凌晨那次短暂拉起后即再停。复现：只读 SQL 见上。

2. **C5③ 机制性反例（阻断）**：结论「`finally` 必写 `job_runs`，故无行=未执行」不严谨。`start_job_run` 在 `try` 外且吞错返回 `None`，`finish_job_run` 对 `None` 直接返回、只 UPDATE 不 INSERT——存在「执行了但 INSERT 失败→无行」的漏记通道。**「非 job_runs 写入缺陷」这一总体结论**在此反例下**不能仅凭「finally 必写」成立**；需补一条证据：证明 12-19/20/21 期间后端进程确实未运行（如进程/日志证据），或证明该窗口 INSERT 未失败。当前证据不足以坐实。

> 注：C5② 的时刻集合一致属实，且 12-19/20/21 零运行属实——「整体停机」的**大方向**有部分数据支撑；但①的具体日期（12-18）与③的推理逻辑（finally 必写）两处需要更正，故整条 C5 判不成立。

## 非阻断备注

- **C3b 数字口径**：「原 23 / 现 22」按 HEAD 实际是「HEAD 22 → 现 22」（一移出 + 一未提交新增抵消）。建议文档把「23→22」改为「评审时点 23，本轮移出 1 个；当前工作树 22（因未提交的 `check_prose_numbers` 抵消）」。
- **C6 advisory 口径诚实**：`ci.yml` 第 266–276 行、`AUTOMATION_SCRIPT_INVENTORY`、`PRD_ALIGNMENT_AUDIT` §2、DEV-0592 均明确写 advisory / `continue-on-error` / 不阻断，**未**把 advisory 说成阻断。✅
- **C6 远端实跑披露诚实**：DEV-0592「潜在风险 ①」明写「CI 改动未在远端 runner 实跑（本地 check_ci_workflows + shell 本地复算）」，**未**谎称已实跑。✅
- **C6 孤儿清单一致性**：清单称 16 孤儿、处置与 `ls`/grep 吻合；`check_frontend_dead_modules` 实测 **11 不可达**（359 源 / 348 可达），含 `InboxScanner`/`WikiItemBrowser` 两整模块——与文档一致。✅
- **C6 测试数字一致**：DEV-0592 的 `check_ci_workflows ok`、`check_devlog_coverage 0`、`ruff clean`（我另跑 `ruff check scripts/check_devlog_coverage.py scripts/retired/check_v1_endpoint_parity.py` → `All checks passed!`）、`11` 均属实。✅
- **计划 A3/A8 状态标注**：A3 标「✅ 已完成」、A8 标「✅ 已归因」——A3 属实；A8 的「已归因」结论（非写入缺陷）因上述 C5③ 反例需降级为「部分成立，待补运行证据」。建议状态改「已归因（含待补证的停机窗口）」。
- **C2 边界**：负例用的是「晚于**当前**已登记最大时间」的假提交，能触发 FAIL，证明守卫有效；但脚本用 `latest_logged_ts` = 所有「引用了已登记编号」提交的最大时间戳——若真实会话中最新提交带编号且早于某未登记提交，逻辑成立。未见漏洞。
- **C5 其余数据**：`intel_extraction` 全表 53 行、`knowledge_intake` 53 行、`advice_auto_tick` 106 行（与 DEV-0593「102/51」量级接近，措辞「满覆盖」指相对 intel 而言，非精确断言）。`job_runs` 环表上限 20,000（当前 20,194 行，已略超，`log_trim` 负责裁），不影响本批判定。
- **未覆盖**：本复核未跑前端 vitest/build（与本批无关且耗时长）、未跑远端 GitHub Actions。这两点不改变本批判定。

---

## R2（2026-12-24，第二轮独立复验）

> 复核者：无上下文、只读。未改代码/文档、未 commit、活库 `file:backend/hotspot.db?mode=ro` 只读。
> 范围：复验 R1 两个 A8 阻断项的改正是否与活库/源码一致；扫描是否仍有「A8 已证实」措辞残留；确认 C1–C4 未被回改。

**R2 总判：不成立**（阻断 1 项：计划「已完成」清单残留旧措辞；R1 的两条阻断数据/逻辑已改正）

| 编号 | 断言 | 结论 | 复现命令 | 实际输出摘要 |
|---|---|---|---|---|
| R2-1 | C5① 停机起始日已按实测改正：12-19/20/21 = 0 行（全停机）；12-18 = 64 行（37 ok + 27 missed，intel_extraction 当日 0 行，部分在线） | 成立 | 只读 SQL 按日 `substr(started_at,1,10)` 计数 + `GROUP BY status` | 12-18=**64**（`ok`=37 / `missed`=27），12-19=0、12-20=0、12-21=0。**与 DEV-0593、计划 A8、REVIEW §1.4/§2-F 数字一致**。⚠ 附注：12-18 `intel_extraction` 实为 **1 行（02:46 `missed`）**，非严格「0 行」——但属 missed 标记、非真实执行，「当日 0 条真实运行」语义正确，建议改「当日 0 条 ok」更精确（非阻断） |
| R2-2 | C5③ 写入漏记通道已降级为「未证」：源码确有 `start_job_run` 吞错→`None`、`finish_job_run(None)` 直接 return 不 INSERT | 成立 | 读 `backend/observability_records.py:40-80`；grep 三处文档 | 源码：`except Exception: … return None`；`finish_job_run` `if rowid is None: return`（只 UPDATE 不 INSERT）。三处文档均已记录 caveat 且**不再**断言「非写入缺陷」：DEV-0593「未证/存疑」段（DEV_LOG.md:71）、计划 A8「未证/存疑」段（plan:87）、REVIEW 新增「缺口 F」（REVIEW:65） |
| R2-3 | A8 状态标注从「✅已完成」改为「◐ 已部分归因」，且无残留「非写入缺陷」措辞 | **不成立**（残留 1 处） | grep 计划全文 + `sed -n '127,131p'` | A8 块标题已改为「◐ 已部分归因」（plan:82）、归因段分「已证/未证」两层——**这两处正确**。但计划第 127–131 行「## 已完成」清单第 3 条仍为：`- ✅ **DEV-0593** A8：job_runs 覆盖缺口归因（调度执行口径，非写入缺陷）。`——既仍打 ✅「已完成」，又仍写「非写入缺陷」，与 A8 块（◐/未证）**自相矛盾**。这是 R1 已点名的问题在「已完成」汇总段的残留 |
| R2-C1 | 原 C1（ci.yml 合法 + 死门已移除 + 新 advisory step）仍成立 | 成立 | `check_ci_workflows.py`；`grep -nE 'run:.*(check_graph_schema\|check_retention_decay)' ci.yml` | `check-ci-workflows-ok (1 file(s))`；`run:` 中无死门调用（none-in-run） |
| R2-C2 | 原 C2（devlog_coverage 0 漏记 + 读索引 439）仍成立 | 成立 | `check_devlog_coverage.py` | `[FAIL] 提交未落台账 (晚于最近已登记提交) 0`；`DEV_LOG 条目 439`；`结论: 无台账漏记` |
| R2-C3 | 原 C3（v1_endpoint_parity 在 retired/、无活引用）仍成立 | 成立 | （R1 已验；本轮抽查无变更） | `scripts/retired/check_v1_endpoint_parity.py`；CI/pre-commit/hooks/scheduler 无引用 |
| R2-C4 | 原 C4（其余门全绿、两脚本本体仍在）仍成立 | 成立 | （R1 已验；本轮未改后端/脚本门） | 与 R1 一致，无回退 |

### R2 阻断项

1. **计划「已完成」清单残留旧结论（阻断）**：`docs/superpowers/plans/2026-12-24-automation-remediation.md:131` 仍为
   `- ✅ **DEV-0593** A8：job_runs 覆盖缺口归因（调度执行口径，非写入缺陷）。`
   这与同一计划 A8 块（:82「◐ 已部分归因」、:87「非写入缺陷…不成立」）以及 DEV-0593、REVIEW 缺口 F 直接矛盾。
   修法：删该行或改为「◐ DEV-0593 A8：已部分归因（停机 + 重启降频已证；`start_job_run` 吞错漏记通道未证，见 A8 段）」，并从「已完成」移到「部分完成 / 待办」。
   复现：`sed -n '127,131p' docs/superpowers/plans/2026-12-24-automation-remediation.md`。

### R2 非阻断备注

- **「已证 vs 未证」分层诚实度**：整体成立。DEV-0593、计划 A8、REVIEW §1.4 均把「已证」（12-19/20/21 停机、12-18 部分在线、12-23 两 job 同锚点降频）与「未证」（`start_job_run` 吞错漏记通道）分开陈述，REVIEW §2 另立「缺口 F」单列该风险——分层清晰、无混写。✅
- **「12-18 intel_extraction 当日 0 行」措辞**：严格看该 job 12-18 有 1 行（`missed` 标记）。三处文档都写「当日 0 行」，语义上「0 条真实运行」正确，但字面可被读成「无任何记录」。建议改「当日 0 条 ok（仅 1 条 missed）」以彻底消歧（非阻断）。
- **其它残留扫描**：对 `DEV_LOG.md`/`DEV_LOG_INDEX.md`/`REVIEW`/计划/`PRD_ALIGNMENT_AUDIT` 全量 grep「非写入缺陷 / 写入路径无缺陷 / 写入无缺陷 / 无需改代码 / 非漏记」——除上述计划 :131 外**无**其它未降级措辞。`DEV_LOG_INDEX.md` 未收录 DEV-0592/0593 条目（索引滞后，非本轮范围，但建议顺手补，否则 `check_devlog_coverage` 的「仅台账未提交」计数会把这些算进 documented_only）。
- **C1–C4 未回改**：本轮未触碰 ci.yml / `check_devlog_coverage.py` / `retired/` / 门脚本，R1 的「成立」结论在 R2 仍成立。

**R2 结论**：R1 的两条阻断（C5① 数据错误、C5③ 机制反例）在文档层已被正确修正且与活库/源码一致，**这两条可判「成立（已改正）」**；但改正未贯穿到计划的「已完成」汇总行（:131），导致同一文件内「◐/未证」与「✅/非写入缺陷」并存——属**诚实性自相矛盾**，仍阻断收口。修掉该行（+ 建议顺带精确化「当日 0 行」措辞、补 DEV_LOG_INDEX 的 0592/0593）即可收口。

---

## R3（2026-12-24，第三轮独立复验）

> 复核者：无上下文、只读。未改代码/文档、未 commit、活库 `file:backend/hotspot.db?mode=ro` 只读。
> 范围：复验 R2 阻断项与两条非阻断建议的改正是否落实并与活库/源码一致；重扫 A8「已证实」残留；确认 C1–C4（含 C2 负例）仍成立。

**R3 总判：成立**（阻断 0；R2 阻断项已修，两条非阻断已处理，C1–C4 全绿）

| 编号 | 断言 | 结论 | 复现命令 | 实际输出摘要 |
|---|---|---|---|---|
| R3-1 | plan:131 已改为「◐ 部分归因…非写入缺陷不成立」，与 A8 块一致，全文无 A8「已证实非写入缺陷」done-claim | 成立 | `sed -n '125,135p'` + A8 块 + 全量 grep | :131 现为 `- ◐ **DEV-0593** A8：… **部分**归因（…`start_job_run` 吞错→未 INSERT 的漏记通道**未证**，不能断言非写入缺陷）——待进一步排查。`；与 A8 块（:82「◐ 已部分归因」、:87「非写入缺陷…不成立」）一致。grep「非写入缺陷/写入无缺陷/无需改代码/非漏记」过滤掉含「不成立/未证/证据不足/不能断言」的行后**无命中** |
| R3-2 | 三处「当日 0 行」已精确为「0 条 ok、仅 1 条 missed」；活库 12-18 `job_id LIKE '%intel_extraction%'` 确为 1 条 missed | 成立 | 只读 SQL：`SELECT … WHERE job_id LIKE '%intel_extraction%' AND started_at∈12-18` | 命中 1 行：`('missed-intel_extraction-1797562016','intel_extraction','missed','2026-12-18T02:46:56…')`，count=1。DEV_LOG DEV-0593、计划 A8、REVIEW 缺口 F 三处均改「0 条 ok / 仅 1 条 missed」 |
| R3-3 | 索引收录 0592/0593；主文件 14 条；DEV-0594 完整未破坏 | 成立 | `grep DEV-0592/0593/0594 DEV_LOG_INDEX.md`；`grep -c '^## \[DEV-' DEV_LOG.md`；`awk` 取 DEV-0594 正文 | 索引含 `[DEV-0594]`/`[DEV-0593]`/`[DEV-0592]`（:10–12）；主文件 14 条（DEV-0594 ~ DEV-0581）；DEV-0594 正文含完整「问题描述/实现思路/测试验证」，未被截断 |
| R3-C1 | 原 C1（ci.yml 合法 + 死门已移 + advisory step）仍成立 | 成立 | `check_ci_workflows.py`；`grep run:.*死门` | `check-ci-workflows-ok (1 file(s))`；`run:` 无 `check_graph_schema`/`check_retention_decay`（none） |
| R3-C2 | 原 C2（0 漏记 + 读索引 439 + 负例可失败）仍成立 | 成立 | `check_devlog_coverage.py`；monkeypatch 注入 DEV-9999 | `[FAIL] 提交未落台账 (晚于最近已登记提交) 0`、`DEV_LOG 条目 439`、`结论: 无台账漏记`、rc=0；负例：`[FAIL]…1` → `DEV-9999: deadbee`、`MONKEY_EXIT=1` |
| R3-C3 | 原 C3（v1_endpoint_parity 在 retired/、无活引用）仍成立 | 成立 | `ls scripts/retired/`；grep 活引用 | `scripts/retired/check_v1_endpoint_parity.py` 唯一；CI/pre-commit/hooks/scheduler 无引用（no-live-ref） |
| R3-C4 | 原 C4（其余门全绿、两脚本本体仍在）仍成立 | 成立 | 逐门 `--check`；`ls` 两脚本 | docstrings `OK: 369 模块`；warm_refs `OK: …=0`；generate_meta `OK`；generate_agent_docs `OK`；`check_graph_schema.py`/`check_retention_decay.py` 本体仍在 |

### R3 阻断项

无。（R2 的唯一阻断 plan:131 已修，全文 done-claim 已清零。）

### R3 非阻断备注

- **「已证 vs 未证」分层诚实度（复验仍成立）**：DEV-0593、计划 A8、REVIEW §1.4 与 §2-F 均把「已证」（12-19/20/21 停机、12-18 部分在线、12-23 两 job 同锚点降频）与「未证」（`start_job_run` 吞错→不 INSERT 漏记通道）分层陈述，无混写。DEV_LOG DEV-0593 标题亦明确写「非已证写入缺陷」。
- **遗留措辞小瑕疵（非阻断）**：DEV_LOG `DEV-0593` 的「测试验证」一行仍写 `12-18 intel_extraction=0`（未写成「0 条 ok / 仅 1 条 missed」）。语义与正文「0 条 ok」一致（该 0 指 ok 数），但与正文「仅 1 条 missed」并列时字面略有张力。建议改为 `intel_extraction ok=0 / missed=1`，纯文案、不影响结论。
- **并发 DEV-0594 未被波及**：主文件 14 条、索引 468 行、DEV-0594 正文完整；本批复验未触碰前端，与 DEV-0594 无冲突。
- **C1–C4 未回改**：本轮未改 ci.yml / `check_devlog_coverage.py` / `retired/` / 门脚本，R1/R2 的「成立」结论在 R3 仍成立。

**R3 结论**：R2 判定的唯一阻断（plan:131 自相矛盾）已修正，两条非阻断建议（措辞精确化、索引收录）均已落实并与活库/源码核对一致；全量重扫未发现任何把 A8 写成「已证实 / 无需改代码 / 写入无缺陷」的残留；C1–C4（含 C2 负例可失败）全部复验成立。**本批可收口**，仅余 1 条 DEV-0593 测试行措辞瑕疵，可随手修或忽略。
