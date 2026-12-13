# DEV_LOG 归档：DEV-0547 ~ DEV-0546

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 08:06 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0547] 2026-12-13 · v0.11.0 B2-FR-5 审批一屏：六步流服务+API+stepper（8跳→1屏，escalate 退役 410）

- **时间**: 2026-12-13 00:55–01:25
- **类型**: 功能实现（v0.11.0 B2 第三批，FR-5 行链贯通主件）
- **关联文件**: `backend/services/approval_flow_service.py`（新 348 行）、`backend/api/approval_flow_api.py`（新 70 行）、`backend/api/advice_api.py`（escalate→410，149 行）、`backend/api/_registry_extensions.py`、`backend/core/routers.py`、`backend/tests/test_approval_flow.py`（新 8 用例）、`scripts/check_v1_endpoint_parity.py`、`frontend/src/api/advice.ts`、`frontend/src/components/sentinel/work/ApprovalStepper.tsx`（新）+ `approvalModel.ts`（新）+ 两测试、`AdviceQueuePanel.tsx`（立项按钮改 adopt）、`WorkbenchPage.tsx`（挂载）
- **问题描述**: PRD FR-5——advice→生产 run 之间 8 个人工 API 跳（confirm/escalate/create_judgment/publish/create_action/approve/start/plan×2）零自动化，验收要求「单屏 ≤2 次人工跳转走完全链；每步三态 + 审计留痕 100%」。
- **实现思路**: (1) **状态从库中沿链派生而非新表**——`flow_state()` 沿 advice.case_id → judgment_repo.list_by_case → action_repo.list_by_case(judgment_id 过滤) → run_repo.list_by_action → ExecutionPlanService.get 只读推导六步三态，无会话态、刷新/重入可恢复，且天然诚实（显示的是库内实况）；(2) 人工闸收为六步：①adopt(=confirm+escalate 幂等组合) ②case 回执（纯校验步，立 Case 是 adopt 的 receipt 非独立端点）③judgment generate+publish 一步 ④action generate+approve 一步 ⑤start+plan/generate 一步 ⑥plan approve——非决策动作并入相邻闸，跳数 8→6 且每步单按钮；(3) 研判走 `judgment_service.create_with_ai` 直达链而非 proposal 账本链（后者产物非 v1 judgment，复核前已定稿）；(4) **证据诚实**：锚定情报先登记 `v1_materials` 台账（`_ensure_material`，已登记则复用台账 hash）再作 evidence_materials 引用——judgment 校验链 `_validate_evidence_hashes` 要求 material 存在且 hash 匹配，杜绝编造；(5) 审计每步成功与失败都写 `audit_log`（`flow.stepN.<key>.done/failed`，复用 observability `record_audit` dict 直传避免双重序列化）；(6) 端点净减：新增 GET flow + POST flow/advance，**同批退役 `POST /advice/{id}/escalate`（410 E_RETIRED，judgment generate 先例）**，前端立项按钮改走 adopt（幂等、保留 AC-09 重试语义、testid 不变）；(7) LLM 降级透传：`ExecutionPlanGenerationError` 是 HotspotException 子类，API 层先 `except HotspotException: raise` 保持原语义（400/503），其余步内异常才归 424。
- **核心变更**: 六步流 service+API 上线（routers 82→83、services 153→154，generate_meta --fix 同步 7 文档）；escalate 端点 410；parity EXPECTED +2；前端 ApprovalStepper 挂 /work（DailyCockpit 后）、escalateAdvice client 移除。
- **测试验证**（实测）: `pytest backend/tests/test_approval_flow.py` → **8 passed**（全链六步真实状态机 + 台账 hash 断言 + 审计 6 条 + 失败留痕 + 409 前置守卫 + 410/404/400）；后端全量 `pytest backend/tests/` → **5,128 passed / 5 skipped** @463s（基线 5,121+7 新增，0 退步）；前端 `vitest run` → **898 passed**（基线 888+10 新增）；`tsc --noEmit` 0 错；守卫：api_layer（advice_api 149≤150、approval_flow_api 70）、large_file、core_routers_completeness 4 passed、generate_meta --check OK；`check_v1_endpoint_parity.py` flow 两端点 [OK]（存量缺失 15 条 = skill-registry 9 / codegarden 4 / dsh 1 / trends 1，均为已退役域 EXPECTED 表未清，HEAD 前即 miss、非 CI 门，已列观察池）。〔复核 R1/R2 回改后本文件用例数与基线刷新见 DEV-0548：10 用例 / 全量 5,133〕
- **潜在风险**: (1) flow 链的 judgment/action/run 取「链上第一行」，同 case 多 judgment 时只推进最新一条（claim_type 唯一索引限制下影响面小），多并行链留 B3 评估；(2) ⑤步 plan 起草失败标本步 failed 后，人工兜底仍走既有 `POST /runs/{id}/plan` 手表单，stepper 不吞该路径；(3) 生产全链（活库真实 LLM）尚未跑通——FR-6「≥1 条生产 run」验收待 B1 LLM 供应恢复窗口走查，机制面已被 test_full_chain 钉住。
## [DEV-0546] 2026-12-13 · v0.11.0 B2-FR-4 研判队列批量处置 + 自动确认留痕可回退

