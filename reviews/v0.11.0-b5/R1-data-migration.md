# v0.11.0 B5 独立复核 R1 — 活库数据操作与迁移回滚的正确性

- reviewer: 无上下文只读 reviewer（本文件唯一允许写入项；未修改任何其他文件，活库仅只读 SELECT）
- 日期: 2026-12-13
- 范围: `8b338791..HEAD`（527b6d89 / 8565b662 / 6d7bb93a / bb5df4fa / 9f8dc458 / 2d0b5e65 / e6863248）
- 环境: .venv/bin/python3，SQLite 3.54.0（DROP COLUMN 需 ≥3.35，前提满足）

## 复核方法（独立复算，非复读测试断言）

1. 逐字对照 151–160 的 up/down 文本（含 154/158/159/160 ADD vs DROP 列名机器提取 diff）。
2. 自建 :memory: 回放脚本 `/tmp/r1_review/replay.py`：全链 `apply_migrations`（001→160）→ 注入对抗性种子数据（同 URL 重复 hotspots；crawler_sources 含「安全内参 json 行」「预停用非 wechat 的雪球」「(搜狗) retired 行」等 6 行）→ up 重放 → 逆序 down → 再 up → 对比表/索引/触发器/视图集合、PRAGMA table_info 全元组（列名+类型+默认值+顺序）、sqlite_master 中三张关键表完整 DDL 文本。
3. 守卫测试真实复跑：`test_fr14_migration_down.py`（4 passed）、`test_semantic_filter_gate.py`（12 passed）、四文件集合计 22 passed。
4. `scripts/fr14_data_hygiene.py` 复制到 `/tmp/r1_review/sandbox/`（含活库副本）跑 `--apply`×2 + `--dry-run` + 人为翻转 resolved 后重放，实测幂等性与覆盖行为。
5. 活库只读实查（`sqlite3 -readonly backend/hotspot.db`）核对文档全部数字。

## ① 可复现的问题清单

### F1（中）semantic_filter 计数分流后，`errors` 字段已无任何写入路径——「契约留给真失败」的声称不成立

- 位置: `backend/services/info_filter_gate.py:235`（初始化）与 :292-298（唯一曾计数处改为 `fail_open += 1`）；`backend/scheduler/jobs/collect.py:503-509`；`backend/scheduler/jobs/_runtime.py:111-114`
- 复现: `grep -n 'errors\"\] +=' backend/services/info_filter_gate.py` → **零命中**（只有 235 行初始化为 0）。
  真失败的两种形态都到不了 `errors`：
  - LLM 链全挂：`backend/services/ai_hub/tasks.py:166-168` `except Exception: return {..., "reason": "llm_failed_fail_open"}`——`semantic_verdict` 设计上永不抛，恒走 fail_open 分支；
  - DB 写/commit 真异常：在 `post_ingest_semantic_filter` 内不捕获 → 冒泡到 `collect.py:507 except` → **`return None`** → `_runtime.py:111` `isinstance(result, dict)` 为假 → `ok=True`，job_runs 记 **ok** 且 meta_json=NULL。
- 结论: P1-3「errors>0 → failed」契约代码本身仍健在（maintenance 等其它 job 仍有 errors 生产方，实测 `backend/scheduler/jobs/maintenance.py:515`），但对 semantic 此 job 分流后**真失败同样被 job 层吞掉记绿**，文档 §⑥「`errors` 计数留给真子失败」只描述了一半——真子失败路径并不计数。属设计意图与代码事实的落差，非本轮引入的回归（改前异常同样被吞，改前 fail_open 计入 errors 是唯一使该 job 变红的信号）。
- 实际输出摘录: 见上 grep；`_runtime.py:107` `ok = True` 先于 errors 检查，except 分支 `return None` 后 wrapper 无任何 failed 通道。

### F2（低）INFO 日志残留错标：`fail_open=` 输出的是恒零的 errors

