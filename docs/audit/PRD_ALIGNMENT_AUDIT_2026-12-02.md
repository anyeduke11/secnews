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

---

## 5. §V9-B2 追加（2026-12-02 晚）：前端重构裁决 — NAV3 反转为 NAV4 + V9 侧栏壳

依据附件 `docs/SENTINEL_V9_产品设计PRD_实现版.md` 与 `docs/sentinel-v9-linked-demo.zip`，owner 通过两轮 AskUserQuestion 锁定六项裁决（详见 DEV-0470）：NAV4 四菜单 / 分批增量改造 / V9 暖纸+lime 基调 / 改写默认亮色 `:root` / 全量迁移 V9 232px 暗色侧栏（demo 桌面层叠生效值）/ PRD 与 demo 自冲突以 demo 为准（口径 = 桌面视口实际渲染的层叠结果，非最早声明）。

**与既有裁决的冲突处置（Rule 7：取更新者，显式记录不折中）**：

| 冲突项 | 被推翻的条款 | 现行口径 |
|--------|--------------|----------|
| 一级菜单数 | 2026-12-01 R4（DEV-0445）NAV3 三菜单 | **NAV4 四菜单**（`/` `/work` `/knowledge` `/settings`），第 5 个入口需 owner 再裁决 |
| 壳形态 | 2026-09-10 壳统一「左侧 AppNav 物理删除不得复活、顶部 3-tab」 | **V9 左侧栏为唯一导航**（232px 暗色侧栏 + 60px sticky topbar + 内容 max-width 1240px = demo `index.html` 在 1440px 下的**层叠生效**档；L54–L56 后置顶层 refinement + L57 独立 `@media` 顶掉 L8/L9/L10 的 236px/72px/1500px 死声明）；仍禁止第二套导航 |
| 二级导航 | bandnav 独立版面条（≤10 chip，可收起，偏好键 `bandnav-collapsed`） | **bandnav 整体退役**，二级项改为主列 topbar 之下的 V9 tab 语言条 `.sn-subtabs`（demo 侧栏 `index.html` L64-73 实测仅 4 个一级 `.navitem`、无二级项 —— 原「并入侧栏 `.sn-subnav`」工程判断已证伪反转）；`BANDNAV_DEFS` 重命名 `SUBNAV_DEFS` 复用（3/3/5/2 = 13 条）；折叠偏好为**功能删除**（fail loud） |
| 管道心跳 | `.pressbar` 全站通栏常驻 | 侧栏底部 `.sn-system-card`；`PipeBar` 组件与 5 项指标不变 |
| 内容宽度 | `--shell-w: 1580px` / `max-w-[1580px]` | **1240px**（demo **层叠生效**值 `.content{max-width:1240px}` —— L55 顶层 refinement 顶掉 L10 基础档 `1500px`）：`tokens.css --shell-w` 为唯一源，由 `PageLayout` 以 `max-w-[var(--shell-w)]` 消费（此前 `--shell-w` 声明但零消费者，属死配置）。〔二次更正：本批曾按「L9/L10 桌面基础档」改判 1500px，根因是主会话 python 解析器 `@media` 花括号栈 pop 缺陷导致 stale 档位泄漏，把 L55 误读为手机档；权威层叠复算后回到 1240px〕页面内层容器 `sentinel.css:65 .layout` / `:257 .endnote` 已改为 `var(--shell-w)` 同源；`pages.css:14 .ed-wrap` 仍硬编码 1240px，**有意偏离**（编辑部域故意不与壳宽耦合），留待 V9-B5 判定 |

**守卫漂移风险**：`frontend/src/routes/__tests__/nav4_shell.test.tsx` 原锁定 NAV3 口径（`not.toMatch(/layer: 'knowledge',/)`、`not.toMatch(/\n  knowledge: \[/)`、chips ≤10、`.masthead`/`.bandnav`/`.pressbar` markup、`max-w-[1580px]`）。本批与壳代码**同批**反转为 NAV4 + 侧栏选择器，未做静默漂移；反转理由记录于 DEV-0470。

**保留不动**：路由树（`/action` `/deep` `/report` `/cases` `/judge` 等直达与重定向）、`menuOf()` 路径前缀覆盖集合（仅 `/knowledge` 系列归属由 work → knowledge）、真实 API 接线（demo 仅作视觉/IA 参考，禁止 mock 顶替）、四态主题意图链。

**未闭合项（如实披露）**：本 app 首屏浏览器视觉验证仍未完成（浏览器通道 `Browser guest is not ready.`），B1 令牌生效仅以 `curl -s http://127.0.0.1:8898/src/tokens/tokens.css` 取证；V9-B3~B6（四页内容迁移 + 附件未覆盖功能扩展）待后续批次。
