# 独立只读复核任务：DEV-0594 前端测试/构建链升级

你是**无上下文的独立复核者**。只凭仓库原文、git 历史与你自己实跑的命令下结论。
**禁止修改任何文件**（只读）；禁止 `git commit` / `git push` / `git checkout` / `git stash`。
需要临时产物时只写 `/tmp/`。

## 环境
- 仓库根：`/Users/duke/Documents/hotspot`（绝对路径）
- 目标提交：`fd281a3e`（`git show --stat fd281a3e`）
- 前端：`cd /Users/duke/Documents/hotspot/frontend && npx vitest run --coverage`
- 审计源：必须带 `--registry=https://registry.npmjs.org`
- 注意：工作树里有**另一个并行批次的未提交改动**（backend/、docs/v0.11.0/ 等）。**不要**把它们算作本提交的问题；只看 `fd281a3e` 的内容。工作树状态的 `generate_meta --check` 可能因他批未完成而红，这不算本提交的缺陷。

## 要复核的断言（逐条给结论）
1. `fd281a3e` 只含 14 个文件，且都在 `git show --stat fd281a3e` 里；没有混入无关改动（特别检查 `.github/workflows/ci.yml` 只有阈值注释 3 行变化）。
2. `frontend/package.json` 的 6 处版本变更与提交信息一致；`frontend/package-lock.json` 与之一致（`npm ls vite vitest jsdom @vitejs/plugin-react @vitest/coverage-v8` 无 invalid）。
3. **审计清零**：`npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org` 与 `npm audit --registry=https://registry.npmjs.org` 均为 0；并核对提交前是 12（4 critical / 2 high / 6 moderate）——用 `git show 6cdaf612:frontend/package.json` 起一个隔离副本自查（可只用 `/tmp`）。
4. **覆盖率阈值重定是否「放水」**：这是最关键一条。提交把阈值从 lines 57.05 / statements 57.05 / functions 57.42 / branches 76.39 改为 69.0 / 66.4 / 61.7 / 60.5。
   提交方的论证是「vitest 4 的 coverage-v8 换了度量口径，新旧不可比」。请**独立验证**：
   - 在 `fd281a3e` 上跑 `npx vitest run --coverage`，记录 lines/statements/functions/branches 的 **covered/total**；
   - 自行判断「covered 的绝对数是否下降」——若分支/函数的 **covered 数上升**，则说明门禁没有以牺牲真实覆盖为代价；
   - 检查 `frontend/vite.config.ts` 的阈值是否**低于**实测值且留有余量（不是恰好等于）。
   - 若你认为「换尺重定基线」不可接受，请给出**可复现的反证**（例如：同一源码用旧栈复测得到不同结论）。
5. **测试改动是否削弱断言**（逐条看 diff）：
   - `src/test/setup.ts`（jest-dom/vitest 入口）
   - `src/shell/DegradedBanner.test.tsx`（mock 类型）
   - `src/components/settings/AutoIntakeCard.test.tsx`（vi.fn 参数类型）
   - `src/components/shared/editorial/InfiniteCanvas.test.tsx`（字符串 contains → 数值解析）
   - `src/components/search/UnifiedSearchPage.test.tsx`（`toHaveStyle({color:'var(--accent)'})` → 断言 `style` 属性含 `var(--accent)`）
   **重点判断第 5 项**：新断言是否仍能因业务逻辑变化而失败？给出你的判断与理由，不要只看「测试通过」。
6. **构建未被破坏**：`npx vite build --logLevel error` rc=0；`dist/assets` 中 `vendor-react` / `vendor-echarts` 仍存在（Vite 7 下 `manualChunks` 对象形式仍有效）；主业务 chunk 未显著增大。
7. **文档与实测一致**：`docs/audit/FRONTEND_MAJOR_UPGRADE_BACKLOG_2026-12-20.md` §3.5/§3.7 的数字与你实跑是否一致（允许 ±0.1pp 的 Node 版本差）；`docs/SECURITY_AUDIT.md` §3.8 的命令与结论是否与仓库现状相符。
8. **可回滚性**：`git revert fd281a3e && npm ci` 是否能回到升级前（只需论证 diff 是否自包含：有无数据库迁移、有无不可逆配置）。

## 输出
写入 `reviews/B-FRONTEND-DEPS-2026-12-24.md`（这是你唯一允许写的文件），格式：

```markdown
# B-FRONTEND-DEPS-2026-12-24 独立复核（fd281a3e）

| # | 断言 | 结论 | 复现命令 | 关键输出 |
（结论只用：成立 / 不成立（附复现命令 + 实际输出）/ 无法判定）

## 复核限制
（你没能验证的部分，如实写）
```

**不要**采信提交信息或文档里的自述数字；每个结论都要有你自己的命令输出。

## 便利（可选）
已有一个隔离 checkout 在 `/tmp/hs-verify`，它就是 `fd281a3e` 的内容且 `frontend/node_modules` 已安装（Node 22.24 可执行文件在 `/tmp/node-v22.24.0-darwin-arm64/bin`）。
主仓库工作树混有他批未提交改动，若要「只看本提交」，在 `/tmp/hs-verify` 里跑前端命令更干净。
**注意**：如果你在 `/tmp/hs-verify` 里跑，`package-lock.json` 是提交态，请用 `npm ls` 校验而不要 `npm install` 改它。
