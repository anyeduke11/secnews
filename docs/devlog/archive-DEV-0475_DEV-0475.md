# DEV_LOG 归档：DEV-0475 ~ DEV-0475

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 15:39 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0475] 全站设计系统一致性批（字号下限 / 色板对齐 / 令牌化 / 冷阴影 / 圆角）

- **时间**: 2026-12-03
- **类型**: 前端样式与色板一致性批（非页面重构）；无后端改动、无版本 bump
- **触发**: owner 指令「处理 index.css 悬空 token 和 e2e 陈旧 MODES 清理」+「全站风格一致性检查」。本批按 design-taste-frontend skill 的 audit-first 纪律执行机械审计 → 修复。
- **审计发现与修复（16 项）**:
  1. **index.css 悬空 token 复核为误报**：`--layer-color` / `--layer-accent` 是 LayerCard.tsx:108-109 按 props 条件注入的 inline 槽位变量，消费选择器全部带 `[style*="--layer-*"]` 守卫，与 `--sn-dot` 同属合法模式。shell-tokens.test.ts 注释更正。
  2. **e2e 陈旧 MODES 重写**：`e2e/knowledge-flow.spec.ts` 的 6 模式清单（briefing/scan/alert/outbox）为 v0.7.0 删除的 4 个认知模式 → 重写为 V9-B5 现存路由（/knowledge 主页 + import/process/compile/compound/review）。
  3. **全站字号下限统一 10px**：CSS 域 15 处（shell.css / sentinel.css / knowledge-home.css / settings-shell.css 的 9px/9.5px → 10px）；TSX 域 4 文件（LayerCardParts / DeepReadArticle / ReviewFlipCard / DailyReport 的 `text-[8px]` / `text-[9px]` → `text-[10px]`）。
  4. **Tailwind 内置冷阴影 → shadow-card**：3 处（ExecOverviewPanel / CaseQueuePanel / KnowledgeSearchBar 的 `shadow-md` / `shadow-lg` → `shadow-card`，随主题切换）。
  5. **bare rounded 收口**：tailwind.config.js 加 `borderRadius.DEFAULT: var(--radius-sm)` 单点映射 206 处 `rounded` 消费（原 DEFAULT 0.25rem=4px 不在 V9 圆角档 8/12/16/22 内）。
  6. **分类色板 CATEGORIES hex 与亮色主题令牌对齐**：旧冷霓虹（#00bcd4/#e85d5d/#f0c929/#7c6aff/#9b8bff/#4ecdc4/#a48bff）→ 当前亮色 --color-* 值（#0e7490/#be185d/#8a6508/#6d28d9/#4338ca/#0f766e）；paper 复用 startup 紫不新造变量。
  7. **getCategoryColorVar 补 paper 分支**：旧实现返回悬空 `var(--color-paper)`（tokens.css 从未定义 → IACVT 色退化）→ 复用 startup 紫（与 feedModel.tagColorOf 同款决策）。
  8. **getQualityColor 与亮色主题对齐**：旧值（#2F7D4F/#8A6400/#A32014）→ 当前 --color-success/warning/error（#2f7a55/#8f6417/#c4392a）。
  9. **DOM 内联统一走 var**：HistoryPageFilters / report/shared 旧用 canvas 油墨 hex `c.color` → 改 `getCategoryColorVar(c.id)` 随主题切换。
  10. **过时 fallback hex 更新**：FeedAtoms / ContentPreferencesCardParts / FeedCard / PracticeDomainsCard / FeatureGatesCard / ReactionButtons 的 `var(--sn-mint, #00e5a0)` 等旧夜航 fallback → 当前令牌值。
  11. **LifecycleProgress STAGE_COLORS → 语义令牌**：旧 Tailwind 默认冷色板 hex → `var(--text-muted/color-info/color-startup/color-warning/color-success)`，DOM 内联随主题。
  12. **planningModel ACTION_CONFIG + priorityBadgeStyle → 语义令牌**：同上迁移。
  13. **compoundingDashboardModel canvas 消费走 useThemeColors 解析**：`buildStageData` 加 `themeColors` 参数（ECharts canvas 不解析 CSS var，必须传 getComputedStyle 解析值），Dashboard 扩 keys 覆盖 KL 阶段令牌。
  14. **测试断言同步新值**：types/index.test.ts（9 处）+ hooks/useHooks.test.ts（3 处）的 hex 断言更新。
  15. **CSS hex 字面 → 令牌**：sentinel.css 2 处（`#fff` → `var(--text-on-color)`、rgba mint → `color-mix(--sn-mint)`）；pages.css 3 处（`#fff` → `var(--text-on-color)`、`#06231a` → `var(--sn-lime-ink)`）。
  16. **shell-tokens.test.ts 注释更正**：index.css `--layer-color` / `--layer-accent` 登记为「历史债」→ 更正为「合法槽位模式（LayerCard 按 props 注入 + 选择器守卫）」。
