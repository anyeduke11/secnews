# DEV_LOG 归档：DEV-0443 ~ DEV-0441

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 19:15 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0443] feat(frontend 视觉重做): redesign-v1 全站落地 R0-R5 — system 主题态+防闪 + token 别名 + 词汇对齐 + 硬编码清偿

- **时间**: 2026-11-30
- **类型**: 全站视觉重做（owner 裁决「彻底视觉重做」路线；设计契约 = `design/redesign-v1/DESIGN.md` 哨兵编辑部 × 安全终端；计划 = `.trae/documents/frontend-visual-redesign-redesign-v1.md`）
- **关联模块**: frontend:contexts · frontend:shell · frontend:tokens · frontend:primitives · frontend:components · frontend:test
- **关联文件**: `frontend/index.html`（内联防闪 IIFE + body 残留类清理） / `frontend/src/contexts/ThemeContext.tsx`（四态意图/解析分离） / `frontend/src/contexts/ThemeContext.test.tsx`（新） / `frontend/src/shell/MenuNav.tsx`（四态 label 链） / `frontend/src/components/settings/GeneralSettings.tsx`（system chip） / `frontend/src/test/setup.ts`（matchMedia mock） / `frontend/src/shell/AppShell.test.tsx`（四态轮换断言） / `frontend/src/tokens/tokens.css`（R1 demo 短名别名 11 项纯 var 转发） / `frontend/src/primitives/DataTable.tsx`+test（R2 `.tbl` 密度契约 44px/uppercase 表头） / R3-R4 硬编码清偿 12 处（Stamp/V1PrototypeKnowledgeCard→`--text-on-color`；IntelQueuePanel/SignalPanel 遮罩→`--bg-overlay`；CompoundingStates→`--color-error`）+ 数据身份色白名单 7 文件（`token-exception` 注释：KL 阶段色/图表序列/中性阴影/canvas 末位兜底）
- **R0 主题**: `ThemeMode` 加 'system'；localStorage 存意图、`data-theme` 只落解析值（CSS 三态块零改动）；matchMedia change 监听实时切换；index.html 内联脚本先于 CSS/React 消首屏闪色；THEME_CYCLE 四态 light→dark→paper→system。
- **探索修正（如实）**: R2 壳 css 精化与 primitives 词汇替换大部分已由 B10/B14 批（2026-11-19）落地（StatusBadge 已走 `.badge/.b-*`、sentinel.css 已按 demo 纪律、PANEL_SHELL 已用 token、tailwind 已指向变量）——本批实际增量 = 别名补全 + DataTable 密度 + 硬编码清偿；R3/R4 的「逐页视觉重写」经实测确认无必要（demo token 值与仓内逐字一致），未做无意义翻写。
- **验证**: `tsc --noEmit` 0 · 全量 vitest **707 passed**（+5 ThemeContext 新测试；1 处 DataTable dense 断言按新契约更新）· `vite build` 0 · 浏览器实测：四态轮换（dark #0a1628 / paper #F7F4EE / system→ls 存意图 dt 落 light）+ 四菜单页 dark token 生效 + console 0 错误 + light/dark 首页截图视觉一致性确认。
- **F5 独立复核**: `reviews/B-VISUAL-R5.md`（5 主张三态，无上下文 reviewer 落盘）。
- **数字口径**: 零架构数字变更（纯前端视觉批）。
- **遗留（如实）**: 390px 窄视口矩阵与 paper 态全页走查未做浏览器实测（token 层三态同构，风险低）；SIGNAL 右栏显示原始 HTML 文本为既有采集数据质量问题，不属本批；全部改动未 commit。
## [DEV-0442] docs(v0.8.10 易用性): 审计报告 6 项行动清单落地 — 台账 155 项 + 三态补查 + 分级判据 + F5 复核

