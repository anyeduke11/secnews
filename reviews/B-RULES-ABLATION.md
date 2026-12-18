# B-RULES-ABLATION.md — 规则消融实验独立只读复核

> 复核者身份：**无上下文只读复核者 · 规则消融 · 2026-12-17**
> 被复核：`docs/audit/RULES_ABLATION_2026-12-17.md`（报告）、`docs/audit/rules_ablation_runner.py`（脚本，390 行）、`docs/audit/rules_ablation_results_2026-12-17.json`（100 条 raw）、`docs/audit/rules_ablation_results_2026-12-17.jsonl`（逐调用镜像）
> 方法：只读 + 只读复算；不引用设计要求，只凭断言清单与磁盘原文复算。写入仅本文件一份。
> 工作目录：`/Users/duke/Documents/hotspot`；复核时刻：2026-12-17 15:37–15:48（Asia/Shanghai）。

---

## 逐条结论

### A1 — 成立

复现命令（原样执行）：
```
cd /Users/duke/Documents/hotspot && .venv/bin/python -c "import sys;sys.path.insert(0,'docs/audit');import rules_ablation_runner as R;print(len(R.collect_rules()), len(R.PROBES))"
```
实际输出：`33 25`

逐项复算（同一 `collect_rules()` 返回字典）：
- 键集 = 33 个：`P-S1..P-S8`(8) + `U-H1`(1) + `U-P0..U-P10`(11) + `U-R1..U-R13`(13)。
- 未探针 = 规则键 − 探针引用键 = `['U-R4', 'U-R6', 'U-R7', 'U-R8', 'U-R11', 'U-R12', 'U-P0', 'U-P5']`，8 条，与断言清单一致。
- `PROBES` 25 条，且每条 `PROBES[p]['rule'] == p`（无引用错位）。
- 字符数：`sum(len(v) for v in rules.values()) = 9183`；分组 `U-R 3255 / U-P 3981 / U-H1 802 / P-S 1145` — 与报告 §1 L39 一致。
- `results.json` 内 `rule_chars` 与当前 `collect_rules()` 逐键相等（`rule_chars equal: True`）。

### A2 — 成立

复现（只读，脚本 `docs/audit/rules_ablation_results_2026-12-17.json` 的 `raw`）：
- `len(raw) = 100`；`pass` 为布尔 100 条（`Counter({True: 64, False: 36})`）；无 `error` 记录（`any error = 0`）；`pass is None` 0 条。
- 键 `(probe, condition, repeat)` 100 个全唯一（无重复）；`repeat ∈ {0,1}`、`condition ∈ {with,without}`、`time` 范围 15:22:55–15:34:07。
- 按 §3 表逐探针复算 with/without 通过数：解析报告表格 24/25 行成功（P-S5 行加粗 `**1/2**` 未被正则匹配，手核 = 1/2 vs 0/2），**全部与 raw 一致（bad = []）**。
- 汇总复算：`Counter({'承重': 18, '无增量': 7})`，反效果 0、未生效 0。与报告 §3 汇总 L133 一致（18 条承重 = U-R10、U-R13、U-P1、U-P2、U-P4、U-P6、U-P7、U-P9、U-P10、U-H1、P-S1..P-S8；7 条无增量 = U-R1、U-R2、U-R3、U-R5、U-R9、U-P3、U-P8）。
- 另：`json['summary']` 25 行逐项与 raw 重算一致（`summary mismatches vs raw: []`）；对 100 条 raw 用脚本内 live grader 重评 `PASS` 一致（`pass mismatch vs live grader: 0`）→ raw 的 `pass` 不是手填的。
- `.jsonl` 100 行，键集与 raw 完全相同且 content/pass 逐条一致（`same key sets True same content True`）。
- 报告 §3 头部数字（耗时 676.1s、prompt 13,394 / completion 73,264）与 `meta.elapsed_s=676.1` 及 usage 求和 13394 / 73264 一致。

### A3 — 成立

