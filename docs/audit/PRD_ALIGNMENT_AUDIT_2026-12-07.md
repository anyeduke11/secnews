# PRD 对齐审计 — v0.9.0 收口批（R0.5 量化闭合 + C-5 第二批退役 + G-V 验证层）留痕

- **日期**: 2026-12-07
- **关联**: `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` §1 G-V / §2 CR-1·CR-3 / §3 R0.3·R0.5·C-5、`docs/audit/FULLSITE_AUDIT_2026-12-05.md`（A-3 / A-5 / P0-3 / C-5）、`DEV_LOG.md [DEV-0519][DEV-0520][DEV-0521][DEV-0522][DEV-0523][DEV-0524][DEV-0525][DEV-0526]`、`reviews/B-R0.5-C5B2.md`、`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` 附录 B
- **性质**: 本批为执行既有审计方案（非新增产品设计），但**改了 API 表面积与 feature gate 集合**，故按根 `AGENTS.md` 规则 1 / 规则 11 留痕，并登记与权威 PRD 的偏差与不变更声明，避免静默漂移。

## 1. 与权威 PRD 的关系

### 1.1 已同步项（PRD 附录 B「关键代码事实速查」，DEV-0526）

C-5 第二批（DEV-0520）退役 6 个路由文件 + 删 `tech_stack` gate 键，使 PRD 附录 B 的 2026-12-02 版整体过时。本批按 AST 反推值人工同步：

| 维度 | 旧（2026-12-02） | 新（2026-12-07 复跑） | 权威口径 |
|---|---|---|---|
| Routers / core_routers | 93 / 73 | **81 / 71** | `scripts/generate_meta.py` AST |
| Services | 147 | **149** | 同上 |
| Migrations | 146 文件（编号至 149） | **150** 文件（编号至 153） | `ls backend/repository/migrations/*.sql \| wc -l` |
| Feature gates | 10（开 9 / 关 1） | **9**（开 8 / 关 1 = mcp） | `backend/config/feature_gates.toml` |
| pytest | 4,956 / 5 skip | **4,943 / 5 skip / 0 failed** | 本批复跑 + CI `backend` job |
| Vitest | 768 / 114 文件 | **845 / 117 文件** | DEV-0520 实测 + CI `frontend` job |

### 1.2 守卫缺口登记（Rule 12 失实回改）

PRD 附录 B 原前言写「架构数字受 `scripts/generate_meta.py --check` 门禁」——**该声称对 PRD 不成立**：受管文档集合实为
`scripts/generate_meta.py:80-88` 的 `AGENTS_DOC_SOURCES` 7 项（根 `AGENTS.md` / `CLAUDE.md` / `backend/api`·`backend/services`·`scripts` 三个 scoped `AGENTS.md` / `README.md` / `PROJECT.md`）+ `docs/ARCHITECTURE.md`，**不含本 PRD**。
这正是 2026-12-02→2026-12-07 期间 `--check` 全绿而 PRD 附录 B / §6.1 数字（Routers / core_routers / Services / Migrations / gates / pytest / vitest）
整体漂移、未被任何守卫发现的原因。
本批已将前言改为「PRD 不在受管集合内、须人工随批同步」，并把「是否把 PRD 纳入 `--check` 受管集合」列为待 owner 裁决的加固项（属新增机制，Rule 2/3 本批不擅自做）。

### 1.3 守卫逃逸发现与处置（本批复算新增）

`scripts/generate_meta.py` 的 `_AGENTS_NUM` 正则（`:93-96`）匹配 `core\s+routers?`（**必须空格**），
故受管文件里写成下划线形式 `core_routers` 的数字声明**完全不进校验**。实际命中：
`scripts/AGENTS.md:85` 写「及 **68** core_routers」——真实值 **71**（`backend/api/AGENTS.md:53` 的「71 个 core router」因用空格而受管且正确）。
探针证据（本代理复跑，非推测）：

