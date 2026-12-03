# DEV_LOG 归档：DEV-0459 ~ DEV-0459

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-03 12:26 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0459] v0.8.12 收口增强①②③: 版本真源对齐 / KPI 代理口径注记 / 路由断言约定固化

- **时间**: 2026-12-01
- **类型**: 治理增强（non-core：版本真源 + 文档台账 + 1 面板文案 + 1 AGENTS 约定 + 1 测试类）
- **关联模块**: backend.version · docs.changelog · docs.progress · frontend.components.sentinel.advice · backend.api.agents
- **关联文件**: `backend/version.py` · `frontend/package.json` · `docs/CHANGELOG.md` · `PROGRESS.md` · `AGENTS.md` · `frontend/src/components/sentinel/advice/WorkbenchKpiPanel.tsx` · `backend/api/AGENTS.md` · `backend/tests/test_advice_api.py`
- **明细**:
  - **① 版本真源与台账脱钩修复**: `APP_VERSION` 0.8.10 → **0.8.12**（owner 裁决「直接 bump」），
    `version.py` docstring 按既有模板补 **v0.8.11**（引擎活化三件 / gate `agent_engine` 默认开 R1
    覆盖 D5=a / NAV4→NAV3 R4 / B2~B5）与 **v0.8.12**（KPI 面板 / `advice_suppressions` migration 145 /
    降 ai_fail / θ 周抽检）两段版本族说明；`frontend/package.json` 同步 0.8.12。
    `docs/CHANGELOG.md` 补 `[0.8.12]` / `[0.8.11]` 两节（原顶部只有 `[Unreleased]` + v0.8.10 P6）；
    `PROGRESS.md` 活跃段头从停在 2026-11-17 v0.8.9 刷到 2026-12-01 v0.8.12（含 G1 即日启动、
    全部改动未 commit、v0.9.0 重构裁决、v0.8.9 tag 待 2026-12-14 满窗）。
  - **② KPI 面板目标文案与生产量纲错配收敛**: `METRICS` 中 K3 / K4 目标串加 **「代理口径」** 标注
    （生产 `match_score` 为画像词面确定性分、K4 无独立人工动作台账）—— 原先表头只显示
    `目标 ≥0.70 / ≤0.10 次/条` 的验收阈值，与 tooltip 里的后端 notes 免责声明并存，
    G1 试点期 owner 易把代理值当真实达标度。
  - **③ `_IncludedRouter` 假阴性坑固化 + 断言推广**: `backend/api/AGENTS.md` 新增**硬约束 8** ——
    路由可达性断言必须走 `app.openapi()["paths"]`，**严禁** `{r.path for r in app.routes}`
    （本版本 `include_router` 生成 `_IncludedRouter` 节点无 `.path`，实测 97 routes 仅 8 个
    distinct path → 假阴性），并给出裸 `FastAPI()` 用例不证明生产装配的模板；
    同型断言从 `test_workbench_kpi_api.py` 推广到 `test_advice_api.py::TestRealAppRegistration`
    （`/api/v1/advice` + `/generate` + `/{advice_id}/adopt` + `/suppressions` 四端点 + 方法断言）。
- **门禁盲区修复（fail loud）**: `generate_meta.py` 的 `check_agents_version()` 正则要求
  `当前状态 (YYYY-MM-DD, vX.Y.Z)` **右括号紧邻版本号**，而根 `AGENTS.md` L3 实际写成
  `v0.8.10 · annotated tag ...)` → **不匹配即 `return []` 静默通过**，版本一致性校验长期失效。
  本次把 tag/release 留痕移出括号（改 `〔发布留痕：…〕`）使门禁**复活**，实证：
  正则现捕获 `0.8.12` 且与 `version.py` 一致 → `--check` 三行 OK。
- **验证**:
  - `.venv/bin/python3 -m pytest backend/tests/test_advice_api.py test_workbench_kpi_api.py
    test_agent_engine_b1.py -q` → **45 passed**（含新增生产装配断言；首轮该断言以
    `/api/v1/advice/adopt` 误判失败 → 核实真实路径为 `/{advice_id}/adopt` 后改正，
    证明该断言确有鉴别力）；`ruff check` → All checks passed。
  - `scripts/generate_meta.py --check` → exit 0（数字 94/53/151/73 + AGENTS 7/7 + **版本一致性复活**）。
  - `cd frontend && npx tsc --noEmit` → exit 0。
- **遗留**: `AGENTS.md` / `CLAUDE.md` / `PROJECT.md` / `README.md` / `docs/ARCHITECTURE.md`
  正文仍有多处「v0.8.10 主线」叙述（非头部声明，门禁不覆盖），随 v0.9.0 重构治理批统一改写。

- **落盘**: 还原点 commit **781ccd7**（main，工作树 0 脏文件，5 门禁全 Passed）；
  重构分支 **feat/v0.9.0-agent-native** 已从该点切出。拆四批提交**不成立**——pre-commit 的
  `generate_meta --check` 会 stash 未暂存改动，使文档批与代码批的数字/版本门禁互相失明
  （实测假失配 routers 94 vs 92、AGENTS v0.8.12 vs version 0.8.10），故合为单次基线提交。
  另: `gitleaks` 拦下 `generic-api-key` **误报**（同一条 `from backend.api import ...` 里并列两个
  以 `_api` 结尾的模块名，被正则当作 key=value），`gitleaks stdin` 复现证明拆行即不复现，
  未建 allowlist、未 `--no-verify`。
- **下一步 (v0.9.0 / owner 2026-12-01 裁决)**: ①写 `docs/v0.9.0/` 版本族计划 +
  治理改写（`frontend/src/AGENTS.md` 硬规则 0 解禁、权威 PRD 同步、
  `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-01.md` 留痕、DEV-0460 起号）；
  ②pi 二次开发四件（工具面放开 read/write/edit/bash —— **owner 已裁决连安全闸一并放开**，
  建议仍限 workspace 根 + 全量审计，作用域边界待 owner 确认 / R2 降级可见 API 字段 + 前端标识 /
  sessions+skills 接生产链路（现零调用方）/ P1-0 执行器接 `v1_runs` 需 migration 146+）；
  ③三页职责重构（资讯＝轮询 / 工作台＝知识+行动聚焦 / 设置＝功能设置+能力补齐）；
  ④Mac DMG（Electron 壳 + 内嵌后端，签名/公证凭据不入仓）。
