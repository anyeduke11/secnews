# v0.11.0 开发进度（断点续跑面板）

> 依据 `docs/v0.11.0/V0.11.0_GOAL.md` §3 与 `V0.11.0_PLAN.md` §10 维护。
> 基线不可退（B1-FR-3 后刷新）：后端 5,093 passed / 5 skipped · 前端 880 passed · tsc 0 错 · `generate_meta --check` OK。
> 最后更新：2026-12-12 23:05

## 批次状态

| 批次 | 状态 | 备注 |
|---|---|---|
| B0 交付链止血 | 🟡 待 CI 验证 | 5 分组 commit 已推送（HEAD=4976b1dd+根卫生修复待提交）；tag v0.9.0/v0.10.0 已推；上次 CI backend job 失败（根卫生守卫），修复文件已 git mv，随 B1 提交验证 |
| B1 供给解锁 | 🔄 进行中 | FR-3 完成（见下）；FR-2 未动工 |
| B2-B6 | ⬜ 未开始 | 依赖 B1 |

## B1 已完成（FR-3 画像供给与门禁三态化）

- 迁移 `158_advice_trial_tier.sql`：仅 `ALTER TABLE advice_drafts ADD COLUMN low_relevance INTEGER NOT NULL DEFAULT 0`
- `advice_service.py`：`TRIAL_THRESHOLD=0.3`；[0.3,0.5) 生成并标 `low_relevance=1`，<0.3 才落阻断；阈值 0.5 不动（D14=d 不降门禁）
- `advice_repo.py`：INSERT 列 + `_COLUMNS` 补 `low_relevance`（读回缺口曾致 1 测试失败，已修）
- `advice_tick.py`：tick 返回加 `trial_generated` 观测位
- `org_profile_service.py` + `main.py`：预置画像包启动幂等种子 `ensure_preset_pack()`（先例 mcp_tool_registry_seed，fail-soft；不走迁移 INSERT——OrgProfile id 必须匹配 ULID `^[A-Z2-7]{26}$`，迁移小写 id 会炸 row_to_model 全路径，教训见 PITFALLS）
- 后端测试：新增 `test_advice_trial_tier.py`（4 用例）；`test_advice_service.py::test_low_match_skips_ai` 适配三态语义；域五件套 69 passed / 8.4s
- 前端：`api/advice.ts` 类型 + `AdviceQueuePanel` 低相关徽标（data-testid=advice-low-relevance）+ 新用例；vitest 122 files / 880 passed；tsc 0
- 活库：`backend/hotspot.db` 迁移 158 已应用、org_profiles=3（支付+互联网/云+制造）

## 下一步（顺序固定）

1. 后端全量回归绿 → 提交 B1 首批（FR-3 全件 + B0 根卫生修复 + reviews/v0.11.0-observation/）→ push → CI 全 job 绿 = B0 收口
2. FR-2 降级产品化：全站横幅消费 `/api/observability/llm/health` + AI 输出 provider 标注 100%
   - ⚠️ 行数守卫余量：gateway.py 17 行 / advice_service.py 已近上限 / observability_router 1 行 → 新逻辑开新模块
3. 每批收尾派无上下文 reviewer 落 `reviews/`

## 已知坑（本批命中）

- 迁移里 INSERT 业务数据违反模型约束 → 小写 id 触发 24 失败 + 38 分钟异常慢（修复后 8.4s）
- 全量 pytest 超 590s 会被 timeout 掐死 → 后台跑用 1500s
- pre-commit 的 generate_meta --check 在未暂存 scripts/ 改动时用旧脚本反推 → 数字改动与代码同 commit
