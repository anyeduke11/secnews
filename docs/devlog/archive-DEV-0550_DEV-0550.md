# DEV_LOG 归档：DEV-0550 ~ DEV-0550

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 09:01 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0550] 2026-12-13 · v0.11.0 B3 复核 R1 回改（FR-7 窗口格式 + my_decision 回填 + 向导两处 + 文档口径）

- **类型**: 复核回改（B3 双 reviewer R1 发现处置，先例 DEV-0548 单立条目；R2 无失败项仅 2 观察）
- **关联文件**: `backend/services/knowledge_reuse.py`、`backend/tests/test_fr7_adoption_boost.py`、`frontend/src/api/v1.ts`、`frontend/src/components/v1/caseDetail/RecallKnowledgeSection.{tsx,test.tsx}`、`frontend/src/components/sentinel/onboarding/OnboardingWizard.{tsx,test.tsx}`、`PROJECT.md`、`scripts/AGENTS.md`、`backend/tests/test_fr8_read_surface.py`、`DEV_LOG.md`（DEV-0549 命令口径修正）
- **问题描述**（R1 `reviews/v0.11.0-b3/R1-链正确性.md`）: P3-1 FR-7 窗口 SQL 阈值用 `datetime('now','-30 days')` 空格格式，与写侧 isoformat `…T…+00:00` 逐字节比较 `'T'>' '` → 阈值日历日窗口外行恒误判窗内（窗口虚增 ~24h）；P3-2 「已决以徽标替代」仅内存态，刷新后按钮重现（声明不成立）；P3-3 向导④全不选静默跳过保存；P2-1 末步文案「设置 → 系统」分区不存在（实为「个人画像」）；P3-4 PROJECT/scripts AGENTS prose 数字漂移（core 73、迁移 150）；P3-5 DEV-0549「107 passed」命令口径写宽（glob 字面实跑 134）。另 86fc9979 已修 P1-1 两项（卫生白名单 + e2e 覆盖层预置），CI e2e-smoke 转绿实证。
- **实现思路**: ① 窗口比较两侧同格式——cutoff 在 Python 侧 `(now(tz utc)-30d).isoformat()` 参数绑定，禁 SQL 表达式跨格式比较（根因是格式而非逻辑，测试播种同步改生产 isoformat 并加边界钉值用例钉死）；② my_decision 由 `auto_recall_for_case` 读时回填（复用同连接单查 `WHERE case_id=?`，不新增端点、不加 api→repo 依赖），前端 `decisions[k.id] ?? k.my_decision` 显示层回填（新决策优先，后端幂等 UPDATE 兜底）；③ 步④去 `length>0` 条件——空选=显式清空（后端本就支持空数组）；④ 文案改「个人画像」；⑤ prose 数字对齐 AST 反推值（槽位外不受 --check 覆盖，登记观察池防再漂）。
- **核心变更**: boost 窗口参数化 + `_case_decisions()` + 候选 `my_decision` 字段（docstring 更新）；RecallKnowledgeSection / v1.ts 类型 + 回填；向导两处；测试 fr7 5→8 用例（新增窗口边界/回填/无 id 兼容）、wizard 5→6、recall-section 3→4。
- **测试验证**（实测）: `test_fr7_adoption_boost.py` → **8 passed**；fr8+fr7 → 13 passed；knowledge_reuse 域 `-k "knowledge_reuse or case_relation"` → 4 passed；前端 `vitest run src/components/v1/caseDetail/ src/components/sentinel/onboarding/` → **14 passed**；`tsc --noEmit` 0 错；转义污染 grep 全 0；后端全量 `pytest backend/tests/`（ignore e2e_live）→ **5146 passed / 5 skipped**（519.37s；5,143 基线 + fr7 新增 3 用例，exit 0 无 failed）；CI @86fc9979：全 job success（backend/e2e-smoke/frontend/backend-core-only/agent-engine）。
- **R2 轮复验修正**（`reviews/v0.11.0-b3/R2轮复验.md`，4/5 成立 + F-1）: F-1 上条「命令口径修正」组合仍失真——正确 107 = `fr8+test_agent_engine.py+b1`（三文件实测复现），DEV-0549 已按此再修；C1 `_recent_adoption_counts` 同根因的两处「近 30 天」查询（`get_reuse_stats`.recent_30d / case ledger CASE WHEN）本轮一并改用 `_adoption_cutoff()`（空格残留 grep=0，31 passed 覆盖两函数既有断言，边界钉值由 fr7 复用）；C2 test_fr8「恰 10」→「恰 11」+ `ten_endpoints`→`eleven_endpoints` 残尾清除。

- **潜在风险**: 窗口修复对存量数据零影响（只改读判定）；若历史 adopted_at 存在非 isoformat 脏值，将按字节序落窗（更保守，不会误放大窗口）；my_decision 增加一次同 case 查询（<1ms 级，v1_knowledge_adoptions 有索引列）。R2 观察项 OBS-1（老用户首见向导）并入 owner 干净机走查；OBS-2 与 P3-4 同类 prose 漂移本轮一并修。
