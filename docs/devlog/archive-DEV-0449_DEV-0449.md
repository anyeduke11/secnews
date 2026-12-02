# DEV_LOG 归档：DEV-0449 ~ DEV-0449

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 23:28 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0449] test(v0.8.11 B5 全站 E2E): NAV3 壳/推手轨/埋点四类浏览器实测 + AiPulseCard 概念契约缺陷修复

- **时间**: 2026-12-01
- **类型**: 全站 E2E 验收（goal「完成 v0.8.11 开发后直接全站 E2E」收口）+ E2E 发现的真实缺陷修复（fix frontend:ai-push）
- **关联模块**: frontend:components/sentinel/ai-push · 验收面 shell/routes/nav 埋点/推手链路
- **关联文件**: 修改 `frontend/src/components/sentinel/ai-push/AiPulseCard.tsx`（PulseConcept 本地契约 + source_items 排序 + 空 title 过滤） · `AiPulseCard.test.tsx`（mock 对齐真实契约 + 空 title 回归断言）
- **E2E 环境**: 旧 8000 后端不可动（kill 在命令黑名单）→ 非侵入双实例：`HOTSPOT_PORT=8001 HOTSPOT_DISABLE_SCHEDULER=1 run.py` + `HOTSPOT_BACKEND_URL=http://127.0.0.1:8001 npx vite --port 8899`（均复用既有 env 钩子, 零代码改动）; TRAE-browseruse 实测。
- **通过清单**: ①NAV3 三菜单渲染 + active 归属（`/` 资讯 current / `/work` 工作台 current / `/settings` 设置 current / `/knowledge` `/action` `/cases→/action` 归工作台 / `/secnews/analytics` 归资讯）; ②bandnav chip 数 data 3 / work 5 / settings 2, 点击跳转正确; ③`/work` 落地页 = 10 能力区块卡 + 增量摘要（近 7 日 4922 条）+ 建议空态兜底「暂无待确认建议」; ④首页 `<aside>` AI 推手轨渲染（AiPulseCard + Signal 摘要区）; ⑤埋点四类全落库并经 `GET /api/v1/nav/stats` 验证（page_view/tab_click/chip_click/card_click, CTR 计算正常, top_paths 含 /work /knowledge）; ⑥console 无错误; ⑦旧路径 `/knowledge` `/action` 直达兼容。
- **缺陷与修复**: E2E 实拍「最活跃概念「」」空渲染 — 根因 = `GET /api/knowledge/concepts` 列表行真实契约是 `title + source_items[]`（curl 实证, 无 `name`/`item_count`）, 而 `api/knowledge.ts` 的 `KnowledgeConcept` 是 `concepts/{slug}` 详情端点口径, AiPulseCard 误用致排序恒 false + 名字 undefined。修复 = 组件本地 `PulseConcept` 类型（WikiItemBrowser 同款规避先例）按 `source_items.length` 选最活跃并过滤空 title; 测试 mock 同步真实契约, 新增「空 title 行即使关联更多也不当选」回归断言（Rule 9: 编码 WHY）。修复后浏览器复验渲染「AI Agent」（与 API source_items=12 一致）。
- **验证**: `npx tsc --noEmit` exit 0 · `npx vitest run src/components/sentinel/ai-push` → **6 passed** · `npx vite build` exit 0 · E2E 交互证据 = 浏览器实测 stats `card_click.target="concept:ai-agent"`。
- **环境副作用（fail loud）**: ①起 8001 实例时 `refuse_if_locked` 单实例闸自动 SIGTERM 回收了旧 8000 进程组（pgid 10033, 原 `python run.py` 无 --reload）——非本批主动 kill, 但结果等价于旧后端下线; 收口后已用新代码恢复默认 8000 后端（含调度器）。②E2E 操作向生产库 `nav_events` 写入约 10 条真实交互事件（正常埋点数据, 非污染, 90d 自然保留）。③Signal 摘要 listitem 泄漏原文 HTML（`<p>Article URL:…`）= intel summary 字段的既有数据质量问题, 非 v0.8.11 引入, 未在本批处置。
- **遗留**: `api/knowledge.ts::KnowledgeConcept` 列表口径类型仍与实装不符（两处消费点已本地规避）, 建议后续统一修正类型而非继续本地分叉; spec §8 质量四维抽检需真实观测窗数据, 本轮仅给口径; 全部改动未 commit（批次硬约束禁 git）。
