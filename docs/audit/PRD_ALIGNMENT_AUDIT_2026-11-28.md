# PRD 对齐审计 — 2026-11-28 · v0.8.10 P0-b B2 引擎基座

- **批次**: DEV-0422 (B2: `backend/agent_engine/` + 控制面 + 出站网关)
- **依据**: 根 AGENTS.md「单一权威 PRD 维护纪律」/「spec 漂移禁止」/「重大设计/计划变更须在 `docs/audit/` 留痕」
- **复核留痕**: `reviews/B-P0b-B2.md`（独立只读 reviewer，14 项）+ `reviews/B-neat-freak.md` + `reviews/B-neat-freak-fix.md`

## 同步面

| 项 | 旧值 | 新值 | 落点 |
|---|---|---|---|
| 实施状态 | 「P0-b 引擎基座待启动」 | 「P0-b B2 引擎基座已交付 (DEV-0422, 2026-11-28)」 | `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` |
| feature gate | 9 键 / 关 1 | 10 键 / 关 2 | `feature_gates.toml` / `AGENTS.md:31` / `README.md:114` / `PROJECT.md:34` |
| routers | 85 | 87 | `ARCHITECTURE.md:7,30,37` / `AGENTS.md:17` / `CLAUDE.md:7,55` / `PROJECT.md:25,40` / `README.md:72,114` / `backend/api/AGENTS.md:5,9,27` / `scripts/AGENTS.md:80` / 3 SVG |
| 出站网关 | 无 | `POST /api/agent-engine/v1/chat/completions` (OpenAI 兼容) | PRD §4.7 R-7 GW-1~GW-4 既有契约 |

## spec 漂移处置

本批 9 端点（status/health/start/stop/sessions CRUD+prompt）+ 1 网关端点全部落 PRD §4.1 R-1（"受管子进程控制面"）+ §4.7 R-7（GW-1~GW-4 出站网关）既有契约；B2 引入字段命名 / 状态码 / 错误体（`detail.message`）严格对齐 B1 已交付 TS 端（`agent-engine/src/server.ts`，b1e796f）。**无需新建 PRD 章节，无 spec 漂移**。

`docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` B2 段「退出条件：引擎可被 hotspot 启停监控 + hello 会话 JSONL 落盘可回放」实测：启停 + 健康 + 建会话 + 列表 + 停机全通；**JSONL 路径** = `~/.pi/agent/sessions/<cwd-bucket>/`（pi SDK 1.6.0 未采纳 `sessionsDir` 重定向，详见下）。

## 已移交 B3

1. **sessionsDir 重定向失效**：pi SDK `@earendil-works/pi-coding-agent@1.6.0` 的 `SessionManager.create(cwd, sessionsDir)` 第二参在 1.6.0 实测被 SDK 内部忽略，文件落 `~/.pi/agent/sessions/<bucket>/` 全局目录；hotspot 数据隔离不彻底。`backend/agent_engine/config.py:6-8` 已如实标注 best-effort。B3 处置选项：升级 SDK 验证 / 引擎侧自管文件桥 / PRD 调整退出条件。
2. **log_tail 含 token 风险**：`process_supervisor` 透传子进程 stdout/stderr 末 10 行至 `/api/agent-engine/status`；若引擎后续打印含 token 行会外泄。建议 B3 保持引擎不打印 token（与 B1 已交付 `main.ts` 日志口径一致）。

## 复核结论摘要（reviews/B-P0b-B2.md）

- 项 1/2/4/5/6/7/8/9/10/11/12/13 共 12 项 = **成立**（契约对齐 / gate 五处登记 / supervisor 三前置 / client 映射 / gateway fail-closed / ≤150 行守卫 / main 钩子 / 测试覆盖 / 全量零回归 4669 passed / services·core_routers 未增 / 安全 / B1 零改动）。
- 项 3（架构数字同步） + 项 14（文档自洽）= 复核时 **不成立**，已按 R1/R2/R3/R4/R5 五条全部修复闭合（见上「同步面」+ DEV-0422 + 本文件）。
- 附加（hello 实测）= 启停 + health + create_session + list + stop 五步通过；JSONL 路径已记入风险 ① 并移交 B3。

## 关联

- `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` 实施状态
- `docs/v0.8.10/V0.8.10_PRD.md` §4.1 R-1 / §4.7 R-7 / §9.2 D1=a / §11 实施
- `docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md` B2
- `agent-engine/` B1 @ b1e796f（14 文件 / +3184 行）+ `reviews/B-P0b-B1.md`
- `DEV_LOG.md` DEV-0421 / DEV-0422
