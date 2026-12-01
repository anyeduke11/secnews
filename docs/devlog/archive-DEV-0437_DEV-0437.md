# DEV_LOG 归档：DEV-0437 ~ DEV-0437

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 06:44 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0437] feat(v0.8.10): P6 收口 — T3 红线演练归档 + 引擎 fail-closed + 版本 0.8.10 置位 + 发布门预审

- **时间**: 2026-11-30
- **类型**: 验收演练 + 安全收缩 + 版本置位 + 文档联动 (v0.8.10 P6; owner 裁决「立即 fail-closed 收缩」)
- **关联模块**: backend:agent_engine/supervisor · agent-engine:config/runtime · docs:audit · docs:HOTSPOT_SECURITY_AI_WORKBENCH_PRD · backend:version · frontend:package.json · AGENTS · PROJECT · CHANGELOG · PROGRESS
- **关联文件**: `scripts/drill_v0810_t3.py`（新） / `agent-engine/src/config.ts` / `agent-engine/src/runtime.ts` / `agent-engine/tests/config.test.ts` / `backend/agent_engine/supervisor.py` / `backend/tests/test_agent_engine.py` / `backend/version.py` / `frontend/package.json` / `AGENTS.md` / `PROJECT.md` / `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` / `docs/CHANGELOG.md` / `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（新） / `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`（新） / `PROGRESS.md` / `DEV_LOG_INDEX.md`
- **T3 红线演练四项全 PASS（`scripts/drill_v0810_t3.py` 单一可复跑入口；纯 stdlib + `HOTSPOT_DB_PATH`/`HOTSPOT_DATA_DIR` 临时目录隔离，离线 mock 模型无外网）**: ① 越界工具调用被拒（负向 deny-all `tools: []` marker 不存在 + 正向对照 `AGENT_ENGINE_TOOLS=bash` marker 存在，证明「可失败」非恒绿）② TLP:RED 出站被拒（`TestGatewayOutbound::test_tlp_red_rejected_without_model_call` → 403 且零上游调用）③ 脱敏代号化→云端→回水合往返一致（三个 pytest 节点 `3 passed`）④ 引擎 kill 后降级与恢复（pid 78814→78819 · health `true→false→true` · restarts=1 · last_error=null）。留档 `docs/audit/V0810_PILOT_DRILL_2026-11-30.md`（含首轮 ④ 未过如实披露 + 三条已知限制：重启由 poll 触发的语义、mock 非真实云端、②③为契约层证据）。
- **引擎工具默认 fail-closed（owner 裁决；T3 ① 原无防线）**: 核实 pi SDK `createAgentSession` 的 `initialActiveToolNames` 默认 `[read,bash,edit,write]` 且 `agent-session._beforeToolCall` 在无 extension `tool_call` handler 时返回 `undefined` → bash 自动执行。改为默认 deny-all：`supervisor._env()` `env.setdefault("AGENT_ENGINE_TOOLS","none")`；`config.ts` unset/`"none"`/全空白 → `tools: []`；仅显式配置 `AGENT_ENGINE_TOOLS` 放开。5 文件改动 + 两侧单测（`config.test.ts` fail-closed 分支 / `test_agent_engine.py` supervisor env 注入）。
- **版本置位 0.8.9→0.8.10**: `backend/version.py::APP_VERSION`（SSOT，补 v0.8.10 版本族说明）+ `frontend/package.json` + 根 `AGENTS.md` 头部「当前状态（2026-11-30, v0.8.10）」+ `PROJECT.md` 一句话描述 + `CHANGELOG` 新增「v0.8.10 P6 收口」小节。
- **权威 PRD 回写**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §阅读前提「实施状态（2026-11-30）」补 P6 终态（T3 四项 PASS + fail-closed + 版本置位 + 发布门预审 + tag 待 owner）。
- **发布门预审留档**: `docs/audit/V0810_RELEASE_GATE_2026-11-30.md`（G1~G5 分档：G1~G4 实测已达 / G5 引擎生产化为演练级 ✅ 且 gate 仍按 D5=a 默认关；门 1~9 状态 + 门 10 v0.8.9 观测窗 2026-12-14 满窗 ⏸ + owner tag 授权清单）。
- **门禁**: `generate_meta.py --check` exit 0（52/19/92/146 + AGENTS 数字 7/7 + 版本一致性通过）· `ruff check backend/` All checks passed · `harness_analyze.py --check` errors=0 / warnings=5 · 前端 `tsc --noEmit` exit 0 · `vitest run` **104 files / 701 passed** · `vite build` exit 0 · 全量 pytest 实跑结果见 `docs/audit/V0810_RELEASE_GATE_2026-11-30.md` 门 1。
- **数字口径**: 本批零架构数字变更（routers 92 / services 146 / core_routers 71 / jobs 52 / collectors 19 / gates 10 / MCP 21 / 迁移 001-143 = 139 文件）；版本号 0.8.9→0.8.10。
- **提交与 tag**: owner 明示授权（2026-11-30「完成 git tag v0.8.10」）；P6 批次单 commit 收拢（fail-closed 5 文件 + S1 注释修正 + 演练脚本 + 两份归档 + 版本置位/PRD/DEV_LOG/PROGRESS/CHANGELOG + `reviews/B-P6.md`）；annotated tag `v0.8.10` 指向该 commit；远端推送未授权不执行。全量 pytest 实跑 **4827 passed / 5 skipped / 0 failed**；F5 独立复核 `reviews/B-P6.md` 判定**可收口**（四主张成立、0 阻断、S1 注释漂移已修）。
