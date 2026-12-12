# v0.11.0 B1 修订轮独立复核（R2 轮）— 2026-12-12

- 复核人：无上下文只读 reviewer（后台 agent `ab8735b981bf6d61e`），与实现会话零共享心智模型
- 视角：修订兑现核验（对 `77b33254` 修订 diff + R1 判不成立项的修复逐一独立实测）
- 约束：只读 + 探针置于 `/tmp`；原始结论文字存档于下方，处置见文末与 `SUMMARY.md`
- 被复核改动：`git show 77b33254 --stat`（21 files, +445/-59），关联 R1 报告 `round1-correctness.md`

## reviewer 原始结论（存档）

### ① 六项逐条结论

**1. P1 修正（generate_for_intel judged 语义）—— 成立**
- 代码：`backend/services/advice_service.py:422-449`。`judged=True` 仅在 relevance_caller 成功返回时置位；判 False → `blocked.append + continue`（:439-440，绕过 trial 分支）；判 True → 落入生成（:443 之后），不进 trial_ids → `low_relevance=0`；异常/无 caller → `judged=False` 走字面三态（:441-449）。
- 实测：`/tmp/r2_probe_advice.py`（monkeypatch `advice_service.match_score` 控分）**8/8 组合全符合**：0.4+判False → created=0、suppression `judged_by=ai`、ai_calls=0；0.4+判True → 3 条 lr=0；0.4+抛异常 → 3 条 lr=1；0.4+无caller → 3 条 lr=1；0.2+无caller → blocked 文案 `字面 match_score (<0.3)`；0.2+异常 → blocked 文案「按字面分数兜底」`judged_by=literal_fallback`；0.6+判False → caller 不被调、lr=0；0.2+判True → AI 覆盖字面生成 lr=0。

**2. P2 修正（pilot 不代确认低相关）—— 成立（但见 N1/G1）**
- 代码：`backend/services/workbench_pilot_service.py:346-350` 仅新增 `if d.get("low_relevance"): continue`，非低相关路径逐字未动。
- 实测（`/tmp/r2_probe_pilot.py` + 变体，走真实 `_run_chain`）：judge_error+0.4 → 3 草稿 lr=1 全部停 `draft`（confirmed=0）；judge_error+0.6 → 全 confirm + escalate 成 Case；AI 选中+0.4 → lr=0 全 confirm + escalated（与修订前一致）。pilot 中 trial 草稿只可能来自 judge_error 路径（`relevance_caller` 成功返回即 `judged=True`），已实证。

**3. 回归面 —— 成立**
- 纯字面三态（caller=None）：探针 D/E 通过 + `test_advice_trial_tier.py` 原三用例绿。
- suppression 落库条件：`advice_service.py:519`（`not created and len(blocked)==len(profiles) and blocked`）本轮 diff 未触及；trial 生成场景（探针 C/D、pilot 场景3）均不落，全 blocked 场景（A/E/F、pilot 场景2）均落。
- 留痕：新文案 `<0.3`（:447）实测输出「1 个画像经字面 match_score (<0.3) 均判与本情报无关」；全仓 grep 无 `<0.5` / 「按不相关处理」残留。

**4. R1-P7 indeterminate 三态分列 —— 成立**
- `backend/services/llm_degraded_mode.py:34-49`：`routing is None` 或 `degraded_unknown` → `indeterminate`，不进 usable/unavailable（`elif` 结构保证）；生产形态核对：`observability_llm_health.py:74/86` 确认 gate 异常置 None。
- 探针 10 组：routing=None 全不可判得 → active=True/indeterminate=True；确证全断 → indeterminate=False；有可用+有不可判得 → flag=False；snapshot_error → 归 indeterminate；allowed+degraded_unknown → indeterminate 优先。`get_degraded_status:70-77` 的 `indeterminate = not available and bool(...)` 组合语义全对。
- 消费面安全：`compute_live_state` 仅被 status/register 消费；前端仅 `DegradedBanner.tsx:44,66-70` 三分列文案，`llmHealth.ts` 新字段可选，旧后端 undefined 时行为等同修订前。新用例 6 个全绿。
- 两个非缺陷备注：`routing={}` 空 dict 归 unavailable（生产不会产生该形态）；`ok=True` 且 providers 为空归「确证全断」（与修订前一致）。

