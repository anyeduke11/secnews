# DEV_LOG 归档：DEV-0506 ~ DEV-0506

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-08 08:03 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0506] v0.9.0 R2 · C-8 行动域可用化（上下文带入 ID + 批量审核核验）

- **时间**: 2026-12-06
- **类型**: 前端可用性批（手填 ID 输入框清零 + 上下文带入；无后端改动、无 migration）
- **触发**: 计划 §3 R2 C-8（审计 P1-12 / W-3「手填 ID 的输入框 = 0」）；范围按 D8 收敛为「上下文带入 ID + 批量审核」两小项，7.3 执行编排 DAG 与 7.4 SLA 已移出本计划。
- **内容**:
  - **建议生成（行动域）**：`AdviceQueuePanel` 手填「已确认情报 ID」输入框 → 「已确认情报」下拉（数据源 `GET /api/intel/items?status=confirmed`，≤100 条）；从情报/案件带入的 `?intel_ref=` 自动预选（window.location 解析，免 Router 依赖）；未选择时生成按钮禁用；情报列表失败显式提示（非静默空态）。
  - **情报确认 → 建议上下文链**：`IntelQueuePanel` 确认成功后展示「已确认 — 去生成建议 →」，链接 `/action?intel_ref=<id>`；驳回不产生该入口（动作类型区分）。
  - **知识采用 / 记结果**：`V1PrototypeKnowledgeCard` 的「目标案件 ID」自由文本输入 → 案件下拉（`GET /api/v1/cases?limit=50`，含上下文带入项兜底）；`prompt('记录结果的目标案件 ID:')` 手填弹窗 → 案件下拉 + 「记结果」按钮（未选禁用）；案件列表失败在列表上方显式提示。
  - **批量审核（核验项）**：`EventsReviewPage` 既有批量通过（两段式确认 + `batch-approve` + min_confidence 0.7）已有测试覆盖（`EventsReviewPage.test.tsx` 两段式断言），本批不重复实现。
  - **守卫**：新增 `frontend/src/components/v1/c8_no_manual_id.test.ts` — 三文件源码扫描「placeholder 含 ID / prompt 手填案件 ID」= 0；建议入口必须为下拉 + `intel_ref` 上下文；知识采用/记结果必须为案件下拉。
- **验证**: `tsc --noEmit` exit 0；全量 vitest **818 passed / 114 files / 0 failed**（新增 C-8 用例：无自由文本 ID 输入 / `?intel_ref=` 预选生成 / 确认后上下文链接 / 驳回无链接）；`vite build` exit 0。
- **风险/挂账**: ① 「非 CVE 案件生成行动成功率 ≥80%」为运行期数据口径，本环境无真实流量，未验证（需真实案件积累后按 run_receipt 口径复算）；② 案件下拉取前 50 条（按后端默认排序），超量场景需搜索选择——列后续可选项；③ 本批未提交。
- **关联文件**: `frontend/src/components/sentinel/advice/AdviceQueuePanel{,.test}.tsx` · `components/v1/panels/IntelQueuePanel{,.test}.tsx` · `components/v1/V1PrototypeKnowledgeCard.tsx` · `components/v1/V1PrototypeKnowledgeView.tsx` · `components/v1/c8_no_manual_id.test.ts`(新) · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` · `DEV_LOG.md`(本条)
