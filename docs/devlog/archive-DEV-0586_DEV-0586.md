# DEV_LOG 归档：DEV-0586 ~ DEV-0586

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-25 23:22 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0586] 2026-12-21 · 前端 dev 链依赖非破坏性修复（npm audit 17→10，仅 lock）

- **时间**: 2026-12-21 07:57–08:05
- **类型**: 依赖安全修复（devDependencies；零源码改动，`package.json` 逐字未变）
- **关联模块**: `frontend:deps`, `ci:npm-audit`
- **关联文件**: `frontend/package-lock.json`（唯一改动）、`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md`（§2 处置依据，本批执行其第 1 类）
- **问题描述**: DEV-0576 把生产依赖清零并转为 CI 阻断门后，devDependencies 仍有 17 条告警（5 critical / 5 high / 7 moderate），CI 只发 `::warning::` 无处置归属。其中 8 条可在补丁/次版本内修掉，剩余 10 条必须跨大版本（vite 5→8 / vitest 2→5）。
- **实现思路**: 只跑 `npm audit fix`（**非** `--force`），仅重解析 `package-lock.json`，不触碰 `package.json` 里的版本声明，避免任何破坏性升级；`--force` 会让 vite/vitest 直接跨大版本，属独立立项，不做。
- **核心变更**:
  - `frontend/package-lock.json`: 69 行变动（+28 / −41），修掉 `cross-spawn`/`glob`/`nanoid`/`postcss`/`postcss-selector-parser`/`semver`/`source-map-js`/`ws` 等 8 个包，移除无引用 `cssesc`
  - **零源码改动**：`git diff --quiet frontend/package.json` → 未改
- **测试验证**（全部本轮实跑）:
  - `npm audit --registry=https://registry.npmjs.org` → **10 vulnerabilities (6 moderate / 4 critical)**（修复前 17 = 7 moderate / 5 high / 5 critical；**high 已归零**）
  - `npm audit --omit=dev` → **found 0 vulnerabilities**（生产依赖口径维持清零）
  - `npx tsc --noEmit` → 0 错；`npx vitest run` → **131 files / 945 tests 全绿**；`npx vite build --logLevel error` → rc=0
- **潜在风险**:
  - ① 剩 10 条只能跨大版本修（vite 8 / vitest 5 / coverage 5），`fixAvailable` 全为 `isSemVerMajor`，已由 `docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` §3 立项，**不在本批**；
  - ② 部分包的 `resolved` 从 npmmirror 改指官方源（mirror 缺该版本），属预期副作用；
  - ③ 本批未联网跑 `npm ci` 干净安装验证，回滚方式为 revert 该 lock 改动 + `npm ci`。