- **四门证据（2026-12-03）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **Test Files 120 passed (120) / Tests 829 passed (829)**；`npx vite build --logLevel error` exit 0；`generate_meta.py --check` → OK（56/19/93/147/73）。
- **F5 独立复核（`reviews/DEV-0475.md`）**: 11 项 **10 成立 / 1 不成立（条目 9, 建议级）/ 0 阻断**。canvas 路径成立（STAGE_THEME_KEYS 5 键被 useThemeColors 全覆盖；jsdom/首帧 fallback 仅致 canvas 静默退化不抛错，严重度低）；bare rounded 收口 0 风险点（圆形元素均已 rounded-full，无 `w-2 rounded` 误用；副作用 rounded≡rounded-sm 属 V9 档收敛）。
  - **条目 9 已采纳修复**: 逐条 `toBe('#…')` 只抄值，tokens.css 亮色块改动不会变红 = 同步契约无守卫 → `types/index.test.ts` 追加 3 用例「ink == light tokens」：解析 tokens.css 全部**无属性选择器** `:root` 块按序合并为亮色生效值，断言 CATEGORIES 油墨 / getQualityColor 三色逐字节对齐 + `getCategoryColorVar` 返回的每个 var 名在 tokens.css 有定义（防 paper 类悬空复发）。令牌一改即红。
- **挂账**：① report/utils.tsx 的 `catColors` 序列色（8 个 hex）为报告模式刻意三主题恒定（跨报告可比性优先），保留；② 206 处 bare rounded 已收口到 --radius-sm，但仍有 12 处 `rounded-[3px]` / `rounded-[5px]` 任意值（非 V9 档，属历史债，待独立清理）；③ 浏览器像素取证仍受 browser guest 不可用阻塞。
- **关联文件**: `types/index.ts` · `types/index.test.ts` · `hooks/useHooks.test.ts` · `components/HistoryPageFilters.tsx` · `components/report/shared.tsx` · `components/v1/panels/ExecOverviewPanel.tsx` · `CaseQueuePanel.tsx` · `KnowledgeSearchBar.tsx` · `components/knowledge/LifecycleProgress.tsx` · `planningModel.ts` · `compoundingDashboardModel.ts` · `KnowledgeCompoundingDashboard.tsx` · `components/sentinel/feed/FeedAtoms.tsx` · `ReactionButtons.tsx` · `components/settings/ContentPreferencesCard.tsx` · `ContentPreferencesCardParts.tsx` · `PracticeDomainsCard.tsx` · `FeatureGatesCard.tsx` · `shell/shell.css` · `components/sentinel/sentinel.css` · `components/shared/editorial/pages.css` · `components/knowledge/home/knowledge-home.css` · `components/settings/settings-shell.css` · `shell/shell-tokens.test.ts` · `tailwind.config.js` · `e2e/knowledge-flow.spec.ts`
