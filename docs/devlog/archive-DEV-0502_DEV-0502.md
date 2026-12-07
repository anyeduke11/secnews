# DEV_LOG 归档：DEV-0502 ~ DEV-0502

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 19:41 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0502] v0.9.0 R2 · C-2 知识流水线合并（4 加工页 → 步骤条单页，D6 裁决落地）

- **时间**: 2026-12-06
- **类型**: 修复批（前端 IA 合并 + 路由收编 + 入口改指；无后端改动、无 migration）
- **触发**: owner 批量采纳 §5 审计推荐（D6）；执行面 = 计划 §3 R2 C-2 / 审计卡 4 选项 A。
- **内容**:
  - **合并页**：新增 `components/knowledge/KnowledgePipeline.tsx` — 单一头部（PageHeader）+ 4 步步骤条（导入→处理→编译→复利，`?step=<key>` 驱动，非法值回退导入），正文原样复用既有 4 个加工组件（业务不重写）；顶部差距 = 原先每页重复的 KnowledgeLayout 四卡片导航 + 快捷模式条在该页不再渲染。
  - **路由收编**：删除 `/knowledge/{import,process,compile,compound}` 4 条子路由；新增顶层 `/knowledge/pipeline`；旧 4 深链由 `/knowledge` 下**单段动态兜底** `:legacyStep` → `LegacyKnowledgeRedirect` 重定向到对应步骤（已知路径映射 4 步，未知单段回落 `/knowledge`；不用 `*` 以免撞「1 path 1 声明」守卫）。
  - **入口改指**：`KnowledgeHomePage`（AI 体系化 / 新建知识库）、`WikiView`（去编译）、`KnowledgeActionBar`（概念卡 / KL 进度 / 研判流）全部改指 `/knowledge/pipeline?step=…`；`KnowledgeTabs` 4 卡片 path 保留旧深链（兜底重定向承接），注释同步。
  - **惰性导出**：`lazy-imports.ts` 删 `KnowledgeImport/Process/Compile/Compound` 4 个 export，新增 `KnowledgePipeline`。
  - **守卫/台账**：`nav4_shell.test.tsx` 新增 C-2 describe（pipeline 路由存在 / 兜底映射 4 键 / 旧惰性导出不得复活 / 步骤条 aria）；**CR-3 基线 57 → 55**（−4 子路由 +1 兜底 +1 流水线）；`ROUTE_REGISTRY.md` 回改 + 决策行；计划 R2 状态 + 审计留痕 §7。
- **验证**: `tsc --noEmit` exit 0；全量 `vitest run` **808 passed / 112 files / 0 failed**（含新增 `KnowledgePipeline.test.tsx` 4 用例：step 解析 / 步骤条 4 项 + aria-current / 点击切换 / 默认导入）；`vite build --logLevel error` exit 0。
- **风险/挂账**: ① R2 其余项（C-3 全文率三级标识 / C-4 相关性 / C-5 死接口批量退役 / C-6 出站统一 / C-7 引擎沙箱 / C-8 行动域小项 / KPI 三内核面板）未完成；② R2 整体 F5 独立复核待收口派发；③ `KnowledgePage.test.tsx` 仍以本地 Routes 挂 4 组件测试（组件级覆盖，不依赖真实路由），未改；④ 本批全部未提交。
- **关联文件**: `frontend/src/components/knowledge/KnowledgePipeline.tsx`(新) · `KnowledgePipeline.test.tsx`(新) · `routes/index.tsx` · `routes/lazy-imports.ts` · `routes/ROUTE_REGISTRY.md` · `routes/__tests__/nav4_shell.test.tsx` · `components/KnowledgePage.tsx` · `components/knowledge/{KnowledgeTabs,KnowledgeActionBar,KnowledgeActionBar.test}.tsx` · `components/knowledge/home/{KnowledgeHomePage,WikiView}.tsx` · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` · `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-06.md` · `DEV_LOG.md`(本条)