```python
_AGENTS_NUM.finditer('及 68 core_routers / 150 迁移文件 / 21 MCP 工具)')      # -> []
_AGENTS_NUM.finditer('及 71 core routers / 150 迁移文件 / 21 MCP 工具)')      # -> [('71', 'core_routers')]
```

**处置**：本批按最小改动改文书写法（`68 core_routers` → `71 core routers`），使该数字既正确又落入门禁；
`--check` 改后 7/7 OK。正则扩围 `core[_\s-]routers?` 列为**后续可选加固**（需先验 `--fix` 回写不会误伤
`ARCHITECTURE.md` L7 的 JSON 槽位 `"core_routers": 71`），本批不擅自改核心脚本（Rule 2/3）。

## 2. 显式偏差登记（Rule 7：冲突/缺口不折中、不粉饰）

| # | 计划/审计条款 | 实际执行 | 判定 | 影响与验收 |
|---|---|---|---|---|
| 1 | C-5 出口「零消费端点 ≤60」 | 第一批 + 第二批共退役 26 端点后实测 **strict 80 / 扣外部 agent 面 12 → 68**，仍 > 60 | **不成立** | 压入 ≤60 须退役未点名域（sources 17 / observability 11 等），超出 C-5 点名范围 → 待 owner 裁决是否开第三批；台账算术已修正（不可复现的条件减法已删） |
| 2 | A-5 / P0-3「人工金标 ≥85%」 | 金标集 `_meta.annotated_by` 明写 **AI-annotated + rubric（非人工）**；整体 88.5% ✓ 但分域 `threat_intel` **4/10=40%**、non-other 合并 **55/68=80.9% < 85%** | **部分成立** | headline 由 `other` 类主导（122/132=92.4%）。人工金标与重点域确率挂账；`_meta.acceptance` 原文只写「≥100 条 ≥85%」未限定子集，故按原文成立、按 P0-3 语义不成立——两种解释均已在 `reviews/B-R0.5-C5B2.md` §2.4 落证 |
| 3 | CR-3「路由数 36 → ≤30 + 路由静态守卫测试」 | 守卫测试**存在**（`frontend/src/routes/__tests__/nav4_shell.test.tsx`：一级恰 4 / `path=` 唯一 / chip 3-3-5-3）但**不锁总数**；仓内可复算口径 unique `path=` **50**（`<Route` 55，含 5 个无 path 嵌套容器），与「36」无桥接 | **无法判定** | 需 owner 先裁决「路由」计量对象，再把阈值写进守卫；本批不擅自改口径 |
| 4 | C-5「`tech_stack` 域整体退役」 | **仅路由面 + gate 键 + 前端消费面**退场；`backend/services/tech_stack_service.py`（1188B）零外部引用、`tech_stack_repo.py` 仅被该 service 引用、表 0 行但 `services:149` 仍计入 | **口径纠偏** | 孤儿清理属 C-5 第三批（含 DDL DROP migration），本批不做（Rule 3） |
| 5 | 410 垫片生命周期 | `_RETIRED_PREFIXES` 5 → 12 条，`sunset_date=0.9.0` | **待摘除** | 0.9.0 发版后按 sunset 摘除垫片并出 migration；RUNBOOK / 冻结清单已登记 |
| 6 | R0.2 轮换 `AGNES_API_KEY` | 密钥在 owner 侧，开发面无法执行；附加 24h 观测报告随之待补 | **blocked（owner 侧）** | 连续登记于 DEV-0499 / 计划 §3 R0 执行状态，非开发面欠交付 |
| 7 | R0.5「生产库 re-tag 已收敛」 | 登记「154 行转移矩阵」经复算证伪（脚本按 `旧->新` 聚合，5 域 ≤20 组合）；实测全文 **13 行**／聚合 **6 行**、`examined=10676 changed=13`；`apply` 无仓内工件 | **数字回改 + apply 无法判定** | `changed=13≠0` 根因 = 常驻 `run.py`（PID 28412，08:25:58）早于规则 mtime（10:06）→ 旧规则回写；已在 `docs/RUNBOOK.md` 新增「改规则 → 重启后端 → re-tag 收敛 → 复算」操作序 |

