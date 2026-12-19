# LLM 三通道接入与健康切换快照 — 2026-12-19（D18 / DEV-0582）

> 后续更新：2026-12-19 DEV-0583（图像模型切 `sensenova-u1.6-lite`、A 修复、三云 429 退避/冷却与并发观测）见 §8；§1–§5 为 DEV-0582 当轮快照，保留不改。
> 关联：owner 2026-12-19 指令「LLM 不降级」；`docs/v0.11.0/V0.11.0_PRD.md` D18 / FR-2 补注；`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-19.md`
> 范围：`config/llm.yaml`、`backend/services/ai_hub/`、`backend/services/llm_usage_stats.py`、`backend/quality/scenario_router.py`、`backend/api/llm_status.py`、`scripts/llm_provider_baseline.py`、`frontend/src/components/settings/ProviderHealthPanel.tsx`
> 凭据：仅存 `.env`（gitignored，0600）的 `AGNES_API_KEY` / `SENSENOVA_API_KEY` / `QINIU_API_KEY`，本文件与日志不落明文。

## 1. 外部事实（实测，2026-12-19）

| 平台 | 文档 / 接口 | 实测事实 | 来源 |
|---|---|---|---|
| Agnes | <https://www.agnes-ai.cn/zh-Hans/docs/agnes-30-flash> | OpenAI 兼容 `POST /v1/chat/completions`；base `https://api.agnes-ai.cn/v1`；模型 `agnes-3.0-flash`（512K context / 65,536 max output）；thinking 仅在显式 `chat_template_kwargs: {"enable_thinking": true}` 时开启；旧 `apihub.agnes-ai.com` 已失效 | 文档页 + 本机探针 |
| SenseNova | <https://platform.sensenova.cn/docs> | base `https://token.sensenova.cn/v1`；`/v1/models` 返回 7 个模型：`sensenova-6.8-flash-lite`、`kimi-k3`、`deepseek-flash`、`sensenova-6.8-flash`、`glm-5.3`、`sensenova-u1.6-lite`、`sensenova-6.9-flash`；`thinking: {"type":"disabled"}` 必需（否则推理吃光 `max_tokens`）；原配置 `deepseek-v4.1-flash` 不在列表；`kimi-k3` 要求 `temperature=1`、`glm-5.3` 需 thinking enabled（未选入）；文档站为 SPA，协议正文未抓取 → 协议细节以本机实测为准，其余 **未证实** | `/v1/models` + 本机探针 |
| 七牛 qiniu | OpenAI 接口 `https://api.qnaigc.com/v1`（owner 提供） | `/v1/models` 返回 97 个模型，含 `qiniu/conatus-free`（1M context / 128K `max_tokens`） | `/v1/models` + owner 指令 |

## 2. 上游探测结果（本机实跑，输出仅状态码/耗时/字符数）

- **Agnes**（`agnes-3.0-flash`，`enable_thinking=false`）：**5/5 OK**，0.57–0.84s；JSON 任务 OK 11 tokens；更早 4 连发出现 1 次 HTTP 500 `do_request_failed`（上游抖动）。
- **SenseNova**：共享池频繁 HTTP 429（`inference exceeds tpm/rpm limit` / `resource pool tpm/rpm exhausted` / quota code 8）；`sensenova-6.8-flash` 偶发 200（0.89s / 0.57s）；`sensenova-6.8-flash-lite` 早先多次成功，本轮原始探测多为 429。
- **七牛 qiniu**：`qiniu/conatus-free` 多次 HTTP 429（`Too many requests for this free model` / `free_campaign_global_limit`）；早先一次成功响应中 `max_tokens=32` 被 reasoning_tokens 吃光、content 为空；**关闭推理的参数未证实**，故未加 `extra_request_body`。

## 3. 代码与配置变更（系统化梳理结果）

