# DEV_LOG 归档：DEV-0478 ~ DEV-0478

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 17:12 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0478] e2e 全面实跑 + 排版一致性批（HTML 泄漏 / 侧栏溢出 / 叠字 / 脏数据 500）

- **时间**: 2026-12-03
- **类型**: e2e 基建修复 + 排版债务批；无版本 bump
- **触发**: owner 指令「e2e 全面测试所有功能 + layout-retrofit 全站一致性（截图取证：卡片/按钮间距、字体悬浮、进度条超界）」。
- **e2e 基建**: 基线 14 failed 根因 = Playwright 浏览器缺失（1234 构建下载中断残留，INSTALLATION_COMPLETE 标记说谎）。沙箱限速 ~20KB/s 无法完成 160MB 下载 → **workaround**: 复制完整 1243 构建到 1234 路径（CDP 前向兼容，冒烟+全量 17/17 实证）。〔环境性处置，不入仓；正规路径 = CI 的 playwright install〕
- **e2e 套件重写 V9 NAV4 口径**（旧 spec 断言 / → /data 重定向为 pre-V9 世界观，/data 路由不存在）:
  - `smoke.spec.ts`: / 直渲染资讯雷达 + 侧栏 4 navitem + 四菜单直达 current 唯一 + **系统卡 scrollWidth 溢出断言**
  - `data-layer.spec.ts`: / 资讯雷达（频道条/检索条/feed 渲染）+ **摘要 HTML 泄漏回归钉**（article 内不得出现 `<p>`/`&amp;` 字面量）
  - action-layer/knowledge-flow: 保留（浏览器装好后全过）
- **摘要 HTML 泄漏修复 5 处**（RSS summary 带 `<p>IT之家…` 字面量直渲）: `FeedRadar.tsx`(reg 卡, 截图主诉) · `HotspotCard.tsx` · `secnews/feed/FeedCard.tsx` · `KnowledgeFavoritesView.tsx` · `UnifiedSearchPage.tsx`（summary 走 plainSummary, fts_snippet 的 `[`/`]` 标记非 HTML 保留）。
- **排版债务修复**（layout-retrofit Step 4, 全部有实测数字支撑）:
  1. `shell.css .beat-lights` 加 `flex-wrap:wrap` — 16 灯×14px+gap=254px > 卡内宽 168px，横向溢出 86px（截图「36 / 38」截断元凶）。
  2. `shell.css .brandsub` 加 `overflow:hidden;text-overflow:ellipsis` — nowrap 文本 172px > 容器 147px，侧栏 scrollWidth 236>232（全路由 4-5px 溢出元凶）。
  3. `PipeBar.tsx` 漏斗 `<i>{stage}</i>` 改为 `<i/>`+文本节点 — 阶段名塞进 6×6px 圆点元素，文字溢出叠排（截图左下乱字「raw0 refine0…」元凶）。
  4. `sentinel.css`×3 + `knowledge-home.css`×7 共 10 处 `repeat(N,1fr)` → `repeat(N,minmax(0,1fr))` — grid blowout 防护（1fr=minmax(auto,1fr) 长不可断内容撑破轨道）。〔F5 复核纠正: 首版误记 8 处〕
- **DOM 缺陷修复**（e2e console error 捕获）: `JudgingQueuePanel.tsx`/`ReviewStackPanel.tsx` `stroke-linejoin`→`strokeLinejoin`（React 驼峰属性）· `TaskMonitor.tsx` 标题栏 button 内嵌 button（validateDOMNesting）→ div 容器 + 平级按钮，折叠/自动/手动三交互语义不变。
- **数据修复**: `/api/v1/cases` 500 根因 = `v1_cases` 表 2026-09-07 验收遗留行 `C12LIVE000000000000000001` 不合 `Case.id` ULID 契约（`^[A-Z2-7]{26}$`）→ pydantic ValidationError 整列 500。owner 裁决删除：先备份 `backups/v1_cases_demo_row_backup_2026-12-03.json` 再 DELETE，接口恢复 200（表余 10 行）。
- **外部写入者事件**（owner 裁决处置）: 18:59-19:02 另一会话将 `WorkbenchPage.tsx` 替换为「self-contained demo」版（-188 行，违反真实接线约束）+ 新增 PersonalAgentWorkbench.tsx/personal-agent.css。owner 裁决「逐个恢复接入真实数据」→ WorkbenchPage.tsx/.test.tsx 恢复 HEAD（B4/DEV-0472 真实版, diff 归零）、demo 两文件进回收站。
- **F5 独立复核（`reviews/DEV-0478.md`，修复有效性视角）**: 7 项全过、0 阻断；3 条备注主会话复算：① V9 设计源 untracked = 既有 owner 待决项（每批排除）；② minmax 实为 10 处（本条已纠正）；③ smoke `.sn-navitem.current` 确为空断言（类名不存在）→ 已改 `.navitem.active` 并复跑。
- **验证（2026-12-03）**: tsc 0 · vitest **116 files / 813 passed** · **e2e 17/17 passed**（首轮 14 failed→0）· vite build 0 · generate_meta OK（无后端代码改动）· 五路由取证扫描 docOverflowX=0 / 容器溢出=0 / 子元素越界=0 / console error=0（/ /work /knowledge /settings /action）。
- **挂账**: ① Playwright 浏览器本地缓存仍靠 1243→1234 复制，网络配额恢复后应 `playwright install chromium --force` 正规化；② 「历史设计迁移 V9」大项 — 工具页已在壳内（PageLayout→SentinelShell），DEV-0475 已收口色板/圆角/阴影/字号，本批收口溢出/叠字/间距类；页面级结构差异（如 secnews 子页卡片语言 vs sn-* 语言）待独立批；③ 截图类「按钮间距不合理」经取证未复现具体项（五路由溢出清零），若 owner 指认具体页面再修。
- **关联文件**: `e2e/smoke.spec.ts` · `e2e/data-layer.spec.ts` · `feed/FeedRadar.tsx` · `HotspotCard.tsx` · `secnews/feed/FeedCard.tsx` · `knowledge/KnowledgeFavoritesView.tsx` · `search/UnifiedSearchPage.tsx` · `shell/shell.css` · `shell/PipeBar.tsx` · `sentinel/sentinel.css` · `knowledge/home/knowledge-home.css` · `sentinel/action/{JudgingQueuePanel,ReviewStackPanel}.tsx` · `TaskMonitor.tsx` · `WorkbenchPage.tsx`(恢复) · `backend/hotspot.db`(删 1 行) · `backups/v1_cases_demo_row_backup_2026-12-03.json`
