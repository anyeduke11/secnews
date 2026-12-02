# DEV_LOG 归档：DEV-0446 ~ DEV-0446

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-02 22:24 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0446] feat(v0.8.11 B2 推手链路): gate 早退删除 + advice_auto_tick 新 job + interest 加权 top≤10 + 连续 3 败熔断 + 链路 e2e

- **时间**: 2026-12-01（**B5 补登**：本批当时未写 DEV 条目，按 F5 复核 `reviews/B-V0811-B123-backend.md` §7.1 要求补记；同时把仓内 6 处误引 `DEV-0441` 的 B2 注释改指本条——原引用系「同号异事」，违反 DEV 号唯一性纪律）
- **类型**: 批次实现补登（spec = `docs/v0.8.11/V0.8.11_PLAN.md` §3 四类资讯→情报→知识→建议推手链路；gate 判定不再拦第一段 job）
- **关联模块**: backend:scheduler · backend:services · backend:extensions · backend:tests
- **关联文件**: `backend/scheduler/jobs/maintenance.py`（`advice_auto_tick` 段 L118-216：常量 `_ADVICE_TICK_WINDOW_HOURS=24` / `_ADVICE_TICK_TOP=10` / `_ADVICE_TICK_FAIL_LIMIT=3` / KV 键 `advice_auto_tick_fail_count`；`_rank_by_interest()` 兴趣加权排序、interest 不可用 fail-open 原序截断 L156-159；熔断进 tick 先判 `return {"skipped": "circuit_open"}` L182-188，失败 +1 落 KV 且 `>=3` break L204-211，成功清零 L216；`intel_extraction_job` L83 起**函数体零 gate 判定**=早退删除） / `backend/scheduler/scheduler.py` L429（intel_extraction core 无条件注释）+ L627-635（`add_job(advice_auto_tick_job, IntervalTrigger(seconds=1800), id="advice_auto_tick")`，与相邻 core job 同块、无 `_is_job_enabled` 包裹） / `backend/scheduler/jobs/__init__.py` L133 / `backend/extensions/__init__.py` L101（`intel_extraction` 移出扩展映射：推手链路须无条件跑） / `backend/services/intel_service.py` L155-160 `_agent_engine_enabled()`（gate 判定下沉服务层）+ L176 引擎路径入口 + L222 降级日志 `intel 提取降级 ai_hub (agent_engine 关闭或不可用)` / `backend/services/advice_service.py` L249-252（`find_active_anchor` 去重 → `skipped.append("dedup")`） / `backend/repository/intel_repo.py` L95（候选 SQL 幂等 `NOT EXISTS intel_items.anchor_hotspot_id`） / 测试 `backend/tests/test_advice_auto_tick.py`（9 例：熔断 break / circuit_open 跳过 / 成功清零 / 异常计败 / 空列表属去重非失败 / job 吞异常 / 排序与 top≤10） · `backend/tests/test_pusher_chain_e2e.py`（3 例：引擎全链路 / gate 关走 ai_hub / 无 profile 的 intel 跳过） · `backend/tests/test_feature_gates.py` L193+L209（53 jobs 口径）
- **验证**: `.venv/bin/python3 -m pytest backend/tests/ -k "intel or advice or extraction" -q` → **91 passed, 4806 deselected**（复核窗口复跑 exit 0） · `ruff check backend/` → All checks passed · `generate_meta.py --check` exit 0（本批贡献 jobs 52→53：新增 `advice_auto_tick`） · 全仓 `grep -n "is_extension_enabled" backend/scheduler/jobs/maintenance.py` → 零命中（早退删除实证）。
- **遗留（如实）**: 引擎侧仍为 mock 模型级端到端（B1 遗留，真实 provider 首轮对话未演练）；`advice_auto_tick` 依赖已确认情报 + `org_profile`，首轮真实产出待生产窗口观测；全部改动未 commit。