- 位置: `backend/services/info_filter_gate.py:326-332`
- 复现: 读码即得——331 行 `f"... rejected={summary['rejected']} fail_open={summary['errors']}"`，而真实 fail_open 值在 `summary['fail_open']`，**全函数无任何日志输出它**；326 行触发条件 `judged or rejected or errors` 不含 fail_open → 全 fail_open 的 tick（R1 供应崩塌期的典型形态）在 INFO 观测面完全静默，只剩 llm_usage_log。
- 影响: 观测面小缺口，与 §⑥「可见性由 llm_usage_log D2 契约 + meta_json 保障」勉强兼容（meta_json 有 fail_open 值），但日志文案已属误导。另 :232 docstring 返回键集合未更新（缺 `fail_open`）。

### F3（低·潜在）157 down 会把「157 之前就已手工停用、且 media_kind 非 wechat」的行错误恢复为启用

- 位置: up `backend/repository/migrations/157_retire_wechat_channel_residuals.sql:47-51`（WHERE 含 `OR COALESCE(media_kind,'') != 'wechat'`，即已停用行也命中并打 DEV-0534 标记）；down `157_..._down.sql:12-22`（凡带 DEV-0534 且无 DEV-0533 非(搜狗) → 一律 `status='active', enabled=1`）
- 复现（自建回放，:memory:）: 预置 `雪球,finance,disabled,0,web` → up(155→157) → 逆序 down → 实测输出：
  `雪球 after down: ('active', 1, 'web', ...) → 误恢复为启用? True`
- 活库现状: `SELECT COUNT(*) FROM crawler_sources WHERE notes LIKE '%DEV-0534%' AND notes NOT LIKE '%DEV-0533%' AND name NOT LIKE '%(搜狗)%'` = **13**（finance5+tech5+startup3，与 157 头注吻合）；这 13 行 157 前是否全部启用无从回溯（157 up 注释断言「仍处于启用态」，owner 2026-12-09 裁决语境下可信），故**当前无实害**，属 down 的 best-effort 边界未在文件头如实声明的潜在不对称。另外 up 第 2)段（只补 media_kind、不打 notes 标记）触碰的行 down 完全找不到（无标记即无回滚目标）。
- 仓库测试未覆盖此形态（`test_fr14_migration_down.py:115-132` 仅用 微步在线 单行）。

### F4（低·文档数字）FR14_DATA_HYGIENE.md:23「149 up / 11 down」与实际不符

- 复现: `ls backend/repository/migrations/*.sql | grep -vc _down` → **156**；`ls *_down.sql | wc -l` → **11**（046 + 151–160）。总数 `ls *.sql | wc -l` = 167，与 `scripts/generate_meta.py --check` 实测 `migrations: 167` 及本仓 `CLAUDE.md:102`「167 = 156 up + 11 down」相互印证。
- 判定: 文档「149」少 7，且与其所依附的仓内权威计数自相矛盾。down 数「1 down（046）→ 11 down」正确。

### F5（低·文档数字）「test_semantic_filter_gate.py … 24 passed」测不出 24

- 复现: `.venv/bin/python3 -m pytest backend/tests/test_semantic_filter_gate.py -q` → **12 passed**；文档「复跑命令」四文件全量集合 → **22 passed**；两种口径都不是 24。数字无法在 HEAD 复算成立（可能是提交时临时并入其它测试文件的计数）。

### F6（低·文档表述）§⑥「实测今日 94 ticks / 18 failed」的时间窗说法不实

- 复现（只读）: `SELECT date(started_at), COUNT(*), SUM(status='failed') FROM job_runs WHERE job_type='post_ingest_semantic_filter' GROUP BY 1 ORDER BY 1 DESC` →
  `2026-12-12|12|0, 2026-12-10|16|0, 2026-12-09|32|1, 2026-12-08|8|6, 2026-12-07|27|11`；**今日（12-13）0 ticks**，最后 tick `2026-12-12T23:45:21Z`。
- 7 天窗合计 95 ticks / 18 failed = 18.9%（文档 18/94=19.1% 系测量时点少一条 tick，可接受）；failed 构成精确吻合：`TimeoutError: job exceeded 1500s ×16` + `interrupted: 进程重启时 job 仍在 running ×2`。
- 判定: 数字本质成立，「今日」措辞不实（实为 7 日滚动窗，文档自己的复跑命令也是 `-7 day`）。另活库修复后尚无 meta_json 实证行（`recent_ok_with_meta=0`）——代码路径经核成立（`_runtime.py:128-130` → `finish_job_run` meta_json ≤2000 字符落账），属新代码未被活库重启执行的自然时滞，非缺陷。

