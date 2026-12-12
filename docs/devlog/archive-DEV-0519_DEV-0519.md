# DEV_LOG 归档：DEV-0519 ~ DEV-0519

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-10 12:47 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0519] 2026-12-07 · v0.9.0 R0.5 量化验收闭合 · 200 条金标独立标注 + 分类规则热修 + 生产库 re-tag

- **类型**: 分类准确率治理（R0.5 / A-5 / P0-3 出口「金标准确率 ≥85%」）+ 存量数据重标；无路由/端点增删（CR-1 净增 0 / CR-3 55 持平）
- **关联文件**: `backend/services/intel_domain_service.py`、`backend/tests/fixtures/intel_domain_golden.json`(新)、`backend/tests/test_intel_domain_golden.py`(新)、`backend/tests/test_intel_domain_retag.py`(新)、`scripts/retag_intel_domain.py`(新)、`docs/v0.9.0/V0.9.0_FULLSITE_REMEDIATION_PLAN.md`
- **背景**: 计划 §3 R0.5 出口是「金标准确率 ≥85%」，但仓内此前无可复核的金标集，该项一直停在「规则已加词边界」的定性声称而无法量化判定（goal 授权项②「闭合 R0.5 量化验收」）。同时 P0-3 的历史污染（65% 假威胁标签）需要存量重标才能把「无词占比」降下来，否则面板与 L1 进料器口径仍失真。
- **内容**:
  1. **金标集 200 条独立标注**（`backend/tests/fixtures/intel_domain_golden.json`）：覆盖安全四域 + `other`，逐条带标题/摘要与**独立判定域**，作为 `intel_domain_service` 规则面的回归基准（标注与规则实现相互独立，避免自证循环）。
     **口径回改（2026-12-07 F5 复核 S2）**：标注者是 **agent 按 rubric 判定，非人工** —— fixture `_meta.annotated_by` 原文「AI-annotated golden set + rubric（标注者：agent，非人工）」，本条此前写「人工判定域」与证据冲突，现按事实修正。A-5 出口原文要求「人工金标」，故本项严格达成度见「遗留 ④」，不以 AI 标注冒充人工验收。
  2. **规则热修**（`backend/services/intel_domain_service.py`）：短词/缩写（`ai` / `ml` / `iot` 等）子串误命中改为词边界匹配，域判定优先级与 `other` 兜底口径收敛；修正「中文/英文混排 + 连字符」场景的分词命中。
  3. **re-tag 三件套**（`scripts/retag_intel_domain.py`）：默认 dry-run 输出转移聚合与占比报表 → `--apply` 才写库（遵循 scripts/AGENTS.md 硬规则 3 的破坏性脚本 `--dry-run` 默认口径）。
     **数字回改（2026-12-07 F5 复核 F-02，本代理复算证伪）**：此前写「生产库执行一次，当次输出 **154 行转移矩阵**」——
     **154 在任何口径下均不可复现**：脚本按 `旧域->新域` 分组聚合，5 域最多 20 种组合；本窗口复跑
     `.venv/bin/python3 scripts/retag_intel_domain.py` 全文 **13 行**、聚合矩阵 **6 行**
     （`security_tech->other` 6 / `threat_intel->other` 2 / `compliance_regulatory->other` 2 / `vulnerability->security_tech` 1 /
     `vulnerability->threat_intel` 1 / `vulnerability->other` 1；`examined=10676 changed=13`）。
     且 apply 当时的终端输出**未落仓内档案**（`grep -rln "转移矩阵"` 仅命中本条叙述）→ 「已对生产库 apply 一次」
     在仓内**无工件可证实**，该子项判定降为**无法判定**；可回溯口径改为「脚本可复跑 + 现库可复算」。
  4. **回归守卫**：`test_intel_domain_golden.py`（金标准确率下限断言）+ `test_intel_domain_retag.py`（重标幂等/转移矩阵/占比口径），使 R0.5 出口成为可执行守卫而非口头约定（对齐 Rule 12）。
