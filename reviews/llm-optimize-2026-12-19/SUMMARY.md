# LLM 三通道 D18 运行期加固 A/B/C —— 复核总结（2026-12-19）

> 范围：owner 指令「ABC全部考虑进去，进行优化」对应的 DEV-0583 改动（A 图像链 URL/extras/冷却/并发槽；B 图像默认模型 `sensenova-u1.6-lite`；C 三云 429 限流退避与并发观测）。
> 规则：实现与验证分离；无上下文只读 reviewer；结论只用「成立 / 不成立 / 无法判定」。

## 1. 复核链

| 轮次 | 报告 | 范围 | 结论 |
|---|---|---|---|
| R1 | `R1-测试与文档一致性.md` | 测试覆盖/隔离、文档与门禁数字、PRD 口径 | **不成立**（10 项发现） |
| R1 | `R1-路由与出站安全.md` | 限流/冷却/超时/并发/信号量/出站凭据 AST 守卫 | **不成立**（12 项发现） |
| R2 | `R2-复验.md` | 逐条核验 R1 22 项发现是否闭环 | **不成立（仅余非阻断尾账）**：19 项成立，3 项部分未闭环（`T3` SUMMARY 缺失、`T9` 测试隔离/覆盖残余、`S12` 测试完整性残余）；无实现/安全阻断缺陷 |
| R3 | `R3-复验.md` | R2 三项尾账（T3/T9/S12）回改后的复验 | **成立**（三项尾账均闭环；未发现阻断性缺陷、凭据泄露或出站白名单绕过；非阻断观察项见 R3 §5） |

## 2. R1 主要发现与回改

- **实现/安全（R1 路由与出站安全）**：非 429 失败清空冷却 → 仅 2xx 带代际 token 清冷却；`record_success` 增加 `gen` 栅栏；`concurrency_snapshot` 聚合存活 loop 并给 `_TrackedSemaphore` 计数加锁；重试遵守 `cancel_event`/总超时/deadline；`max_cooldown` 与 schema 交叉校验、`max_retries<=10`；`understand()` extras 不覆盖核心字段且 `stream: False`；网关按 attempt 取信号量、退避不占槽、chat 各分支补槽；provider key 配置反查；流式成功清冷却；`_maybe_record_429` 异常不外溢；`route_gate` 仅 429 为首要原因计 skipped 且异常路径检查冷却；`_join_url` 边界规范化；负 `Retry-After` 拒绝；补齐对应测试。
- **测试/文档（R1 测试与文档一致性）**：AIService 冷却拒绝不写失败调用行；图像冷却检查置于 `breaker.allow()` 前（不占半开探针）；`record_429` 缺省 policy 不再产生 30s 默认冷却；PRD 流式措辞收窄；快照注记/对齐审计表述修正；PROGRESS/HANDOFF/DEV_LOG DEV-0583 补齐。
- **R2 后尾账回改**：
  - `T3`：生成本 `SUMMARY.md`，并同步快照/审计/PROGRESS/DEV_LOG 引用与状态。
  - `T9`：`rate_limit.py` 暴露窄 patch 点 `_async_sleep`/`_sleep`；`test_concurrency.py` 去掉 `sleep(0.01)` 依赖并补异常释放用例；AIService 冷却快速失败改用 `temp_db` 查真实 `llm_usage_log` 计数；健康面板补 `hits_429=0`/`size=null` 用例。
  - `S12`：网关/图像集成重试改非零退避（`backoff=1.0`），断言退避期间信号量 `in_flight == 0`；补 sleep 中取消、部分 deadline、并发异常释放用例。
  - 文案：PROGRESS「并发槽移入 `_post` 内」改为「每次 attempt 内联循环并取并发槽」；快照陈旧 77 passed 改为 111 passed。

## 3. R2 非阻断边界（记录，不阻断收口）

- deadline 夹逼后下一次 attempt 至少 0.1s 可能略超总 deadline；取消在响应记录前返回时可能跳过 429 记录/`raise_for_status`（`R2-复验.md` §5.2）。
- `_join_url` 对绝对 path 直通（当前 endpoint 静态，`R2-复验.md` §5.3）。
- 策略绝对值（`backoff_seconds`/`max_cooldown_seconds`）无硬上限（§5.4）。
- 多 loop 并发观测容量相加（§5.5，单 worker 主路径不受影响）。
- `_provider_key` 未注册临时 cfg 回退 `cfg.type`（§5.6）。
- AIService 直调并发预算缺口仍登记为已知边界（§5.8）。

## 4. 实测门禁（实现侧，最终树）

- 全量后端：`5,345 passed / 5 skipped / 535.20s（EXIT 0）`
- 定向 10 文件：`111 passed in 2.99s`；三文件（限流/图像/并发）`67 passed in 2.06s`；R3 独立复测：10 文件 111 passed、三文件 67 passed、另 5 文件 66 passed、10+3 健康文件 171 passed
- 前端全量：`131 files / 945 passed`；`ProviderHealthPanel.test.tsx 23 passed`；`tsc --noEmit` 0 错；`vite build` rc=0
- 门禁：ruff All checks passed；`generate_meta --check` OK（jobs 58 / collectors 19 / routers 86 / services 158 / core_routers 76 / migrations 169 / mcp_tools 21）；`generate_agent_docs --check` OK；`test_service_cycle_guard.py` 8 passed；gateway 1370 行；`git diff --check` 无问题

## 5. 无法判定 / 需外部复核（R2 记录）

- `sensenova-u1.6-lite` 真实探针（文生图 200/15.93s、多模态 chat 503 `NO_AVAILABLE_POOL`、对照 429）为执行方实测记录；只读 reviewer 未联网、未使用密钥复跑。
- 活库 8000 服务 `/api/observability/llm/health`、健康面板真实渲染与生产 tick 需 owner 重启后确认（见 `HANDOFF.md`）。
- R2 reviewer 未复跑全量后端/前端（仅定向 108 + 附加 135）；R3 同样以定向与原文核验为主，全量数字以执行方实测日志为准。

## 6. 总体判定

- R1、R2 严格口径均为**不成立**（R2 仅余 3 项非阻断尾账，无实现/安全阻断缺陷）。
- 3 项尾账已逐项回改；**R3 复验判定成立**（三项均闭环，无阻断性缺陷）。
- 最终判定：**成立**（本批可按 R3 结论收口；R2/R3 登记的非阻断边界保留为观察项）。
