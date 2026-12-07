# DEV_LOG 归档：DEV-0496 ~ DEV-0496

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 12:17 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0496] 外部批登记收口配套：指标测试改判 + gitleaks 证据豁免

- **时间**: 2026-12-05
- **类型**: 收口配套批（指标桩与 `.gitleaks.toml` 已随 219d29e 入库，前端两处桩随 DEV-0494 提交入库）；无 migration
- **触发**: 登记外部会话整站修复批时全量复跑 + pre-commit gitleaks 拦截。
- **内容**: ① `backend/tests/test_metric_registry.py` 两条断言按 `metric_window` 契约改判
  （weekly/monthly 3 而非 2；`test_knowledge_and_review_metrics` 补播种窗口内 hotspot）；
  ② 前端两处桩跟随 DEV-0493 契约迁移修正（HEAD 态独立 worktree 复跑证实失败归属外部批、
  非 DEV-0494/0495 引入）：`shell/AppShell.test.tsx` makeFetch 补 `/api/metrics/today_intake`
  分支并把「壳不重复自发取数」计数口从 `/api/hotspots` 改到指标端点（`fetchIngested24h`
  已由热点 total 迁到注册表 value）；`SentinelHomePage.test.tsx` 真实数据驱动用例的头条
  证据从 `heading level=1` 改落 `h2.headline`（页面新增标题 h1 后原查询取到「资讯雷达」），
  并补断言页面标题 = 资讯雷达；③ 新增仓库根 `.gitleaks.toml` —
  `[extend] useDefault = true` 继承默认规则集（关键：pre-commit 不传 --config，
  仓库根配置文件会**整体替换**内置规则，漏写 extend 等于关闭密钥扫描），
  仅对 `reviews/B-P1-REPAIR-2026-12-04-R3.md` 的 `(disk|api)_sha256=<64hex>`
  复核完整性证据做「路径 + 行内容双约束」豁免。
- **验证**: `test_metric_registry.py` + `test_report_overview.py` 16 passed；
  `AppShell.test.tsx` + `SentinelHomePage.test.tsx` 46 passed（修前 2 failed 确定性复现）；
  gitleaks 门禁自检 —— 随机形态 AKIA 密钥对入暂存 `leaks found: 2`（默认规则未降级），
  AWS 文档示例值不报（gitleaks 默认 allowlist 自带，与本文件无关）；
  外部批提交 219d29e 五道钩子（ruff / generate_meta / harness / tsc / gitleaks）全 Passed。
- **挂账**: DEV-0493 引入页面标题 `<h1>资讯雷达</h1>` 后，`SentinelHomePage.test.tsx` 另
  16 处 `getByRole('heading',{level:1})` 「已加载」门禁退化为恒真（各用例后续断言仍有效，
  不致空转）—— 是否统一改盯头条节点待下批裁决，本批不冒险改写 16 处。
- **关联文件**: `backend/tests/test_metric_registry.py` · `frontend/src/shell/AppShell.test.tsx` · `frontend/src/components/sentinel/SentinelHomePage.test.tsx` · `.gitleaks.toml` · `DEV_LOG.md` · `docs/CHANGELOG.md`