1. **`config/llm.yaml`**
   - `default_provider: agnes`；`fallback_order: [agnes, sensenova, qiniu, pi, ollama, qwen, openai]`（pi 保留兜底）。
   - `agnes`：base `https://api.agnes-ai.cn/v1`，全任务模型 `agnes-3.0-flash`，`extra_request_body: {chat_template_kwargs: {enable_thinking: false}}`，`max_concurrent: 2`，`timeout_seconds: 90`。
   - `sensenova`：base `https://token.sensenova.cn/v1`，`score/tag/ner/chunk_summary = sensenova-6.8-flash-lite`，`summary = sensenova-6.8-flash`，`image = sensenova-u1.5-lite`（保留，见 §6），`extra_request_body: {thinking: {type: disabled}}`，`max_concurrent: 1`，`timeout_seconds: 90`。
   - 新增 `qiniu`：base `https://api.qnaigc.com/v1`，全文本任务 `qiniu/conatus-free`，`max_concurrent: 1`，`timeout_seconds: 90`。
   - `task_overrides`：`t1_score` / `gate_verdict` / `enrich_struct` / `enrich_brief` → agnes `agnes-3.0-flash`；`t3_summary` → sensenova `sensenova-6.8-flash`；`t3_chunk_summary` → sensenova `sensenova-6.8-flash-lite`；`image_generation` 保持 sensenova `sensenova-u1.5-lite`。
2. **出站与平台目录**：`backend/services/ai_hub/egress.py` 白名单移除 `apihub.agnes-ai.com`，加入 `api.agnes-ai.cn`、`api.qnaigc.com`；`backend/services/ai_hub/pool.py` 追加 `agnes` / `qiniu` 平台预设。
3. **路由与直调**：
   - `model_router.py` GATE 档兜底改为 `agnes/agnes-3.0-flash`。
   - `scenarios.py` / `llm_status.py`：`/api/llm/evaluate?scenario=` 的 provider 跟随路由解析（修复硬编码 `sensenova` 导致跨厂商模型发错域名）；`ScenarioRoute.provider` 新增；env/kv 自定义模型按 yaml 模型声明反查 provider；`evaluate_article` / `AIService.evaluate` 新增 `model` 透传（复核修：此前 scenario=deep 仅回写展示 model，实际出站仍用 provider score 档）。
   - `service.py`：`AIService` 直调（evaluate / gate_detect）合并 provider `extra_request_body`；`EVAL_SUPPORTED_PROVIDERS` 加入 `qiniu`。
   - `scenario_router.py`：deep 场景兜底权重重排为 `[sensenova, agnes, qiniu, pi, anthropic, openai, qwen, ollama]`。
4. **可审计评估基线（解决旧失败统计阻塞新凭据）**：
   - `llm_usage_stats.py`：settings 键 `llm_provider_baseline`（provider → `{since, reason, basis, key_fingerprint, config_fingerprint, base_url, models, recorded_at}`）；`_aggregate` 只统计 `occurred_at >= since` 的调用，历史行保留在 `llm_usage_log`；输出 `baseline_at` / `baseline_reason` / `excluded_pre_baseline_total` / `excluded_pre_baseline_failures`；有基线但尚无新调用的 provider 以 `total=0` 保留条目（无样本放行）。
   - 写基线同时写 `audit_log`（action `llm_provider.baseline.set`，不含明文凭据）。
   - `scripts/llm_provider_baseline.py`：`--provider ... --reason ... --basis ...` 写入；`--status` 只读查看。
5. **前端**：`ProviderHealthPanel` 在 7 日统计行显示 `· 基线 YYYY-MM-DD 起 (近7日基线前排除 N 次)`；测试 `ProviderHealthPanel.test.tsx` 追加用例。

## 4. 隔离临时 DB 真实路径 E2E（2026-12-19）

使用真实 gateway / AIService 路径与真实 .env 凭据，数据库为临时隔离文件（不写活库）：

| 调用 | 结果 |
|---|---|
| `LLMService.score` | provider `agnes` / `agnes-3.0-flash`，750ms，得分 8.5 |
| `generate(task="gate_verdict")` | provider `agnes`，659ms，`{"verdict":"keep","score":8}` |
| `generate(task="deep_read")` | provider `sensenova` / `sensenova-6.8-flash`，577ms，OK |
| `evaluate_article`（默认） | provider `agnes`，1454ms，`ok=true` |
| `ai_service.gate_detect`（默认） | provider `agnes`，595ms，0.0 |
| `llm_degraded_mode` | `active=false` / `available=true` / `usable_providers=['agnes','sensenova']` / `registered=null` |

