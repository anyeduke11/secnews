# DEV_LOG 归档：DEV-0556 ~ DEV-0556

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-16 10:19 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0556] 2026-12-13 · v0.11.0 B5 FR-10 TLP 分级实化（C6 空机制 → 服务端三级判定 + 拒发留痕）

- **时间**: 2026-12-13 07:50–08:35
- **类型**: 功能实现（v0.11.0 B5 第一 FR，PRODUCT_DESIGN §4.3 落地）
- **关联文件**: `backend/agent_engine/outbound.py`、`backend/api/agent_engine_gateway_api.py`、`backend/tests/test_agent_engine.py`、新 `scripts/fr10_tlp_probe.py`
- **问题描述**: C6 空机制——pi 引擎走 OpenAI 兼容协议**从不发 tlp 字段**（`agent-engine/src` grep 0 命中），生产 chat 审计 799 条全部 tlp=AMBER 默认值；RED 拒发零生产验证；审计无分级来源列，无法区分「默认 AMBER」与「判定后 AMBER」。session 级传递不可行的事实依据：全部引擎共享单一网关 token（agentdir `_gateway_api_key` 全局物化）、请求构造在 pi SDK 内部、引擎逻辑会话与进程不一一对应。
- **实现思路**: 判定放**网关服务端**（唯一全流量必经点）：① `resolve_level(explicit, kinds, rules)` 三级——显式标签即用（唯一例外：GREEN 声明命中内部类别（email/私网/内部域，rehydrate=true 规则派生）→ 校正降 AMBER，防错报不升不拒；未知标签 422 fail-closed 不变）；② 无标签但内容命中**凭据类**（rehydrate=false 规则派生，非硬编码）→ 自动判 RED **拒发**——行为演进：占位符也不出站（占位符存在本身泄漏「该内容含凭据」；书面依据 §4.3「含凭据=RED」）；③ 其余默认 AMBER 不放松。`prepare` 改为先令牌化取 kinds 再定级（显式 RED 例外先拒）。`OutboundBlocked` 携带 source+prompt_sha256，网关拒发分支落 `ok=False error=blocked` 审计行——「审计 tlp 覆盖率 100%」自此含被拒请求；审计新增 `tlp_source` 字段（explicit/auto_red_credentials/declared_green_verified/declared_green_downgraded/default）。
- **核心变更**: 测试演进 2 处 + 新增 3 用例：`test_tokenize_and_rehydrate_roundtrip` 分离 Bearer 材料（凭据走拒发断言）、`test_bearer_token_never_rehydrated`→`test_credential_request_blocked_at_gateway`（原「脱敏后仍可出站」契约被 §4.3 取代，改钉 403+零模型调用）、新 `test_credential_hit_auto_red`/`test_declared_green_corrected`/`test_resolve_level_pinning`/`test_custom_credential_rule_drives_auto_red`/`test_blocked_audited`；probe 脚本 owner 可复跑。
- **测试验证**（实测）: `test_agent_engine.py` → **74 passed**（69+5 净）· 生产探针 `scripts/fr10_tlp_probe.py` → **6/6 PASS**，真实审计文件 `data/agent-engine/gateway-audit.jsonl` 落 3 行（`RED/explicit/ok=False`、`RED/auto_red_credentials/ok=False`、`GREEN/declared_green_verified/ok=True`；探针打桩 llm_service.chat，验证面=网关判定+审计落盘）· **真实路径补强**（不打桩）：declared-green 请求实走 ai_hub，全 provider 熔断开（R1 供应现状）→ HTTP 503，但审计照样落 `GREEN declared_green_verified ok=False 90061ms`——非默认 tlp 生产记录成立 · drill v0810 **4/4** + v0811 **6/6**（T3-② 项覆盖 RED 403+零调用语义，行为演进不破红线）· ruff 全绿 · 后端全量 **5,188 passed / 5 skipped**（478.27s；5,183+5 用例净增）
- **潜在风险**: ① 行为变化面：告警研判/日志粘贴类 chat 若含 Bearer 样式串，从「脱敏可出站」变「403 拒发」——fail-closed 有意收紧，用户提示文案是否需引导留 owner；② 客户标识（org_profiles 域）作为 RED 来源本批未接（§4.3 三来源之一），规则派生架构已预留（加 rehydrate=false 规则即生效），接线时点观察池；③ GREEN 生产记录当前依赖调用方显式声明（pi 侧无注入点），引擎任务自动 GREEN 判定需内容级公开源特征库——属过度设计暂不做，FR-12 多角色激活时重估。
