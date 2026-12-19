# LLM 三通道接入与健康切换快照 — 2026-12-19（D18 / DEV-0582）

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