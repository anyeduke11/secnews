# DEV_LOG 归档：DEV-0594 ~ DEV-0594

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-28 12:16 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0594] 2026-12-24 · 前端测试/构建链升级收口（Vite 5→7.3.8 + Vitest 2→4.1.12 + jsdom 25→31.3.0，dev 链 audit 12→0，覆盖率门禁按新口径重定基线）

- **时间**: 2026-12-24
- **类型**: 依赖安全收口 + 测试度量口径迁移（承接 `FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` S1；前序 DEV-0586 立项、DEV-0576 生产依赖清零）
- **关联模块**: `frontend:toolchain`, `ci:frontend`, `docs:audit`
- **关联文件**: `frontend/package.json`、`frontend/package-lock.json`、`frontend/vite.config.ts`、`frontend/src/test/setup.ts`、`frontend/src/shell/DegradedBanner.test.tsx`、`frontend/src/components/settings/AutoIntakeCard.test.tsx`、`frontend/src/components/shared/editorial/InfiniteCanvas.test.tsx`、`frontend/src/components/search/UnifiedSearchPage.test.tsx`、`.github/workflows/ci.yml`、`README.md`、`PROJECT.md`、`frontend/src/AGENTS.md`、`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md`、`docs/SECURITY_AUDIT.md`、`reviews/B-FRONTEND-DEPS-2026-12-24.md`（复核报告）、`reviews/dispatch/REVIEWER_TASK_2026-12-24_DEV0594.md`（派发书）
- **问题描述**: 2026-12-20 立项时 devDependencies 余 10 条（4 critical / 6 moderate）；2026-12-24 复查增至 **12 条（4 critical / 2 high / 6 moderate）**——新增 `jsdom`/`parse5` 两条 high（`jsdom 20.0.0–27.0.0`，修复版 31.3.0），「先顶着」期间敞口还在扩大。此前实测「vite 7 + vitest 4/5 必然把覆盖率门禁打红」，被记为唯一阻断点。
- **实现思路**（含技术决策原因）:
  - **第一性原理定位阻断点**：不是覆盖率下降，是**度量器换代**。旧 `@vitest/coverage-v8` 统计 Vite 转换后的**生成行**（30,977 行）；同源码换 istanbul 得 **8,650 行 / 9,020 分支**，与新 v8 逐项吻合 ⇒ 新旧数字不可比。故按 `FRONTEND_REWRITE_V1_PLAN.md` §7.2「基线 = 当前实测、只升不降」的**原意**换尺重测基线，而不是把覆盖率真降 20pp。
  - **最小跨版本**：`vitest 4.1.12`（4.1.11 起已修 `<=4.1.10` critical）+ `vite 7.3.8`（vitest 4 peer 接受 `^6 || ^7 || ^8`，**不需要 Vite 8**）+ `jsdom 31.3.0`（新 high 必需）+ `plugin-react 5.2.0` + `jest-dom 6.9.1`。
  - **不升 Vite 8**（Rolldown 移除 `manualChunks` 对象形式、无安全收益）与 **不升 Vitest 5**（无额外安全收益）⇒ 单独立项，见立项文档 §5/§7。
  - **新阈值**：lines 68.9 / statements 66.3 / functions 61.7 / branches 60.4 = 提交态多轮实测下界（69.09/66.50/62.02/60.61）− 约 0.2pp。复核指出原阈值 lines 余量仅 0.09pp 过薄；同机多轮复测到 functions 汇总差 6 个点（0.17pp），故按「实测下界 − 0.15～0.2pp」重定。
