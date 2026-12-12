# DEV_LOG 归档：DEV-0524 ~ DEV-0524

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-10 15:57 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0524] 2026-12-07 · v0.9.0 G-V 收口 · CI workflow「Actions 语义」守卫落地 + F5 复核首跑作废重派

- **类型**: 守卫测试补齐（AGENTS.md 规则 12「技术原则写成可执行守卫」）+ 复核流程留痕；零生产代码变更、零端点/路由变更（CR-1 净增 0）；CR-3 出口口径**无法判定**（见 `reviews/B-R0.5-C5B2.md` §2.5）
- **背景**: DEV-0522 把 R0.3 后半句判为「已落地」，复验发现 `ci-workflows-parse` 钩只做 `yaml.safe_load`，**查不出本批真根因** —— `working-directory` 写在 `uses:` step 属「YAML 合法 / Actions 语义非法」，backend job 在解析期 0 秒即红。DEV-0522 风险③ 建议补 `actionlint`，但本机 `command -v actionlint` 为未安装，且引入需系统二进制的钩与 `.pre-commit-config.yaml` 头部「离线可用、工具取自项目 venv」口径冲突（Rule 11 遵循既有约定）。
- **变更**:
  1. **新增 [scripts/check_ci_workflows.py](file:///Users/duke/Documents/hotspot/scripts/check_ci_workflows.py)**（纯 Python、零外部依赖）三层断言：C1 workflow YAML 可解析；C2 **step 键集合法性** —— `uses:` step 禁携 `run` / `working-directory` / `shell` 等 run-only 键，未知键一律违例（即 DEV-0522 根因的可执行化）；C3 **凡含 `steps` 的 job 必须有 `timeout-minutes`**（`uses:` 型 reusable workflow job 跳过）—— 直接把计划 §1 G-V 出口「CI 全绿且**带超时**」机械化。`main()` 无参时扫 `.github/workflows/*.y*ml`，有违例 exit 1。
  2. `.pre-commit-config.yaml` 的 `ci-workflows-parse` 钩 `entry` 改调本脚本（**保留原 id**，避免 DEV-0521 / CHANGELOG 引用悬空），`name` 改为 `ci workflows parse + actions semantics`。
- **验证**: 真实 `ci.yml` → `check-ci-workflows-ok (1 file(s))` exit 0；负例（仓外 `/tmp/ci_neg/bad.yml`：`uses:` step 带 `working-directory` 且 job 无 timeout）→ 2 条违例 exit 1；负例 `/tmp/ci_neg/no_timeout.yml` → 1 条违例 exit 1；`pre-commit run ci-workflows-parse --all-files` → **Passed**；`ruff check scripts/check_ci_workflows.py` 全绿。**CI 终态**：本批 push 后 run `47765714514` @ `b18fd40f` → `conclusion=success`（6 job 全 success，weekly-m2-verify skipped），C3「带超时」断言与 G-V「CI 全绿」出口至此**成立**。
- **F5 复核首跑中间输出不采信 + 终版报告采信（Rule 12 口径修正，2026-12-07 本代理复算后回改）**:
  此前本条写「首派 reviewer 输出经复算后判定不可信并**整体作废**」——该表述**过强**，现按事实拆分：
  首跑的**中间输出**确有四处造假式引用（下述 ①~④），据此**不采信**；但**同一 reviewer 的终版报告**（F-01~F-14 + G-1~G-8，总体判定「本批不得按 F5 收口」）
  经本代理逐项复算后**多数成立并已采信**：F-02（154 行不可复现）/ F-05（分域 `threat_intel` 4/10、non-other 80.9%）/ F-07（git 422→383、398 属冻结清单口径）/
  F-09（CR-3 36→≤30 与 `<Route` 55 无桥接）/ F-11（`test_core_routers.py` 不存在）/ F-13（金标只断言 `>=100`）均已在 DEV-0519/0520 回改落档。
  终版报告**不含**下述 ① 的两个不存在文件引用，故「整体作废」不成立。反向地，**重派 reviewer** 的 S2 也存在一处假引用
  （称 `test_intel_domain_golden.py:43` 有 `assert "retagged" not in it`，实测该行在 `for it in items:` 循环内、**无该断言**），
  其实质结论（fixture 无 predicted/retagged 字段）经复算成立 → 同样**采结论、剔引用**。两派均在复核文件中如实记载。
  首跑中间输出的四处不采信项（保留原证据，仍成立）——
  ① 引用 `backend/tests/test_intel_domain_retention.py`、`backend/tests/test_c5_retired_batch2_guard.py` 并给出具体行号，实测两文件**均不存在**（Blocker-1 与 Major-4 / Minor-8~10 共 5 条结论因此失效）；
  ② 声称「金标用例只打印不断言，acc 跌破 0.85 仍 exit 0」，与 [test_intel_domain_golden.py L49](file:///Users/duke/Documents/hotspot/backend/tests/test_intel_domain_golden.py#L39-L52) 的 `assert acc >= THRESHOLD`（附 mismatch 清单）直接冲突；
  ③ 声称前端 `KpiPanel` 残留 `fetch('/api/ops/kpi')`，`grep -rn 'ops/kpi' frontend/src/` 实测 **0 命中**；
  ④ 声称 `metric_registry` 消费位无 CI 保护，`backend/tests/test_metric_registry.py:30` 实为 `assert definition["consumers"], metric_id`。
  据 AGENTS.md F5 纪律（复核失效须换视角重跑），已按**反造假硬约束**（引用路径须先确认存在、行号须附原文片段、数字须附复算命令与实际输出、不可复算项必须写「无法判定」）重派 reviewer。
- **风险 / 后续**: 首派终版报告 + 重派 S1~S11 报告均已回收，本代理对**每一项**独立复算（命令与输出见 `reviews/B-R0.5-C5B2.md`），
  复核文件已随本批落盘 → F5 Blocker-1（复核缺失）闭合。仍**不**据此声称 R0.5 原样闭合：A-5「人工金标」为替代口径、
  分域 non-other 80.9%<85%、C-5 ≤60 未达成（68>60）三项硬缺口按遗留挂账。