### F7（低·运维陷阱无文档）手工 down 后 `schema_version` 不清理，下次 init_db 会静默跳过重放

- 复现（自建回放）: 全链 down 后 `SELECT version FROM schema_version` 仍含 `151_…`–`160_…`（脚本尾行输出 `schema_version still lists 151..160? True`）。runner 按 stem 跳过已记录版本（`backend/repository/db.py:428-430`），若对活库跑完 down 链后直接重启后端，154/158/159/160 删除的列不会被重建，业务 SQL 即报 `no such column`。
- 判定: 10 个 down 文件头与 FR14_DATA_HYGIENE.md §② 均未提示「回滚须同步 DELETE schema_version 相应行」。runner 本身无缺陷（`_down` 排除逻辑 `db.py:415` 实测正确，11 个 down 无一被 apply_migrations 执行）。

### F8（低·脚本潜在）fr14_data_hygiene.py 两处仅对「未来重跑」有害的隐患，当前活库无实害

- `scripts/fr14_data_hygiene.py:94`：`error_msg = error_msg || ' | FR-14处置: ' || ?`——SQLite 中 NULL || 任意 = NULL，若某行 error_msg 为 NULL，处置原因**静默丢失**（活库两条均非 NULL，实测无影响）。修法：`COALESCE(error_msg,'')`。
- `:25`：快照文件名硬编码 `fr14_aiscores_orphans_2026-12-13.csv`——若未来再现孤儿并 `--apply`，会**覆盖历史快照**（当前孤儿=0，重跑不写文件，无实害）。
- 已核实无问题的部分（正面结论）：重复 `--apply` 实测 0 变化（sandbox 三连跑输出一致）；`WHERE id=? AND resolved=0`（:94-95）保护已处置行不被覆盖（sandbox 将 id=1 翻转回 pending 重放后，id=319 的 error_msg 追加次数不变）；CSV 快照列 `id,hotspot_id,score,reason,scorer,scored_at,created_at` 与 `PRAGMA table_info(ai_scores)` 逐列一致，25,865 行 = 清理前孤儿数，恢复途径成立。

### 正面核查（无问题，列出以界定覆盖面）

- **154 逐列对照**: up 14 个 ADD COLUMN（gate_status…enrich_at）与 down 14 个 DROP COLUMN 机器 diff **完全一致**；down 先删两个引用索引再删列，顺序正确。158/159/160 同理逐文件互逆。
- **153 down vs 131**: DDL 与 `131_run_ledger.sql:39-50` 逐行 diff 仅差首部 1 空行，「逐字复制」声明成立。
- **152 down**: 如实声明纯数据 DELETE 不可逆、恢复靠 DEV-0500 快照、no-op 占位（`152_hotspot_url_dedup_down.sql:1-7`）。自建回放含重复 URL 数据重放 152 up：保留 quality_score 最高行（k2），down 无变化，再 up 幂等。
- **155 down 与 156 标记行的排除逻辑**: 存在且有效（`155_..._down.sql:19-20` `NOT LIKE '%DEV-0533: 恢复 JSON API 源%'`）。严格逆序回滚（156 down 先摘标记）时该排除会落空，但 155 down 从不触碰 kind/api_url，实测「安全内参」终态 `active/1/web/json + api_url 保留 + notes 摘净`——结果与 156 down 注释声明的设计意图（保留可用 JSON 源）一致，不视为缺陷。
- **schema 往返复原（强于仓库测试口径）**: 自建回放最终对比 tables / 非自动索引 / 触发器 / 视图 集合相等，`PRAGMA table_info` 全元组（列序+类型+默认值）相等，sqlite_master 三表 DDL 文本相等，全部 True。测试文件 `_state` 只比列名集合，本复核用更强口径重验通过。

## ② 独立复算关键数字 vs 文档记录

