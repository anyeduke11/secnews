# DEV_LOG 归档：DEV-0584 ~ DEV-0584

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-25 20:39 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0584] 2026-12-20 · pi 通道崩塌根因留痕（FR-2 证据闭合，零代码改动）

- **时间**: 2026-12-20
- **类型**: 审计留痕 + PRD 证据补注（零生产代码改动）
- **关联文件**: `docs/audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md`（新）、`docs/v0.11.0/V0.11.0_PRD.md`（FR-2 补注）、`DEV_LOG.md`
- **问题描述**: v0.11.0 FR-2 需求句要求「诊断 pi 崩塌根因（凭据/配额/上游）」，仓内此前无结论落档。
- **结论**: ① 直接触发 = pi 默认模型（`~/.pi/agent/settings.json` → `magpie` / `agnes/agnes-3.0-flash`）指向的旧 Agnes 端点 `https://apihub.agnes-ai.com/v1` 自 12-07 起不可用（会话原文 `lookup apihub.agnes-ai.com: no such host`；12-20 复测 DNS 可解析但 HTTPS 6s 无响应 `http=000`）；② 放大因素 = `config/llm.yaml` `providers.pi.models.*` 12-18 前全空串 → `gateway` 调 `run_pi_print(prompt, "")` 不传 `--model` → 所有 pi 调用固定撞同一死上游，pi 内部重试至 `timeout_seconds: 90` 被杀；③ 非凭据缺失（`auth.json` 空对象为 pi 设计，认证由 magpie 本地网关自管）、非配额、非代码回归。
- **数字（活库只读复算）**: `pi` 全量 9226 / ok 7222；`timeout after 90s` 1808 次；`pi exit rc=143` 7 次；12-07 `ok=311/timeout90=183`；12-08 起 `ok=17/1630`（1.0%，仅 12-10 偶发 17 条）；最后一条 `pi timeout after 90s` = 12-18。
- **修复状态（均前批已落地）**: `729b8869`（12-18 P0-4，`--model` 接线 + `pi.models.score = qwen-token-plan/qwen3.8-flash`）→ 12-18 后超时归零；`7120abbc`（12-19 D18）三云主链后 pi 降为兜底；12-19 09:03 magpie.app 重启（PID 18066）。12-20 复测：pi 默认模型 5.5s 返回 OK、`--model qwen-token-plan/qwen3.8-flash` 3.0s 返回 OK、magpie 直连 `agnes/agnes-3.0-flash` HTTP 200 / 1.1s。
- **验证**: `docs/audit/PI_CHANNEL_ROOT_CAUSE_2026-12-20.md` §4 四组复算命令（按天错误分布 / 会话原文 / 配置 / 通道复测）；本批未改代码故未重跑全量测试。
