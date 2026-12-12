# FR-13 空产出目录处置登记 · 恢复或退役 100%

- 日期：2026-12-13（v0.11.0 B5 / FR-13）
- 范围：`llm-wiki-2.0/` 四个产出目录 `digest/ sources/ summaries/ feed/`
- 口径：PRODUCT_DESIGN §5.3「死账处置规格」——空/停滞目录逐个登记「恢复或退役」，本文件即登记面；判定依据全部为当轮实测（命令与证据在各行内），不做推测。

## 判定表

| 目录 | 实测现状（2026-12-13） | 写入方 | 判定 | 依据 |
|---|---|---|---|---|
| `summaries/` | 21 个 `weekly-*.md`（另 1 个 `.gitkeep`），最新 `weekly-2026-W50.md`（frontmatter `generated_at: 2026-12-12T20:00:00Z` = 上海时周日 04:00） | `weekly_maintenance_job`（Sun 04:00，`job_registration.py:455-458`）链式调用 `scheduled_summary_job` → `summary_service.generate_weekly_summary` 写 `KNOWLEDGE_DIR/summaries` | **恢复（已活跃）** | 快照「停 W44」已被 W45–W50 连续产出推翻；W37–W44 历史空洞对应 v0.9.0 重构中断，留档案不补生成 |
| `feed/` | 5 个月档，最新 `2026-11.md` | `wiki_archiver_job`（每日 03:50，`job_registration.py:287-293`）→ `sink_cold_to_feed` 写 `feed/{yyyy-mm}.md` | **恢复（正常节奏）** | 30 天沉降周期下，2026-12 档须待 12 月条目满 30 天（约 2027-01）才出现；「停 2026-11」是设计节奏而非断链 |
| `digest/` | 空（仅 `.gitkeep`，2026-08-30 建目录以来零写入） | **无**——`digest_generator_job` 写 `digests` 表（`digest_service`→`digest_repo`），与 wiki 目录无关 | **退役** | 简报能力已由 `digests` 表 + `/` 资讯 feed 简报卡承接（v0.7.0 Briefing 模式删除裁决）；`backend/wiki_fs/paths.py` 无 DIGEST_DIR 常量，全仓 `grep wiki_root().*digest` 零命中 → 目录是死规划 |
| `sources/` | 空（仅 `.gitkeep`，零写入） | **无**——全仓无写该目录的代码路径 | **退役** | 原文留存的职责实际由 `items/*.md`（frontmatter source/url）+ `hotspots` 表承接；「sources/ 原文来源留存」是架构文档中的未兑现规划 |

## 处置动作

- 两个退役目录**保留磁盘目录与 `.gitkeep`，不物理删除**：wiki 根属 owner 数据域，B5 批次只做登记裁决；物理清理由 B6 收口或 owner 决定（无代码引用，删除零风险）。
- `docs/CLAUDE.md` / `AGENTS.md` 架构节中「sources/ 原文来源留存」「digest/ 每日简报归档」两处描述与本登记冲突，已在 DEV-0558 记录，待 B6 文档同步时按「历史规划，已退役」加注（不在本批静默改架构文档正文）。
- `learning_loop_snapshot`（FR-13 面板数据面）的 `output_dirs` 字段持续输出四目录文件数/最新文件，`digest`/`sources` 长期为 0 是**预期诚实状态**，不是面板故障信号。

## 复跑命令（审计）

```bash
for d in digest sources summaries feed; do \
  echo "$d: $(find llm-wiki-2.0/$d -type f ! -name '.gitkeep' | wc -l | tr -d ' ') files, newest=$(ls -t llm-wiki-2.0/$d 2>/dev/null | grep -v gitkeep | head -1)"; done
grep -n "scheduled_summary_job\|digest_generator\|wiki_archiver" backend/scheduler/job_registration.py
```