路由解析（同轮验证）：`score → [agnes, sensenova, qiniu, pi, ollama, qwen, openai]`；`summary → [sensenova, agnes, qiniu, pi, ollama, qwen, openai]`；`deep_read → [sensenova, agnes, qiniu, pi, openai, qwen, ollama]`（复核修后 pi 在 qiniu 之后，尾部按权重表排列）；`gate/enrich → agnes`；`image → sensenova-u1.5-lite`。
注：health 快照的 `stats_7d/24h` 在调用前首次 `route_gate` 已把空统计缓存 30s（TTL 设计），非缺陷；服务进程最多滞后 30s 可见新统计。

## 5. 活库评估基线（`backend/hotspot.db`，2026-12-19 01:31 UTC 写入）

执行命令（8000 端口无监听时）：

```bash
.venv/bin/python3 scripts/llm_provider_baseline.py \
  --provider agnes --provider sensenova --provider qiniu \
  --reason "owner 2026-12-19 三通道凭据轮换（Agnes/SenseNova/七牛），旧失败统计属旧配置与旧凭据" \
  --basis "docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md"
```

复核方式：用独立只读 URI `file:backend/hotspot.db?mode=ro` 查询 `settings` / `audit_log` / `llm_usage_log`；`--status` 走常规 SQLite 连接（会执行 WAL PRAGMA，不写业务数据），仅供查看，不是严格只读连接。

| provider | since（UTC） | 基线后 total / fail | 7 日窗口内排除的基线前 total / fail | 结果 |
|---|---|---|---|---|
| agnes | 2026-12-19T01:31:16.459012+00:00 | 0 / 0 | 871 / 871 | allowed=True（无样本放行） |
| sensenova | 2026-12-19T01:31:16.463954+00:00 | 0 / 0 | 4 / 4 | allowed=True |
| qiniu | 2026-12-19T01:31:16.464110+00:00 | 0 / 0 | 0 / 0 | allowed=True |
| pi（未设基线） | — | — | — | 7d 1185/1185（24h 2/2），沿用旧统计（配置未换，符合预期） |

- `audit_log` 新增 3 条 `llm_provider.baseline.set`（target=agnes / sensenova / qiniu，occurred_at 2026-12-19T01:31:16.462459+00:00 / .464007+00:00 / .464272+00:00）；`settings.llm_provider_baseline` 仅含三个 provider，无明文 key（只存 `key_fingerprint` / `config_fingerprint`）。
- 排除计数口径：`excluded_pre_baseline_*` 只统计**当前统计窗口（7 日/24h）内**且早于基线的行；全量历史基线前行未清除（例如 agnes 全量基线前 7285 行/5292 失败，sensenova 5031 行/4082 失败），仍保留在 `llm_usage_log` 可审计。
- 副本演练（`/tmp/hotspot_llm_baseline_copy.db`）同一命令得到 `usable_providers=['agnes','sensenova','qiniu','pi']` 且 `degraded_mode.active=false`。
- **待 owner**：活库 8000 服务尚未重启加载新 `llm.yaml`；重启后才会走三通道主链（P0-6）。未执行 `register_llm_degraded.py`（owner 指令不降级、不代签）。跨进程基线：CLI 写入后，运行中的后端进程最多 30s 统计缓存 TTL 才会看到新基线，且进程内 5m 窗口/breaker 需 5m 滚出或重启才复位（本次写入时 8000 无监听，重启后直接生效）。

## 6. 观察池 / 残风险

> 2026-12-19 后续（DEV-0583）：本节第 1、6 条已处理，第 3 条部分处理（429 退避/冷却与观测）；第 7 条仅新增并发观测，AIService 直调并发预算缺口仍未修；详见 §8。原文保留为当轮快照。