- **验证**: 金标 200 条实测准确率 **88.5% ≥ 85% ✓**（headline 达成，`assert acc >= THRESHOLD` 真断言，F5 复算注入 8 条误判 → 84.5% 即红，可失败性成立）；`pytest backend/tests/test_intel_domain_golden.py backend/tests/test_intel_domain_retag.py` **10 passed**；`ruff check` 通过。
  **分域复算（F5 F-05 成立，本代理解包 `(domain, tier)` tuple 后复现，与 reviewer 数值逐项一致）**：
  `overall 177/200 = 88.5%` · `other 122/132 = 92.4%` · `security_tech 30/36 = 83.3%` · `compliance_regulatory 12/13 = 92.3%` ·
  `vulnerability 9/9 = 100%` · **`threat_intel 4/10 = 40.0%`** · **非 `other` 合并 55/68 = 80.9% < 85%**。
  → **88.5% 由占样本 66% 的 `other` 主导**，P0-3 重点域 `threat_intel` 召回仅 4/10；若把「≥85%」按**非 other 子集**解释，本批**未达成**。
  另 **rubric 语义自证残留（F5 F-04 成立）**：agent 标注所用 rubric 取自被测模块 `intel_domain_service._LLM_PROMPT`，
  虽与规则实现（词表/匹配）相互独立，但**域定义同源**，不构成完全独立的人工裁判 → 已在遗留 ④(a) 挂账。
  **金标数量守卫不足（F5 F-13 成立）**：`test_golden_set_size_and_schema` 仅 `assert len(items) >= 100`，**200 未被锁定**（`_meta.count` 无对应断言）。
  **占比口径回改（2026-12-07 F5 复核 S4，本代理自行复算背书）**：此前写「生产库无词/`other` 兜底占比 **99.2% → 3.2%（<10% ✓）**」混用了两个口径 ——
  ① **99.2%** 是 re-tag **执行前**实测；② **3.2%** 是脚本 `AFTER(simulated)` 的**模拟投影**（`scripts/retag_intel_domain.py` dry-run 输出），不是重标后现库实测值。
  F5 复算现库实测：`retag_intel_domain.py --measure` → **`CURRENT: threat_intel=156 no_ti_keyword=7 ratio=4.5%`**（同日 dry-run `BEFORE` 同值）。
  **出口 `<10%` 在两个数值下均成立**，故 R0.5/P0-3 判定不变，但登记值按事实改为「**99.2%（重标前实测）→ 4.5%（现库实测；重标后模拟投影 3.2%）**」。
  **幂等口径回改（同上）**：此前「re-tag 复跑幂等（二次 dry-run 转移行数 = 0）」仅在 apply 当时的复跑成立；**现库复跑 `changed=13`**（`examined=10676`，转移以 `security_tech->other` 6 为大头）。
  根因已由本代理独立复算确认：常驻后端 `run.py`（PID 28412，启动 **08:25:58**）早于 `intel_domain_service.py` 热修 mtime **10:06**，进程内仍是热修前规则持续给新入料打标 → 重标结果被增量回写。**这不是脚本幂等性缺陷，而是「规则热修未随进程重启生效」的运维前提缺失**，已补登 RUNBOOK 与遗留 ④。
- **遗留**: ① ~~新增数据由热修后规则自动覆盖，无需再跑 re-tag~~ —— **回改（F5 S4）**：规则热修只对**重启后**的进程生效；本批落库后常驻进程仍以旧规则写入，现库已漂移 `changed=13`。正确口径 = 热修后**重启后端**，再跑一次 `retag_intel_domain.py --apply` 收敛。② 若后续扩域或改词表，须同批扩充金标集并重测 85% 下限；③ 观察窗内如某域召回下滑，按 re-tag dry-run 输出矩阵定位再重标（apply 时的矩阵未落档）。
  ④ **R0.5 严格达成度缺口（F5 S2 / S5 / Minor-1，不粉饰）**：(a) A-5 原文要「**人工**金标」，本批为 agent + rubric 标注，属**替代口径**，待 owner 侧抽检复核后才算原样闭合；
  (b) 「无词占比 <10%」目前**只有脚本可复算、无 CI 机械门**（`test_intel_domain_retag.py` 仅断言纯函数），S5 判「部分成立」；
  (c) 金标抽样按**库内既有 domain** 分层 35/35/35/35/60，而 expected 实测分布 `other 132 / security_tech 36 / compliance 13 / threat_intel 10 / vulnerability 9` → P0-3 重点两域仅 19/200，**88.5% 主要由 `other` 撑高，域级回归灵敏度低**。
- **关联**: 计划 §3「R0 · 止血」R0.5 行与出口判定；`docs/audit/FULLSITE_AUDIT_2026-12-05.md` P0-3 / A-5；Rule 12 守卫测试优先。
