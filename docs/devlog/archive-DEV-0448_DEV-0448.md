# DEV_LOG 归档：DEV-0448 ~ DEV-0448

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 23:24 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0448] docs(v0.8.11 B5 治理收尾): spec §0/§2/§3/§6 口径对齐实装 + NAV4→NAV3 文案 + B2/B3 补登 DEV 号

- **时间**: 2026-12-01
- **类型**: 治理与文档收口（零运行逻辑改动；依据 F5 独立复核 `reviews/B-V0811-B123-backend.md` §6/§7 与 `reviews/B-B4.md`、`reviews/B-V0811-B1.md` 遗留清单；owner 授权本批处置）
- **关联模块**: docs:spec · docs:PRD · docs:audit · frontend:lib · backend:scheduler(注释) · DEV_LOG
- **关联文件**: `docs/v0.8.11/V0.8.11_PLAN.md`（§0 R1/R3、§2 tool 行、§3 推手链路块+注记、§6 advice 行） / `docs/audit/V0811_AI_WORKBENCH_DECISION_2026-11-30.md`（文末追加「B5 收口补记」，历史正文未改写） / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` L37（四菜单叙述保留 + R4 反转注记） / 根 `AGENTS.md` L3（壳口径改 NAV3 + 历史括注） / `CLAUDE.md` L7/L47/L116 / `frontend/src/lib/navTrack.ts` L18（注释 四菜单→NAV3） / `backend/scheduler/scheduler.py` L429+L627、`backend/scheduler/jobs/__init__.py` L133、`backend/scheduler/jobs/maintenance.py` L86、`backend/extensions/__init__.py` L101、`backend/tests/test_feature_gates.py` L193+L209（6 处 `DEV-0441` 误引 → `DEV-0446`，纯注释）
- **①§6 order=relevance（择一处置 = 改 spec，非补实现）**: `advice_api.list_advice` 无 `order` 入参，`advice_repo.list_drafts` L85 固定 `ORDER BY created_at DESC`；前端 `listAdvice` 三处消费点（`AdviceDigestCard.tsx` L85 / `AdviceQueuePanel.tsx` L56 / `WorkbenchPage.tsx` L41）params 不含 `order`，`ListAdviceParams`（`api/advice.ts` L60-67）亦无该字段 → **前端零消费 relevance 排序**，补参数属无消费点的扩展，故 spec 行改为实装口径并写明裁决：相关性排序的实际位置在 `advice_auto_tick` job 侧（interest 加权 top≤10）。
- **②§3 status 口径**: `advice_drafts(status=generated)` → `status=draft`（`AdviceStatus` 枚举 `v1_0_models.py` L203-206 仅 draft/confirmed/dismissed；`advice_service.py` L309 落 `AdviceStatus.draft.value`；`test_pusher_chain_e2e.py` L134 断言 `{"draft"}`），段下加「2026-12-01 owner 口径修正 · B5」注记。
- **③§2 路径失效**: `backend/agent_engine/command_guard.py` → `backend/services/command_guard.py`（spawn argv 守卫）+ 登记侧 `backend/agent_engine/tools_registry.py`；同批 §0 R3 模块名 `agent_tools_registry` → `tools_registry.py`，§3 `maintenance.py L90-93` 行号引用改为函数锚（`intel_extraction_job`，gate 判定下沉 `intel_service._agent_engine_enabled`）。
- **④R1 双开关措辞**: PLAN §0 R1 行与回滚列改写为实装的**三重闸**（feature gate 控控制面路由注册+autostart / `AGENT_ENGINE_TOKEN` 缺失 fail-closed 拒 spawn `supervisor.py` L81 / `AGENT_ENGINE_TOOLS` 默认 `"none"` 零工具 `supervisor.py` L44），并声明 `settings.agent_engine.enabled` **未实现**（口径承接 DEV-0444 漂移登记 + `feature_gates.toml` L23-29 注释）；审计件追加 B5 补记（追加节，不重写历史正文）。
- **⑤NAV4 残留文案**: 根 `AGENTS.md` / `CLAUDE.md` / `navTrack.ts` 的「四菜单 / 4-tab」当前态描述改 NAV3 三菜单（`/` 资讯 → `/work` 工作台 → `/settings` 设置；bandnav ≤10 chip），历史裁决句以「2026-12-01 R4 已反转为 NAV3」注记保留、不抹历史。
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "advice" -q -p no:randomly` → **21 passed, 4876 deselected**（本批未改后端逻辑，纯回归确认；advice_api 测试集另由 `-k "intel or advice or extraction"` 91 passed 覆盖） · `ruff check backend/api backend/tests/` → All checks passed · `python3 scripts/generate_meta.py --check` → exit 0（jobs 53 / routers 93 / services 147 / core_routers 72；数字与版本一致性 7/7 文档绿） · 前端 `npx tsc --noEmit` exit 0 + `npx vitest run src/lib/navTrack.test.ts` → **8 passed**（navTrack.ts 仅注释改动）。**注**: 本批动了 6 处后端注释（`DEV-0441`→`DEV-0446`），故补跑定向门 `-k "advice or intel or nav or feature_gate or telemetry"` → **202 passed, 4695 deselected, 1 warning (30.11s)**。
- **数字口径**: 零架构数字变更（纯注释与文档）。
- **遗留（如实）**: ①复核 §7.5 两条**非阻断建议**未纳入本批——`test_telemetry_window.py` 缺 `nav_events` 真删 >90d 行的自动化用例（本轮仅 reviewer 手工实证）、`agent-engine/src/builtins.ts` IPv6 `::1` 注释与 hostname 判定未对齐。②`frontend/src` 非壳文件仍有 2026-09-13 时代的「四菜单」历史注释（`PageLayout.tsx` L4、`CommandBar.tsx` L4、`routes/index.tsx` L24/L159、`lazy-imports.ts` L99、`components/v1/*`、i18n 两处），属带日期的历史叙述或 B4 未覆盖的次要注释，未在本批逐条改写。③`docs/v0.8.11/` 目录仍未纳入版本控制、全部改动未 commit（批次硬约束禁 git）。
