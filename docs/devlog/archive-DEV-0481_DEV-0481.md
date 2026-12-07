# DEV_LOG 归档：DEV-0481 ~ DEV-0481

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 17:27 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0481] design-taste-frontend 风格契约收敛批（外部遗留纳入 + 宽度/圆角/内边距令牌化）

- **时间**: 2026-12-04
- **类型**: 前端样式契约批；无版本 bump
- **触发**: owner 指令「Use Skill: design-taste-frontend 选择合适的风格继续优化整个前端布局和UI」。Design Read = 单机安全 AI 工作台密集产品 UI（skill §11 redesign–preserve；dials 继承 VARIANCE 4 / MOTION 3 / DENSITY 6，不拉升）。
- **一、外部会话遗留纳入（fail loud 注来源，20 文件 +794/−203 中占大头）**: 开工时工作区已有 10 文件未提交改动（polish.css 403→941 行总体重写为 `.sentinel.sn-shell` 前缀分层 + `--page-gutter` + 统一排版；SentinelHomePage 频道/归域收纳为 `FeedFilterPanel`；feed 卡重构 flash-card 三段式；MenuNav 首页去双条；SignalPanel 溢出防护；3 测试同步）。diff 审阅判定与 V9 口径一致、数据接线未被顶替（`useHotspotData` 调用与 HEAD 逐字一致，复核确认）→ 按 DEV-0480 先例纳入本批统一验证。
- **二、主会话契约修复（审计清单执行）**:
  1. `sentinel-action.css .ac-scr` / `sentinel-graph.css .kg-scr`：`max-width:1440px` → `var(--shell-w)`（与全站 1240px 壳宽对齐）；`editorial/pages.css .ed-wrap` 裸 `1240px` 同步令牌化。
  2. `PageLayout.tsx` tool-main 去掉 `px-4 sm:px-8`（与壳内 `.tool-main{padding:28px var(--page-gutter) 48px}` 分叉的内边距双轨归一，左右轨唯一来源 `--page-gutter`）。
  3. 圆角令牌化：10 个 CSS 文件单值 `border-radius` 精确匹配 8/12/16/999px → `var(--radius-sm/--radius-md/--radius-lg/--radius-full)`（999→9999 为等价 pill，复核指出非字面「精确」）；多值声明与非档位值（5/6/7/9/10/11/13/14px 单值 + 24/34px 等）按 preserve 原则未动。
  4. 死代码清理：`FeedDomainBar` 组件 + `FeedDomainBarProps`（复核确认含测试/e2e 全仓 0 调用方，归域 chips 已由 FeedFilterPanel 承接）+ polish `.sn-domainbar` selector。
  5. 审计遗留项核实消解：`@keyframes blink` 重复不存在（外部已删）；polish 单类特异度失效点已被外部 `.sentinel.sn-shell` 前缀总体重写消解；图表 DOM 色字面量已走 `var(--chart-N)`。
- **三、F5 独立复核（reviews/DEV-0481.md，修复有效性视角）**: 主会话复算 reviewer 数值。1 阻断 B1 = `nav4_shell.test.tsx:417` 壳守卫仍锁旧串 `sm:px-8`（本批改 PageLayout 后 vitest 1 failed）→ 断言更新为锁新契约全串 + 负向 `not px-[0-9]` 防分叉复活，复跑全绿。计数纠正：改动实为 20 tracked 文件（非 14），polish 属追加非重写。非阻断备注 7 条中 FeedDomainBar/`.sn-domainbar` 两条本批已修，余转挂账。
- **验证（2026-12-04 全独立复跑）**: `npx tsc --noEmit` exit 0；`npx vitest run` **116 files / 813 passed / 0 failed**（B1 修复前后各一轮）；`npx vite build --logLevel error` exit 0；`npx playwright test` **19/19 passed**×2（外部改动后 + 死代码删除后）；三主题（light/paper/dark）× 四路由（/ /work /knowledge /settings）取证 12 张截图：**docOverflowX=0 / shells=1 / topbars=1 / sidebars=1 / pageerrors=0** 全项达成（截图为仓外中间产物 `/tmp/dev0481-shots/`）。`generate_meta.py --check` 未跑 —— 本批零后端文件改动（显式声明非静默）。
- **挂账**: ① 非档位单值圆角（5/6/7/9/10/11/13/14px ≈ 130 处）与 4px 以下装饰值未收敛，待「圆角档位统一」批（涉及视觉微调需三主题比对）；② 外部 polish 新增 2 处裸 `border-radius:9px` 未令牌化；③ polish `@media(max-width:~1180px)` 内容左右内边距 32→24px 属外部未声明行为变更，本批接受未回改；④ `.flash-side` 孤儿 CSS（feed 卡重构后遗留）；⑤ P0 未迁移目录 report/search/tags/extract/quality 的 sn-* 语言迁移（d3 未动，下批）；⑥ demo 版 /work 无真实接线（DEV-0480 遗留）。
- **关联文件**: `frontend/src/components/sentinel/{sentinel-action.css,sentinel-graph.css,personal-agent.css,sentinel.css,SentinelHomePage.tsx,SentinelHomePage.test.tsx}` · `feed/{FeedControls,FeedAtoms,FeedStream}.tsx` · `frontend/src/styles/sentinel-polish.css` · `frontend/src/shell/{MenuNav.tsx,AppShell.test.tsx}` · `frontend/src/components/{PageLayout.tsx,PageLayout.test.tsx,v1/panels/SignalPanel.tsx,settings/settings-shell.css,shared/editorial/pages.css,knowledge/home/knowledge-home.css}` · `frontend/src/routes/__tests__/nav4_shell.test.tsx` · `reviews/DEV-0481.md`
