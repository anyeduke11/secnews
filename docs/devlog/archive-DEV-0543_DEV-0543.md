# DEV_LOG 归档：DEV-0543 ~ DEV-0543

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 06:28 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0543] 2026-12-12 · v0.11.0 B1 双 reviewer 独立复核与回改（trial×AI 语义修正 + pilot 不代确认低相关）

- **时间**: 2026-12-12 23:25–23:50
- **类型**: 独立复核闭环（实现与验证分离）+ 复核回改
- **关联文件**: `reviews/v0.11.0-b1/round1-correctness.md`（新增）, `round2-compat-data.md`（新增）, `SUMMARY.md`（新增，逐条处置表）, `backend/services/advice_service.py`（judged 语义 + fallback_note）, `backend/services/workbench_pilot_service.py`（低相关不代确认）, `backend/services/llm_degraded_mode.py`（三态分列 indeterminate）, `frontend/src/shell/DegradedBanner.tsx`/`.test.tsx`、`frontend/src/api/llmHealth.ts`（无法确认文案）, `backend/tests/test_advice_trial_tier.py`（+3 组合用例）, `test_llm_degraded_mode.py`（+1）, `test_advice_provider.py`（失败不覆盖改真语义）, `frontend/.../AdviceQueuePanel.test.tsx`（provider 断言）, `scripts/register_llm_degraded.py`（新增 CLI）, `docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md`（§3.2 spec 漂移修正）, `159_advice_provider.sql`（注释修正）
- **问题描述**: 按仓规派两名无上下文只读 reviewer 复核 cc9cc959+bca1287d。R1（正确性/防作弊）判两点**不成立**：① trial 与 AI 相关性判定组合语义双向偏离设计文档且零测试——AI 明确判无关时字面分 [0.3,0.5) 仍生成 trial（推翻语义否决），且生产主路径（tick/pilot 恒注入 relevance_caller）走的正是未测路径；② pilot 无条件 confirm 全部草稿，trial 草稿绕过人工研判，低相关徽标形同虚设。另有 P3-P8 小项（留痕文案 <0.5 失真/设计文档 trial_low_relevance 值域静默漂移/过时 contextvar 注释×3/register_degraded_mode 无入口/不可判得谎报全断/失败不覆盖测试名不副实）。R2（兼容/数据盘）基本成立，指出活库 159 未落（运维时序）与 381 条历史阻断整体过期的一次性数据效应需显式声明。
- **实现思路**（技术决策原因）:
  - trial 语义收敛为「**字面兜底档**」而非「独立否决推翻档」：relevance_caller 成功返回即构成 AI 语义判定（judged=True）——判无关 → blocked（设计文档「明确无关不生成」），判相关 → allowed 无标；仅无 caller 或判定异常走字面三态（≥0.3 trial / <0.3 blocked）。pilot 路径经此修正天然不再产 trial（其 relevance 恒成功），judge_error 场景才产——再叠加 pilot 跳过 confirm 低相关草稿的双保险。
  - 不可判得（routing=None/degraded_unknown）单列 `indeterminate`：active 仍 True（降级一等状态须可见），但横幅文案分列「无可用通道」（确证）vs「健康状态无法确认」（存疑），兑现「不臆测」承诺。
  - 注册入口走 `scripts/register_llm_degraded.py` CLI 而非 router（单用户机器 owner 自助；observability_router 行数豁免余量仅 1 行，禁扩）。
- **核心变更**: 复核 8+5 项逐条处置（表见 `reviews/v0.11.0-b1/SUMMARY.md`）；观察池 2 条（预置画像删除复活→并入 FR-15 验收；digest provider 列→并入 B5-FR-14）；活库处置：init_db 应用 159（provider 列已落）。
- **测试验证**（均本轮实测）:
  - 全量后端：`pytest backend/tests/ -q` → **5,109 passed / 5 skipped / 483.51s**（5,105+4：trial 组合 3 + degraded indeterminate 1，零倒退）。
  - 关联集：`-k "pilot or advice or tick or suppress or degraded"` → **164 passed / 16.54s**；trial+provider+degraded **18 passed**；suppression+service **32 passed**。（R2 轮复核独立复算为 165/19，方向为少记 1——记录早于最后 1 个 degraded 用例落盘，口径修正见 DEV-0544）
  - 前端：`vitest run` → **123 files / 886 passed**（+1 用例：indeterminate 文案；+2 provider 渲染断言）；`tsc --noEmit` 0 错。
  - reviewer 独立复算吻合项：5,105/5、69、5/6/23、123/885、meta 153/156、活库 org_profiles=3/158 已应用/种子幂等、迁移无 INSERT——**未发现伪造通过**。
- **潜在风险**:
  - **381 条历史阻断整体过期（R2-P2，设计内一次性效应）**：预置包使 active 画像集 1→3，按既有覆盖过期规则旧记录全部失效；后端重启后 tick 将对最近 24h 窗口情报重新生成（≤10 条×3 类/tick，其中低相关档带标注、不进 pilot 自动确认）。这正是 FR-3 要解锁的对象，但用户盘中「已挡」区历史可解释性变化须在发布说明披露。
  - pilot judge_error 时仍产 trial 草稿（落人工队列），属设计内逃生门。
  - FR-2 豁免注册待 owner 执行 `scripts/register_llm_degraded.py --reason --basis`（活库未注册，横幅现走实时判定）。
