# DEV_LOG 归档：DEV-0450 ~ DEV-0450

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 23:41 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0450] fix(v0.8.11 遗留): Signal 摘要 HTML 泄漏 — 展示位统一过 plainSummary

- **时间**: 2026-12-01
- **类型**: 缺陷修复（DEV-0449 遗留项「Signal 摘要 listitem 泄漏原文 HTML」处置，owner 点名修复）
- **根因**: `v1_signal_bridge.py` L258 直接把 `hotspots.summary`（RSS 原文可含 `<p>Article URL:…</p>` 元数据）拷贝进 `v1_signals.summary`；`SignalPanel.tsx`（主列表 L150 / 抽屉 L68 / 立项 title+question L109-111）与 `SignalPanelCompact.tsx`（首页右栏 L45）是全站仅有的两处 `V1Signal.summary` 消费组件，且都是**裸渲染**未过仓内既有展示净化函数 `plainSummary`（types/index.ts，FeedMustRead/CommandBar/standfirst 等摘要位既有约定）
- **处置（仓内既有模式 = 展示层净化，不改 bridge/DB 存量，与 hotspot 摘要族口径一致）**: `SignalPanelCompact.tsx` L45、`SignalPanel.tsx` L68/L150 改 `{plainSummary(s.summary)}`；`openCase` 立项 title/question 同过 plainSummary（防脏 HTML 经立项写入 case 域二次泄漏）
- **测试**: `SignalPanel.test.tsx` 新增回归用例「HTML 残留摘要 → 双面板展示剥离标签、立项 title 不带标签」（Rule 9: 编码 WHY = bridge 拷贝源可带 RSS 残留）
- **验证**: `npx tsc --noEmit` exit 0 · `npx vitest run src/components/v1 src/components/sentinel` → **176 passed / 23 files** · `npx vite build` exit 0 · 浏览器实测 8898 首页 `document.body.innerText` 无 `<p` 字面（修复前右栏 listitem 直接显示 `<p>Article URL:…`）
- **遗留（如实）**: DB 存量 `v1_signals.summary` 脏行未回填（展示层已免疫，如需源头净化属数据迁移批另裁）；立项进 case 的**历史**脏 title 不在本批范围。