## 3. G-V 验证层闭合证据（计划 §1）

- **CI 全绿**：run **`47765714514`** · headSha `b18fd40f8882936c7cfb787485932cf939903052` · `status=completed / conclusion=success`。
  逐 job 复算（`gh run view 47765714514 --json jobs` + 起止时间差）：
  `backend` **1020s success**、`e2e-smoke` 89s、`frontend` 71s、`backend-core-only` 29s、`agent-engine` 27s、`weekly-m2-verify` skipped（weekly 触发）。
  `backend` 跑满 1020s 是「真实执行」的直接证据，与 DEV-0522 修复前「0 秒即红」形成对照。
- **带超时机械化**：`scripts/check_ci_workflows.py` C3 断言（凡含 `steps` 的 job 必须声明 `timeout-minutes`），
  由 pre-commit 钩 `ci-workflows-parse` 执行；正例 exit 0 / 两个负例 exit 1（DEV-0524 验证）。
- **诚实口径**：DEV-0524 提交后两次 docs-only push 触发的 run 中，`47782261754`（`c46714b6`）被
  `concurrency.cancel-in-progress: true`（`ci.yml:15-17`）在新 push 时**取消**（非失败）；
  tip run **`47782622505`（`589a244e`）→ `status=completed / conclusion=success`**（docs 治理批同样过 6 job 门禁）。

## 4. F5 复核（AGENTS.md 批次收尾门禁）

`reviews/B-R0.5-C5B2.md` 已落盘（2026-12-07）：合并首派终版 F-01~F-14 与重派 S1~S11，实现侧代理对**每一项**独立复算后给三态结论。
总体判定：**F5 程序门禁成立**；**R0.5 部分成立**；**C-5 ≤60 不成立**。
两派 reviewer 均存在引用缺陷（首派中间输出 4 处不存在文件/冲突引用、重派 1 处 `golden.py:43` 假引用），已在复核文件 §0 记载并「采结论、剔引用」。

## 5. 结论

- 本批**不新增**产品设计、不新增一级入口、不新增端点（CR-1 净增 0；`@router.*` 430→422→383 单调不升）。
- 权威 PRD 已按 §1.1 同步数字，并按 §1.2 纠正「受管门禁」失实声称。
- §2 七项偏差按 Rule 12 全部如实登记，其中 3 项为**未达成/无法判定**，不以 headline 数字替代。

## 6. 交付链与「docs 批 CI 自循环」边界（Rule 12 如实留证）

收口批 commit 链（均已 push，`origin/main` = 链尾）：

| commit | 内容 | 触发 run | 终态 |
|---|---|---|---|
| `b18fd40f` | DEV-0523/0524 代码 + 守卫 | `47765714514` | **success**（backend job **1020s**） |
| `c46714b6` | F5 复核落盘 + 失实回改（docs） | `47782261754` | **cancelled**（被后续 push 抢占） |
| `589a244e` | DEV-0525 登记 + DEV_LOG 拆分（docs） | `47782622505` | **success** |
| `f0b9ebed` | DEV-0526 PRD 纠偏 + 守卫逃逸修复（docs） | 被 `37062288` push 抢占 | **cancelled**（实测） |
| `37062288` | 计划 CR-3 口径注记（docs） | run `47786110319` | **cancelled**（被 `29b1391e` push 抢占，实测） |
| `29b1391e` + 本留痕批 | 计划状态行收口定性 / 交付链留痕（docs） | **链尾 commit 的 run** | 按 §6 边界声明不回写仓库，终态在会话侧汇报 |

**边界声明**：`concurrency.cancel-in-progress: true` 决定「每次 push 取消上一个在跑的 run」，
因此**逐次把 docs 批 CI 终态写回仓库会形成「提交→触发 CI→再提交」的无终止循环**。
本批据此定规：CI 绿灯权威证据 = **最后一个含代码/门禁变更的 run**（`47765714514`）+ 已完成的 docs 批 run（`47782622505`）；
链尾 docs-only run 的终态在会话侧汇报留证，不再回写仓库。