1. SenseNova 图像模型：原配置 `sensenova-u1.5-lite` 不在 `/v1/models`，列表现为 image-only 的 `sensenova-u1.6-lite`；本轮不动图像通道，留待图像链专项验证（并见下方第 6 条既有问题）。
2. 七牛 `qiniu/conatus-free`：免费模型全局限流明显（429），且推理 token 可能吃光 `max_tokens`；关闭推理参数未证实，未写入配置。
3. SenseNova 共享池 429 频繁（rpm/tpm 受限），`max_concurrent` 已降至 1；若主链抖动，依赖 `fallback_order` 切到 qiniu / pi。
4. pi 旧 7 日失败统计（1185/1185）未设基线（配置未换，保留真实历史）；D18 起 pi 降为兜底通道，但 `route_gate` 保留 7 日豁免作为云端全败时的本地兜底（前端标注「7 日降级 · 仍承接」）；若后续把 pi 去掉或重设统计需另评。
5. 活库服务需 owner 重启后生效；基线写入与历史行保留不改变 `llm_usage_log` 原始数据，仅影响聚合窗口。
6. 图像通道：`image_service.py` 已改为跟随 `route.provider`（默认仍 sensenova）；既有问题仍留：`base_url` 已含 `/v1` 而 `SCENARIO_ENDPOINT[IMAGE]` 为 `/v1/images/generations`（拼接结果为 `/v1/v1/images/generations`）；`understand()` 未合并 `extra_request_body` → 观察池，待图像链专项验证。
7. 并发预算缺口（既有）：`AIService` 直调 `evaluate`/`gate_detect` 不走 `get_semaphore`，`sensenova.max_concurrent=1` 只约束 gateway/image_service 路径 → 观察池。
8. `routing_writer.py` 自动生成的最小 provider block 不含 `extra_request_body`/`max_concurrent`/`timeout_seconds`（走 schema 默认值）→ 观察池。
9. 复核回改（2026-12-19，R1/R2 reviewer 后）：配置缺失/未声明 provider 拒绝默认回落 sensenova/openai 端点或借用 `SENSENOVA_API_KEY`；evaluate 缓存键纳入 provider 与显式 model；deep_read 权重纳入 pi（与 fallback_order 一致）；基线写入同进程复位 `ProviderHealth`（由 `ai_hub/provider_health.py` 向 `llm_usage_stats` 注册复位钩子，保持服务依赖图无环，`test_service_cycle_guard.py` 通过）；settings 读取失败返回空统计而非重计旧失败；scenario=deep/light 的 model 真正透传到出站请求。二轮复核回改（2026-12-19）：`SCENARIO_DEFAULT_MODEL[DEEP]` 由失效的 `deepseek-v4-pro` 改为 `sensenova-6.8-flash`；修复测试经 `_config` setter 赋值导致的 `_config_overridden` 全局污染（改 patch `_config_value`）；清理旧口径注释/测试名；补 qiniu 密钥映射、evaluate 缓存键隔离、gateway chat/stream 缺 base_url 拒绝、yaml provider 主机白名单反向校验用例。R2 路由/出站安全复核回改（2026-12-19）：显式 `provider` + `scenario` 时 model 改取该 provider 场景档位（防 qiniu 端点 + agnes 模型错配）；`image_service` 跟随 `route.provider`；写基线只复位目标 provider 的 5m 窗口/breaker；统计读取失败时路由标 `degraded_unknown=True`；`ai_egress_all_via_proxy` 纳入 `fallback_order`（含 pi/ollama 即不宣称全走代理）；健康面板横幅仅「外部全断且 pi 放行」才称由 pi 承接；evaluate 缓存键改用实际生效 model。

10. 已知边界（R2 路由复核观察，接受不修）：env/kv 自定义模型若不在 yaml 任何 provider 的模型声明中，仍按 v0.7.4 历史行为回落 `sensenova`（无法从模型名判定归属）；`pi`/`anthropic` 模型在 evaluate 路径返回 `provider_unsupported`（AIService 仅支持 OpenAI 兼容协议）；未声明 `sensenova` 仍走 legacy base_url/key env 映射、`type=openai` 缺 base_url 回落 `https://api.openai.com/v1`（该类型即 OpenAI 自身）；`deep_read` 尾部权重 `openai→qwen→ollama` 为 deep 场景刻意重排，与 yaml fallback_order 尾部不同；基线复位不清 `AIService._auth_open_until`（401 熔断 600s 冷却自然过）；`key_fingerprint` 为 sha256 截 16 hex（非明文、非完整指纹）。

## 7. 复现命令

