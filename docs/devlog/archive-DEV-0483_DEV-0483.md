# DEV_LOG 归档：DEV-0483 ~ DEV-0483

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-06 17:40 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0483] /work 问候称呼一次性提交（localStorage 持久化）

- **时间**: 2026-12-04
- **类型**: 前端功能小批；无版本 bump
- **触发**: owner 指令「改成『早上好，"称呼"』，称呼需要第一次打开的时候提交，注意只提交 1 次」。
- **内容**: `PersonalAgentWorkbench.tsx` 问候语从硬编码「早上好，林舟」改为 `早上好，{称呼}`；首次打开（localStorage 键 `hotspot-work-name` 缺失）在页头显示「初次见面 · 怎么称呼你？」表单，**提交一次即持久化、表单永不再现**（无修改入口，按「只提交 1 次」字面执行）；未设置时显示「早上好，新朋友」。样式复用 `.pa-button.primary` + `--sn-*` 转发层令牌（personal-agent.css 新增 `.pa-name-form` 块）。
- **验证**: tsc 0；vitest 816 passed（WorkbenchPage.test 新增「仅提交一次 + remount 不再出表单」用例 + 原骨架用例改锁「新朋友」）；Playwright 实测三段流程：首开出表单 → 提交即更新 h1 并写 localStorage → 刷新后称呼保留且无表单，errs=0（截图 `/tmp/dev0483-{first,after}.png`）。
- **挂账**: ① 行动卡 mock `owner: '林舟'` 4 处未接称呼（demo 数据，已向 owner 提示未获裁决）；② 称呼无修改入口（如需「设置→修改称呼」需 owner 再裁决，与「只提交 1 次」字面冲突）。
- **关联文件**: `frontend/src/components/sentinel/{PersonalAgentWorkbench.tsx,personal-agent.css,WorkbenchPage.test.tsx}`
