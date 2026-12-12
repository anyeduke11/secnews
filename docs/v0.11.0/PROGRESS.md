# v0.11.0 开发进度（断点续跑面板）

> 依据 `docs/v0.11.0/V0.11.0_GOAL.md` §3 与 `V0.11.0_PLAN.md` §10 维护。
> 基线不可退（B1-FR-2 后刷新）：后端 5,105 passed / 5 skipped · 前端 885 passed · tsc 0 错 · `generate_meta --check` OK。
> 最后更新：2026-12-12 23:20

## 批次状态

| 批次 | 状态 | 备注 |
|---|---|---|
| B0 交付链止血 | ✅ 收口 | CI run 48988483055 全 job success（含根卫生修复）；tag+push 达成 |
| B1 供给解锁 | 🟡 复核修订已回改 | FR-3 `cc9cc959` + FR-2 `bca1287d` 均 CI success；双 reviewer 复核 R1 判 P1/P2 不成立 → 已修（judged 语义/pilot 不代确认 trial/indeterminate 三态等 8 项，见 `reviews/v0.11.0-b1/SUMMARY.md`）；剩回归确认+R2 轮复核+观察窗项 |
| B2-B6 | ⬜ 未开始 | 依赖 B1 |

## B1 已完成（FR-3 门禁三态化，commit cc9cc959）

- 迁移 `158_advice_trial_tier.sql`：仅 `ALTER TABLE advice_drafts ADD COLUMN low_relevance INTEGER NOT NULL DEFAULT 0`
- `advice_service.py`：`TRIAL_THRESHOLD=0.3`；[0.3,0.5) 生成并标 `low_relevance=1`，<0.3 才落阻断；阈值 0.5 不动（D14=d 不降门禁）
- `advice_repo.py`：INSERT 列 + `_COLUMNS` 补 `low_relevance`（读回缺口曾致 1 测试失败，已修）
- `advice_tick.py`：tick 返回加 `trial_generated` 观测位
- `org_profile_service.py` + `main.py`：预置画像包启动幂等种子 `ensure_preset_pack()`（先例 mcp_tool_registry_seed，fail-soft；不走迁移 INSERT——OrgProfile id 必须匹配 ULID `^[A-Z2-7]{26}$`，迁移小写 id 会炸 row_to_model 全路径，教训见 PITFALLS）
- 后端测试：新增 `test_advice_trial_tier.py`（4 用例）；`test_advice_service.py::test_low_match_skips_ai` 适配三态语义；域五件套 69 passed / 8.4s
- 前端：`api/advice.ts` 类型 + `AdviceQueuePanel` 低相关徽标（data-testid=advice-low-relevance）+ 新用例；vitest 122 files / 880 passed；tsc 0
- 活库：`backend/hotspot.db` 迁移 158 已应用、org_profiles=3（支付+互联网/云+制造）

## B1 已完成（FR-2 降级一等状态 + provider 标注，本批）

- 新 `llm_degraded_mode.py`：active 判定唯一来源=route_gate 结论/显式注册（settings 键 `llm_degraded_mode`，owner 豁免机器可读留痕，可撤销）；health 顶层透传 `degraded_mode`
- 新 `shell/DegradedBanner.tsx` 挂 AppShell 主列（NAV4 恒可见）；测试 5 用例
- provider 标注：迁移 159（advice_drafts.provider）+ usage.py 线程局部快照（**非 contextvar**，asyncio.run 边界测试锁定）+ advice 生成轮次 clear/read + deep_read 真实值优先（router 推导退为兜底）
- 实测：全量后端 5,105/5skip（+12 用例零倒退）· 前端 885 · tsc 0 · 守卫 22 · meta OK（services 153/migrations 156）
- 待办：活库 `register_degraded_mode()` 需 owner 签字 reason/basis 后落库（DEV-0542 风险段）

## 下一步（顺序固定）

1. 提交 FR-2 → push → 等 CI（run 48988483055=FR-3+B0 卫生在跑，新 run 验 FR-2）；全 job 绿 = B0 收口 + B1 代码面收口
2. 派无上下文只读 reviewer 复核 B1 代码批 → `reviews/v0.11.0-b1/`
3. B1 观察窗项：重启后端让 tick 用新画像跑起来，跟踪「连续 7 日 generated>0 + 阻断率 <50%」（B6 窗满复核）
4. B2 行链贯通（FR-4/5/6）：优先 FR-4 研判队列（复用 demo :224 交互）

## 已知坑（本批命中）

- 迁移里 INSERT 业务数据违反模型约束 → 小写 id 触发 24 失败 + 38 分钟异常慢（修复后 8.4s）
- 全量 pytest 超 590s 会被 timeout 掐死 → 后台跑用 1500s
- pre-commit 的 generate_meta --check 在未暂存 scripts/ 改动时用旧脚本反推 → 数字改动与代码同 commit
- contextvar 不跨 `asyncio.run` 回传 → provider 快照必须用线程局部（有回归测试锁定）
- 线程局部快照泄漏：deep_read 测试曾读到上一测试残值 → 生成前必须 clear
