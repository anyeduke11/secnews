# 自动化任务综合评审（2026-12-24）

> **评审对象**：本仓库全部「自动化任务」的产出结论，分四类——
> ① CI 门禁（`.github/workflows/ci.yml`）② pre-commit / ZCode 钩子 ③ 审计与消融脚本（`docs/audit/*_2026-12-22.*`、`scripts/check_*/audit_*`）④ 产品调度器 job（`backend/scheduler/`）。
> **证据基线**：HEAD `6cdaf612` + 未提交工作树；活库 `backend/hotspot.db` 只读（`file:...?mode=ro`）；本机 macOS sandbox-exec 不可用（rc=71，既有环境限制）。
> **方法**：只读源码/配置/测试 + 复跑门禁脚本 + 只读 SQL 实测运行事实。实现侧不自评 PASS；批次复核见 `reviews/B-automation-2026-12-24.md`。
> **配套计划**：`docs/superpowers/plans/2026-12-24-automation-remediation.md`（第 2 项整合后的优化方案）。

---

## 0. 结论先行

1. **方向正确，但有三个结构性缺口**：自动化门禁只守「代码面」（架构数字/ruff/tsc/单测），不守「运行事实」与「契约形状」；产品自动化 job 用「进程成功」冒充「业务有产出」；门禁自身卫生差（一半 check 脚本没接入、个别门断言的是 CI 里不存在的运行数据）。
2. **审计 2026-12-22 已如实暴露这些缺口**（P0 缺陷全部落在门禁盲区，绿测试却漏网），本评审的增量是把「为什么漏网」机制化归因，并把「未落实的改进」整合成可排期计划。
3. **本轮仅落地 1 项零风险修复**（intel_extraction 静默 ok 盲区 → `job_runs.meta_json` 可观测 + 守卫测试）；其余门禁卫生/自动化补充项按计划交 owner 就关键选项拍板后再动，避免自作主张改 CI 口径。

---

## 1. 自动化任务盘点（四类 + 门禁状态实测）

### 1.1 CI 门禁 job（`ci.yml`）

| job | 触发 | 关键 step | 本轮判定 | 性质 |
|---|---|---|---|---|
| `backend` | push/PR | gitleaks、ruff、pip-audit、pytest+coverage≥88、core 分类、`generate_meta --check`、`check_prose_numbers --check`、`generate_agent_docs --check`、mimosa(best-effort)、`check_docstrings`、`check_warm_refs`、`check_graph_schema`、`check_retention_decay` | 守代码面强、守运行/契约弱（见 §2-A/B） | 主体有效，含 2 个死门（§3.3） |
| `backend-core-only` | push/PR | 关 2 gate 启动 + `test_feature_gates` | 有效（组合矩阵） | ✅ |
| `frontend` | push/PR | `npm audit`（生产阻断 / dev 仅报告）、tsc 硬阻断、vitest+coverage、vite build | 有效 | ✅ |
| `weekly-m2-verify` | 周日 | 全环境 pip-audit（报告）、optional 路径审计、DB 体积巡检、COLD 加密校验 | **报告模式为主**（新 CVE 不可控，刻意不阻断）；缺陷=失败只发 `::warning::`，无人看即静默 | ⚠ 需聚合可见性（§3.2） |
| `agent-engine` | push/PR | pnpm typecheck + vitest | 有效 | ✅ |
| `e2e-smoke` | push/PR | Playwright `@smoke` 子集（自起 uvicorn 8123 + 临时库 + 禁调度器） | 有效但覆盖面窄（仅壳层冒烟） | ⚠ 扩面见计划 A4 |

### 1.2 pre-commit / ZCode 钩子