| 指标 | 文档记录（FR14_DATA_HYGIENE.md） | 本复核实测 | 判定 |
|---|---|---|---|
| 迁移文件数 | 149 up / 11 down（:23） | **156 up / 11 down**（167 总；generate_meta --check `migrations:167`；CLAUDE.md 同记 156+11） | **不符**（F4） |
| up→down→up 回归 | 0 fail + 快照复原 | 守卫 4 passed；自建回放含数据全维复原 True | **成立（口径更强）** |
| 154 列对照 | 14 增 14 删 | 机器 diff 14/14 一致 | 成立 |
| dead_letters 处置率 | 319/319 = 100%（§③） | 活库 `resolved` 分组 = 319/319，pending 0 | 成立 |
| 处置原因落法 | 原文保留 + 追加 | id=1/319 error_msg = 原文 + ` \| FR-14处置: …` | 成立 |
| 快照方向修正 | 「未处置 317」反了，实为 resolved=317/未处置 2 | 与脚本 reasons 键 {1,319} 及活库现状一致 | 成立 |
| ai_scores 孤儿 | 清理后余 10 行、孤儿 0（§⑤） | total=10，orphan=0 | 成立 |
| 快照 CSV | 3.0 MB / 25,865 行 | 3,000,133 B / 25,865 行；列 = 表列 | 成立 |
| 清理前基线 | 29,455 − 3,580 = 25,875 | 与 CSV 行数+余 10 行自洽 | 成立 |
| v1_signals | 9,305 行 / 最后写入 2026-12-02（§④） | 9,305 / `2026-12-02T09:22:40Z` | 成立 |
| tick 失败率 | 今日 94/18 = 19.1%（§⑥） | **今日 0 ticks**；7 日窗 95/18 = 18.9%；构成 Timeout×16 + interrupted×2 精确吻合 | 部分成立（数字近真，「今日」不实，F6） |
| 守卫测试数 | 24 passed（:86） | semantic 文件 12；四文件集合 22 | **不符**（F5） |
| budget_exhausted → meta_json | summary 透传落账可复算 | 代码路径核实（_runtime:128 + finish_job_run ≤2000 字符）；活库修复后暂无新 tick 实证（12-13 未跑） | 代码成立，live 未验证 |
| SQLite 版本 | 3.54（DROP COLUMN ≥3.35 已验） | 3.54.0 | 成立 |

## ③ 结论判定

1. **「151–160 down 与 up 语义真互逆（schema 面）」——成立。** 逐字/机器对照 + 带数据 :memory: 全链回放（表/索引/触发器/视图/列类型默认值序/DDL 文本六维相等）。152/155/156/157 的不可逆与 best-effort 声明与文件实况一致。
2. **「152 占位 down 如实声明不可逆」——成立。**
3. **「155 down 排除 156 标记行」——成立**（正向部分回滚场景有效；严格逆序全链回滚时该排除失效但结果仍符合 156 down 注释的设计意图，无实害）。
4. **「fr14_data_hygiene.py 幂等、快照可恢复、处置不覆盖已处置行」——成立**（sandbox 实测）；两处潜在隐患（NULL error_msg 吞原因、固定文件名覆盖历史快照）当前活库无实害，属观察池。
5. **「semantic_filter 分流后 errors>0→failed 契约仍覆盖真失败」——不成立。** 分流后 `errors` 无任何写入方；真失败（异常）路径经 collect.py except 吞为 `None` → job_runs 记 ok。契约代码健在但对本 job 已是死路径（F1）；文档 §⑥ 的表述需要修正，否则「failed 率可查询复算」验收口径会把真失败计成成功。
6. **文档数字与活库/复跑一致性——大部分成立、三处不符**（149 up、24 passed、「今日 94 ticks」），均为记录性问题而非行为性错误。
7. **无法判定项**: 「157 down 误恢复」是否在未来活库回滚场景造成实害，取决于那 13 行停用前的真实状态（库内无历史快照可比），本轮以潜在缺陷登记；修复上线后 semantic tick 真实 failed 率 <10% 亦无法判定（12-13 尚无新 tick）。

## 建议去向（不构成修改，仅按落点登记）

- F1: 并入 FR-14⑥ 既有验收的口径修正（文档措辞 + 或在 gate 内 catch DB 写异常计入 errors / 在 collect.py except 返回 `{"errors": 1}` 而非 None）——属「已声明不变量 × 已覆盖表面」缺口，证据充分，**通过四条准入测试**。
- F2/F7: 文档/down 头注补一行即可，落 FR-14②/⑥ 验收附属。
- F3/F8: 无当前实害、纯推测性未来场景 → 观察池。
- F4/F5/F6: 既有验收记录数字修正，不另立条目。