```bash
# 测试（隔离环境）
.venv/bin/python3 -m pytest backend/tests/test_pi_primary_config.py backend/tests/test_ai_hub_provider_routing.py \
  backend/tests/test_llm_egress_guard.py backend/tests/test_llm_evaluate_scenario.py backend/tests/test_scenario_routing.py \
  backend/tests/test_ai_quality_gate.py backend/tests/test_llm_pool.py backend/tests/test_llm_provider_baseline.py \
  backend/tests/test_llm_settings_override.py backend/tests/test_llm_yaml_image.py -q
cd frontend && npx vitest run src/components/settings/ProviderHealthPanel.test.tsx

# 基线状态（常规连接查看，不写业务数据）
.venv/bin/python3 scripts/llm_provider_baseline.py --status
```

## 8. 2026-12-19 后续优化（DEV-0583：A/B/C）

> 触发：owner 2026-12-19 指令「ABC全部考虑进去，进行优化」——对 §6 观察池中的 A（图像路径与 extras）、B（SenseNova 图像默认模型）、C（三云 429 限流/退避与并发观测）一并处理。

### 8.1 变更清单

- **A 图像链修复（`backend/services/ai_hub/image_service.py`）**：
  - 新增 `_join_url(base_url, path)`：用 `urlsplit/urlunsplit` 规范化拼接，base 以 `/v1` 结尾且 path 为 `/v1` 或以 `/v1/` 开头时循环去重（含 `/v1/v1/...` 路径场景），保留 base query/fragment，拒绝空/非绝对 base，绝对 path 原样返回；`generate()` / `understand()` 统一走该函数（`understand` 路径为 `/chat/completions`）。
  - `understand()` 先合并 `AIService._request_extras(provider)`（仅 dict 合并，MagicMock 跳过），再回填 `model/messages/max_tokens/temperature` 核心字段，扩展体不可覆盖核心请求内容；`generate()` 图片端点不合并 chat 向 extras（如 `thinking`）。
  - 429 冷却前置检查：位于 `breaker.allow()` 之前（冷却拒绝不占用半开探针）；冷却中直接 `ImageGenerationError("provider=X 429 冷却中 (剩余 Ns), 稍后重试")` 并记 queue skipped、不写失败调用行；HTTP 调用改用函数体内联重试循环 + `wait_for_retry_async`（携带请求代际 token、deadline 与递减超时），保留既有 `resp.status_code >= 400` 错误文案。
  - 并发槽在每次尝试的 `async with sem, httpx.AsyncClient(...)` 内获取/释放，重试等待期间不占用并发额度。
