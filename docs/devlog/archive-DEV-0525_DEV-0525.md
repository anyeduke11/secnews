# DEV_LOG 归档：DEV-0525 ~ DEV-0525

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-10 15:59 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0525] 2026-12-07 · v0.9.0 收口批 F5 复核落盘 + CI 绿灯终态回填 + 失实登记回改

- **类型**: 文档 / 治理批（登记回改 + 复核产物 + 运维手册补登）；零生产代码变更、零端点/路由变更（CR-1 净增 0）。
- **背景**: 收口批（DEV-0519/0520/0521）交付后 F5 门禁未闭合（无 `reviews/B-R0.5-C5B2.md` = 批次不算完成），且三处登记文本经复算证伪；同时 DEV-0523/0524 的 CI 终态一直「待 run」挂账。
- **内容**:
  1. **F5 复核产物落盘** `reviews/B-R0.5-C5B2.md`：合并两派 reviewer（首派终版 F-01~F-14 + 重派 S1~S11），本代理对**每一项**独立复算后给三态结论（成立 / 不成立 / 无法判定），附复算命令与实际输出。总体判定：**F5 程序门禁成立**；**R0.5 部分成立**（整体 88.5% 复算吻合，A-5 人工金标为 AI 替代口径、分域 non-other 55/68=80.9%<85%、`threat_intel` 4/10=40%）；**C-5 ≤60 不成立**（strict 80 / 扣 agent 面 68 > 60）。
  2. **三处失实文本回改**（Rule 12：回改而非删除，保留原证据链）：① DEV-0519 / CHANGELOG 的「re-tag **154 行**转移矩阵」→ 复跑实测全文 **13 行**／聚合 **6 行**、`examined=10676 changed=13`，apply 无仓内工件判**无法判定**；② DEV-0524 / CHANGELOG 的「首派 reviewer 输出**整体作废**」→ 拆分为「**中间输出**四处不采信（含两个不存在测试文件）、**同 agent 终版报告**复算后采信」，并披露重派 reviewer 自身的 `golden.py:43` 假引用；③ DEV-0520「`<Route` 55 持平 ✓」（CR-3）→ **无法判定**。
  3. **CR-3 判定精确化**（本代理复算，覆盖 reviewer F-09 的「无守卫」结论）：路由静态守卫**确实存在** —— `frontend/src/routes/__tests__/nav4_shell.test.tsx`（一级导航恰 4 项 / `path=` 声明唯一 / 二级 chip 3-3-5-3），但**不锁路由总数**；计划口径「36 → ≤30」与实测 `frontend/src/routes/index.tsx` unique `path=` **50**（`<Route` 55，含 5 个无 path 嵌套容器）无桥接定义 → 判**无法判定（口径未桥接 + 守卫不锁总数）**，挂账待 owner 裁决计量对象。
  4. **CI 绿灯终态回填**：run **`47765714514`** @ headSha `b18fd40f8882936c7cfb787485932cf939903052` → `status=completed / conclusion=success`，6 job = e2e-smoke / frontend / backend-core-only / agent-engine / **backend success**，weekly-m2-verify **skipped**（weekly 触发非红灯）。复算命令 `gh run view 47765714514 --json status,conclusion,headSha,jobs`。§1 G-V 出口「CI 全绿且带超时」由「无法判定」转**成立**（「带超时」由 DEV-0524 `scripts/check_ci_workflows.py` C3 断言机械化）。**job 级耗时已取得**（`jobs[]` 含 `startedAt/completedAt`；此前记「未取得」系 `--jq` 投影用错字段，已回改）：`backend` **1020s** / e2e-smoke 89s / frontend 71s / backend-core-only 29s / agent-engine 27s / weekly-m2-verify skipped —— `backend` 跑满 1020s 是「真实执行」的直接证据，与 DEV-0522 修复前 **0 秒即红**对照。
  5. **RUNBOOK 补登**：新增「intel_domain 分类规则热修与存量重标」节，兑现 DEV-0519 早已写下的「已补登 RUNBOOK」声称（此前该声称失实，`grep` 实测 RUNBOOK 无对应条目）。含「改规则 → 重启后端 → re-tag 收敛 → 复算」四步、现库实测 `threat_intel=156 no_ti_keyword=7 ratio=4.5%`、以及「dry-run 的 `AFTER(simulated)` 3.2% 是模拟投影 ≠ 现库实测」的口径区分。
  6. **CR-1 口径固定**：计划 §2 CR-1 行补 `@router.*` git 逐 ref 序列 `219d29ec`=430 → `41ae4918`=422 → `d2a492b3`=422 → `5315d3e8`=383 → HEAD=383（430→383 单调不升），并写明台账「398」出自 C-5 冻结清单「端点总数」口径（`V0.9.0_C5_ENDPOINT_FREEZE_2026-12-06.md:42/48`），与 `@router.*` 不同源不可混写。
- **关联文件**: `reviews/B-R0.5-C5B2.md`、`DEV_LOG.md`（DEV-0519/0520/0523/0524 回改）、`docs/CHANGELOG.md`、`docs/RUNBOOK.md`、`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`（§1 G-V / §2 CR-1·CR-3 / R0.3·R0.5 段 / C-5 第二批段）、`docs/SECURITY_AUDIT.md`。
- **验证**: 交付面 commit `c46714b6`（pre-commit `generate_meta --check` Passed / `gitleaks` Passed；docs-only 故 ruff·tsc·钩 skip）→ 已 push，`git ls-remote origin main` = `c46714b639…`；其触发 run `47782261754` 被 `concurrency.cancel-in-progress` **取消**（新 push 抢占，`ci.yml:15-17` 配置预期、非失败）；tip run `47782622505`（`589a244e`）→ **`conclusion=success`**。本批工作树**亲自复跑全量 pytest**：`4943 passed / 5 skipped / 0 failed` · **480.42s** · exit 0。所有回填数字均为本代理当次复算输出，非引用 reviewer。
- **风险 / 后续**: 本批不改变任何**硬缺口**事实：C-5「≤60」仍**不成立**（68>60）、A-5 人工金标仍为 AI 替代口径、分域 non-other 80.9%<85%、CR-3 口径未桥接、R0.2 密钥轮换在 owner 侧。`tech_stack` service/repo/表孤儿与 410 垫片 `sunset_date=0.9.0` 摘除待 C-5 第三批裁决。


- **类型**: 守卫测试补齐（AGENTS.md 规则 12「技术原则写成可执行守卫」）+ 复核流程留痕；零生产代码变更、零端点/路由变更（CR-1 净增 0）；CR-3 出口口径**无法判定**（见本条 F5 项与 `reviews/B-R0.5-C5B2.md` §2.5）。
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
