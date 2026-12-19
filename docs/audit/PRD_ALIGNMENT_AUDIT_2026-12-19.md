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

- **成立**：D18 已按「先改产品文档、再改实现」顺序登记；无静默漂移；`v0.11.0_PRD` 仍为 v0.11.0 执行基线（draft.3）。
- **未决/owner**：活库 8000 服务重启加载新配置（P0-6）；`sensenova-u1.5-lite` 图像模型是否切 u1.6-lite 留观察池。