# DEV_LOG 归档：DEV-0560 ~ DEV-0560

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-17 15:49 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0560] 2026-12-13 · feat(v0.11.0 B5): FR-14 工程债与数据卫生 — S110 治理入 CI + 迁移 down 补齐 + 活库卫生 + semantic_filter 预算

- **类型**: 批次实施（B5 FR-14，7 子项全落）
- **关联文件**: `ruff.toml`（S110 入 select、ignore 删除、scripts 豁免）；backend 45 文件 65 处 `# noqa: S110  # 原因`；`backend/repository/migrations/151~160_*_down.sql`（10 新）；`backend/tests/test_fr14_silent_pass.py`（新 3）/ `test_fr14_migration_down.py`（新 4）/ `test_fr14_readonly_guard.py`（新 3）；`backend/services/info_filter_gate.py` + `backend/scheduler/jobs/collect.py`（⑥）；`scripts/fr14_data_hygiene.py`（新）；`docs/v0.11.0/FR14_DATA_HYGIENE.md`（新）；`CLAUDE.md`/`docs/ARCHITECTURE.md`（migrations 157→167）
- **问题描述**: v0.11.0 FR-14 七子项——65 处立即 pass、156 up/1 down、kl_dead_letters、v1_signals、ai_scores 孤儿、semantic_filter 失败率、_now_iso。（R1 复核 F4 更正：原误记「149 up」，实测 001-160 缺 066-069 = 156 个 up 文件）
- **实现思路（含技术决策原因）**:
  1. **①S110**: 65 处逐条读上下文，全部为有意 fail-soft（SSE/审计/ROLLBACK 兜底/缓存写/停机收尾）→ 选「带原因标注」而非改日志（热路径加日志噪音负收益）；`# noqa: S110  # 原因` 落 except 行 + ruff select 纳入 S110 → **CI 即防回潮守卫**（规则 12），守卫测试只补 ruff 做不到的「noqa 必须带原因」与「配置回退防御」。RUF100 验证：S110 不入 select 时 65 noqa 全判 unused → 必须成对改配置。
  2. **②down**: 命名 `*_down.sql` 走 runner 既有排除规约（db.py:415，先例 046）；schema 类真实可逆（sqlite 3.54 DROP COLUMN 实测 OK），数据类按 notes 标记尽力回滚且 152 不可逆处如实注明；回归 = 空库全链 up→逆序 down→再 up 快照复原 + 152 三行去重语义 + 155/156/157 链标记摘净。预检断言先写错（fresh 库 command_log 已被 153 DROP）→ 修正为「153 down 重建→再 up 又删」闭环。
  3. **③⑤活库**: 快照数字复跑推翻两处旧记录——dead_letters「未处置 317」实为**已处置 317/未处置 2**（方向反）；ai_scores 29,455 → 25,865（152 已消 3,580）且孤儿全部为 `kl-` 前缀旧 id 方案遗存（三域 0 命中），当前写方已改产 ULID。处置=标注原因+退役（error_msg 追加不覆盖）、孤儿=CSV 快照 3.0MB→DELETE→0。幂等脚本 `scripts/fr14_data_hygiene.py`。
  4. **④⑦守卫**: v1_signals 唯一活写点 = C05 R01 evidence commit 链（白名单），scheduler/collectors 零写；_now_iso 口径=生产代码（现 0），tests fixture 辅助不属工具函数重复口径。
  5. **⑥semantic_filter**: 20.6% 快照与今日 job_runs 口径 18/94=19.1% 吻合（97 ticks≈94）；失败 16/18 为 **1500s 看门狗超时**（串行 50 条×90s 慢响应）非 LLM 报错 → tick 自预算 1200s 温和收尾（复用「不打标下轮重扫」既有自愈）+ fail-open 计数移出 errors（P1-3 errors 契约留给真失败，R1 期降级每 tick 必红淹没有效信号；llm_usage_log D2 契约保可见）+ job 透传 summary 落 meta_json。llm_usage_log 调用口径 36.7% 属 R1 供应面归 FR-2，双口径拆分登记。
- **核心变更**: 见关联文件；backend 生产逻辑改动仅 info_filter_gate/collect 两文件（⑥），其余全为注释行/新增文件。
- **测试验证（命令 + 实测数字）**:
  ```
  $ ruff check backend --select S110 -q            # 处置前 65 → 处置后 exit 0
  $ ruff check backend/ scripts/                   # exit 0（RUF100 无 unused noqa）
  $ pytest backend/tests/test_fr14_silent_pass.py -q        # 3 passed
  $ pytest backend/tests/test_fr14_migration_down.py -q     # 4 passed
  $ pytest backend/tests/test_fr14_readonly_guard.py -q     # 3 passed
  $ pytest backend/tests/test_semantic_filter_gate.py -q   # 单文件 13 passed（含复核回改的 errors 用例；四文件集 23——R1-F5 更正原「24」）
  $ python3 scripts/fr14_data_hygiene.py --apply   # 孤儿 25865→0（快照 3.0MB）；dead_letters 319/319=100%
  $ pytest backend/tests/ -q                        # 全量终基线 5,228 passed / 5 skipped（578.60s，+16=FR-14 11 + FR-18 5，零倒退）
  ```
- **潜在风险**: ① 65 处 noqa 依赖 ruff select 生效——ruff.toml 若被回退 S110，RUF100 会反向报错（守卫 test_s110_enabled_in_ruff_config 已钉）；② tick 预算 1200s 下 R1 长期持续时每 tick 判别量下降（24h 窗口 48 ticks 容量足够，无丢失面）；③ 数据操作对活库，快照 CSV 在 backups/（gitignore 域），恢复 = 导入快照；④ semantic_filter 修复后的失败率 <10% 终验需修复后运行数据 → 两层制留 B6 观察窗复跑（复跑命令在 FR14_DATA_HYGIENE.md）。