**5. 测试质量 —— 成立（无假通过），两处口径可更紧**
- `test_advice_provider.py:66-73`：改为「先成功→失败→断言保留」，是真「不覆盖」语义 ✓。
- `test_llm_degraded_mode.py:80-102`：断言的是 `get_degraded_status` 的 flag，未直接断言 `compute_live_state` 的 unavailable 列表为空（status 返回不含该字段）——该点由探针补验成立。建议后续加一条 compute_live_state 直断。
- 新组合用例判别力核验：`test_ai_judges_irrelevant_blocks_despite_trial_band`（:175）回退 judged 语义必失败，是真回归锁；fixture 实际分独立复算 = **0.3333 ∈ [0.3,0.5)**，非侥幸。`AdviceQueuePanel.test.tsx` provider 断言与组件 `:333` 渲染、factory 数据（sensenova/pi）对齐，测试文本中无其他 "pi" 子串，非假通过（子串匹配方式略脆，nit）。

**6. 实测数字**
- 指定后端 7 文件：**84 passed / 10.91s**，0 失败。
- 指定前端 2 文件：**18 passed**（DegradedBanner 6 + AdviceQueuePanel 12）。
- 交叉复算 DEV-0543 记录：`-k "pilot or advice or tick or suppress or degraded"` 实得 **165**（记录 164）；trial+provider+degraded 实得 **19**（记录 18）；suppression+service **32**（吻合）。两处同为 +1、方向是「比记录多一个通过」，非虚报；推测记录早于最后 1 个 degraded 用例落盘。全量 5,109 未复跑（约 8 分钟，非本次验收要求），+4 增量（trial 3 + indeterminate 1）与文件级 diff 计数吻合。

### ② 新引入问题清单

- **N1（成立，中等）—— pilot escalate 目标未随 confirm-skip 联动**：`workbench_pilot_service.py:348` 把 trial 草稿 append 进 `advice_ids` 后跳过 confirm，但 `:375` 仍 `escalate(advice_ids[0])`。实测（`/tmp` 混合探针）：画像按 `created_at DESC` 迭代，末建画像落 trial 区间时 `advice_ids[0]` 是未确认草稿，即使另侧有 3 条已 confirmed 草稿，action 阶段仍报 `error:advice … is draft, only confirmed can be escalated`、case_id=None；trial-only 场景同理报错而非显式「留人工」skip。修订前该路径恒成 Case（即 P2 修的 bug），故不是功能倒退，属**修得不完整**。
- **G1（成立，缺口）**：P2 修正**无任何自动化测试**——`backend/tests/` 中无 pilot 测试引用 `low_relevance`（grep 为空），仅靠本轮探针实证。
- **记录口径 +1 差**（见第 6 项）。
- 既有观察（非本轮引入）：多画像异常时 `fallback_note` 为循环内单变量覆盖，混合成因只记最后一条文案——修订前结构相同。

### ③ 总体判定

**修订兑现，判定成立（附一条待修连锁）**。R1 判不成立的 P1/P2 两项修正语义全部经独立探针实测符合（组合矩阵 8/8、pilot 端到端 4 场景），P3/P7/P8 小项亦落地且无回归；指定测试集 84+18 全绿，无假通过、无伪造数字（记录数反而少 1）。遗留：N1 与 G1 应回改或并入本批验收，不构成对本批已声明门禁（全绿基线、防作弊）的破坏。

## 实现侧处置（2026-12-12，DEV-0544）

| 遗留项 | 处置 | 证据 |
| --- | --- | --- |
| N1 | 已修：`workbench_pilot_service.py` confirm 循环同步维护 `confirmed_ids`；action 阶段 escalate 取 `confirmed_ids[0]`；无 confirmed 但有草稿 → `skipped detail=all_trial_pending_manual`（不报错、显式留人工）；advice 阶段 `artifact_id` 优先取已确认草稿。**伴生修正**：回归测试暴露 `res.case_id` 旧代码从 escalate 返回值取 `"id"`（草稿主键）而非 `"case_id"`，已改正——修复前该字段恒为草稿 id，属既有语义错误 | 见 G1 新测试 |
| G1 | 已补：`backend/tests/test_workbench_pilot_trial.py` 3 用例（混合 trial+confirmed → escalated 成功且 trial 保持 draft；trial-only → skipped 不抛；无草稿 → no_advice 不变）。混合用例在 N1 修复前必失败（钉的是修复后行为） | 单文件 3 passed；`-k "pilot or advice"` 关联集 104 passed |
| 记录口径 +1 差 | 本条 DEV-0544 顺带修正：164→**165**、18→**19**（reviewer 独立复算为准） | R2 第①-6 项 |
| fallback_note 单变量覆盖（既有观察） | 观察池（非本轮引入、修订前结构相同、无生产证据显示混合成因场景） | R2 第②节 |
| compute_live_state 直断建议（nit） | 并入观察池，B2 触碰 degraded 面时顺带补 | R2 第①-5 项 |
