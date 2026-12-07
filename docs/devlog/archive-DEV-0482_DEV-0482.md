# DEV_LOG 归档：DEV-0482 ~ DEV-0482

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 17:33 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0482] 遗留页宽契约收敛（--read-w 令牌 + ReportPage .ed-tabs 收纳）

- **时间**: 2026-12-04
- **类型**: 前端样式契约批（DEV-0481 挂账⑤/d3 的低风险子集）；无版本 bump
- **触发**: owner 指令「Use Skill: design-taste-frontend 选择合适的风格继续优化整个前端布局和UI」。范围裁决经 AskUserQuestion：owner 选「**新增 --read-w 令牌，视觉不变**」（否决统一壳宽方案）。
- **内容（7 文件 +35/−15）**:
  1. **阅读栏宽度显式化**: `tokens.css` 新增 `--read-w: 896px`（与 `--shell-w: 1240px` 并列，= Tailwind `max-w-4xl` 等值 56rem）；`UnifiedSearchPage.tsx:126` / `TagsPage.tsx:99` / `ExtractPage.tsx:88` / `SecNewsAnalyze.tsx:73` 四处裸 `max-w-4xl` → `max-w-[var(--read-w)]`，页级文本流页面列宽自此单一来源（A/B 两档契约：数据网格铺满 `--shell-w` / 阅读流窄栏 `--read-w`）。
  2. **/report 样式族自持 + Tab 收纳编辑语汇**: `ReportPage.tsx` 显式 `import '../shared/editorial/pages.css'`（此前 `.ed-typo` 靠其他路由 chunk 全局副作用偶然生效）；日报/周报/月报 Tab 从 6 行内联 style（13px sans + ink chip）改为 `.ed-tabs`/`.ed-tab` 类（与 QualityDashboardPage 同源，含 role=tablist/tab + aria-selected）。
  3. **壳守卫 +2**（`nav4_shell.test.tsx`）: 锁 `--read-w: 896px` 存在、四文件消费 `max-w-[var(--read-w)]` 且裸 `max-w-4xl` 不得复活；锁 ReportPage 样式族 import 与 `ed-tab` 类串。
- **⚠️ 过程 fail loud（Rule 12）— rounded-lg 误改已回滚**: 按 Explore 审计报告「`rounded-lg`(8px) 应映射 `--radius-sm`」曾对 report 目录跑 `perl -pi -e` 批量替换（27 处命中，6 文件）。随后核查 `frontend/tailwind.config.js:101-111` 发现 **DEV-0475 批早已把 `borderRadius.{DEFAULT,sm,md,lg,xl,full}` 全部映射到 `var(--radius-*)` 阶梯**（`rounded-lg` 即 `var(--radius-lg)`=16px），替换反而把 16px 档位错改成 8px——属未申报视觉变化。`git checkout --` 还原 6 文件（DailyReport / MonthlyReportBlocks / MonthlyReportHighlights / WeeklyReportBlocks / WeeklyReportHighlights / sharedBlocks）。教训：**对既有 config 映射先验证再动**；DEV-0481 挂账①的「~130 处非档位圆角」指**手写 CSS 字面量**，不含 Tailwind 工具类（工具类已令牌驱动）。
- **F5 独立复核**: `reviews/DEV-0482.md`（无上下文只读 reviewer，A1~A7 逐项裁定 + 主会话复算）。
- **验证（回滚后独立复跑）**: `npx tsc --noEmit` exit 0；`npx vitest run` **116 files / 815 passed / 0 failed**（813→815 = 新增 2 守卫）；`npx vite build --logLevel error` exit 0（回滚前跑，回滚文件均 HEAD 原样）；Playwright 探针 3 主题 × 5 路由（/report /search /tags /extract /quality）15 组合：**innerMax=896px 等值兑现（视觉零变化）/ docOverflowX=0 / shells=1 / pageerrors=0**，/report 圆角分布回 HEAD 口径（8px×103 / 16px×12）；/report Tab 计算样式三主题（12px JetBrains Mono，active 底色 lime/amber 对比安全）；截图为仓外中间产物 `/tmp/dev0482-shots/`。`generate_meta.py --check` 未跑 —— 零后端改动（显式声明）。
- **挂账**: ① report 族 ~230 处 inline `var()` 样式 + ~80 处 `text-[10/11px]` 迁 `.ed-*`（中风险、report 目录零测试兜底，建议 DailyReport 单页先行试点）；② quality 页 `.ed-wrap` 与 tool-main 同值不同源可后续合并；③ **纠正 DEV-0481 审计清单**：`OnboardingHint.tsx` 非死代码（DeepReadHeader/ReviewMode 在用，reviews/DEV-0476.md 已复核保留）；④ `--accent-soft` 收编 11 处 `color-mix` 遗留。
- **关联文件**: `frontend/src/tokens/tokens.css` · `components/report/ReportPage.tsx` · `components/{search/UnifiedSearchPage.tsx,tags/TagsPage.tsx,extract/ExtractPage.tsx,secnews/analyze/SecNewsAnalyze.tsx}` · `routes/__tests__/nav4_shell.test.tsx` · `reviews/DEV-0482.md`
