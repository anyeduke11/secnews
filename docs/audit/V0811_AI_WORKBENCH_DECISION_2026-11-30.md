# V0.8.11 AI-Native 资讯工作台 — 红线反转裁决留痕（2026-11-30）

## 背景

owner 要求基于 NAV4 冗余问题完成全链路重构：资讯流→AI 自动抽取知识→自动生成个性化行动计划，AI 助手成为关键推手。经三轮摸底（壳/守卫、后端链路/埋点、Pi 引擎域）与两轮 AskUserQuestion 裁决收敛，计划 `.trae/documents/nav3-fullchain-redesign.md` 于 2026-11-30 批准。

## 裁决内容（R1-R4，权威口径见 docs/v0.8.11/V0.8.11_PLAN.md §0）

| # | 覆盖的原裁决 | 新裁决 |
|---|---|---|
| R1 | D5=a agent_engine gate 默认关（v0.8.10 DECISION_BRIEF / IMPLEMENTATION_PLAN L464"默认关是发布前提"） | 默认开（双开关保留一键回关） |
| R2 | 引擎=可选增强失败回退 ai_hub 不阻断主链（DECISION_BRIEF L138） | 引擎=主执行体，ai_hub 降为降级路径（降级可见） |
| R3 | 引擎不反向调用业务 API（DECISION_BRIEF L138） | 受控只读业务工具（GET+127.0.0.1+端点白名单+≤64KB，写仍禁） |
| R4 | NAV4 四菜单唯一壳（2026-09-13） | NAV3 三菜单（路由树不动仅归属层合并） |

## 影响与保留

- T3 红线演练四项 PASS 证据（V0810_PILOT_DRILL_2026-11-30.md）保留为基线；V0.8.11 须重跑 + R3 越权新用例全 PASS 才过发布门。
- 前端刻意无 agent UI 消费（DECISION_BRIEF L162-164）→ 本批仍不直连执行面，仅新增只读状态/展示卡。
- 回滚：R1 单行 TOML；R3 registry 清空；R4 单 commit revert；复核不过 R3 降级纯 prompt 注入。

## 事实修正登记

pi CLI 本机实装 1.7.0（文档 1.5.2 过时）；skill 实存 7 个（文档"12 个"漂移）；agent-engine 网关从未成功启动（node_modules 缺失）；agent_bridge.py 旧 CLI 直调为死代码。

## B5 收口补记（2026-12-01 · 追加，不改写上表历史正文）

独立复核 `reviews/B-V0811-B123-backend.md` §6 指出本文件与 `docs/v0.8.11/V0.8.11_PLAN.md` §0 R1 所述
"双开关"与实装不符，现按实际语义登记口径修正（正文表格保留原句作为裁决史）：

- **R1 实装为三重闸，无 settings 面**：① feature gate `extensions.agent_engine=true`（只控控制面：
  `/api/agent-engine/*` 路由注册 + `main.py` autostart）；② env `AGENT_ENGINE_TOKEN` 缺失即
  fail-closed 拒绝 spawn（`backend/agent_engine/supervisor.py` L81）；③ env `AGENT_ENGINE_TOOLS`
  默认 `"none"` → 零工具暴露（`supervisor.py` L44 + `agent-engine/src/config.ts`）。
- **`settings.agent_engine.enabled` 未实现**（全仓 grep 后端/前端零命中，仅本 spec 文本提及），
  裁决意图由 ②③ 两道 env 闸承接，无需新增设置项。已登记于 DEV-0444。
- **回滚方式不变**：TOML 单行回关 = 路由 404 + 不 autostart = 回 v0.8.10 行为；收紧工具面另可
  清空 `tools_registry` 白名单或保持 `AGENT_ENGINE_TOOLS=none`。
- **同批文档口径修正**（B5）：PLAN §0 R1 行与回滚列、§0 R3 白名单模块名、§2 tool 行 `command_guard.py`
  路径、§3 `advice_drafts(status=draft)` 与 `intel_extraction_job` 描述、§6 撤下 `order=relevance`；
  根 `AGENTS.md` / `CLAUDE.md` / `frontend/src/lib/navTrack.ts` 的 NAV4 文案同步为 NAV3（R4）。
