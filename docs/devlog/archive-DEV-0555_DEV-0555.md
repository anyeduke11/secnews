# DEV_LOG 归档：DEV-0555 ~ DEV-0555

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-15 22:39 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0555] 2026-12-13 06:30–07:10 · v0.11.0 B4 复验轮：F-I 重做（triage 判定改 drill 布尔真值权威）

- **时间**: 2026-12-13 06:30–07:10
- **类型**: 复核回改的复核（R1 回改轮复验 reviewer 判 F-I **不成立**，先例 DEV-0550 单立条目）
- **关联文件**: `scripts/fr9_alert_triage.py`、`backend/tests/test_fr9_writeback.py`、`docs/v0.11.0/PROGRESS.md`（N-3 锁表/LicenseCard 文案同步）
- **问题描述**: 复验 reviewer 独立实锤——产生器 `runner.py:196-197` `_fire_boundary_alert` 对**每条** boundary_violation 无条件写 `"drill": <bool>` 键（v0.10.0 FR-7 演练/真实分离），`json.dumps` 落库后 detail 文本恒含子串 `drill`（键名本身）→ DEV-0554 的子串特征表 `DRILL_TEST_MARKERS` 对真实越界（`drill:false`）恒命中归 drill_test，**F-I 声称的效果对现行告警形态系统性失效**；且 `--apply` 把 `drill:false` 覆写为 `drill:1`，抹掉 FR-7 分离标记。红测未拦原因：我写的「真实越界」样例 detail 不带 drill 键、非真实产生器形态——与 R1 当年批 F-D 全等查表属同型教训（**钉值测试样例必须取自产生器实际输出形态**）。
- **实现思路**: 判定改两层：**detail JSON 的 `drill` 键存在时布尔真值即权威**（true→drill_test，源头 HOTSPOT_DRILL；false→None 拒跑走人工），仅无 drill 键的历史存量退回子串特征（`DRILL_TEST_MARKERS` 移除 `"drill"` 词，剩 `/var/folders/`/tmp/pytest）；detail 非 JSON dict→None。`apply_` 补标改 `"drill" not in detail` 才写 1，已有布尔原值不覆写。测试以产生器全键形态为基准样例（drill:false 即使 message 含 /tmp 路径仍 None——键优先于特征，防误归类）+ 新用例 `test_triage_apply_preserves_drill_flag` 钉「apply 后 r1 行 `drill is True`、r2 行 `drill==1`」（temp_db + monkeypatch SNAP_DIR 防 T01 写生产 data/，首轮即被 T01 守卫抓红后修正）。
- **核心变更**: F-I 重做完成——真实生产越界（NFR-2 红线信号）不再可被脚本静默清除；历史存量归类行为不变（现库 dry-run 复跑 1 条=llm_outage 吻合）。
- **测试验证**（实测）: `test_fr9_writeback.py` → **17 passed**（16+1 新用例）· ruff 全绿 · **reviewer N-1 场景独立复现**：副本库插产生器形态 `drill:false` 生产行 → dry-run **exit=2 拒跑**、`--apply` 同样拒绝、acked 仍 **0**（修复前：drill_test 1 + 覆写 drill:1）· 活库 dry-run 复跑（1 条 = llm_outage:716）· 后端全量终量 **5,183 passed / 5 skipped**（461.17s；5,182+1 新用例）· R3 复验 reviewer 另独立复现 N-1 拒跑场景并逐条回灌 90 行快照原始 detail（分布与 DEV-0552 完全一致，零拒绝，无需回滚）。
- **复验其余项判定**（reviewer 原文）: F-A/F-B 成立（openapi 枚举 186 写端点/35 锁内、proposals 7+artifacts 4 全锁、动态 402 实测+路径变体无分叉）、F-D 成立（后端 emitted reason 六码全映射、LicenseCard 8 passed）、core.include 成立（--classify 实测 core；license_issue 按真实路径 non-core）。
- **潜在风险**: ① 新发现的 N-2——`POST /api/wiki/write`（MCP 21 tools 家族唯一 HTTP 直连写面）不在锁表，expired 可达参数校验层；属切分表边界问题，与 proposals 域 copilot-draft 过度锁定同并 FR-18 定价页复核 → 观察池；② N-4——`generate_meta --classify` 不校验路径存在性（不存在路径也输出 core），工具卫生 → 观察池；③ drill 键语义若未来产生器改名（如 is_drill），键缺失退回特征路径仍安全（特征不含 drill 词后保守拒跑）。
