# v0.11.0 B3 复核 SUMMARY — 复用+首印象（FR-7 / FR-8 / FR-15）

> 复核链：R1 链正确性（无上下文）→ R2 兼容门禁安全（无上下文，并行）→ 回改 → R2 轮复验（无上下文）。
> 报告：`R1-链正确性.md`（167 行 9 问题）/ `R2-兼容门禁安全.md`（总判定成立，2 观察）/ `R2轮复验.md`（4/5 成立 + F-1）。
> 结论用词仅限：成立 / 不成立 / 无法判定。

## 批次范围

- **FR-8**：builtin_fetch 白名单 3→11（含链闭环 action.list）+ 新静态端点 `/api/v1/run-receipts`、`/api/intel/detail`（service 收口，api_layer 冻结合规）— commit `2070faeb`
- **FR-7**：adoption→boost（30 天 adopted，封顶 +3，只排序不放宽门槛）+ 前端三态回执 + `my_decision` 回填 — commit `01fa53cb`
- **FR-15**：首启 5 步向导（SentinelShell 覆盖层，零新路由/端点/desktop 改动）+ `/settings` 重播卡 — commit `6d23b339`
- **登记**：DEV-0549 / DEV-0550 + PROGRESS/HANDOFF — commit `3c404f88`

## 复核发现与处置（终态）

| # | 发现 | 来源 | 处置 | 结论 |
|---|---|---|---|---|
| P1-1 | 送审终点 3c404f88 过不了根卫生门（HANDOFF.md 未加白）+ FR-15 覆盖层拦 e2e 390px 抽屉用例 | R1/CI | `86fc9979`：白名单同 commit 注理由 + smoke.spec beforeEach 预置 done；本地复跑原失败用例 790ms 过、smoke 7 passed；CI @86fc9979 全 job success | 成立（修复实证） |
| P3-1 | FR-7 窗口 SQL 空格格式 vs 写侧 isoformat，`'T'>' '` 致阈值日窗口外误计（~31 天） | R1 | `694db791`：cutoff Python 侧 isoformat 参数绑定 + 边界钉值用例（旧实现必红，R2轮复验内存 sqlite 复算证伪通过） | 成立 |
| P3-2 | 「已决徽标」仅会话内存态，刷新后按钮重现 | R1 | `694db791`：召回候选 `my_decision` 读时回填 + 前端 `decisions ?? my_decision`；无既有决策/无 id 形态均 None，既有调用方 31 passed 无破坏 | 成立 |
| P3-3 | 向导④全不选静默跳过保存 | R1 | `694db791`：去 `length>0`，空选 `patchInterests([])` 显式清空 + 钉值用例 | 成立 |
| P2-1 | 末步文案「设置 → 系统」分区不存在 | R1 | `694db791`：改「设置 → 个人画像」（对照 sections.tsx:57 实证）；旧文案全前端 0 残留 | 成立 |
| P3-4 | PROJECT.md「73 core」/ scripts/AGENTS.md「150 迁移」prose 漂移（钉值槽位外） | R1 | `694db791` 修正 + 守卫候选入 PROGRESS 观察池 | 成立 |
| P3-5/F-1 | DEV-0549「107」命令口径失真；R1 轮修正组合仍错（实跑 65） | R1→R2轮 | `edcfe077`：三文件组合 `fr8+test_agent_engine.py+b1` 实测 107 复现后写死 | 成立 |
| C1 | `_recent_adoption_counts` 同根因窗口比较另有两处（reuse_stats / case ledger） | R2轮 | `edcfe077`：`_adoption_cutoff()` 单源三处统一，空格残留 0 | 成立 |
| C2 | test_fr8「恰 10」/`ten_endpoints` 命名残尾 | R2轮 | `edcfe077` 清除 | 成立 |
| R2-OBS | 老用户升级首见向导（可跳过/可重入，设计内） | R2 | owner 干净机走查项（PROGRESS 观察池 ⑤） | 无法判定→owner |

## 成立主链（R1/R2 独立复算）

FR-8：11 端点 path+params 与 handler 逐名**零漂移**、链闭环 case→action→run 真实可行、GET-only/禁模板/fail-closed 红线未放松、生产 app openapi 装配守卫绿。FR-7：boost 加算在门槛判定之后（只排序不放宽属实）、前后端 body 四字段对应、封顶与文案一致。FR-15：三接口响应字段与前端类型全符、localStorage 键/REOPEN 事件/`/work` 四处单源、NAV4 零新路由。

## 无法判定项（不阻断，登记）

- 引擎侧 builtin_fetch 审计落账（外部 TS 运行时，R1 未复跑）——既有 drill v0810 4/4 + v0811 6/6 + 白名单物化链测试覆盖，B6 E2E 复验
- PRD FR-15「完成后 org_profiles ≥1」口径歧义（种子预置包平凡满足）——干净机走查时按真实选择路径确认

## 终局门禁（全部实测）

后端 **5,146 passed / 5 skipped** · 前端 **912 passed** / tsc 0 · ruff / `generate_meta --check` / `generate_agent_docs --check` OK · drill 4/4+6/6 · parity 存量 15 MISS 无新增 · DEV_LOG 14 条 ≤120KB · CI：`86fc9979`/`694db791` success 已收，`edcfe077` 收 CI 后终确认。

## 判定

三 FR 验收口径（FR-8 ≥8 端点、FR-7 boost 端到端、FR-15 五步可完成可跳过可重入）**成立**；R1 全部 9 项发现处置闭环、R2轮复验 5 项中最后 1 项（F-1）及 C1/C2 已在 `edcfe077` 修复，**B3 代码面收口成立**（待 `edcfe077` CI success 终确认）。活库观察窗项（FR-6 生产 run、FR-7 真实 adoption ≥3、循环日 ≥10 天）按两层制留 B6。
