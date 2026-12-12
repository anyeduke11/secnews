# DEV_LOG 归档：DEV-0542 ~ DEV-0542

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 06:16 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0542] 2026-12-12 · v0.11.0 B1-FR-2 AI 降级一等状态 + provider 产出标注（D17=a）

- **时间**: 2026-12-12 22:55–23:20（收口回归 23:17）
- **类型**: 功能实现（v0.11.0 B1 第二批）
- **关联文件**: `backend/services/llm_degraded_mode.py`（新增）, `backend/services/observability_llm_health.py`（degraded_mode 透传）, `backend/repository/migrations/159_advice_provider.sql`（新增）, `backend/services/ai_hub/usage.py`（record_llm_call 线程局部 provider 快照）, `backend/services/advice_service.py` + `backend/repository/advice_repo.py`（provider 列读写）, `backend/services/deep_read_service.py`（真实快照优先于 router 推导）, `backend/tests/test_llm_degraded_mode.py`（新增 5）, `backend/tests/test_advice_provider.py`（新增 6）, `backend/tests/test_deep_read_service.py`（+1）, `frontend/src/api/llmHealth.ts`（新增）, `frontend/src/shell/DegradedBanner.tsx`/`.test.tsx`（新增 5）, `frontend/src/shell/AppShell.tsx`（横幅挂载）, `frontend/src/api/advice.ts` + `AdviceQueuePanel.tsx`/`.test.tsx`（provider 展示）, 数字文档 ×6（generate_meta --fix）
- **问题描述**: FR-2（全版本最高风险 R1）——12-08 后 LLM 供应崩塌（7 日 ok%：pi 36.8 / agnes 49.5 / sensenova 43.0，无通道达 80%），诊断根因=90s 子进程超时×上游 401/429；且无全站降级可见性（用户面对静默失败）、AI 产出无 provider 溯源（深度阅读 provider 还是 router 推导值非实际值）。D17=a：降级是一等产品状态。
- **实现思路**（技术决策原因）:
  - **降级模式注册**（新 `llm_degraded_mode.py`）：`active` = 实时全通道 routing 不可用 或 settings 键 `llm_degraded_mode` 有未撤销注册记录；判定唯一来源 = `llm_health_snapshot` 的 route_gate 结论（前端不复刻阈值，v0.10.0 R4 双口径教训）；`register_degraded_mode()` 落 owner 豁免机器可读留痕（reason/basis/registered_at/metrics 快照，可撤销）。health 响应顶层新增 `degraded_mode`（只增字段向后兼容）。
  - **全站横幅**（新 `shell/DegradedBanner.tsx`，挂 SentinelShell 主列顶部，NAV4 四菜单恒可见，不新增一级入口）：低频轮询 5min；全通道不可用与部分受限文案分列（诚实区分）；「收起」仅本会话不持久化；读取失败 fail-quiet 不臆测降级。
  - **provider 产出标注**：`record_llm_call` 成功（ok=True）时写**线程局部**快照 `(provider, model)`——不用 contextvar 的原因：`advice._default_ai_caller` 经 `asyncio.run` 起新 loop，协程内 contextvar.set 不回传外层同步上下文；loop 跑在调用线程上，线程局部可正确跨该边界。安全前提：读取方在生成返回后「立即」读、中间无 await/线程切换（advice/deep_read 均满足，同线程协程交错安全）。advice：生成前 clear、每画像轮后读，落 `advice_drafts.provider`（迁移 159，可空=如实缺标注，注入 caller 不伪造）；deep_read：真实快照优先，mock/旁路回落原 router 推导（原链路语义不破）。
  - **「100% provider 标注」精确口径**（防过度承诺）：按产出物落库列覆盖**决策链两件套 advice_drafts + deep_reads**（用户据以行动的持久化 AI 产出）；所有 AI 调用（含 digest/评分/过滤）provider 本就 100% 落 `llm_usage_log` 可逐条溯源；digest 已有 `summary_mode` 覆盖降级原因侧，其 provider 列登记为观察池候选（见收尾第三段），不在本批冒险扩表。
- **核心变更**: 后端 5 改 2 增 + 迁移 159 + 测试 12 新用例；前端 3 改 2 增 + 测试 5 用例；数字文档 services 152→153 / migrations 155→156 由 --fix 写回。无新依赖、无 gateway.py 改动（行数余量 17 行保留）。
- **测试验证**（均本轮实测）:
  - 全量后端：`pytest backend/tests/ -q` → **5,105 passed / 5 skipped / 517.51s**（FR-3 基线 5,093 + degraded 5 + provider 6 + deep_read 1，零倒退，skipped 未增）。
  - 新增用例：`test_llm_degraded_mode.py` **5 passed**（含「全通道拒→snapshot 顶层 active=true」）；`test_advice_provider.py` **6 passed**（含 asyncio.run 边界锁定测试、注入 caller 不伪造、失败不覆盖）；`test_deep_read_service.py` **23 passed**（+1 真实快照优先）。
  - 相关过滤集：`-k "deep_read or llm_health or usage or observability or provider or advice or degraded"` → **337 passed / 31.27s**。
  - 前端：`tsc --noEmit` 0 错；`vitest run` → **123 files / 885 passed**（+DegradedBanner 5 用例）；横幅组件测试 5 ≥ spec 要求 2。
  - 守卫：`test_large_file_guard/api_layer/repo_root_hygiene/service_cycle` → **22 passed**（含 degraded 测试文件）；`generate_meta --check` → OK（57/19/82/**153**/72/**156**/21 + AGENTS.md 7/7）。
- **潜在风险**:
  - 「≥1 通道 7 日成功率 ≥80%」未达成（外部供应未恢复）→ 按 D17=a 走「降级模式显式注册 + owner 豁免」路径；注册动作 `register_degraded_mode()` 机制可用已测，但**豁免记录尚未对活库执行**——待 owner 签字确认 reason/basis 后落库（本条即登记待办）。
  - provider 快照依赖「生成后立即读」约定，未来若有产出物在生成与读取之间引入 await/线程切换，需改用显式返回值传递（已在 usage.py 注释声明约束）。
  - 横幅轮询 5min：降级翻转可见延迟 ≤5min（可接受，健康页即时）。
