# DEV_LOG 归档：DEV-0504 ~ DEV-0504

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-07 23:49 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0504] v0.9.0 R2 · C-7 引擎 L3 沙箱（bash 复用 seatbelt profile + B2 措辞降级）

- **时间**: 2026-12-06
- **类型**: 安全加固批（引擎 spawn 层沙箱 + 文档措辞；无 migration）
- **触发**: 计划 §3 R2 C-7（审计 P1-8「引擎沙箱化」）。
- **内容**:
  - **Seatbelt profile 原语**：`backend/services/execution_runner/sandbox.py` 新增 `build_engine_profile`（写 = 声明路径 + 临时目录；读 = blanket + 凭据载体定向 deny；网 = 仅 loopback）与 `wrap_engine_argv`，并把 `credential_paths` 公开。
  - **引擎装配**：新增 `backend/agent_engine/sandbox.py::build_spawn_command` — 三态 mode `sandbox-exec / unavailable / disabled`（`HOTSPOT_ENGINE_SANDBOX=0` 回滚）；写面 = B1 allowlist + sessions/agentDir/审计/快照/策略目录；凭据 deny = 仓库根 + backend 一层。
  - **supervisor 接线**：`_command`（逻辑 `node <entry>`）仍过 `command_guard` 白名单，spawn/poll 改用包装后的 argv；状态快照新增 `sandbox` 字段如实回报（不假装有沙箱）。
  - **B2 措辞降级（文档）**：`V0.9.0_PI_SCOPE.md` §B2 明确 command_guard 黑名单定位 = **防误操作**，非对抗性边界；新增 §2.1 记录 L3 沙箱边界/降级/回滚/证据。
- **验证**: 后端 `pytest test_engine_sandbox + test_agent_engine + test_agent_engine_b1` **108 passed**；其中**真机 drill**：允许目录写成功、仓库根越界写被内核拒（`test_engine_sandbox.py::TestRealDrill`）；**引擎实起 drill**：sandbox-exec 包装下 `node dist/main.js` 启动、`/health` 200（`{"status":"ok","sdkVersion":"1.7.0"}`）、`tools read,write,edit,find,grep,ls,bash,builtin_fetch`、`tool-guard policy=loaded`；ruff 触碰文件全过；`generate_meta --check` OK（services 149 不变）。
- **风险/挂账**: ① Seatbelt 仅 macOS；Linux 生产需容器隔离（沿用 sandbox.py 既有声明，`sandbox=unavailable` 如实回报）；② 读面仍为 blanket（node 依赖复杂），工具级读路径由 B1 toolguard 约束 — 已在 PI_SCOPE §2.1 显式记录；③ R2 其余项（C-4/C-5/C-6/C-8、KPI 面板）未完成；④ 本批未提交。
- **关联文件**: `backend/agent_engine/sandbox.py`(新) · `backend/agent_engine/supervisor.py` · `backend/services/execution_runner/sandbox.py` · `backend/tests/test_engine_sandbox.py`(新) · `backend/tests/test_agent_engine.py` · `docs/v0.9.0/V0.9.0_PI_SCOPE.md` · `docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md` · `DEV_LOG.md`(本条)