- **核心变更**:
  - `package.json` 6 行版本变更；`package-lock.json` 重解析（292 包；npm 12 默认拦 install scripts，实测 esbuild 二进制可用）。
  - `vite.config.ts`：阈值换新口径 + 注释说明迁移依据与余量。
  - 测试修正 5 处：`setup.ts` 改 `@testing-library/jest-dom/vitest`；`DegradedBanner.test.tsx` 把 `mockHealth()` 工厂返回类型改为 `typeof fetch`（1 处替代原 6 处赋值断言）；`AutoIntakeCard.test.tsx` 的 `stubFetch` 参数改 `(payload?: unknown) => void`；`InfiniteCanvas.test.tsx` 改**数值解析**断言（jsdom 31 省略零值/规范空格）；`UnifiedSearchPage.test.tsx` 断言内联 `var(--accent)` 声明（jsdom 31 不再解析 inline `var()`）。
  - `ci.yml` 覆盖率步骤注释同步最终阈值 68.9/66.3/61.7/60.4（复核回改后二次校准）；README / PROJECT / `frontend/src/AGENTS.md` 的 Vite 5→7 字样。
  - 文档：立项文档 §3.4–§3.7 重写（含同源码对照表）、§4.2 Electron Chromium 实测关闭未证实项、§5 执行顺序与 §7 决策卡更新；`docs/SECURITY_AUDIT.md` 新增 §3.8 并更正 §3.7「需跨 vitest 5/Vite 8」的过严表述。
- **测试验证**（本轮实跑）:
  - `npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` → **found 0**；`npm audit --registry=https://registry.npmjs.org` → **found 0**（升级前 12：4C/2H/6M）。
  - `npx tsc --noEmit` → **0 错**。
  - `npx vitest run --coverage` → **131 files / 945 tests 全绿**（提交态 = CI；主工作树另含并行批次未提交的 `advice.flow.contract.test.ts`，故当时显示 132/946）；Lines 69.09 / Statements 66.50 / Functions 62.02 / Branches 60.61（阈值 68.9/66.3/61.7/60.4 全过；多轮区间 lines 69.09–69.14 / statements 66.47–66.60 / functions 61.85–62.23 / branches 60.58–60.68）。
  - `npx vite build --logLevel error` → **rc=0**；`vendor-echarts` 625,333 B（升级前 625,932）、`vendor-react` 181,539 B（前 181,595），未增大。
  - Playwright `--grep @smoke`（隔离 8899/8124 + 临时库）→ **9/9 passed**（四菜单直达、移动抽屉、对比度 AA）。
  - CI 口径 **Node 22.24.0** 干净安装：`npm ci` 240 包 → 945/945 全绿 → audit 0/0 → build rc=0（CI run 51501248405 全 job 绿）。
  - **独立复核**：`reviews/B-FRONTEND-DEPS-2026-12-24.md` 共 10 行断言 —— 9 行「成立」，1 行（7a 文档数字）「基本成立，1 处口径差异」，无「不成立」（关键项 4「阈值是否放水」由复核者用 vitest 2 + istanbul 在旧源码独立复现 69.06/60.02/61.84，确认是度量口径换代）；复核提出的 2 项已采纳：① 文档测试计数校准为提交态 131/945（132/946 含并行批次未提交文件）；② 阈值余量由 lines 0.09pp 加厚到约 0.2pp。
  - `generate_meta.py --check` OK（提交态: 86 routers / 76 core / 158 services / 21 mcp_tools；工作树因并行批次未提交代码显示 85/79）；`generate_agent_docs.py --check` OK；`check_prose_numbers.py --check` OK。
  - 兼容性反证：5 处测试修正在**旧栈（vitest 2 + jsdom 25）与新栈（vitest 4 + jsdom 31）均全绿**，两步可独立回滚。
- **潜在风险**: ① 新口径对「单语句大字面量」粒度粗（`App.tsx` 13 行→1 行、`messages.*.ts` 360 行→1 行），文件级覆盖趋势需另看 statements 维度；② `npm ci` 在 npm 12 下默认拦 install scripts，本机实测 esbuild 可用，但新环境首次安装需确认 `allowScripts` 策略；③ 全量后端 pytest 已在隔离 worktree（= 提交态 HEAD，剔除并行批次未提交改动）复跑：**5,333 passed / 17 skipped（471.29s）**；主工作树因并行批次存在未提交后端改动，其结果不可用于本批判定；④ Vite 8 / React 19 仍未做（立项文档 §5 S2/S3、§7 决策卡）；⑤ 沙箱目录 `.v*sim` 已于收口前清理（当前不存在）；⑥ 本地 8898 上的 dev server 启动于升级前，需重启才走 Vite 7。