- **B 图像默认模型切换**：`config/llm.yaml` 的 `sensenova.models.image` 与 `task_overrides.image_generation.model`、`scenarios.SCENARIO_DEFAULT_MODEL[IMAGE]`、`model_router._fallback(IMAGE)` 及关联测试统一由 `sensenova-u1.5-lite` 改为 `sensenova-u1.6-lite`（历史文档/历史 spike 脚本不改）。
- **C 429 限流/退避与并发观测**：
  - `backend/config/llm_schema.py`：新增 `ProviderRetry`（`max_retries=0 / backoff_seconds=1.0 / max_backoff_seconds=8.0 / cooldown_seconds=30.0 / max_cooldown_seconds=300.0`，校验范围、`max_retries<=10` 与 `max_backoff<=max_cooldown`）；`ProviderConfig.retry: ProviderRetry | None = None`；无 retry 配置或非数值对象 → 不重试、不冷却（`record_429` 缺省 policy 同样不冷却）。
  - `config/llm.yaml` 三云 `retry`：sensenova `max_retries=1, backoff=1.0, max_backoff=4.0, cooldown=30.0, max_cooldown=300.0`；agnes `max_retries=1, backoff=1.0, max_backoff=4.0, cooldown=20.0, max_cooldown=300.0`；qiniu `max_retries=0, backoff=1.0, max_backoff=2.0, cooldown=60.0, max_cooldown=300.0`。
  - 新增 `backend/services/ai_hub/rate_limit.py`：`RetryPolicy`（dataclass 校验负值/界限）/ `policy_for(cfg)`（无 retry 配置或非真实 schema 对象 → 不重试不冷却；截断 max_retries 与冷却/退避界限）、`parse_retry_after`（数字秒 / HTTP-date；负值与过去时间返回 None，不再夹 0 立即重试）、`retry_delay`（0-based attempt，指数退避封顶且 attempt 上限 30；超过 `max_retries` 或 `Retry-After > max_backoff` 返回 None）、`RateLimitTracker`（线程安全，可注入 clock；`record_429` 以 `min(max(cooldown, retry_after), max_cooldown)` 取最大延长冷却并递增冷却代际 `gen`；`begin_request` 捕获代际，`record_success(provider, token=...)` 仅清当前代际冷却；snapshot 字段 `hits_429 / skipped_calls / cooldown_remaining_s / last_retry_after_s`）、`response_retry_delay`（仅 2xx 成功清冷却，非 429 错误不清冷却）、`request_with_429_retry`（async）/`request_sync_with_429_retry`（sync）、`wait_for_retry_async/sync`（支持 token、cancel_event、deadline 与 sleep 注入）、`_maybe_record_429`（异常不掩盖原错误）；模块底部向 `llm_usage_stats.register_baseline_reset_hook` 注册基线复位（导入期异常不影响主功能）。
  - 接线：`gateway.py` 的 `_call_openai` 与 `_call_provider_chat`（openai / openai_compatible 分支）改为函数体内联重试循环（HTTP 调用保留在函数直属作用域，AST 凭据出站门禁继续可见）+ `wait_for_retry_async`；信号量按 attempt 获取（退避等待不占槽，`_call_provider` 对 openai 系列改用 nullcontext、其余分支仍持外层槽，`_call_provider_chat` ollama/anthropic/openai 均持 provider 级槽）；每次 attempt 以剩余超时创建 client，`chat()` 将 `cancel_event` 透传至重试等待并在取消时返回 cancelled；provider 限流 key 由 `runtime_support._provider_key` 从配置反查（不再用 `cfg.type` 兜底）；`_iter_http_chat_stream` 异常路径补记 `_maybe_record_429`、成功路径 `record_success(token=...)`；6 处跳过日志文案改为 `provider %s skipped (breaker / 429 cooldown / 7d / 5m), trying next`（gateway 1370 行 ≤ 守卫 1375，辅助函数移至 `runtime_support.py`）。`service.py`（`AIService`）新增 `_rate_limit_blocked`，`evaluate` 冷却期返回 `{"ok": False, "provider": p, "error": "rate_limit_cooldown"}`，`gate_detect` 冷却期返回 None，二者仅 `mark_skipped` 不写失败调用行（拒绝不恶化 7d/24h 统计）；sensenova 直调改为函数体内联循环 + `wait_for_retry_sync`（token + deadline + 剩余超时）。`route_gate.py` 在 5m 判定后、breaker 前检查冷却：冷却中 `reasons.append("429")`，`consume_probe=True` 且 429 为首个排除原因时才 `mark_skipped`；异常分支仍独立检查冷却（冷却中返回 `allowed=False, reasons=["429"]`），避免统计读取失败绕过 429。
  - 并发观测：`backend/utils/concurrency.py` 新增 `_TrackedSemaphore`（`capacity / in_flight / waiting`，计数更新与读取带锁）与 `concurrency_snapshot()`（聚合所有存活 loop 的注册信号量，已关闭 loop 不计；无存活 loop 时回退 `_latest`，返回 `{group: {size, in_flight, waiting}}`）；`reset_concurrency` 同时清 `_latest`；`registry_snapshot` 仍返回 `{group: size}` 保持兼容。
  - 健康快照与界面：`observability_llm_health.py` 为每个 provider 增加 `rate_limit`（tracker 快照）与 `concurrency`（`llm:<provider>` 组，无则 `size=None, in_flight=0, waiting=0`）；`ProviderHealthPanel.tsx` 展示 `429 N 次 · 冷却 ceil(s)s · 冷却跳过 N · Retry-After Xs` 与 `并发 in_flight/size (等待 waiting)`，并新增 reason 标签 `429: 429 限流冷却`。
  - 测试：`conftest.py` 增加 autouse `_reset_rate_limit_tracker`（测评前后清空 tracker 与并发观测 `_latest`）；新增 `backend/tests/test_llm_rate_limit.py`（含 429→200、429→500/401 不清冷却、代际 token 栅栏、cancel_event/deadline、负 Retry-After、schema/策略上界、route_gate 429 优先级与异常路径、网关 provider key 反查、流式成功清冷却、chat 重试等待取消等）；`test_image_service.py` 追加 `_join_url` 边界、不 `/v1/v1`、`understand` 合并 extras 且核心字段受保护、429→500 保持冷却、generate/understand 冷却快速失败、重试成功、最终失败保留文案并冷却、冷却先于半开 breaker 探针；`test_concurrency.py` 追加 `in_flight`/`waiting` 快照、cancel 释放与跨 loop 临时 asyncio.run 不覆盖聚合用例；`ProviderHealthPanel.test.tsx` 追加 429/限流/并发展示用例；`test_credential_egress_guard.py` 经全量实跑发现 `_post` 闭包导致 AST 扫描器失明，已改回函数体内联循环并通过全部 8 个已知携凭据函数可见性断言。

