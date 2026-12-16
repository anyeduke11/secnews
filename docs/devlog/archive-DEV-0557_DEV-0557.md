# DEV_LOG 归档：DEV-0557 ~ DEV-0557

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-16 11:13 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0557] 2026-12-13 · v0.11.0 B5 FR-11 llm_pi_service 旁路收敛（D13=b 等效检查 + 豁免登记）

- **时间**: 2026-12-13 08:50–09:25
- **类型**: 功能实现（v0.11.0 B5 第二 FR，D13 已决=b 落地，依赖 FR-10 判定源）
- **关联文件**: `backend/services/llm_pi_service.py`、`backend/tests/test_llm_pi_accounting.py`（autouse 审计隔离 fixture）、新 `backend/tests/test_fr11_bypass_guard.py`
- **问题描述**: C8 架构悬案——`llm_pi_service.call` 以子进程直调裸 pi CLI（`pi -p --mode text`，provider 配置在 `~/.pi/agent/auth.json`，真实出机），完全绕开出站网关 GW-2 脱敏/GW-3 TLP；v0.10.0 FR-6 只补了记账（llm_usage_log + ProviderHealth）未收敛边界，「AI 单出口」导入层成立运行层不成立。全仓扫描确认运行层裸 pi spawn 面 = 2 处：llm_pi_service（编排层旁路）+ `ai_hub/pi_transport.py`（ai_hub 合法出口内部，非旁路）。
- **实现思路**: D13=b = 旁路保留 + **等效检查** + **显式豁免登记**（c 退役编排层列 v1.0.0 后方向）：① `call()` 在 spawn 前过 `outbound.prepare([prompt], None)`——与网关同一判定源（FR-10 三级判定直接复用，零新逻辑）：GW-2 令牌化后的 `safe_prompt` 才进 argv（原 prompt 不出本机），GW-3 凭据命中 → `OutboundBlocked` → 抛 `PiUnavailable("拒发")` **零 spawn**；规则损坏 ValueError 同样 fail-closed；② 响应 `rehydrate(out, mapping)` 还原（GW-2 对称，凭据类无映射天然永不还原）；③ GW-4 等效审计 `_bypass_audit()` 落同一 `gateway-audit.jsonl`，`event=agent_engine.pi_bypass`、`route=pi_cli` 区分来源，被拒行带 `prompt_sha256` 不落原文；④ 记账 `_record_usage` 全链改传 `safe_prompt`（拒发场景传空串）——**原文不进 llm_usage_log**；⑤ 错误码双轨保留（账本英文 `timeout/exit/empty stdout`，异常中文文案，v0.10.0 钉值不破）；⑥ `BYPASS_EXEMPTION` 模块级登记（module/kind/decided/reason/equivalence/direction 六字段）+ `call_count().exemptions` 暴露可查。
- **核心变更**: 旁路从「无边界直调」变「与网关同判定源的等效通道」；新增 AST 守卫 `test_no_unregistered_pi_bypass`——全仓 `backend/**/*.py` 扫 subprocess run/Popen/check_output 带 `"-p"` 字面量的文件，白名单外即红（先例 credential_egress_guard 思路；新旁路不登记白名单进不了 CI）。
- **测试验证**（实测）: 新 `test_fr11_bypass_guard.py` → **5 passed**（拒发零 spawn+审计 RED 行 / 令牌化+回水合+账本无原文 / 豁免登记结构 / 规则损坏 fail-closed / AST 守卫全仓零违例）· 既有 `test_llm_pi_accounting.py` → **7 passed**（加 autouse 审计隔离 fixture 后；错误码双轨断言 `timeout`/`empty stdout` 原样成立）· `test_pusher_chain_e2e` 等 llm_pi 消费面 14 passed · ruff 全绿 · 全量 **5,193 passed / 5 skipped**（459.18s；5,188+5）
- **潜在风险**: ① advice_tick/workbench_pilot 的 prompt 若含 email/内部域名，pi 看到的是占位符——判断类任务语义基本无损（占位符带类别名），但依赖原文精确字符串的场景（如代码生成含邮箱）质量可能降；先例网关 chat 同模式，未见投诉面；② `_bypass_audit` 在记账桩测试（monkeypatch _record_usage）下仍写真实审计路径——已由 fixture 统一隔离，新增旁路测试需带 `_audit` fixture（T01 守卫会抓）；③ 白名单更新=豁免扩张面，PRD「逐条可查」的审计点，diff review 须盯 `allowed` 集合变更。
