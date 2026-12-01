---
date: 2026-12-02
type: prd-alignment-audit
subject: docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md
decision: v0.9.0 立项（分期由 F0~F5 改为 V1~V5）
supersedes: docs/archived/V0.8.6_PRD_NINE_CHAPTER_2026-09-15.md（物理拆分产物）
---

# PRD 对齐审计留痕：2026-12-02 v0.9.0 立项改写

> AGENTS.md「单一权威 PRD 维护纪律」要求的留痕文件。**裁决依据** =
> [第一性原理审计报告](PRD_FIRST_PRINCIPLES_AUDIT_2026-12-02.md)（deep-audit 五框架，HEAD `a634596`）；
> **断言复核** = [`reviews/A-2026-12-02-断言复核.md`](../../reviews/A-2026-12-02-断言复核.md)（A1~A5 全「成立」）+ **F5 批次复核** [`reviews/B-PRD-2026-12-02.md`](../../reviews/B-PRD-2026-12-02.md)（P3 不成立 / 余 4 条成立含收窄，修正已吸收）；
> **被改文档** = [`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`](../HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md)。
> 本留痕不复述审计结论，只登记「改了什么 / 为什么 / 冲突如何处置 / 未决项」。

## 1. 变更范围（一次性批次，未触碰业务代码）

| 类别 | 变更 | 触发理由 |
|---|---|---|
| 目标口径 | 由「四菜单壳 + 九对象 + G1~G5」改为 **K1 知识转化率 / K2 有回执的行动 / K3 可观测的学习回路** 三内核，G1~G5 降为派生目标 | 第一性原理拆解：owner 要的结果只需三件承重物，分期必须沿内核闭合排序而非沿壳排序 |
| 事实基线 | §2.2/§2.3/§3.1/§3.6/附录 B 全部以 `sqlite3 -readonly backend/hotspot.db` 复跑重写，每个数字附复跑命令 | 原基线（Material 6 / Signal 5 / Run 0）与实测（9,208 / 9,200 / 4）失真 3 个数量级 |
| 免责条款 | 撤销「本轮未复证，不能当作当前生产事实」blanket 免责 | 权威文档同时携带不可信数字与免责条款 = 没有基线 |
| 分期 | **F0~F5 作废 → V1~V5**，每行给可数退出条件；原 F 期任务以「来源」列映射保留 | F 期三条硬伤：研究/执行闭环混序、退出条件建在应降级本体上、执行器默认只读与全放开裁决冲突 |
| 本体收敛 | 新增**四轴裁决**：`hotspots` / `intel_items` / `v1_knowledge` / `llm-wiki-2.0/*.md` 为四轴真源；`v1_materials`/`v1_signals`/`v1_evidence_receipts` 降为只读投影或停写 | 双本体并行自动运行且互不相通，2.8 万行对飞轮无贡献却污染全部 KPI 分母 |
| 文件结构 | PRD 803 行 → 620 行；尾部叠加的 v0.8.6 九章版移入 `docs/archived/` | 「唯一权威 PRD」文件内物理叠加两份文档，检索必得双结论 |
| 架构数字 | §6.1 对齐当前权威口径 94r / 73 core / 151 s / 53 jobs / 4,928 passed；§6.2 前端如实标注为未复跑快照 | 与 `generate_meta.py --check` 实测值不符（Rule 12） |

## 2. 冲突处置（Rule 7：显式记录，不折中）

| 冲突 | 旧条款 | 现行 | 处置 |
|---|---|---|---|
| C-1 写边界 | §5.1「workspace 外写 = 不做」 | **B1 目录 allowlist**（集合内读写无限制，集合外拒绝） | 旧条款**推翻**，PRD 内就地标注 + `docs/v0.9.0/V0.9.0_PI_SCOPE.md` §1 为唯一权威 |
| C-2 安全继承 | 「八条底线与四层防线全继承」 | owner 2026-12-02 裁决全放开（引擎获写/执行能力） | 旧条款**作废**，由 B1~B4 四契约替代；`shell=True` / 交互式输入 / 凭据传递三条禁令**继续有效** |
| C-3 壳数量 | 四菜单壳纪律（每菜单 ≤2 区块） | NAV3 三菜单（2026-12-01 R4） | 历史叙述保留于阅读前提，加删除线 + 指向文首状态行 |
| C-4 数字抖动 | 正文 10,232 vs 附录 B 10,238 | 同日不同时点快照 | **不回改正文**，在附录 B 加 ±10 行采集漂移说明 |

## 3. 未决项与验证缺口（如实登记）

1. `AGENT_ENGINE_ALLOWED_PATHS` 首发目录清单**待 owner 确认**（提议 `workspace/` + `llm-wiki-2.0/` + `backend/config/*_skills/`）。
2. `hotspots` 10,232/10,238 少于旧记 14,503 的**原因未归因**，PRD 内保持「未证实项」表述，列为 V3-4 任务，不下结论。
3. §6.2 前端数值未复跑（本批为文档改动，未启动前端测试）；已标注禁止作验收基线。
4. `grep -n "未经本轮复证"` 命中 1 处 = 新写作废声明中对旧口径的**引述**，非残留免责条款。
5. ~~本批 F5 独立复核待产出~~ → **已闭环**：`reviews/B-PRD-2026-12-02.md` 结论 **P1 成立 / P2 成立但范围须收窄 / P3 不成立 / P4 成立但措辞与结构须修正 / P5 成立但须加限定语**，五条修正要求已全部回改进 PRD（11 处 Edit：§0 状态头、§1 K1/K3 行、§2.2 两处、§3.6 #1/#1b/#2 + 附列 finding + 判定纪律、§4 V1、§7 R10/R11、附录 A 复核登记）。其中 **P3 为本批唯一被推翻的事实断言**（详见 DEV-0460「F5 复核处置」段），复核后 `generate_meta.py --check` 复跑仍 exit 0。

## 4. 门禁结果

```
python3 scripts/generate_meta.py --check   → exit 0
  {"jobs": 53, "collectors": 19, "routers": 94, "services": 151, "core_routers": 73}
  OK: AGENTS.md 数字一致性校验通过 (7/7 文档) / 版本一致性校验通过
python3 scripts/harness_analyze.py --check → exit 0, errors=0 / warnings=5（全部 baseline waived）
.venv/bin/ruff check backend/              → All checks passed
```

纯文档改动，未重跑 pytest / vitest；测试基线沿用 v0.8.12 B4 终态（4,928 passed / 5 skipped、vitest 见 `docs/CHANGELOG.md`）。
