# DEV_LOG 归档：DEV-0541 ~ DEV-0541

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 05:30 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0541] 2026-12-12 · v0.11.0 B1-FR-3 画像供给与门禁三态化落地（D14=d，含 B0 根卫生修复随批）

- **时间**: 2026-12-12 22:40–23:00（收口回归 23:00）
- **类型**: 功能实现（v0.11.0 B1 首批）+ 交付链止血收尾
- **关联文件**: `backend/repository/migrations/158_advice_trial_tier.sql`（新增）, `backend/services/advice_service.py`（TRIAL_THRESHOLD + 三态分支）, `backend/repository/advice_repo.py`（_COLUMNS/INSERT 补列）, `backend/scheduler/jobs/advice_tick.py`（trial_generated 观测位）, `backend/services/org_profile_service.py`（PRESET_PROFILES + ensure_preset_pack）, `backend/main.py`（启动种子接线）, `backend/tests/test_advice_trial_tier.py`（新增 4 用例）, `backend/tests/test_advice_service.py` / `test_advice_auto_tick.py`（适配三态语义）, `frontend/src/api/advice.ts`（low_relevance 类型）, `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx`/`.test.tsx`（低相关徽标）, `docs/ARCHITECTURE.md`（migrations 154→155）, `docs/v0.11.0/PROGRESS.md`（新增）, `secnews（原hotspot）功能完善沟通记录.md`→`docs/secnews-功能完善沟通记录.md`（git mv，修 B0 CI）, `reviews/v0.11.0-observation/baseline.md`
- **问题描述**: FR-3（断点1）——行链供给卡在画像饥饿：org_profiles 仅 1 条 → 381 条 advice 100% no_relevant_profile 阻断 → advice_auto_tick 恒空转。D14=d 裁决：不降阈值（MATCH_THRESHOLD=0.5 保留），加预置画像包补供给 + 门禁三态化（blocked/trial/allowed）+ onboarding 引导（联动 FR-15，本批未做）。
- **实现思路**（技术决策原因）:
  - 三态化落点唯一在 `generate_for_intel` 相关性闸门：`score<MATCH_THRESHOLD` 且无 AI 语义判定时，`score≥TRIAL_THRESHOLD(0.3)` 走 trial（照常生成三行 + `low_relevance=1`，K3 学习回路可见），`score<0.3` 才落 `no_relevant_profile` 阻断记录。trial 不落阻断 → `active_suppression` 仍为 None，可正常研判。阈值本身不降——trial 是「带标注生成」不是「确信生成」（R6 相关性风险）。
  - 预置画像包**不在迁移 INSERT**，改应用启动幂等 `ensure_preset_pack()`（先例 `mcp_tool_registry_seed`，main.py:117 段后，fail-soft 只告警不阻断）。根因：OrgProfile.id 受 pydantic `^[A-Z2-7]{26}$`（ULID，v1_0_models.py:482）约束——迁移版曾用非法小写 id 使所有 `row_to_model` 读 active 画像路径抛 ValidationError（24 failed + 38 分钟异常慢）。改启动种子 + 合法 ULID 哨兵 id（`PRESETCLOUDINTERNETPROF222`/`PRESETMANUFACTURINGPRF2222`）后域测试恢复 8.4s。迁移 158 最终仅保留 `ALTER TABLE advice_drafts ADD COLUMN low_relevance INTEGER NOT NULL DEFAULT 0`。
  - 行业范围（owner 2026-12-12 拍板）：互联网/云服务 + 离散制造 2 个预置包（叠加既有支付画像 = 3 个）。
  - 前端 API 层无字段裁剪，`_row_to_draft` 已透传 low_relevance；AdviceQueuePanel 在「匹配 x.xx」后条件渲染「低相关」徽标（trial 区间才显示）。
- **核心变更**: 后端 6 文件改 + 迁移 158 新增 + 测试 3 文件（1 新增）；前端 3 文件；docs 3 文件（含 git mv 修 B0 根卫生）；无新依赖。
- **测试验证**（均本轮实测）:
  - 全量后端：`.venv/bin/python3 -m pytest backend/tests/ -q` → **5,093 passed / 5 skipped / 479.38s**（基线 5,089 + 本批新增 4 = 5,093，无倒退，skipped 未增）。
  - B1 域五件套：`pytest test_advice_trial_tier.py test_advice_service.py test_advice_auto_tick.py test_advice_suppression.py test_advice_api.py` → **69 passed / 8.39s**（修复前 24 failed / 38 分钟）。
  - 结构守卫四类：`pytest test_large_file_guard.py test_api_layer_guard.py test_repo_root_hygiene.py test_service_cycle_guard.py` → **17 passed**（advice_service 768 行 < 800 上限）。
  - 前端：`npx tsc --noEmit` → 0 错；`npx vitest run` → **122 files / 880 passed**（基线 879 + 新增低相关用例 1）；AdviceQueuePanel.test.tsx 单文件 **12 passed**。
  - 架构数字：`generate_meta.py --check` → OK（57 jobs / 19 collectors / 82 routers / 152 services / 72 core_routers / **155 migrations** / 21 mcp_tools；AGENTS.md 7/7 + 版本一致性）。
  - 活库：`ensure_preset_pack()` 幂等（首跑 seeded=2，二跑 seeded=0）；`org_profiles`=3；迁移 158 已应用（`PRAGMA table_info(advice_drafts)` 含 low_relevance）。
- **潜在风险**:
  - FR-3「tick 连续 7 日 generated>0」属 B1 观察窗验收，需后端持续运行积累，本批不阻断（留 B6 窗满复核）。
  - onboarding 引导补画像（FR-15 联动）本批未做，留 B3。
  - 预置画像为通用模板，真实相关性提升需活库 tick 实测验证（阻断率 <50% 待观察）。
