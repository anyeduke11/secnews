# DEV_LOG 归档：DEV-0526 ~ DEV-0526

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-11 22:43 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0526] 2026-12-07 · v0.9.0 收口批 · 权威 PRD 数字纠偏 + `core_routers` 守卫逃逸修复 + 规则 11 留痕

- **类型**: 文档一致性（规则 1「禁止静默漂移」）+ 守卫口径修复；零生产代码变更、零端点/路由变更（CR-1 净增 0）。
- **背景**: 收口批复算 PRD 时发现两处**登记面失实**：① 权威 PRD 附录 B / §6.1 的架构数字停在 2026-12-02（Routers 93/73、Services 147、Migrations 146、gates 10、pytest 4,956、vitest 768/114），而 C-5 第二批（DEV-0520）已把实际值改为 81/71、149、150、9 —— 属规则 1 禁止的 spec 漂移；② PRD 前言声称「架构数字受 `generate_meta.py --check` 门禁」，但受管集合 `AGENTS_DOC_SOURCES`（`scripts/generate_meta.py:80-88`）为根 `AGENTS.md` / `CLAUDE.md` / 三个 scoped `AGENTS.md` / `README.md` / `PROJECT.md` + `docs/ARCHITECTURE.md`，**不含 PRD** —— 该门禁声称对 PRD 为假，正是漂移 5 天未被 CI 发现的根因。
- **内容**:
  1. **PRD 附录 B + §6.1 两表按 AST 反推值同步**：Routers/core_routers `93/73 → 81/71`、Services `147 → 149`、Migrations `146（编号至 149）→ 150（编号至 153）`（补 150 attention_events DROP FK / 151 quality_logs 归档主表 / 152 hotspot_url_dedup / 153 command_log 退役）、gates `10 → 9`、pytest `4,956 → 4,943`、vitest `768/114 → 845/117`；两处前言改为「**本 PRD 不在受管集合内，须人工随批同步**」+ 复跑命令。
  2. **守卫逃逸修复**：`_AGENTS_NUM` 正则要求 `core\s+routers?`（**空格**），故 `scripts/AGENTS.md:85` 的下划线写法 `68 core_routers` **完全不进校验**（真值 71；同仓 `backend/api/AGENTS.md:53` 写「71 个 core router」用空格 → 一直受管且正确）。改为 `71 core routers` 使该数字既正确又落入门禁。
  3. **规则 11 留痕**：新建 `docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-07.md`，登记收口批七项偏差（C-5 ≤60 **不成立** 68>60 / A-5 人工金标为 AI 替代口径 · non-other 80.9%<85% **部分成立** / CR-3 **无法判定** / `tech_stack` 非「整体」退场 / 410 垫片 sunset 待摘 / R0.2 owner 侧 / re-tag 数字回改）+ §1.3 守卫逃逸探针证据 + G-V 闭合证据链。
  4. **CI 与 job 耗时口径回改**（DEV-0525 遗留失实）：`gh run view --json jobs` 的 `jobs[]` **含** `startedAt/completedAt`（此前写「字段不存在」系 `--jq` 投影用错），实测 run `47765714514` 逐 job 耗时 = `backend` **1020s** / e2e-smoke 89s / frontend 71s / backend-core-only 29s / agent-engine 27s / weekly-m2-verify skipped —— `backend` 跑满 1020s 是「真实执行」的直接证据（对照 DEV-0522 修复前 0 秒即红）。同时如实登记 docs 批 run `47782261754` 被 `concurrency.cancel-in-progress` 取消（配置预期、非失败）。
  5. **取证自证**：本批工作树亲自复跑全量 pytest → **4943 passed / 5 skipped / 0 failed · 480.42s · exit 0**；并把 DEV-0520 中「本批工作树两次全量…1077.49s」的**执行方无法自证**表述改为「tip commit 亲跑 480.42s + CI backend job 1020s 为权威取证」（Rule 12）。
  6. **自我失误披露（Rule 12 fail loud）**：本窗口早先新增 DEV-0525 条目时，`Edit` 的 `new_string` **漏写被替换的 `## [DEV-0524]` 标题行**，导致 DEV-0524 条目标题被覆盖、正文并吞；随后 `split_devlog.py --keep 25` 按「28 条」口径正常切分（**脚本无责**，其解析数与 `grep -c "^## \[DEV-"` 当次一致），但 commit `589a244e` 的 DEV_LOG 已**不含 DEV-0524**（`DEV_LOG_INDEX.md` 同步缺行）。本批已从 `git show c46714b6:DEV_LOG.md` 取回该条目原文（26 行，含 F5 披露回改）重新插回，并补回本窗口对其类型行的 CR-1/CR-3 口径修订；插回后标题序列 0526 → 0525 → 0524 → 0523 完整。
     **后续纪律**：向 DEV_LOG 插新条目一律以「`old_string` = 既有标题行 + `new_string` 末尾原样重述该标题行」的写法操作，插完立即 `grep -c "^## \[DEV-"` 与预期条数比对。
- **关联文件**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（附录 B / §6.1）、`scripts/AGENTS.md`、`docs/audit/PRD_ALIGNMENT_AUDIT_2026-12-07.md`（新建）、`DEV_LOG.md`（DEV-0520/0525 回改）、`docs/CHANGELOG.md`、`reviews/B-R0.5-C5B2.md`。
- **验证**: `generate_meta.py --check` → **7/7 OK**（`{"jobs":56,"collectors":19,"routers":81,"services":149,"core_routers":71,"migrations":150,"mcp_tools":21}`）；探针复算 `_AGENTS_NUM.finditer('及 68 core_routers …')` → `[]`（逃逸证明）、`('及 71 core routers …')` → `[('71','core_routers')]`（受管证明）；**负例实证**：把该行临时改回 `68 core routers` 再跑 `--check` → **`MISMATCH: AGENTS.md 架构数字声明与代码反推值不一致: scripts/AGENTS.md: core_routers 68 vs 71`**（改前该值同样错却零告警），随后还原为 71 并复跑 `--check` OK —— 证明守卫**可失败且现已覆盖该行**；悬空引用体检：退役 6 路由文件名仅存于历史档案与 C-5 冻结清单，活的指令/运维文档 0 命中。
- **风险 / 后续**: ① 正则扩围 `core[_\s-]routers?` 是更彻底的修法，但需先验 `--fix` 回写不被 `ARCHITECTURE.md` L7 的 JSON 槽位 `"core_routers": 71` 误伤 —— 本批不改核心脚本（Rule 2/3），列为可选加固；② 是否把 PRD 纳入 `--check` 受管集合待 owner 裁决；③ PRD §6.2 前端表仍是 2026-11-19 快照（该处已有「不得作为验收基线」自注，本批未复跑组件计数）。