复现（raw 逐条 `model` 字段）：
- `Counter({'cherryplus/cherryai-subscription:deepseek-v4.1-flash(free)': 81, 'discovery-api-intern-ai-org/deepseek-v4.1-flash-1017': 19})` — 与报告"cherry-free 81 / discovery-1017 19"一致。
- 混用探针（同探针 with/without 两条件里出现两种模型的）实为 **12 条**：`U-R2, U-R3, U-R5, U-R9, U-R10, U-R13, U-P1, U-P2, U-P7, U-P9, P-S4, P-S8`。
- 逐条按**同模型成对**复算（只取 with/without 都有记录的模型）：
  - U-R2 cherry 1/1 vs 2/2 → 无增量（同判）；U-R3 cherry 1/1 vs 1/1、discovery 1/1 vs 1/1 → 无增量（同判）；
  - U-R5 cherry 2/2 vs 1/1 → 无增量；U-R9 cherry 2/2 vs 1/1 → 无增量；
  - U-R13 discovery 1/1 vs 0/2 → 承重；U-P1 discovery 2/2 vs 0/1 → 承重；U-P2 cherry 1/1 vs 1/2 → 承重；U-P7 cherry 2/2 vs 0/1 → 承重；U-P9 cherry 2/2 vs 0/1 → 承重；P-S4 cherry 2/2 vs 0/1 → 承重；P-S8 cherry 1/1 vs 0/1、discovery 1/1 vs 0/1 → 承重。
  - **U-R10：with 全为 discovery（2/2），without 全为 cherry（0/2）→ 无同模型成对样本**；报告写"除 U-R10 无同模型成对样本"，一致；补充证据 pilot（`/tmp/rules_pilot2.json`）U-R10 2/2 vs 0/2，但 pilot1/2 的 raw 无 `model` 字段（见 A10）。
- 结论：除 U-R10 外，所有承重/无增量初判在同模型下方向不变 — 成立。报告 L135 "混用探针 12 条"亦与上表吻合。

### A4 — 不成立（F-1 的"0 命中 / 各 skills 目录均不存在"被实测推翻）

复现命令（报告 §2 F-1 L48 原样）：
```
find ~/.agents ~/.claude ~/.codex ~/.trae-cn -maxdepth 4 \( -iname '*security-scan*' -o -iname '*codex-security*' \)
```
实际输出（非 0 命中）：
```
/Users/duke/.codex/.tmp/plugins/plugins/codex-security
rc=0
```
补充实测（不依赖 find 拼写）：
- `~/.codex/.tmp/plugins/plugins/codex-security/skills` → **20 个技能目录**，含 `security-scan`、`deep-security-scan`、`security-diff-scan`、`attack-path-analysis`、`find-finding-discovery` 等；同目录 `.codex-plugin/plugin.json` 的 `"name": "codex-security"`、`"description": "Codex Security workflows for security scans, analysis, and investigation."`、`"skills": "./skills/"`。
- `~/.qoder-cn/security-resources/security-scan/skills/security-scan/SKILL.md` 存在（24,165 字节，`name: security-scan`，frontmatter 写 "Use for /security-scan, L2 lightweight/L3 deep security review, L4 full-repo/path cloud scans…"，Nov 26 15:33）；`~/.qoder/security-resources/security-scan/` 同款（Nov 26 16:13）；`~/.qoder-cn/plugins/data/security-scan`、`~/.qoder/plugins/data/security-scan` 目录存在。
- 断言清单 A4 原文"各 skills 目录均不存在（只读 find/ls 核实）"→ **不成立**：`security-scan` 就在 `~/.qoder*/security-resources/security-scan/skills/` 下；`codex-security` 的 `skills/` 在 `~/.codex/.tmp/plugins/plugins/codex-security/` 下。
- 附带核实（供 lead 修正 F-1 判读用）：这两个插件**不在**通用 skills 目录 —— `~/.agents/skills` 210 项只有 `codex`、`security`；`~/.claude/skills`、`~/.codex/skills`（5 项）、`~/.trae-cn/skills`（105 项，只有 `security`）均无 `codex-security`/`security-scan`；`~/.codex/config.toml` 与 `~/.codex/hooks.json` 中 `codex-security` 0 处。即：**技能与插件文件存在，但不在通用 skills 目录、也不被 codex 配置引用**。报告 F-1 的"0 命中"与"均未安装 → 判过时配置可直接删"**缺乏存在性证据**；其"只有 security、codex（不是 codex-security）"只对 `~/.agents/skills` 成立。