### 8.2 真实上游探针（2026-12-19，Key 经内存注入 `config/llm.yaml` 临时副本，仅输出状态/耗时/结构；一次性脚本未落盘）

| 请求 | 模型 | 结果 |
|---|---|---|
| `POST https://token.sensenova.cn/v1/images/generations`（`watermark=false`, `size=1024x1024`, prompt "a small red dot on white background"） | `sensenova-u1.6-lite` | **HTTP 200 / 15.93s**；响应键 `created / data / output_format / size / usage`；`images=1`；首条键 `['b64_json']`，`b64_len=630,376`，无 `url` → 文生图端点可用 |
| `POST https://token.sensenova.cn/v1/chat/completions`（1×1 PNG data URI + `thinking:{type:"disabled"}`） | `sensenova-u1.6-lite` | **HTTP 503 / 0.15s 与 0.17s（两次）**，错误 `NO_AVAILABLE_POOL`（`internal_server_error`）→ **无法判定**是模型不支持多模态还是共享池暂不可用，登记观察池 |
| 同 payload 对照 | `sensenova-6.8-flash` | **HTTP 429**，`code 8` `inference exceeds tpm/rpm limit` |

### 8.3 验证命令与结果（实现侧实测，2026-12-19 12:00–13:05）

```bash
.venv/bin/python3 -m pytest backend/tests/test_llm_rate_limit.py backend/tests/test_image_service.py \
  backend/tests/test_concurrency.py backend/tests/test_llm_yaml_image.py backend/tests/test_model_router_image.py \
  backend/tests/test_scenario_routing.py backend/tests/test_pi_primary_config.py backend/tests/test_scenario_model_api.py \
  backend/tests/test_credential_egress_guard.py backend/tests/test_large_file_guard.py -q
.venv/bin/python3 -m pytest backend/tests/ -q
cd frontend && npx vitest run && npx tsc --noEmit && npx vite build --logLevel error
.venv/bin/python3 -m ruff check backend/ scripts/
.venv/bin/python3 scripts/generate_meta.py --check && .venv/bin/python3 scripts/generate_agent_docs.py --check
```

- **全量后端**：`.venv/bin/python3 -m pytest backend/tests/ -q` → **5,345 passed / 5 skipped / 535.20s（EXIT 0）**（R2 尾账回改后的最终树）。
- **定向 10 文件**：限流/图像/并发/图像配置/路由/出站凭据/大文件守卫 → **111 passed in 2.99s**；三文件（限流/图像/并发）**67 passed in 2.06s**；R3 独立复测另 5 文件 66 passed、10+3 健康文件 171 passed。
- **前端**：全量 `npx vitest run` → **131 files / 945 passed**（含健康面板零值/null 新用例）；`ProviderHealthPanel.test.tsx` 23 passed；`npx tsc --noEmit` → 0 错；`npx vite build --logLevel error` → rc=0。
- **门禁**：ruff All checks passed；`generate_meta --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check` OK；`test_service_cycle_guard.py` 8 passed；gateway 1370 行 ≤ 守卫基数 1375；`git diff --check` 无问题。
- 全量门禁终值见 `reviews/llm-optimize-2026-12-19/SUMMARY.md` 与 `DEV_LOG.md` DEV-0583。

### 8.4 复核与回改（R1 → R2）

