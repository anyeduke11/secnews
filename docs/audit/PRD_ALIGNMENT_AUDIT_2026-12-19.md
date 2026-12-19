# PRD 对齐审计 — 2026-12-19（LLM 三通道主链 / D18）

> 依据项目规则 1（唯一权威文档）与规则 7（重大设计/计划变更写对齐审计）。
> 触发：owner 2026-12-19 指令「LLM 不降级，我提供3个llm，进行系统化梳理和解决」——Agnes / SenseNova / 七牛云三通道接入。

## 1. 冲突识别

| 文档 | 既有表述 | 新事实 | 处理 |
|---|---|---|---|
| `docs/v0.10.0/V0.10.0_PRD.md`（D3=b） | pi 为主通道，外部 provider 降级由 pi 兜底 | owner 指令改为三云端通道为主链、pi 兜底，且不注册降级 | 由 `docs/v0.11.0/V0.11.0_PRD.md` §10.2 **D18**（2026-12-19）显式覆盖；v0.10.0 PRD 作为历史基线不回改 |
| `docs/v0.11.0/V0.11.0_PRD.md` FR-2 | 验收「≥1 通道 7 日成功率 ≥80%（或降级模式显式注册且 owner 豁免）」 | 三通道接入 + 历史失败统计需可审计截断 | FR-2 增补「2026-12-19 补注（D18）」：基线后口径；验收条款文字不变但口径明确 |
| `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（权威 PRD） | ai_hub「5 providers」/ 旧 `apihub.agnes-ai.com` | 新增 `qiniu` provider（配置共 8 个：agnes / anthropic / ollama / openai / pi / qiniu / qwen / sensenova）；agnes 基址迁移；sensenova 多模型 | 在 ai_hub 段追加「2026-12-19 LLM 三通道主链切换」记录；当前状态行 providers 5→8、pi 角色改为兜底；历史 2026-09-27/2026-12-08 条目保留为历史 |

## 2. 落地清单（与 PRD 对应）

- `config/llm.yaml`：`default_provider: agnes`；`fallback_order: [agnes, sensenova, qiniu, pi, ollama, qwen, openai]`；三通道模型与请求体见 `docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md` §3。
- `backend/services/ai_hub/egress.py`：白名单加入 `api.agnes-ai.cn` / `api.qnaigc.com`，移除失效 `apihub.agnes-ai.com`。
- `backend/services/ai_hub/pool.py`：新增 `agnes` / `qiniu` 平台预设。
- `backend/services/ai_hub/scenarios.py` + `backend/api/llm_status.py`：`/api/llm/evaluate?scenario=` provider 跟随路由，修复跨厂商发错端点；env/kv 自定义模型反查 provider；`evaluate_article`/`AIService.evaluate` 增加 `model` 透传（复核修）。
- `backend/services/ai_hub/route_gate.py` / `gateway.py` + `ProviderHealthPanel`：pi 兜底豁免文案从「主通道」改为「兜底通道」（D18），行为保留 7 日豁免。
- `backend/services/ai_hub/service.py`：`AIService` 直调合并 `extra_request_body`；支持 `qiniu`。
- `backend/quality/scenario_router.py`：deep 兜底权重纳入 agnes / qiniu。
- `backend/services/llm_usage_stats.py` + `scripts/llm_provider_baseline.py`：可审计评估基线（`llm_provider_baseline` + `audit_log`），不改写历史 `llm_usage_log`。
- 前端 `ProviderHealthPanel`：展示基线说明；`ProviderHealthPanel.test.tsx` 追加用例。
- 活库 `backend/hotspot.db`：2026-12-19T01:31:16Z 写入 agnes / sensenova / qiniu 基线（`audit_log` 3 条），未注册降级。

## 3. 复核回改（2026-12-19 R1 → R2）

第一轮（R1）两视角无上下文只读 reviewer 发现并已修复：配置缺失时 provider 端点/密钥默认回落到 sensenova/openai（已改为拒绝）；evaluate 缓存键未含 provider/model（已纳入）；deep_read 权重漏 pi（已纳入）；基线写入未复位同进程 ProviderHealth、settings 读失败重计旧失败（已修）；scenario=deep/light 的 model 未真正透传出站（已修）；文档 provider 数量/健康端点路径/窗口排除计数口径（已修正）。图像通道既有 `/v1/v1` 与直调 max_concurrent 缺口登记观察池。

第二轮（R2）两视角复验发现并已修复：显式 `provider` + `scenario` 同传时 model 改取该 provider 场景档位（防跨厂商模型错配）；`image_service` 改用 `route.provider`；写基线只复位目标 provider 的 5m 窗口/breaker（实现为按 provider 钩子，不在 `llm_usage_stats` 反向 import）；统计读取失败时路由标 `degraded_unknown=True`；`ai_egress_all_via_proxy` 纳入 `fallback_order` 并同步前端提示；健康面板横幅仅「外部全断且 pi 放行」才称由 pi 承接；`SCENARIO_DEFAULT_MODEL[DEEP]` 从失效 `deepseek-v4-pro` 改为 `sensenova-6.8-flash`；修复 `_config` setter 跨测试污染；PRD 基线事实、快照权重/顺序/文案/时间戳及旧口径注释与测试名清理。未修项登记快照 §6 第 10 条「已知边界」。

## 4. 结论

- **成立**：D18 已在 `v0.11.0_PRD` draft.4 / 权威 PRD 登记运行期加固条款，`v0.11.0_PRD` 仍为 v0.11.0 执行基线（draft.4）；draft.4 列出的功能条款与当前实现对齐（提交时序不作过程证明）。
- **已处理（2026-12-19，DEV-0583）**：`sensenova-u1.5-lite` 图像模型确认切 `sensenova-u1.6-lite`（文生图端点实测 200，15.93s）；图像 `/v1/v1` 拼接、`understand()` 未合并 `extra_request_body` 已修；三云 429 已加按 provider 退避/冷却、`route_gate` reason `429` 与健康快照/面板的限流与并发观测（`V0.11.0_PRD.md` draft.4 / FR-2 补注 / D18 备注已同步）。R1 两路复核（测试与文档一致性 / 路由与出站安全）均判不成立，已回改：AIService 冷却不写失败调用行、图像冷却先于 breaker、流式措辞、缺省 policy 不冷却、`_join_url` 规范化与 extras 核心字段保护；仅 2xx 成功清冷却并带请求代际 token 栅栏、非 2xx 错误不清冷却；等待支持 `cancel_event`/`deadline` 与剩余超时；重试/冷却上界校验（负 Retry-After 非法）；并发快照聚合存活 loop 并加计数锁；网关信号量按 attempt 取槽、provider key 反查、流式成功清冷却、`_maybe_record_429` 不掩盖原错误；`route_gate` 仅在 429 为首要原因计 skipped 且异常路径仍查冷却；R2 复验见 `reviews/llm-optimize-2026-12-19/`。多模态 chat 用 u1.6-lite 两次 503 `NO_AVAILABLE_POOL`，无法判定，留观察池。
- **未决/owner**：活库 8000 服务重启加载新配置（P0-6）；三云 429 运行期表现继续观察；AIService 直调并发预算缺口（原快照 §6 第 7 条）仍未修。

## 5. DEV-0583 对齐记录（A/B/C 优化）

- **文档更新**：`docs/v0.11.0/V0.11.0_PRD.md` 升 draft.4，FR-2 补注 D18 运行期加固，D18 行风险备注与修订记录更新；`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` 追加 D18 运行期加固条目；`docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md` 新增 §8。
- **对齐范围**：draft.4 列出的功能条款与实现逐项对齐；未改动 v0.11.0 既定批次范围与验收条款（FR-2 的 ≥80% / 降级注册 / provider 标注判据不变）。配套文档（复核报告、DEV_LOG、HANDOFF、PROGRESS 门禁行）按批次收尾流程补齐；工作树 diff 本身不证明「先文档后实现」的提交时序。
- **实测事实**：u1.6-lite 文生图 200（15.93s，b64_json）；u1.6-lite 多模态 chat 两次 503 `NO_AVAILABLE_POOL`（无法判定）；同 payload 用 `sensenova-6.8-flash` 对照返回 429。
- **复核**：`reviews/llm-optimize-2026-12-19/`（两视角无上下文只读 reviewer，按「成立 / 不成立 / 无法判定」出结论；R1 两视角均判不成立 → 回改 → R2（19/22 成立，3 项非阻断尾账）→ 尾账回改 → R3 复验**成立**；详见 `SUMMARY.md`、`R2-复验.md`、`R3-复验.md`）。