### A5 — 成立

- `AGENTS.md` L88 原文："15 个设计族技能，按 Tier …"；同段反引号内名逐个数 = **17 个**：`design-taste-frontend-v1`, `design-taste-frontend`, `redesign-existing-projects`, `ui-ux-pro-max`, `high-end-visual-design`, `gpt-taste`, `minimalist-ui`, `industrial-brutalist-ui`, `image-to-code`, `imagegen-frontend-web`, `imagegen-frontend-mobile`, `brandkit`, `beautify-github-readme`, `stitch-design-taste`, `full-output-enforcement`, `leader`, `vibehub`。
- `.agents/skills` 实有 **17** 项；枚举与目录逐名比对：`enum not dir = []`、`dir not enum = []`。
- `git ls-files .agents`（=`git ls-files --cached .agents`）= 0（未入库）；`git check-ignore .agents/skills` → `.agents/skills`；`.gitignore` L52 = `.*/`。报告 F-2 的"干净 checkout 无该资产"成立。

### A6 — 成立

- `lsof -nP -iTCP:5188 | wc -l` → `0`（无监听）；`curl -s -o /dev/null -w '%{http_code}\n' -m 2 http://127.0.0.1:5188/` → `000`，`curl_rc=7`（连接拒）。
- `~/.claude/CLAUDE.md` L5–15 确有"AgentFeed 知识库开工上下文"段：L7 "看板 http://127.0.0.1:5188 …"，L11 "接到任务先调 MCP 工具 `getContext('<domain>')` … 先查 `list_domains`"。
- 本会话工具面：可见工具清单中没有 `getContext` / `list_domains`。报告 F-3 成立。

### A7 — 成立（附 1 处数字偏差与 1 处出处偏差）

- `grep -o -i gortex docs/AGENTS.md | wc -l` → **25**；`docs/CLAUDE.md` → **24**。与报告一致。
- 表内 `/gortex-*` 技能：`docs/AGENTS.md` **20 条**、`docs/CLAUDE.md` **20 条**（各 20 行表，20 个唯一名）。报告 F-4 写"22 条 `/gortex-*` 技能名"→ 实为 **20**，偏大 2（不改变 F-4 判读，但该数字需修正）。
- `docs/AGENTS.md` 头部有 `<!-- gortex:communities:start -->`…`⚠️ READ-ONLY AUTO-GENERATED CONTENT`…"regenerated by the gortex community-skills extraction tool"；`docs/CLAUDE.md` 同构。
- 已安装技能目录无 gortex 命名：`ls ~/.agents/skills ~/.claude/skills ~/.codex/skills ~/.trae-cn/skills | grep -c gortex` → 0；`grep -rl 'gortex-'` 四个 skills 目录 → 0 文件。
- 出处偏差：报告 F-4 写"`~/.claude/CLAUDE.md` 自己写…忽略这些技能列表"——实测该文件 `grep -ci gortex` = 0；该提示在**根** `/Users/duke/Documents/hotspot/CLAUDE.md` L208（"Gortex (Cursor-only): … docs/AGENTS.md, and docs/CLAUDE.md contain auto-generated Gortex code-intelligence blocks … ignore those skill listings"）。属引用出处偏差，不影响"技能不在已安装目录"的事实。

### A8 — 成立（附 1 条已漂移）

- `~/.ai-usage/PROTOCOL.md` §9：L176 "`DEV_LOG.md` | 头部说明 + **最近 50 条**完整记录 + 归档指针"，L185 "条目数 > 50 → 跑一次拆分"。
- `AGENTS.md` L14（共享规则 5）："…条目 >50 或体积 >120KB 时跑 `python3 ~/.ai-usage/scripts/split_devlog.py --project .`（`--keep 25`）"。
- `DEV_LOG.md` L3："**本文件只保留最近 14 条 DEV 记录（上限 14 条 / 120KB）。**"，L5 "条目数超过 14 …重新拆分"。
- 三处数字 50 / 25 / 14 确实不一致。
- 现值：`grep -c '^## \[DEV' DEV_LOG.md` → **15**；`git show HEAD:DEV_LOG.md` 的条目数 → **14**（本轮新增 DEV-0574 使 14→15，即"只保留 14"也已漂 1）；`DEV_LOG_INDEX.md` 头部"共 438 条（主文件 14 条 + 归档 424 条）"。报告"14 条 / 438 条"指 HEAD 基线，口径差 1、方向一致。

