# DEV_LOG 归档：DEV-0480 ~ DEV-0480

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 17:20 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0480] 保留外部会话遗留并单独提交（/work Personal Agent 工作站 + 全局视觉打磨 + dark 色板）

- **时间**: 2026-12-03
- **类型**: owner 裁决批（保留 + 单独提交）；无版本 bump
- **触发**: DEV-0479 收口时 F5 复核将工作区外部会话遗留判为阻断（不属本批 + 与 DEV-0478 裁决相反）；owner 裁决「全部保留并单独提交」。
- **内容（三组，均为外部会话产出，本批仅验证 + 落账）**:
  1. **/work 工作台重做**: `WorkbenchPage.tsx` → 「card-based Personal Agent workstation」（-188 行，自述 *self-contained interactive demo with local state*，零 fetch/api 调用）+ 新增 `PersonalAgentWorkbench.tsx`（596 行）+ `personal-agent.css`（378 行）；`WorkbenchPage.test.tsx` 同步改写为 demo 版测试（-~100 行）。
  2. **全局视觉打磨**: 新增 `frontend/src/styles/sentinel-polish.css`（403 行，自述 *No business logic, routing, or API behavior is changed*），`main.tsx` 追加 import。
  3. **dark 主题色板**: `tokens/tokens.css` dark 块由「近黑深蓝夜巡」（#0a1628 系）改为「深绿炭黑」（#0b1512 系，与暖纸亮色共享墨色/信号色），173 行改动。
- **⚠️ 裁决冲突留痕（fail loud，Rule 7/12）**: 第 1 组与两项既有约束**相反** —— ① DEV-0478 期间 owner 曾裁决「逐个恢复接入真实数据」→ WorkbenchPage 恢复 B4/DEV-0472 真实接线版、demo 文件进回收站（DEV_LOG DEV-0478 条目在案）；② `frontend/src/AGENTS.md` 硬约束「**真实后端接线不可替换**: demo 仅作视觉语言 + IA 参考, 禁止用 localStorage mock 顶替 `/api/*`」。**本次 owner 重新裁决保留 demo 版并提交**，属显式推翻前次裁决 —— 不以「折中」处理，前后两版均留痕可溯。后续若需 /work 接真实数据，须重做（B4 真实版可从 git 历史 DEV-0479 之前的 HEAD 取回）。
- **验证（独立复跑，非沿用他批结论）**: `npx tsc --noEmit` exit 0；`npx vitest run` → **116 files / 813 passed**（含改写后的 WorkbenchPage.test）；`npx vite build --logLevel error` exit 0；`npx playwright test` → **19/19 passed**（smoke 四菜单 `/work` 壳可达用例覆盖，未覆盖 demo 内部交互）。
- **挂账**: ① demo 版 /work 无真实 API 接线（e2e 仅验壳可达）；② `sentinel-polish.css` 与既有 `shell.css`/`sentinel.css` 的样式分层关系未审计（403 行全局规则，后续视觉批应确认无重复定义/特异度冲突）；③ dark 色板改动未做三主题截图比对（paper/lime 语义令牌未动，仅 dark 物理值）。
- **关联文件**: `frontend/src/main.tsx` · `frontend/src/tokens/tokens.css` · `components/sentinel/{WorkbenchPage.tsx,WorkbenchPage.test.tsx,PersonalAgentWorkbench.tsx,personal-agent.css}` · `frontend/src/styles/sentinel-polish.css`