- **pre-commit**（`.pre-commit-config.yaml`）：ruff、`generate_meta --check`、`harness_analyze --check`、frontend tsc、`check_ci_workflows`、gitleaks（缺失则跳过）。与 CI step 一一对应，口径一致。✅
- **ZCode 钩子**（`scripts/hook_runner.py` + `hooks/{bash_risk,post_edit_quality}.py`，全部 **warn-only 永不阻断**）：post-edit 只镜像 `check_docstrings` / `harness_analyze` / `generate_meta` 三项 + Tailwind 提醒。**不跑 route-smoke / 契约测试** → 这正是 F-01(actions 500)、F-06(审批一屏断裂) 能进主干的直接原因（编辑后无任何「该端点可被真实请求」的即时反馈）。⚠ 见计划 A2。

### 1.3 审计与消融脚本（`scripts/`）

- `scripts/` 共 **130** 个 `.py`；其中 `check_*`/`audit_*` **23** 个，**仅 7 个**接入门禁（CI / pre-commit / hooks / scheduler），**16 个为孤儿**（详见 §3.3）。
- 2026-12-22 深审证据齐全且可复跑：`api_e2e_results_*.json`（398/398 operation 实测）、`controls_e2e_results_*.json`（含 `.rerun.json`）、`ablation_v0110_results_*.json`、`gate_ablation_*.json`、`boundary_ablation_*.json`、`zero_consumption_*.json`。**问题不在证据，在结论回收**：这批脚本产出后只有「读报告→人写计划」一条回路，没有「结论→守卫测试」的自动化收口（见 §2-C）。

### 1.4 产品调度器 job（58 个）

只读 SQL 实测（2026-12-24）：

| 观察 | 实测 | 判读 |
|---|---|---|
| job 执行成功语义 | `_runtime.py` 的 `@instrument_job` 仅在 job **返回 dict** 时写 `job_runs.meta_json`；返回 `None` 则 meta 为空 | 多数 job 只证明「没抛异常」，不证明「有产出」 |
| `intel_extraction` | 12-22~24 窗口 job_runs **8 ok + 1 failed**（12-24 出现 1 次 failed），但 `intel_items` 自 **12-17 起零新增**，且所有 ok 轮 `meta_json` 全空 | **静默 ok 典型样本**（本轮已修，§3.1）；覆盖缺口归因见计划 A8（停机 + 重启降频可解释大部分；另有 `start_job_run` 吞错的潜在漏记通道待查，DEV-0593） |
| 告警量 | `observability_alerts` 近 3 日每天 2 critical + 22 warn，**全部未 ack**，多为 `api.error_rate_pct`=100% 的空流量噪声 | 自动化报警本身噪声化，无「噪声抑制」门 |
| K1 分子 | `v1_knowledge` 近 7 日仅 1 条 | 与供给盲区同源（审计 §6.2） |
| LLM 通道 | 近 3 日 agnes 失败占比高（12-22 430/682），pi 7 日 2795/3022≈92.5% ok | FR-2 通道质量未达 ≥80%/per-provider（审计口径） |

---

## 2. 系统性缺口归因（「为什么绿了却漏网」）

| 缺口 | 机制 | 审计 2026-12-22 的实证 | 后果 |
|---|---|---|---|
| **A. 门禁只守代码面，不守运行事实** | 门禁测「单元逻辑/类型/数字一致」，不测「活库生产产出」 | 18 FR 中成立仅 3；K2/K3 生产 run/adoption/attention 全为 0，但后端 5,327 passed 全绿 | 「绿」≠「能用」；K1 1/708=0.14% 却门禁全过 |
| **B. 契约形状无人守** | route smoke 只覆盖 161/398 无参 GET；组件测试用扁平 mock | F-01 actions/generate 500、F-06 审批一屏 `{flow:{steps}}` vs 前端 `steps` 断裂 | 参数化写端点/跨端契约缺陷稳定漏网 |
| **C. 审计结论无「守卫化」回路** | 审计→报告→人读→（有时）写计划；无「把 finding 变成会失败的测试/门禁」的机械步骤 | F-04/F-05/F-10 等审计后靠人工才补测 | 同类问题可在下次审计前复现 |
| **D. job 用「进程成功」冒充「业务有产出」** | `ok` = 函数没抛异常（meta 为空即无法区分） | intel_extraction 多次 ok 却零产出、meta 全空；告警噪声化 | 供给枯竭/通道劣化在 job 层「看起来正常」 |
| **E. 门禁自身卫生差** | 孤儿脚本、死门、陈旧工具、报告模式静默失败 | §3.3 | 门禁可信度受损；本地必红门让人忽略真信号 |
| **F. job_runs 写入静默吞错** | `start_job_run` 写库失败返回 `None`、`finish_job_run(None)` 不 INSERT（"所有写操作吞错永不阻塞"） | A8 排查中发现（DEV-0593）：12-18 仅 37 条真实 ok，intel_extraction 当日 0 条 ok（仅 1 条 missed），无法据此断言「执行了」 | 任一 job 都可能「跑了但没记录」→ 运行事实不可信；与 D 叠加放大盲区 |

