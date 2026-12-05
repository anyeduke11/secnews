# B-V9-STYLE-FIX-REVIEW — 前端修复进展复核

- 日期：2026-12-04
- 快照：复核结束时当前工作树，共 59 个改动文件（56 个前端文件 + 3 个 `assets/readme/*.svg`）
- 方式：只读复核；检查 `git diff HEAD -- frontend/src`、V9 PRD、`frontend/src/AGENTS.md`、现有测试与浏览器实际渲染
- 说明：复核期间工作树被并发修改，本报告只保留最终快照仍成立的问题；中间态出现的圆角/反色文字回归已消失，不计入结论

## 总结

**主体修复已完成，但不能判定为“全规格收口”。**

- 静态门禁：`tsc`、803 个测试、`vite build` 全部通过。
- 浏览器：4 主路由 × 桌面/移动 × 3 主题共 24 组，控制台错误 0、横向溢出 0；移动顶栏 60px、资讯工具组 52px、底部导航显示正常，关键触控目标均 ≥40px。
- 仍有 **1 个 P1、6 个 P2、2 个 P3** 需要处理或明确挂账。

## Standards

1. **P2 — 壳层绕过 `--sn-*` 转发层**
   - `frontend/src/shell/shell.css:351,354` 直接消费 `--radius-sm`、`--accent-soft`。
   - 规则：`frontend/src/AGENTS.md:49` 要求壳层消费必须经 `.sentinel{--sn-*}` 转发层。
   - 建议：在 `shell.css` 的 `.sentinel` 块增加对应转发变量后消费。

2. **P3 — 设置域注释与实现漂移**
   - `frontend/src/components/settings/settings-shell.css:15` 仍写“圆角只用 6/8/10px”，实际已映射全局 8/12/16px。
   - `frontend/src/components/settings/settings-shell.css:19` 写辅助文字最小 11.5px，实际 `--sn-fs-mute` 映射到 `--text-xs:11px`。

3. **P3 — 死代码仍被修改**
   - `frontend/src/components/sentinel/personal-agent.css:386-395` 继续补充 reduced-motion 规则。
   - 当前唯一消费者是未被路由引用的 `PersonalAgentWorkbench.tsx`；`/work` 已不加载该 CSS。属于范围蔓延，建议删除死组件或明确保留理由。

## Spec

1. **P2 — `/work` 两个视图深链缺失**
   - PRD `docs/SENTINEL_V9_产品设计PRD_实现版.md:45,133-134` 要求 `#/work/brief`、`#/work/actions`。
   - 实际仅注册 `/work`，视图选择保存在组件本地 state；Playwright 验证两个深链均回落到 `/`。

2. **P2 — “本周行动”模型与规格不一致**
   - PRD `:134,171-178` 要求行动列表、监管检查项队列、能力证据、成长报告。
   - 实际 `WorkActionTab.tsx:66-87` 用 SLA 跟踪队列替代行动队列；成长报告仅跳 `/report`，监管检查项队列缺失。
   - `docs/CHANGELOG.md:301,314` 已登记 SLA 与报告跳转偏离，但监管检查项缺口未登记。

3. **P2 — 简报操作仅部分实现**
   - PRD `:147` 要求沉淀卡片、生成行动、问 Hotspot、复制 Markdown。
   - 实际有 Hotspot 与复制；“去处理”只导航到 `/action`，无生成行动；沉淀卡片未实现。
   - `docs/CHANGELOG.md:313` 已明确登记“沉淀到知识库”不实现，但“生成行动”缺口仍未闭环。

## Correctness / Accessibility

1. **P1 — 移动底部导航激活态对比度不足**
   - `frontend/src/shell/shell.css:354` 激活文字使用 `--sn-accent`，亮色主题解析为 lime `#c5f04b`；背景为 22% lime 叠在卡纸上。
   - Playwright 计算：文字 `rgb(197,240,75)`，有效背景约 `rgb(241,249,210)`，对比度 **1.21:1**，远低于 AA 4.5:1。
   - 影响：亮色主题下当前一级入口几乎不可读。建议激活态改用深橄榄 `--accent` 或深墨文字。

2. **P2 — 四步工作流第 4 步读取错误字段**
   - `frontend/src/components/sentinel/work/WorkBriefTab.tsx:55` 使用 `adviceCounts?.draft`。
   - 后端实际 counts 为 `status:type` 复合键；真实响应含 `draft:detection=3`、`draft:emergency=3`、`draft:protection=3`，`counts.draft` 为 `None`。
   - 结果：第 4 步计数恒不显示，且 `workStages()` 收到 `null` 后恒判 `pending`。应改用 `sumAdviceCounts(adviceCounts, 'draft')`。

3. **P2 — 移动触控选择器与实际 DOM 不匹配**
   - `frontend/src/styles/sentinel-polish.css:866-871` 写 `.sub-item > a`。
   - 实际结构是 `.sub-item > .sub-body > a`（`FeedMustRead.tsx:68-72`）。
   - Playwright 800px 复测：目标链接 `min-height:0`、高度约 24.64px，未获得声明的 40px 触控目标。

## 验证证据

- `npx tsc --noEmit`：通过。
- `npx vitest run --reporter=dot`：114 个文件、803 个测试通过。
- `npx vite build --logLevel error`：通过。
- Playwright 24 组主路由/视口/主题：控制台错误 0、横向溢出 0。
- `/work`、`/knowledge` 主页无双 tab 行；子路由二级导航保留。
- `/knowledge/review` 引导关闭按钮：54×40px。
- `git diff --check`：通过。

## 范围备注

- `assets/readme/architecture.svg`、`hero.svg`、`roadmap.svg` 是复核期间出现的并发改动，不属于前端修复范围，本报告未审查其内容。
- 原有未跟踪文件 `docs/SENTINEL_V9_产品设计PRD_实现版.md`、`docs/sentinel-v9-linked-demo.zip` 未修改。
