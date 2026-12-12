# DEV_LOG 归档：DEV-0530 ~ DEV-0530

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 00:09 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0530] 2026-12-08 · P2 治理批 · 零引用 mock 组件删除 + `_now_iso` 33 处收敛 + 版本单源守卫

- **类型**: 清理 / 重构 / 新增守卫；零端点增删（CR-1 净增 0），services 计数保持 149。
- **关联模块**: `frontend:sentinel` · `backend:time-util` · `release:version`。
- **背景**: 承接 `docs/audit/REPO_QUALITY_ANALYSIS_2026-12-07.md` 的 D8（工具函数重复）/ D9（原型外露）/ D7（版本号多套）。第一性原理复核后**只做可机械验证、低回归风险的三项**：
  D9 零引用死代码删除、D8 纯副本收敛、D7 加不变量守卫；**不做** D11（useQuery 迁移，见「未实现」）。

- **内容**:
  1. **D9 删零引用 mock 原型（DEV-0529 审计点）**: `frontend/src/components/sentinel/PersonalAgentWorkbench.tsx`（627 行，含硬编码
     `intelItems`/`initialKnowledge`/`initialActions` mock + `localStorage` 假数据）及其专属样式 `personal-agent.css`。全仓 grep 确认
     **零外部 import**、tsx 覆盖率 0%。整对删除。Vitest **117 文件 / 845 passed** 不动、tsc 0 错。
  2. **D8 `_now_iso` 33 处收敛**: 33 个模块（repository/api/services/scheduler/domain）各自定义 `def _now_iso(): return datetime.now(timezone.utc).isoformat()`
     —— 逐字节相同。新建 `backend/utils/time.py::now_iso()` 单一源，33 处改为 `from backend.utils.time import now_iso as _now_iso`
     （保留本地名 → 调用点 + monkeypatch 目标全部不变）。`ruff --fix` 清掉随之失效的 `datetime`/`timezone` 导入（F401 59 处 + I001 18 处）。
     另把 21 个「原 def 位置埋在中后段、import 落点跟着偏后」的 alias import **回迁到顶部 import 块**（E402 全仓 ignore 但
     埋没在 line 142/172 之类位置属反向污染）；迁后逐个 AST 核对 `late imports=0`。
     33 模块逐个 `importlib` 冒烟：32 个（除 util 自身）`_now_iso` 均可调用。
  3. **D7 版本单源守卫**: 新增 `backend/tests/test_version_consistency.py`——钉 `frontend/package.json` version == `backend/version.py`
     `APP_VERSION`（v0.8.10 置位记录 DEV-0437 明列这两处须同步）+ 两者均为 semver。**负例实证**：临时把 frontend 改 9.9.9 → 守卫变红，复原后复绿。
     **不校验 `desktop/package.json`**：其 version 由 `scripts/build_v5_dmg.sh` 消费命名 DMG（`Hotspot-0.9.0.dmg` 已本地构建），按里程碑
     独立前置于后端，属合法差异——故未改动它（避免破坏 DMG 构建）。

- **测试验证**:
  - 全量 pytest（排除本机容器不可用的 sandbox-exec / socket / port-probe 5 文件）: **4886 passed / 5 skipped / 0 failed**（746s）。
  - 定向 `_now_iso` 相关模块子集: **1122 passed / 2 skipped**。
  - 前端: `tsc --noEmit` 0 错；`vitest run` **117 files / 845 passed**；`vite build` 成功。
  - 静态门: `generate_meta.py --check`（81/71/149/150/21 OK）· `generate_agent_docs.py --check`（共享规则块一致）· `ruff check backend/` All passed。
  - 版本守卫负例: 注入漂移 → FAILED `test_frontend_package_version_matches_backend`；复原 → 2 passed。
- **潜在风险**: ① `_now_iso` 收敛后如需改时间格式只改一处，但**语义未变**（仍 UTC isoformat），对存量数据零影响；
  ② 若未来某模块需特殊时间语义（如本地时区），不能再复用该 util（现在它们全用 UTC，语义统一）；
  ③ `desktop/package.json` 0.9.0 与后端 0.8.12 的差异仍在，属发布里程碑口径，**正式 v0.9.0 置位时**应由 owner 统一 bump
  version.py + frontend/package.json（守卫会拦住漏掉 frontend 的情况）。