- **时间**: 2026-11-30
- **类型**: 文档修复（owner 指令「开始修复这 6 项」；对象 = `docs/V0810_USABILITY_ANALYSIS_REPORT.md` 本身，闭合 `docs/audit/V0810_USABILITY_AUDIT_2026-11-30.md` 行动清单 P0×3/P1×2/P2×1）
- **关联模块**: docs:v0.8.10 · docs:audit · reviews
- **关联文件**: `docs/v0.8.10/V0810_PRD_FEATURE_INVENTORY.md`（新） / `docs/V0810_USABILITY_ANALYSIS_REPORT.md` / `reviews/B-USABILITY.md`（新）
- **①场景引用**: §2.1 出处改标 V0.8.10_PRD §2 L63-69（五场景）+ 权威 PRD §6.1 L599-601（日常流），原「权威 PRD §6.1-6.3」误标清偿。
- **②功能点台账**: 新台账逐条枚举两份 PRD = **155 项**（非旧估 168），每条含 PRD 行号锚 + 状态证据；§1.1/§3.1-3.4/§5.1 全部数字改挂台账口径（已交付 117/75.5% · 部分 22 · 偏差 5 · 未覆盖 10 · 无法判定 1；旧「未覆盖 2 项」严重低估，实际 10 项集中在 AI 工具协议面 + backlog）。
- **③三态补查**: §2.4 五组件源码实查填表（行号锚），替换全部「待查」。
- **④分级判据**: §四 定义高/中/低可数判据并重评 11 项——三项原「高影响」全部降级：事项队列已挂 /action（R1 在案）/ SLA 已脱 gate（DEV-0440）/ Run「点启动必失败」不成立（execute_plan 零生产调用方）。
- **⑤F5 复核**: 无上下文 reviewer 复验修订版 5 断言 = **4 成立 / 1 不成立**（A3 OrgProfileCard loading 失实——实有 null 哨兵「载入中」分支 L189-190，已按复核修正 §2.4 为 5/5），留痕 `reviews/B-USABILITY.md`，对齐报告自设「复核留痕」口径。
- **⑥证据强度**: §2.5 增列标注端到端演练/契约/单元/生产实测四级，与「已知限制」节冲突消解（引擎不可达行改「✅ 符合（限有人轮询语义）」）。
- **数字口径**: 零架构数字变更；PRD 功能点口径 168→155（台账取代无据估算，差异已在台账汇总节声明）。
- **未纳入（如实）**: 权威 PRD §2.2 Run/Artifact 活体计数回写与 §2.4 效力层级标注（§四 #10/#11 遗留低项）；改动未 commit。
## [DEV-0441] fix(v0.8.10 易用性): 批量生成端点 + Run 回执提示 + 文档台账修正 — 报告 §5.3 P1/P2 收口

- **时间**: 2026-11-30
- **类型**: 易用性修复（owner 圈定四项：P2 文档修正 / Run 提示 / 批量按钮 / 引擎入口口径）
- **关联模块**: backend:api · frontend:sentinel · frontend:v1 · frontend:api · docs
- **关联文件**: `backend/api/advice_api.py` / `backend/api/v1_knowledge_intake_api.py` / `backend/tests/test_advice_intake_batch_api.py`（新） / `frontend/src/api/advice.ts` / `frontend/src/api/knowledgeIntake.ts` / `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx` / `frontend/src/components/sentinel/action/RunStage.tsx` / `frontend/src/components/sentinel/action/stages.test.tsx` / `frontend/src/components/v1/KnowledgeIntakeBlock.tsx` / `frontend/src/routes/ROUTE_REGISTRY.md` / `docs/v0.8.10/V0.8.10_PRD.md`
- **批量生成**: 新端点 `POST /api/v1/advice/generate-batch` + `POST /api/v1/knowledge/intake/generate-batch`（≤10 条/次 clamp 与 intel_extraction job 同口径；逐条复用单条 service 生成不造第二套逻辑；单条失败 fail-open 落 failed 不中断整批）。前端两面板加「批量生成/批量沉淀」按钮 + 结果 toast/notice。
- **Run 提示（含报告断言翻案）**: 报告「点启动必失败 ExecutorDisabledError」**不成立** — `execute_plan` 全仓零生产调用方（grep 证实），前端启动走 `POST /actions/{id}/start` + 人工回执链，不触执行体。真实缺口=queued 静默积压无说明 → `RunStage` 在存在 queued/claimed run 时显示「自动执行默认关闭，运行通过人工回执推进：认领 → 开工 → 登记结果」。`pi_executor_enabled` 默认关属 owner 裁决项未动。
- **文档台账**: `ROUTE_REGISTRY.md` L85「有 (设置 pi agent 卡)」失实修正为「无 (仅 API 可用; B5 缺口)」+ 新增 agent-engine 行（10 端点仅 API、gate 默认关、fail-closed）——同时闭合报告 P2「引擎入口口径」项；`V0.8.10_PRD.md` IntelFeedBlock → IntelQueuePanel 实名回写。报告所指 `backend/api/AGENTS.md`「71 core routers 滞后」**核对无效** — 现文 92 routers 与 generate_meta 一致，未改。
- **测试（Rule 9 意图锚）**: 新文件 `test_advice_intake_batch_api.py` 2 例（失败不中断+clamp≤10+只取 confirmed / created·idempotent·failed 三分类）；`stages.test.tsx` 增 queued 提示断言。后端定向 advice+intake **39+2 passed** · ruff clean · 前端 `tsc --noEmit` exit 0 · 全量 vitest **702 passed**（基线 701+1）· `generate_meta --check` OK。
- **数字口径**: 零架构数字变更（新端点入既有 router，routers 92 / services 146 / jobs 52 不变）。
- **未纳入本批（如实）**: `intel_domain` 分类器专项与 `/compliance` 模板（立项级，owner 已知）；改动未 commit。
