# R3 · F-I 重做复验报告（v0.11.0 B4 复验轮）

- **复核对象**: commit d1dda426（R1/R2 回改）之上的 F-I 重做（工作区态 → DEV-0555 / commit4）
- **复核人**: 无上下文只读 reviewer（与 R1/R2 非同一实例；本 agent 第二轮，携带其首轮 N-1 上下文以做对照复现）
- **复核时间**: 2026-12-13
- **范围**: `scripts/fr9_alert_triage.py`、`backend/tests/test_fr9_writeback.py`、`docs/v0.11.0/PROGRESS.md`
- **结论**: **F-I 重做成立**。首轮四缺陷终态：F-A/F-B 成立、F-I 成立（重做后）、F-D 成立、core.include 成立。

## 逐项验证（全部独立复算，未采信口头声称）

### 1) N-1 原场景复现（drill:false 产生器形态）——拒跑成立
- 副本库插入真实产生器形态行（全键 detail、`"drill": false`、message 含 /private/tmp）：
  - dry-run 实测 `exit=2`，stderr「[拒绝] 1 条 metric 无可归类规则, 需人工介入: id=1」
  - `--apply` 同样在 preview 阶段拒绝（`apply_` 未触达，无快照、无写库），行终态 `acked=0, acked_by=''`
- 对照修复前（首轮实测）：同形态行被归 drill_test 并 ack + 覆写——缺陷不复现。

### 2) drill:true 形态 + apply 不覆写——成立
- `classify(..., detail 含 "drill": true)` → drill_test（理由串明示「detail.drill=true」）
- `apply_` 后该行 `drill` 仍为 **True（python bool 原值）**，未被改写为 1；仅无 drill 键的历史存量（含 tmp 特征）补标 `drill=1`
- 无特征、无键历史存量 → None → 整批拒跑（方向安全）；非 JSON / JSON 字符串 / 空 detail → 一律 None 拒跑

### 3) 测试实测
- `test_fr9_writeback.py` → **17 passed**（首轮 16 + 新用例 `test_triage_apply_preserves_drill_flag`；新样例「drill:false 但 message 含 /private/tmp → None」正是首轮子串缺陷的最小钉值；SNAP_DIR monkeypatch 到 tmp_path 不落生产 data/）

### 4) 存量回灌检查（新缺陷排查）——无回归
- `data/fr9-triage/fr9-triage-snapshot-2026-12-12-202756.json` 90 行**原始 detail** 逐条过新 `classify()`：分布 `drill_test 1 / test_load 55 / llm_outage 20 / collector_errors 14`，与 DEV-0552 记录**完全一致**，零拒绝 → 已处置 90 条无需回滚
- 历史唯一 boundary_violation（id=577）原始 detail **本就无 drill 键**（早于产生器带键形态）→ 路径特征命中 drill_test；旧 apply 补的 `drill=1` 属合法补标而非 false→1 覆写抹标——首轮担心的覆写实害未发生
- 活库 CLI dry-run 复跑：exit 0（1 条 = llm_outage:716）

## 残留观察（不构成不成立）
- `drill: "false"`（字符串型）会被真值判定当 truthy——但产生器写的是布尔（`runner.py:196-197` `in {...}`），JSON 落库只会 true/false，真实数据形态不可达，仅手工改库触发。不必修。
- 后端全量：commit4 前补跑终量 → **5,183 passed / 5 skipped**（461.17s，与重做用例数吻合）。

## 首轮附带项处置核对
- N-2（/api/wiki/write 写面）/ N-4（--classify 不校验存在性）→ 已登记 PROGRESS B4 观察池⑥⑦，随 FR-18 一并裁决
- N-3（PROGRESS 锁表旧口径/LicenseCard 6 文案）→ 已随重做同步修正（锁表行含 proposals/artifacts、LicenseCard 8）