- **时间**: 2026-12-13 00:35–01:05
- **类型**: 功能实现（v0.11.0 B2 第二批）
- **关联文件**: `backend/repository/migrations/160_intel_status_source.sql`（新增）, `backend/repository/intel_repo.py`（_COLUMNS+update_status 加 status_source）, `backend/services/intel_service.py`（confirm/reject/archive 落 source + 新 `revert_auto`）, `backend/api/intel_api.py`（`POST /items/batch`）, `backend/scheduler/jobs/maintenance.py`（auto 路径 4 处标源）, `backend/services/workbench_pilot_service.py`（pilot 确认标 auto）, `backend/tests/test_intel_api.py`（+4 用例）, `frontend/src/api/intel.ts`（batchDisposition + 类型）, `frontend/src/components/v1/panels/IntelQueuePanel.tsx`/.test.tsx（批量条/回退区 +2 用例）, `frontend/src/config/async-state-allowlist.json`（静默 catch 登记 41→42）, `docs/ARCHITECTURE.md`（migrations 156→157）
- **问题描述**: FR-4 研判队列三缺口（B2 底账）：① 381+ 情报积压靠单条 confirm/reject 逐条点击，无批量端点（advice_api 仅 generate-batch、intel_api 全单条）；② 自动确认（tick conf≥0.9）与人工确认无区分——PRD §7「循环日只认人工动作、自动确认不计入」无字段支撑，demo :224「自动确认留痕可回退」不可实现；③ 「确认→建议端到端」需人工路径可高效清积压。
- **实现思路**（技术决策原因）:
  - 留痕选**新列 status_source**（auto|human|NULL=存量不可回溯）而非复用 created_by：created_by 是「谁建的」（agent 提取），与「谁定的状态」两个事实正交；NULL 显式表达「无法回溯」，UI 对 NULL 不显示徽标不可 revert——诚实口径，不回填伪造来源。
  - 批量端点 `POST /items/batch`（≤50）逐条循环复用单条服务函数而非 SQL 批 UPDATE：reject 的 dislike 负反馈 + advice dismiss 联动是逐条语义（FR-P0-08 教训），批 UPDATE 会静默丢联动——慢一点换语义正确。单条失败只记该条 results（fail-soft 整批），响应 ok_count/fail_count 可数。
  - `revert_auto` 守卫 = confirmed ∧ auto 才放行，回退后 source='human'（回退本身即人工研判动作，计入循环日）；API 批量路径 source 恒 human——auto 只能由 tick/pilot 传参产生，客户端无法伪造 auto。
  - 前端 auto 回退区数据源=confirmed 列表（limit 50 对齐后端批量口径）过滤 status_source='auto'；静默 catch 按仓规登记 allowlist（辅助面失败降级为隐藏该区，主队列 error 态不受影响）。
- **核心变更**: 批量 confirm/reject/archive/revert 端点 + 队列 UI 多选批量条 + 自动确认徽标区可逐条回退；循环日口径落字段。
- **测试验证**（均本轮实测）:
  - 后端新增 4 用例（batch 混合部分结果/批量留痕 human+revert 守卫/参数校验 400×3/service 级 auto→revert→再确认→二次 revert 拒）→ `test_intel_api.py` 8 passed；`-k "intel"` → 118 passed。
  - 前端新增 2 用例（批量条出现+调用断言/auto 区只含 auto 行+revert 调用）→ IntelQueuePanel 7 passed；`vitest run` → **123 files / 888 passed**（+2 零倒退）；`tsc --noEmit` 0 错；asyncStateAllowlist 守卫过。
  - meta：`generate_meta.py --fix` migrations **156→157**，`--check` OK（7/7 文档同步）。
  - 全量后端（含迁移 160 全量应用面）：`pytest backend/tests/ -q` → **5,121 passed / 5 skipped / 466.10s**（5,112+4 intel 用例 +5 DEV-0545 用例，零倒退）。
  - 活库：`init_db()` 应用 160（schema_version 含 160_intel_status_source、PRAGMA 见 status_source 列）；当前 draft 积压 42 条 = 观察窗「<30%」before 值。
- **潜在风险**:
  - 存量 confirmed 行 status_source=NULL 不可回退（诚实不可回溯），发布说明需披露；新 auto 确认自本 commit 起才有留痕。
  - batch 上限 50/次 + reject 联动 advice dismiss：大批量驳回会连带 dismiss 大量建议（设计内，与单条同语义），研判队列 UI 已提示失败条数。
  - FR-4「14 天 ≥10 天有人工研判」是观察窗指标（B6 复核），本轮只交机制面。
