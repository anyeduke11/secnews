# B-V9-STYLE-FIX — 独立只读复核

- 日期：2026-12-04
- 范围：V9 风格一致性修复（`/work` 真实工作台、导航收敛、移动端导航/触控、设置令牌、颜色令牌）
- 复核方式：独立 reviewer 只凭仓库源码、`git diff`、grep 与浏览器复算；未参考设计结论文档，未修改文件。

## 结论

**成立（未发现阻断）。**

首轮聚焦复核四项均成立：

1. `/work` 已移除 `PersonalAgentWorkbench` 与 localStorage mock，简报、热点、建议、知识、复习、SLA、管道均走真实 API。
2. `showSubTabs` 仅抑制 `/work`、`/knowledge` 主页的壳层二级导航；子路由保持原导航。移动底部导航与 `LAYER_DEFS` 同源，保留 `href`、`aria-current` 与 React Router 导航。
3. `CATEGORIES` 改为 `var(--*)` 后，全仓未发现要求字面 hex 的生产消费方；现有消费方使用标签或 `getCategoryColorVar()`。
4. 新引用的 `--accent`、`--text-muted`、分类色、success/warning/error 等 token 均在 `tokens.css` 定义。

## 发现与修复

- **P2（已修复）**：`frontend/src/components/layout/OnboardingHint.tsx:85` 的行内 `minHeight:'auto'` 覆盖移动端 40px 规则，390px 下按钮高度仅 25.8px。
  - 修复：移除行内 `minHeight`，保留 padding。
  - 复测：`/knowledge/review` 390px 下按钮 `54×40px`、`min-height:40px`、横向溢出 0、控制台错误 0。

## 验证证据

- `npx vitest run --reporter=dot`：114 个文件、803 个测试全部通过（最终 CSS/行内样式收尾前）。
- 最终收尾后相关回归：125 个测试通过。
- `npx tsc --noEmit`：通过。
- `npx vite build --logLevel error`：通过。
- Playwright：4 主路由 × 桌面/移动 × light/dark/paper 共 24 组，控制台错误 0、横向溢出 0。
- 桌面：侧栏 232px、topbar 60px、移动底部导航 `display:none`。
- 移动：topbar 60px、资讯工具组 52px、底部四入口显示；关键工具栏/主按钮/赞踩/深读/引导关闭按钮均 ≥40px。
- `git diff --check`：通过。

## 备注

- 工作区原有未跟踪文件 `docs/SENTINEL_V9_产品设计PRD_实现版.md` 与 `docs/sentinel-v9-linked-demo.zip` 未修改。
- 首轮 reviewer 调用曾因传输超时无输出；后以更聚焦的只读任务完成复核。
