# 任务书：v0.11.0 B6 文档收口三件（Claude Code 执行）

> 派发人：Codex（主线）。执行者：Claude Code 无上下文实例。产出后由 Codex 做独立复核。
> 仓库：`/Users/duke/Documents/hotspot`（本文件所在仓库根）

## 背景（只读事实，不要凭记忆改）

- 当前版本 v0.11.0「知行合一」，B0–B5 代码面收口，B6 发布收口进行中。
- 唯一活跃进度面板：`docs/v0.11.0/PROGRESS.md`；根 `PROGRESS.md` 头部仍写「v0.9.0 进行中」，已过期。
- spec 验收首跑不通过：`reviews/v0.11.0-spec-acceptance.md`（阻断集中在 owner 动作与观察窗）。
- 定期检查欠账：`CHECK_LOG.md` 最后一条为 `[CHECK-0006]`（2026-09-15），已远超 40 轮阈值。
- 当前最大编号：DEV-0567、CHECK-0006。`DEV_LOG.md` 只保留最近 14 条，超 14 条须拆分。

## 交付物（三个文件，缺一不可）

### D1 根 `PROGRESS.md` 头部对齐 v0.11.0
- 只改文件头部「当前阶段」相关段（文件前 12 行内）与「下一步」指向，不重写历史索引表、不动既有活跃段正文。
- 新头部须包含：当前版本 v0.11.0、阶段 = B6 发布收口（🟡）、后端/前端门禁基线数字（5,238 passed / 5 skipped · 931 passed · tsc 0）、
  一句「唯一活跃面板见 `docs/v0.11.0/PROGRESS.md`」，以及 spec 验收不通过的现状与指针。
- 必须删除「**v0.9.0 进行中**」这类过期声明（可保留在历史段落里，只要不在头部作为现状）。

### D2 `CHECK_LOG.md` 追加 `[CHECK-0007]`
- 严格按根 `AGENTS.md` §2.2 模板：时间 / 对话轮次 / 检查范围 / 五维度表（a 历史问题重复性、b 功能目标达成度、c 功能变更追踪、d 操作合规性、e 资料引用验证）/ 发现问题（带 P0-P2 级别与关联 DEV 号）/ 改进建议 / 后续行动。
- 检查范围写 `DEV-0554 ~ DEV-0567`（14 条），逐条从 `DEV_LOG.md` 原文核对，不许编造。
- 每个维度结论必须给证据锚点（`文件:行号` 或实际命令 + 输出摘要）。至少给出 3 条具体发现，其中至少 1 条是本轮新发现（不得全部复述已知观察池）。
- 时间用 `date '+%Y-%m-%d %H:%M'` 实测值。

### D3 `DEV_LOG.md` 追加 `DEV-0568`
- 编号 = DEV-0568（当前最大 0567 + 1），按 `AGENTS.md` §1.1 模板全字段：
  时间 / 类型（配置变更）/ 关联文件 / 问题描述 / 实现思路 / 核心变更 / 测试验证（**实测命令 + 数字**）/ 潜在风险。
- 若追加后 `grep -c '^## \[DEV-'` 结果为 15（超过文件头声明上限 14），
  必须运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 14`，
  并核对其输出与 `DEV_LOG.md` 头部指针是否一致；`DEV_LOG_INDEX.md` 若被脚本刷新属正常。

## 验收（可数断言，动手前已定）

① `git status --porcelain` 只含以下文件：`PROGRESS.md`、`CHECK_LOG.md`、`DEV_LOG.md`，
   外加 split 脚本可能产生的 `DEV_LOG_INDEX.md` 与 `docs/devlog/archive-*.md`；出现任何 `backend/`、`frontend/`、`scripts/*.py` 改动即失败。
② `grep -c '^## \[CHECK-' CHECK_LOG.md` = 7；`grep -c '^## \[DEV-' DEV_LOG.md` = 14（拆分后）。
③ `sed -n '1,12p' PROGRESS.md` 含 `v0.11.0`，且不含 `v0.9.0 进行中`。
④ CHECK-0007 五维度表 5 行齐全，`grep -c '\[P[012]\]' CHECK_LOG.md` 相对原文净增 ≥3。
⑤ 全仓代码零改动：`git diff --name-only | grep -E '^(backend|frontend)/'` 输出为空。
⑥ 所有引用的数字（门禁、活库计数）要么来自你本轮实跑命令，要么标注来源文件:行号；不得两者皆无。

## 边界（触限即停，写 `reviews/dispatch/BLOCKED.md` 说明，不要自行扩大）

- 只读活库：`sqlite3 -readonly backend/hotspot.db`；严禁任何写库、迁移、`--apply` 类命令。
- 允许跑：`git status/diff/log`、`grep/rg`、`sed/awk`、`wc`、`sqlite3 -readonly`、`python3 -m pytest -q -k <小集>`（单次 ≤120s，可不跑）。
- 单次全量 pytest（约 8 分钟）**不要跑**；用 `docs/v0.11.0/PROGRESS.md` 与 `HANDOFF.md` 的记录值并注明来源。
- 不 commit、不 push、不建分支、不改 `.github/`、不改 `CLAUDE.md`/`AGENTS.md` 规则块、不碰 `docs/v0.11.0/` 下既有文件。
- 预算：≤40 分钟、≤60 次工具调用。触限即停并写 BLOCKED。

## 不要（明确禁止）

- 不要修改任何测试断言、不要新增 `.skip`/`xfail`。
- 不要为了让数字好看而改写历史条目、不要删除既有 CHECK/DEV 记录。
- 不要在 `DEV_LOG.md` 里插到中间：新条目只追加在第一条记录之前（保持时间倒序）或用脚本拆分，禁止用「下一条标题」做 old_string 锚点插入（已知会吞标题）。
- 不要声称「已验证」未实际运行的命令。