---

## 3. 已落地（本轮，已验证）

### 3.1 intel_extraction 静默 ok 盲区修复（DEV-0591）

- **做什么**：`maintenance.intel_extraction_job` 返回类型 `None → dict`，各退出路径写 `candidates/created/confirmed/outcome`（背压加 `backlog/cap`；异常 `outcome='crashed'` 且 `errors=1`，使 `@instrument_job` 记 `status=failed` 而非假 ok）。`@instrument_job` 早已支持 dict→`job_runs.meta_json` 与 `errors>0→failed`，**零业务逻辑变更**。
- **对你意味着什么**：以后调度器每次跑完 intel 提取，`job_runs.meta_json` 里能直接看到「本轮没东西可做(no_candidates)」还是「提取了 N 条(extracted)」——供给枯竭会立刻可见，不再被一串 ok 掩盖。在「系统 → 任务运行记录」可查。
- **验证（实跑）**：新测试 `test_intel_extraction_job_metrics.py` **4 passed**（含 crash→`errors>0` 用例）；monkeypatch 负例（旧 `return None`）→ 断言失败（守卫可失败）；`test_intel_service.py` 17 passed；ruff clean。
- **状态**：✅ 已验证。

---

## 4. 未落实 / 未做（诚实登记，交计划）

下列均**未在本轮修改**，登记原因后进计划（第 2 项产物）：

| 项 | 为什么本轮没做 | 去计划 |
|---|---|---|
| 门禁卫生：16 孤儿脚本治理、2 个死门处置、2 个陈旧工具下线/修复 | 需 owner 就「删 vs 接入 vs 标废弃」拍板，避免误改 CI 口径 | §A1 / A3 |
| 把运行事实/契约检查接进 CI（空流量噪声门、契约形状守卫、job 产出守卫） | 属门禁口径变更 + 需逐个 job 改造，范围大 | §A4 / A5 |
| pre-commit/hook 补 route-smoke/契约即时反馈 | 会改 pre-commit 行为（影响每次提交体验） | §A2 |
| weekly 报告模式失败聚合可见性 | 涉及 CI 通知机制选择 | §A6 |
| 审计结论「守卫化」回路 | 流程改造，需落 RUNBOOK | §A7 |
| FR-2 通道质量 / FR-3 供给恢复 | 既有审计计划 P0-7/B6 范围，非本自动化评审范围 | 引用 `2026-12-22` 计划 |

---

## 5. 局限与边界（如实区分）

- **全量后端 pytest 未在本轮复跑**：本机 18 个 `sandbox-exec` 失败为既有环境限制（非回归）；本轮只跑定向（intel 20 passed + 新增 3 + 单测 17）。
- **活库只读**：本轮所有运行事实来自 `mode=ro` 查询，未写库；owner 专属写操作（许可/告警 ack/生产 run）不代签。
- **评审粒度**：对 130 个脚本做了「是否接入门禁」的机械盘点与关键 4 个 FAIL 门的手工归因；未逐个复跑 16 个孤儿脚本的语义正确性（列为计划 A1 的子任务）。
