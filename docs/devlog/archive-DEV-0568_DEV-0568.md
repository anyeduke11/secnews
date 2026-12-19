# DEV_LOG 归档：DEV-0568 ~ DEV-0568

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-19 10:50 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0568] 2026-12-14 · v0.11.0 B6 文档收口三件（根 PROGRESS 头部对齐 + CHECK-0007 + 本条目）

- **时间**: 2026-12-14 23:12–23:45
- **类型**: 配置变更（纯文档；零代码零测试改动）
- **关联文件**: `PROGRESS.md`（头部）、`CHECK_LOG.md`（追加 CHECK-0007）、`DEV_LOG.md`（本条）、`DEV_LOG_INDEX.md`（split 刷新，属正常产物）
- **问题描述**: 根 `PROGRESS.md` 头部停在 v0.9.0（标注 2026-12-02），与唯一活跃面板 `docs/v0.11.0/PROGRESS.md`（B6 发布收口）脱节，接手者会读到过期现状；`CHECK_LOG.md` 末条 CHECK-0006 为 2026-09-15 09:43，远超定期检查 40 轮阈值；本批文档动作需按 AGENTS §1.1 登记。
- **实现思路**: ① 根 PROGRESS 只改头部：现状块指向 `docs/v0.11.0/PROGRESS.md`，门禁基线取该面板头部与 DEV-0566/0567 记录值并**注明来源**（预算内不重跑约 8 分钟全量 pytest）；原 v0.9.0 活跃段改标「〔沿革，非现状〕」保留原文不删，避免删历史；v0.8.9 满窗项按「2026-12-14 到期、未见判定记录」如实改写。② CHECK-0007 按五维度模板，检查范围 DEV-0554~0567（14 条逐条回 `DEV_LOG.md:7-176` 原文），每条结论给 `文件:行号` 或本轮实跑命令锚点；新发现一律取自本轮只读实查，不复述观察池。③ 本条目按 §1.1 全字段补齐（0560/0561 缺时间字段的同型问题已在 CHECK-0007 登记，历史条目不改）。
- **核心变更**: 三件文档；根 PROGRESS 不再把 v0.9.0 当现状；CHECK_LOG 恢复定期检查链（0006→0007）。
- **测试验证**（实测）:
  - `sqlite3 -readonly backend/hotspot.db`：`mcp_tool_registry`=**21**（`dsh%`=0）· `schema_version` max=`160_intel_status_source` · `collection%` 表=**0** · `attention_events`=**0** · `advice_drafts`=**12**（MAX `2026-12-03`）· `v1_knowledge_adoptions`=**1**（仅 demo_user）· `settings` 无 `degraded` 键
  - `.venv/bin/python3 scripts/generate_meta.py --check` → **OK**（jobs 58 / collectors 19 / routers 86 / services 156 / core_routers 76 / migrations 169 / mcp_tools 21）+ 版本一致性 7/7
  - `grep -c '^## \[CHECK-' CHECK_LOG.md` = 6 → **7**；`grep -c '\[P[012]\]' CHECK_LOG.md` = 20 → **25**（Codex 复核回改：原记 26 系误计）
  - `date '+%Y-%m-%d %H:%M'` = **2026-12-14 23:33**
  - `git status --porcelain` 仅三件文档（+ split 产物）
- **潜在风险**: ① 门禁数字沿用 `docs/v0.11.0/PROGRESS.md:4` 与 DEV-0566/0567 记录值而非本轮全量实跑，已在 PROGRESS 头部注明来源，勿当作新基线；② CHECK-0007 的活库数字是 2026-12-14 时点快照，下次重启后（迁移 161 应用、attention 起计）需复跑；③ split 脚本刷新 `DEV_LOG_INDEX.md` 后，`AGENTS.md:41` 的「21 条 / 118KB」口径仍与实际漂移，本轮按边界不动 AGENTS，已列 CHECK-0007 后续行动。
