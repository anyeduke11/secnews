# v0.11.0 开发进度（断点续跑面板）

> 依据 `docs/v0.11.0/V0.11.0_GOAL.md` §3 与 `V0.11.0_PLAN.md` §10 维护。
> 基线不可退（B2-FR-4 后刷新）：后端 5,121 passed / 5 skipped · 前端 888 passed · tsc 0 错 · `generate_meta --check` OK（migrations 157）。
> 最后更新：2026-12-13 00:30

## 批次状态

| 批次 | 状态 | 备注 |
|---|---|---|
| B0 交付链止血 | ✅ 收口 | CI run 48988483055 全 job success（含根卫生修复）；tag+push 达成 |
| B1 供给解锁 | ✅ 代码面收口 | FR-3 `cc9cc959` + FR-2 `bca1287d` + 复核回改 `77b33254` + N1/G1 `596e8a92` 全部 CI success（48993706515/48995842295）；双 reviewer + R2 轮复验闭环（`reviews/v0.11.0-b1/`）；观察窗项（7 日 tick + 阻断率）留 B6 窗满复核 |
| B2 行链贯通 | 🟡 进行中 | FR-6 机制面已收（DEV-0545：tick meta/budget/drill 恢复）；剩 FR-4 批量处置端点+队列 UI、FR-5 一屏、FR-6 生产 run 活库执行 |
| B3-B6 | ⬜ 未开始 | 依赖 B2 |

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

1. 提交 N1/G1 修复 → push → 等 HEAD CI 绿 = B1 代码面收口
2. B1 观察窗项：重启后端让 tick 用新画像跑起来，跟踪「连续 7 日 generated>0 + 阻断率 <50%」（B6 窗满复核）
3. B2 行链贯通（FR-4/5/6）：优先 FR-4 研判队列（复用 demo :224 交互），每批派无上下文 reviewer

## B2 已完成（FR-4 研判队列批量处置，DEV-0546）

- 迁移 160 `intel_items.status_source`（auto|human|NULL=存量不可回溯）；confirm/reject/archive 落源，tick/pilot 自动路径标 auto
- `POST /api/intel/items/batch`（confirm|reject|archive|revert，≤50，逐条 fail-soft 保留 reject 联动语义）
- `revert_auto`：仅 confirmed∧auto 可回退人工，回退后计循环日（PRD §7 口径落字段）
- 前端：IntelQueuePanel 多选批量条 + 「自动确认 N 条·查看/回退」区；async-state allowlist 登记 1 条
- 实测：后端 intel 集 118 passed（新增 4）；前端 123 files/888 passed（新增 2）+ tsc 0；meta migrations 157；活库 160 已落，draft 积压 42 = before 值

## B2 已完成（FR-6 机制面，DEV-0545）

- run tick job 返回结构化 dict（errors 语义分离：业务 failed≠job 错误）→ job_runs.meta_json 起新轮次可观测
- budget 两列接线（C12）：`set_execution_plan` 单点派生（seconds=plan.total_timeout_sec，tokens=agentdir.MAX_TOKENS 同源），COALESCE 防冲
- drill T3-tools 适配 12-02 引擎边界收紧（工作根迁 workspace/ + ALLOWED_PATHS 显式）：v0810 4/4 + v0811 6/6 实测恢复
- 回归：关联集 457 passed；新增 5 用例全绿

## B2 实施底账（只读调研 2026-12-13，Explore agent 佐证齐全）

- **FR-4 差距**：demo `v0.10.0-frontend-demo.html:224-390` 研判对象=intel draft（置信列/auto 0.9 留痕/revert/循环日只认人工，archive 不计）；现 `AdviceQueuePanel.tsx` 有筛选/单条采纳/驳回留痕，缺批量处置与自动确认可视化；后端 `advice_api.py`/`intel_api.py` 全部单条端点，**无批量 confirm/dismiss**；auto 段=`jobs/maintenance.py:99-112`（`HOTSPOT_INTEL_AUTO_CONFIRM_CONF` 默认 0.9）
- **FR-5 挂点**：`ActionQueueView.tsx:80-96` 已同屏堆叠 Judging+Case+Advice+Approval 四队列（一屏雏形在 /action）；新屏挂 /work 或 /action 均归 work 菜单（`menuOf.ts:91-92`），挂 /work 需补 `SUBNAV_DEFS.work :50-54` 入口；8 跳链各落点见调研（intel→knowledge→advice→case→approve→run→proposals→artifacts）
- **FR-6 缺口**：`run_auto_execute_tick_job() jobs/maintenance.py:489 返回 None 吞异常 → job_runs.meta 全空`，修法照抄 `advice_tick.py:209-236`（返回 dict，注释先例=108 条 meta 教训）；budget 列已存在（101 :54-55）未接线；生产 run 链=escalate→action approve（run_api.py:186）→`run_service.create_or_replay :98`→claim/start/finish→`execution_runner/runner.py:473 execute_and_settle`（receipt :453 / artifact :417 写入方齐）
- **回归面**：test_run_auto_execute / test_run_ledger / test_run_receipt / test_execution_* / AdviceQueuePanel.test.tsx / nav4_shell.test.tsx

## 已知坑（本批命中）

- 迁移里 INSERT 业务数据违反模型约束 → 小写 id 触发 24 失败 + 38 分钟异常慢（修复后 8.4s）
- 全量 pytest 超 590s 会被 timeout 掐死 → 后台跑用 1500s
- pre-commit 的 generate_meta --check 在未暂存 scripts/ 改动时用旧脚本反推 → 数字改动与代码同 commit
- contextvar 不跨 `asyncio.run` 回传 → provider 快照必须用线程局部（有回归测试锁定）
- 线程局部快照泄漏：deep_read 测试曾读到上一测试残值 → 生成前必须 clear