- **R1 两路无上下文只读复核**（报告见 `reviews/llm-optimize-2026-12-19/R1-测试与文档一致性.md`、`R1-路由与出站安全.md`）：两路均判 **不成立**。
  - 测试与文档一致性：AIService 冷却写失败调用行污染 7d/24h、image 冷却在 breaker.allow 之后占半开探针、快照 §6 注记高估第 7 条、PRD 流式措辞过宽、`record_429` 缺省 policy 默认冷却、测试/隔离缺口、对齐审计断言过强、复核目录/DEV_LOG/PROGRESS/HANDOFF 引用悬空或过期。
  - 路由与出站安全：非 429 失败清空冷却、`record_success` 无代际栅栏、`concurrency_snapshot` 被临时 loop 覆盖且计数未加锁、重试绕过 cancel_event/整体超时、max_cooldown 未约束内联等待且 schema 缺 cross-field 校验、understand extras 可覆盖核心字段、网关信号量位置不一致/chat 缺信号量、provider key 回退 `cfg.type`/流式成功不清冷却/`_maybe_record_429` 可掩盖原错误、route_gate skipped 过宽且异常路径绕过 429、`_join_url` 边界、退避/重试无上界与负 Retry-After、测试缺口。
- **已回改（实现侧）**：
  - `rate_limit.py`：`RetryPolicy`/`policy_for` 上界与交叉校验；负/过去 `Retry-After` 返回 None；`retry_delay` attempt 上限；tracker 增加冷却代际 `gen` 与 `begin_request/record_success(token=...)`；`response_retry_delay` 仅 2xx 成功清冷却；`wait_for_retry_async/sync` 支持 token、cancel_event、deadline；`_maybe_record_429` 异常不外溢。
  - `gateway.py` / `runtime_support.py`：provider key 从配置反查；`_call_openai` 与 `_call_provider_chat` 按 attempt 取信号量并递减超时、传 token/cancel_event/deadline；`_call_provider` 对 openai 系列使用 nullcontext、其他分支保留外层槽；`_call_provider_chat` ollama/anthropic/openai 补信号量；流式成功 `record_success(token=...)`；chat 取消返回 cancelled；gateway 行数 1370 ≤ 1375。
  - `service.py` / `image_service.py`：直调循环携带 token/deadline/剩余超时；`understand()` 先合并 extras 再回填核心字段；`_join_url` 用 `urlsplit/urlunsplit` 规范化并拒绝空/相对 base；generate 图片端点不合并 chat 向 extras（注释已澄清）。
  - `route_gate.py`：仅当 429 为首个/唯一排除原因计 skipped；异常分支仍先检查冷却，冷却中直接返回 `allowed=False`。
  - `concurrency.py`：`_TrackedSemaphore` 计数加锁并新增 `counts()`；`concurrency_snapshot` 聚合存活 loop、关闭 loop 不计，无存活 loop 时回退 `_latest`。
  - 测试：补齐 429→500/401、代际 token、cancel/deadline、schema/策略上界、并发跨 loop、网关 provider key/流式成功/chat 取消、route_gate skipped 优先级与异常冷却、understand extras 保护、`_join_url` 边界、image 429→500 等用例；`test_llm_rate_limit.py` 等定向 10 文件 111 passed、三文件 67 passed。
  - 文档：本快照 §6/§8、v0.11 PRD draft.4、权威 PRD D18 段、对齐审计 §4/§5、PROGRESS、HANDOFF、DEV_LOG DEV-0583 同步更新。
- **R2 复验**（`R2-复验.md`）：22 项中 **19 项成立**、3 项部分未闭环（均为非阻断尾账：`T3` SUMMARY 缺失、`T9` 测试隔离/覆盖残余、`S12` 测试完整性残余）；无实现/安全阻断缺陷。
- **R2 后回改**：`rate_limit.py` 暴露窄 patch 点 `_async_sleep`/`_sleep`；网关 OpenAI/chat 与图像 generate/understand 重试用例改为非零退避并断言退避期间 `in_flight == 0`；补 sleep 中取消、部分 deadline、并发异常释放用例；AIService 冷却快速失败改用 `temp_db` 查真实 `llm_usage_log` 计数；健康面板补 `hits_429=0`/`size=null` 隐藏分支用例；PROGRESS 与快照陈旧文案/数字已改；`SUMMARY.md` 已生成。
- **R3 复验**（`R3-复验.md`）：总体**成立**（T3/T9/S12 三项尾账均闭环；未发现阻断性缺陷、凭据泄露或出站白名单绕过；R2 §5 已登记边界保留为非阻断观察）。最终判定：**成立**。
