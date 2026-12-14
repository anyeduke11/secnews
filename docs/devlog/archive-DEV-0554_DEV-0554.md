# DEV_LOG 归档：DEV-0554 ~ DEV-0554

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-14 23:35 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0554] 2026-12-13 · v0.11.0 B4 复核回改（R1 锁表补全 + triage 条件化 + reason 前缀 / R2 数字残留 + core.include）

- **时间**: 2026-12-13 05:10–06:30
- **类型**: 复核回改（B4 双 reviewer 发现处置，先例 DEV-0550 单立条目；报告 `reviews/v0.11.0-b4/R1-许可与写回安全边界.md` / `R2-兼容门禁数字.md`）
- **关联文件**: `backend/license/gate.py`、`backend/tests/test_fr16_license.py`、`backend/tests/test_fr9_writeback.py`、`scripts/fr9_alert_triage.py`、`frontend/src/components/settings/LicenseCard.{tsx,test.tsx}`、`core.include`、`README.md`、`docs/ARCHITECTURE.md`、`DEV_LOG.md`（DEV-0551 时间字段 + DEV-0552/HANDOFF/PROGRESS 活库口径）、`reviews/v0.11.0-b4/*`
- **问题描述**（双报告合并）: R1 F-A/F-B（中危成立）——切分表「行动链（审批/run/回执）」三项，gate 锁表缺 `/api/proposals`（提案审批→双签 Run）与 `/api/v1/artifacts`（回执登记/verify/accept/reject），expired 用户可绕直接 API 完成行链，与本 diff 自声明「逐行对齐」矛盾；R1 F-I（中危成立）——triage `classify()` 对 `executor.boundary_violation` 无条件归 drill_test，会把真实生产越界（NFR-2 红线信号）当噪声清掉，与头注释声称的特征判定不符；R1 F-D（低危）——后端 `license_invalid: <detail>` 前缀串使前端全等查表永不命中定制文案 + `bad_expiry` 无映射；R2 P1/P2（中）——README「83 个」与 ARCHITECTURE 图题「87 router / 149 services」落在 generate_meta 正则盲区（中文词序/图题头）未随本批刷新；R2 P3（中）——`core.include` 不含 `backend/license/`，付费锁改动可绕完整架构门；R2 P4（低）——「活库 critical 未 ack=0」写时已失真（快照后新触发 id=716 error_rate 一条真实活跃告警）；R2 P5/P6——triage docstring 快照路径口径、DEV-0551 缺时间字段。
- **实现思路**: ① 锁表补两前缀（proposals/artifacts 全写方法），头注释按切分表三行重排，钉值测试扩 8 前缀 + `license_invalid` 不受影响的读面直通断言；② triage classify 增 detail 特征参数（`/var/folders/`/tmp/pytest/drill 命中才归 drill_test，否则 None → 脚本拒绝执行走人工，新增 16 用例钉「真实越界归 None」）；③ 前端 `reasonText()` 冒号前 code 查表（前缀匹配）+ 补 bad_expiry，新 2 用例（前缀命中/未知透传）；④ README 83→85、ARCHITECTURE 图题 87/149→85/154（手改，槽位外漂移同因登记观察池——候选守卫「中文词序数字纳入 --check」与 B3 prose 漂移并案）；⑤ core.include 补 `/backend/license/`（agent_engine 属既有口径不随本批扩大，入观察池）；⑥ 活库口径三处修正为「存量 90→0 + 快照后新增 1 条（716，归 escalation/owner 路径）」。
- **核心变更**: 锁前缀 7→9；triage 规则可重跑安全性（未来真实越界不再被静默归类）；前端 expired 文案命中链修复；license 域纳入 core 架构门。
- **测试验证**（实测）: `test_fr16_license.py`+`test_fr9_writeback.py`+`test_feature_gates.py` → **85 passed**（fr16 20 / fr9 16 / gates 49）；前端 `LicenseCard.test`+`SettingsPage.test` → **16 passed**（8+8）· `tsc --noEmit` **0 错**；triage dry-run 复跑（现库 1 条 = llm_outage:716）；`generate_meta --check` OK；ruff 全绿；后端全量 **5,182 passed / 5 skipped**（461.78s；5,181+triage 新 1 用例）；前端全量 **920 passed**（918+2）。
- **R1 其余项处置**: 「Pi/MCP GET 读面仍开放 vs §6.3 ❌ 字面差」——切分表免费层语义列只约束「能力」非「方法」，GET 浏览属「只读浏览」免费口径（DEV-0551 已注记 FR-18 定价页须一致），判定成立不改，登记观察池；「trial 低时钟钉死无限续期」「tier 签发不校验」「agent-engine autostart 不受许可门控」——D11=a 君子锁口径已认 + 单用户本地场景，入观察池；R2 P7「七钩子」措辞为任务书口径非仓库文本（仓库无落点，不成立）；R2 P8 存量 prose（4,928/NAV3/338 tsx）非本批新增，并入既有 prose 漂移观察项。
- **潜在风险**: proposals 全写方法锁定意味着 expired 用户连「记录 AI 起草失败」（POST /api/proposals/failed）也被 402——起草本属行链（消耗 LLM），与研判域免费的边界待 FR-18 定价页素材时 owner 复核措辞；triage 已处置的 90 条不回滚（分类结果与修正后规则一致：1 条 boundary_violation 的 detail 本就含 /var/folders 特征）。
