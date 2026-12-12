# DEV_LOG 归档：DEV-0514 ~ DEV-0514

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-08 21:45 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0514] v0.9.0 R3 · D-5 弹层原语 Dialog/Confirm + 破坏性操作确认闸收口 + tablist a11y 五站点

- **时间**: 2026-12-06
- **类型**: 前端基建 + a11y（无路由增删、无后端改动；CR-1 净增 0 / CR-3 `<Route` 非测试实测 55 = 基线持平）
- **触发**: 计划 §3 R3 批次 D-5；审计 FULLSITE_AUDIT L359 验收「6 处弹层迁移 primitives/Dialog；无确认破坏性按钮 = 0」+ tablist 补 tabpanel/aria-controls/方向键 + 破坏性操作统一确认组件。
- **内容**:
  - **`primitives/Dialog.tsx`（新，L1 弹层唯一入口）**: role=dialog + aria-modal + tabIndex=-1；Escape 关闭（输入态 INPUT/TEXTAREA/SELECT/contentEditable 豁免，onKeyDown 挂 panel 元素）；Tab 焦点圈定（focus trap）；backdrop mousedown 关闭（判 target===currentTarget，panel 侧 stopPropagation）；开闭焦点归还；z-index 统一 `--z-modal`；panel 内置 `m-auto` 居中，皮肤 100% 由消费方 className/overlayClassName 提供；`portal` 默认 body、依赖 `.sentinel` 作用域皮肤的 ReviewOverlay 传 portal=false 原位渲染；`testId` 供既有测试定位。
  - **`primitives/Confirm.tsx`（新）**: `useConfirm()` Promise 化确认闸，复用 Dialog 渲染；danger=true 时禁 backdrop 关闭、确认按钮红色；并发请求队列化；无 Provider 兜底 window.confirm（告警一次）。ConfirmProvider 挂 App.tsx。
  - **6 处弹层迁移 Dialog**（F5 复核修正：原文名单误把 Confirm 接入方写成 Dialog 迁移方）: 实测 Dialog 消费方 = **ReviewOverlay**（ac-rv-modal 皮肤，portal=false 原位渲染）**、IntelQueuePanel、CompileTrigger、ConceptDetailDialog、TaskSubmitDialog、ItemDetailDialog** 六组件统一 `--z-modal`/Escape/焦点圈定；**Confirm 接入 9 组件** = TagsPage、InfoFilterCard、SourceSettings、CustomRulesPanel、ReviewManageView、OrgProfileCard、ProxySettings、DatabaseMaintenance、NoteEditorList（删除/重建类破坏性确认）。
  - **原生 confirm 3 处 → useConfirm**（F5 复核修正计数口径：原写「window.confirm 3 处」，实为 window.confirm 2 处 = InfoFilterCard 删卡片 + TagsPage 删标签，另裸 `confirm(` 1 处 = SourceSettings）；复扫业务代码零残留（命中仅 App.tsx 注释与 Confirm.tsx 无 Provider 兜底实现自身）。
  - **裸奔破坏性按钮 8 处补确认闸**: resetSource / removeRule(quality) / removeCard(OrgProfile) / remove(ReviewManage) / handleResetHealth / NoteEditorList 删除 / DatabaseMaintenance.handleClearCache / handleCleanupQualityLogs —— 均首行 `if (!(await askConfirm({...danger:true}))) return;`；危险区 vacuum/dedup/cleanup 走既有 pendingDanger 两步确认不动。
  - **`hooks/useTablistNav.ts`（新）**: WAI-ARIA Tabs 键盘导航（ArrowLeft/Right 循环、Home/End、切换后焦点跟随）+ `tabIdOf`/`panelIdOf` 命名。5 站点接线（ReviewOverlay + ReportPage 'rp' + QualityDashboardPage 'qd' + WorkbenchPage 'work' + KnowledgeHomePage 'kb'）：tablist onKeyDown、tab 按钮 id/aria-controls/roving tabIndex、面板 role=tabpanel id/aria-labelledby。
  - **测试口径变更**: ReviewOverlay.test.tsx Escape 用例由 `fireEvent.keyDown(window)` 改为 `fireEvent.keyDown(screen.getByRole('dialog'))` —— 旧实现自装 window 级监听，新 Dialog onKeyDown 挂 panel，与真实用户焦点在弹层内行为等价；空格翻面用例不动（仍属 ReviewOverlay 自身 window 监听）。
- **验证**: `tsc --noEmit` exit 0；`vitest run` **830 passed / 116 files**（含新增 Dialog.test.tsx 5 用例 + Confirm.test.tsx 5 用例）；`vite build --logLevel error` exit 0；CR-3 `<Route`（非测试）实测 55 持平基线；window.confirm 复扫零残留（除兜底实现）。
- **挂账**: 无新增。D-3 挂账①②不变。
- **关联文件**: `frontend/src/primitives/Dialog.tsx`(新)、`frontend/src/primitives/Confirm.tsx`(新)、`frontend/src/primitives/Dialog.test.tsx`(新)、`frontend/src/primitives/Confirm.test.tsx`(新)、`frontend/src/hooks/useTablistNav.ts`(新)、`frontend/src/App.tsx`、`frontend/src/components/sentinel/review/ReviewOverlay.tsx(+test)`、`frontend/src/components/report/ReportPage.tsx`、`frontend/src/components/quality/QualityDashboardPage.tsx`、`frontend/src/components/sentinel/WorkbenchPage.tsx`、`frontend/src/components/knowledge/home/KnowledgeHomePage.tsx`、`frontend/src/components/settings/DatabaseMaintenance.tsx`、TagsPage / InfoFilterCard / SourceSettings / CustomRulesPanel / ReviewManageView / OrgProfileCard / NoteEditorList / ProxySettings、`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`
