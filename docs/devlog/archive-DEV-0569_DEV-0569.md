# DEV_LOG 归档：DEV-0569 ~ DEV-0569

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-19 12:29 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0569] 2026-12-15 · 深度解读第一性原理分析与自适应解读方案（设计方案 + demo，零生产代码改动）

- **时间**: 2026-12-15 21:51–22:40
- **类型**: 设计方案（纯文档 + 原型；**未改任何生产代码**，P1–P4 待 owner 裁决）
- **关联文件**: `docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`（新，设计方案）、`原型/README_V3_深度解读demo.html`（新，自包含 demo）
- **问题描述**: `/deep/:type/:id` 深度解读被固定在 `what_why_how` / `swot_lite` / `five_w` 三套框架 + 固定头尾节（`key_takeaways` / `next_actions` / `evidence_gaps`），结构由 `ai_hub/prompts/deep_read.py` 常量决定而非文档本身；原文在页面上不可见（`stripInlineMarkdown` 纯文本 + 折叠卡），任何文档看起来都一样。
- **实现思路**: 第一性原理推出解读本质 = 把外部文档转换为读者决策所需的最小认知差分，据此提出 A1–A4 四条属性并逐条对照现状（A2/A4 违背）。方案核心三条：① **信号驱动分节**——`classify_doc_shape()` 抽 8 个 doc-signal 映射为 `kind`，未知 kind 回落 `text`（"适配任何文档"的硬保证）；② **两栏陪读布局**（左原文 sticky / 右解读流）；③ **证据分层**（`evidence: 原文|回源|推断|未提供`）+ 诚实降级。分类从"结构决定源"降级为"领域词表 + 默认 tone"；`framework` 下拉建议移除。
- **核心变更**: 新增 `kind?: 'verdict'|'summary'|'facts'|'text'|'actions'|'timeline'|'gaps'|'claim'`、`evidence?`、`fold?` 三个可选字段（向后兼容）；布局 maxWidth 1080→min(1240px)；前端 `DeepReadPageSectionCard` 拆为 `DeepReadSectionBlock` + `lib/deepReadRender.ts`（安全 MD 渲染：先转义后替换）。**均只写进方案，未落地。**
- **测试验证**（实测）:
  - `sqlite3 -readonly backend/hotspot.db`：`deep_reads` = **24 条**（hotspot 21 / knowledge 2 / wiki 1）；framework 字段 **空 16 / what_why_how 6 / swot_lite 2**（2/3 未记框架）；**空节 3/24**；截断自述 **5/24**；节正文 min 0 / mean 150 / max 1000；`key_takeaways` 均长 **208 字**（超 60~150 预算）；平均时延 **34.9s**（最长 96.6s）；tokens_out 均值 **280** vs 预算 1800
  - `hotspots` = **12799 行**，`enrich_brief` / `enrich_payload` **全为 0**，无全文列 → 深读输入基本只有摘要（median 472 字）
  - demo：无头 Chrome 1440px / 900px 双视口 9 样本全部正确渲染；`node --check` 语法通过；深色/浅色双主题不破版；动作 5 种格式解析正确
  - 演示中修复 3 处布局缺陷并按类登记：原文栏 `max-height:calc(100vh-200px)` 致断崖空白 → 改自适应 + 超视口才内滚；左栏补 `align-self:stretch`；深色 `.topbar` 硬编码浅色 → `var(--paper)` + `color-mix`
- **潜在风险**: ① P1 改 prompt 会改变所有历史解读结构（旧 cache 仍可读，但新旧解读形态不同，需 owner 接受）；② 原文回填（P3）依赖抓全文，受 T3 出站统一出口约束，成本高；③ kind 增多会拉长 prompt，**34.9s 时延是 P1 后的硬指标**需实测；④ 本方案未改 PRD —— 按 AGENTS §1.1，**落地前须先更新 `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`** 再改代码。
- **待 owner 裁决**: ① `framework` 下拉是否彻底移除；② 存量 24 条是否批量 `force` 重生成；③ P3 原文回填是否纳入本批（还是先交 P1+P2）。