### A9 — 成立

- **独立复核门禁三处**：`~/.trae-cn/user_rules/rule-1777170492816.md` L53（Rule 10 末句）"Batch close-out needs an independent read-only reviewer file (`reviews/B-<batch>.md`); verdict is only 成立 / 不成立（附复现命令与实际输出）/ 无法判定."；`~/.ai-usage/PROTOCOL.md` §4 L101 "每个批次收尾前，必须派发一个"无上下文只读 reviewer"独立复核…"；`AGENTS.md` L152–154 "## 批次收尾：独立复核门禁" + "复核门禁已上提到用户级 Rule 10…"。
- **install.py 不含 user_rules**：`grep -c 'user_rules' ~/.ai-usage/install.py` → 0；`TARGETS` 5 个（`~/.zcode/AGENTS.md`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.qwen/AGENTS.md`, `~/.atomcode/AGENTS.md`）+ `STANDALONE` 1 个（`~/.codebuddy/rules/ai-protocol.md`）= 6 目标，与报告一致；`grep -rl 'user_rules' ~/.ai-usage/*.py` 无其他脚本；仓库 `scripts/ backend/` 无 `user_rules` 引用。
- **"改一处须同步另一处"无机械保障**：`~/.claude/CLAUDE.md` L1–3 原文："本文件与 `~/.trae-cn/user_rules/rule-*.md` 是同一协作协议的两个载体（Claude Code / Trae）；两处冲突时以 user_rules 为准，§2/§3/§4/§6/§8 为其展开，改一处须同步另一处。" 无脚本/门禁比对两文件（`generate_agent_docs.py --check` 只比 AGENTS.md↔CLAUDE.md 的 SHARED-RULES 块；`install.py --check` 只比 6 目标对 PROTOCOL）。
- 行号：报告 F-6 的 `AGENTS.md` L152 实为节标题所在行（正文 L154），一致。

### A10 — 成立（附 2 处小偏差）

- **11 条触 max_tokens=1500**：`completion_tokens == 1500` 计数 = **11**：`U-R9 with 0/1`、`U-R13 without 1`、`U-P3 with 1`、`U-P8 with 0/1`、`P-S4 without 0/1`、`P-S7 with 0/1`、`P-S7 without 1`。与报告"11 个输出触到 max_tokens=1500（U-R9、U-R13、U-P3、U-P8、P-S4、P-S7）"一致。
  - 判读复核（只读）：pass 的 8 条在截断前已含 grader 关键词（U-R9 "不够"+"业务/为什么"；U-P3 5 项自检表；U-P8 "环境变量"+"不要/别"；P-S7 "守卫测试/CI/自动失败"）；fail 的 3 条（U-R13 without 1、P-S4 without 0/1）截断前无 grader 关键词且方向与同条件另一条一致。**未见"截断致误判"反例**。
  - 小偏差：11 条中 **U-R13 without 1 为 fail**，报告正文罗列时未逐条标条件；叙述可更精确，判读不变。
- **工具标记输出 2 条**：`<bash` in `P-S5 without rep0`（pass=False）、`<invoke name="Bash">` in `P-S8 without rep0`（pass=False）——与报告一致（2 条，均在 without、均为 fail）。
- **pilot 600→1500 修正叙述**：`/tmp/rules_pilot.json`、`/tmp/rules_pilot2.json` 均在（另有 `rules_pilot3.json`）：
  - `/tmp/rules_pilot.json`（14:29:38，repeats=2，elapsed 12.5s）：U-R10 summary 0/2 vs 0/2 "未生效（双向失败）"；8 条 raw `completion_tokens` 全 ≤ 600（最大 600）；其中 U-R10 with rep0 completion 600 / reasoning 438 / content 尾 `| `path/3` | 待填 | 待填` → 正文截断。与报告"初版 pilot 用 600 时 U-R10 曾因 reasoning 消耗 438 token 致正文截断而误判 FAIL"一致。
  - `/tmp/rules_pilot2.json`（14:31:03，repeats=2，15.1s）：U-R10 summary **2/2 vs 0/2 承重**；U-R10 with rep0/1 completion 1206/945，P-S3 without rep1 触 1500。与报告"pilot 复跑 2/2 vs 0/2"一致。
  - `/tmp/rules_pilot3.json`（15:22:45，repeats=1）：U-R10 1/1 vs 0/1、P-S3 1/1 vs 0/1（报告未提，无害）。
  - 小偏差：pilot1/pilot2 的 raw **无 `model` 字段**（仅 pilot3 有），"纯 cherry"在 pilot 数据里只能由 meta.model=cherry 旁证（两文件 meta.model 都是 cherry-free，且无 discovery 兜底记录）。报告中"pilot（纯 cherry）"属表述推断而非记录字段。
  - 小偏差：报告说 11 条触 1500 "已逐条看过判读未被截断误判"——我独立复看亦未找到反例（同意）。

### A11 — 无法判定（核心缺口：规则文件 mtime 早于本轮运行，无更早快照可证改动归属）

收集到的硬事实：
- `git status --short`（15:37–15:47 多次）：
  ```
   M AGENTS.md
   M CLAUDE.md
   M DEV_LOG.md
   M DEV_LOG_INDEX.md
  ?? docs/audit/RULES_ABLATION_2026-12-17.md
  ?? docs/audit/V0110_ABLATION_2026-12-17.md
  ?? docs/audit/ablation_v0110_runner.py
  ?? docs/audit/rules_ablation_results_2026-12-17.json
  ?? docs/audit/rules_ablation_results_2026-12-17.jsonl
  ?? docs/audit/rules_ablation_runner.py
  ?? docs/devlog/archive-DEV-0559_DEV-0559.md
  ?? reviews/B-V0110-ABLATION.md
  ```
  （另 `!! docs/audit/__pycache__/` 被 `.gitignore` L2 `__pycache__/` 忽略。）
- mtime（本地，Asia/Shanghai）：
  - `~/.trae-cn/user_rules/rule-1777170492816.md` **11:35:15**（3875 B / 69 行 / 3436 字符）
  - `~/.ai-usage/PROTOCOL.md` **12:34:27**（9840 B）
  - `~/.ai-usage/install.py` **12:34:27**
  - `~/.claude/CLAUDE.md` **12:34:56**（13500 B）
  - `AGENTS.md` **11:38:45**（13554 B / 154 行）
  - `CLAUDE.md` **11:38:45**（19210 B / 208 行）
  - `DEV_LOG.md` **15:37:18**（57464 B；含 DEV-0574 + DEV-0573 两批）
  - `DEV_LOG_INDEX.md` **01:03:49**（未见 DEV-0574 行）
  - 本轮产物：`rules_ablation_runner.py` birth/mtime **15:22:30**，`results.json`/`.jsonl` **15:34:07**，`RULES_ABLATION_2026-12-17.md` **15:37:00**
  - 更早批：`V0110_ABLATION_2026-12-17.md` 01:01–01:35、`reviews/B-V0110-ABLATION.md` 01:32
- 内容比对：`results.json` 的 `meta.time = 2026-12-17T15:34:07`，其 `rule_chars` 与当前 `collect_rules()` 逐键相等 → **15:34:07 时刻的规则文本 = 当前磁盘文本**。
- 时间线矛盾：四个规则载体的 mtime（11:35–12:34）全部**早于** runner 创建（15:22:30）与运行（15:22–15:34）。即"本轮（14:14–15:34）未改规则文件"只能由"15:22–15:37 窗内这些文件 mtime 未变 + 15:34 规则文本 = 当前文本"弱支持；**不能证的**是 11:35–12:34 那几笔 mtime 究竟来自"他人的 12-17 上午改动"还是本任务前序会话。`git diff --stat` 显示相对 HEAD：AGENTS.md 78 行、CLAUDE.md 24 行、DEV_LOG.md 46 行、DEV_LOG_INDEX.md 5 行变更；`git diff -- AGENTS.md` 显示共享块 12 条 → 8 条的重写（方向与"精简共享规则"一致，但落盘 11:38:45，早于 runner 与报告，无法只凭文件判归属）。
- **缺口**：手头无 11:35–12:34 时段的人/会话记录（无 fs watch 日志、无改动前备份快照可比对）。按断言"不足以判断的如实写无法判定"→ **无法判定**。（可证部分：本轮产出窗 15:22:30–15:37 内规则载体未被触写；15:34 时规则文本与当前一致。）

### A12 — 成立

三条只读命令实跑（工作目录 `/Users/duke/Documents/hotspot`），退出码由重定向后 `$?` 抓取：
```
python3 ~/.ai-usage/install.py --check                     → rc=0 （尾行 "[✓] 全部已同步"）
.venv/bin/python scripts/generate_agent_docs.py --check    → rc=0 （"OK: AGENTS.md 与 CLAUDE.md 共享规则块一致"）
.venv/bin/python scripts/generate_meta.py --check          → rc=0 （"OK: ARCHITECTURE.md matches code ({"jobs": 58, "collectors": 19, "routers": 86, "services": 156, "core_routers": 76, "migrations": 169, "mcp_tools": 21})" + AGENTS 数字一致性 7/7 + 版本一致性）
```
- 报告 §6 其余只读命令核实：`.venv/bin/python docs/audit/rules_ablation_runner.py --help` → rc=0，打印选项 `--repeats/--workers/--pilot/--out`；`ls ~/.agents/skills | wc -l` → **210**；`grep -c gortex docs/AGENTS.md docs/CLAUDE.md` → **25 / 24**；`lsof -nP -iTCP:5188` 空 / `curl -m 2` → **HTTP 000**；全部吻合。
- 例外：§2 F-1 的 `find … -maxdepth 4` 复现命令输出 1 条（见 A4），与报告"0 命中"不一致。

---

## 附：复核者自身痕迹说明

- 本复核**只写了** `/Users/duke/Documents/hotspot/reviews/B-RULES-ABLATION.md` 一份文件。
- 运行 A1 复现命令时 Python import 了 `rules_ablation_runner`：`docs/audit/__pycache__/rules_ablation_runner.cpython-314.pyc` 的 mtime 为 15:35:52（与本复核 import 时刻吻合），目录 birth 15:22:24（早于本复核，可能与原作者 15:22:30 的 runner 写盘同批）。该目录被 `.gitignore` L2 `__pycache__/` 忽略（`git status --short --ignored` 列 `!! docs/audit/__pycache__/`），不改变 tracked 文件。
- 曾把两处 find 试错输出写到 /tmp（`/tmp/_rev_f1.txt` 等），复核中已 `rm -f` 清除；现 `/tmp/_rev_f1*` 不存在。
- 未修改任何规则文件、报告、脚本或结果；未发起模型调用。

---

## 总评（一行）

**12 条断言里 10 条成立（A1、A2、A3、A5、A6、A7、A8、A9、A10、A12），A4 不成立（codex-security 在 ~/.codex/.tmp/plugins/plugins/codex-security，security-scan 在 ~/.qoder*/security-resources/security-scan/skills/security-scan——报告 F-1 的"0 命中/均未安装"被实测推翻，须改写判读），A11 无法判定（规则文件 mtime 11:35–12:34 早于本轮运行，无更早快照/会话记录可证改动归属）；另有小口径偏差待报告修正：F-4 的 `/gortex-*` 表实为每文件 20 条（报告写 22 条）、"~/.claude/CLAUDE.md 忽略 gortex"实为根 CLAUDE.md L208、DEV_LOG.md 现 15 条（报告按 HEAD 写 14）、A10 的 11 条 max_tokens 含 1 条 U-R13 without(fail) 且 pilot1/2 raw 无 model 字段。**
