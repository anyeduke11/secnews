# B-devlog-split-fix — 工具链修复批独立复核

- **复核对象**：`~/.ai-usage/scripts/split_devlog.py`（修复版）+ 仓外原版备份 `.bak-20261128`
- **仓库侧产出**：`DEV_LOG.md` · `DEV_LOG_INDEX.md` · `docs/devlog/archive-DEV-0392_DEV-0074.md`（新增，替代 `archive-DEV-0420_DEV-0188.md`）· `AGENTS.md`
- **基线**：`HEAD = 64c7f92`
- **复核方式**：无上下文独立复算。所有脚本/沙箱产物一律落 `/tmp/devlog_review/`，仓内未新增任何文件（本文件除外）。工作树未被本次复核改动（`git status --porcelain` 前后一致）。
- **结论口径**：`成立` / `不成立（附复现命令 + 实际输出）` / `无法判定（附缺口）`

---

## 总体结论

**仍需修复**（2 项，见文末「必须修复项」）

- 核心机制修复有效、方向已改正、无损性成立、门禁全绿。
- 但存在 **1 个真实潜伏缺陷**：`extract_preamble()` 用**排序后**条目的 start offset 去切**原始**文本，主文件 preamble 因此会吞掉整条条目 → 同一条目在主文件与归档间重复出现、preamble 块随重复运行累积。该缺陷在**当前仓库工作流（新条目置顶）**下不触发，故已交付产物本身干净；但它正是本批声称要解决的「结果与输入顺序无关」这一目标本身。
- 另有 **DEV-0424 条目自身 5 处数字/文件名与已交付产物不一致**，以及 1 处「已在索引头部注明」的断言为假（仓内两份文档互相矛盾）。

---

## 复核项 1 · 方向 bug 是否真存在且已修 → **成立**

### 1.1 独立判断原版方向（不采信实现侧描述）

原版 `plan_split()`：

```python
for i in range(len(entries) - 1, -1, -1):   # 从尾部向头累积字节
    blen = len(entries[i][4].encode("utf-8"))
    if size + blen > max_bytes and cut < len(entries):
        cut = i + 1
        break
    size += blen
    cut = i
if len(entries) - cut > keep_max:
    cut = len(entries) - keep_max
return cut
...
keep_entries   = entries[cut:]    # 尾部切片
archive_entries = entries[:cut]   # 头部切片
```

**关键推演前提**：原版 `split_project()` **完全没有调用任何排序函数**（`collect_entries()` 也不排序），`entries` 的顺序 = `parse_entries()` 的**文件物理顺序**。而本仓 `DEV_LOG.md` 的物理顺序是**新→旧**（`git show HEAD:DEV_LOG.md` 第 7 行即 `DEV-0423`，全仓逐条降序）。

于是：
- `entries[0]` = 最新，`entries[-1]` = 最旧；
- `plan_split()` 从 `entries[-1]`（**最旧端**）向头累积字节，把「尾部」当作待保留侧；
- `keep_entries = entries[cut:]` = **尾部 = 最旧侧** → 主文件留最旧；
- `archive_entries = entries[:cut]` = **头部 = 最新侧** → 归档存最新。

两处方向叠加 ⇒ **主文件留旧、归档存新**，与「DEV_LOG.md 只保留最近条目全文」完全相反。方向确实反了，且是**结构性反转**（字节累积方向 + 切片语义同时反），非笔误。

**独立复现（原版 dry-run，HEAD 状态沙箱）**：

```bash
mkdir -p /tmp/devlog_review/sbx/docs/devlog
cd /Users/duke/Documents/hotspot
git show HEAD:DEV_LOG.md > /tmp/devlog_review/sbx/DEV_LOG.md
git show HEAD:docs/devlog/archive-DEV-0420_DEV-0188.md > /tmp/devlog_review/sbx/docs/devlog/
python3 ~/.ai-usage/scripts/split_devlog.py.bak-20261128 --project /tmp/devlog_review/sbx --dry-run --verbose
```

实际输出：

```
· sbx   [dry] 将切分 52 条 → 保留 49 条，归档 3 条
    archive: /tmp/devlog_review/sbx/docs/devlog/archive-DEV-0423_DEV-0421.md
```

`archive-DEV-0423_DEV-0421.md` = 把**最新 3 条**（DEV-0423/0422/0421）归档、**最旧 49 条**留主文件 —— 与 DEV-0423 风险⑤所述完全一致。方向 bug **真实存在**，已确认。

### 1.2 修复版方向

修复版引入 `sort_entries()`（键 = `(日期, 编号数值, 标题, 正文摘要)`，`reverse=True`），`plan_split()` 改为返回 `keep_count`，切片改为：

```python
keep_entries    = entries[:keep_count]        # 头部 = 排序后最新
archive_entries = entries[keep_count:]        # 尾部 = 更旧
```

**沙箱独立复现**（修复版 `--force`，同一 HEAD 状态）：

```bash
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/sbx --force --verbose
```

实际输出：

```
· sbx   ✓ 289 条 → 主文件保留 34 条，归档 255 条 → docs/devlog/archive-DEV-0390_DEV-0074.md，清理旧归档 1 个
主文件前 3: DEV-0423 / DEV-0422 / DEV-0421      ← 最新
主文件末 3: DEV-0393 / DEV-0392 / DEV-0391
归档前 3:   DEV-0390 / DEV-0389 / DEV-0388      ← 更旧
归档末 3:   DEV-0076 / DEV-0075 / DEV-0074      ← 最旧
```

方向已修正为「主文件留最新、归档承接最旧」。**成立**。

---

## 复核项 2 · 无损 → **成立**

对比口径：执行前 = `git show HEAD:DEV_LOG.md` + `git show HEAD:docs/devlog/archive-DEV-0420_DEV-0188.md`；执行后 = 工作树 `DEV_LOG.md` + `docs/devlog/archive-DEV-0392_DEV-0074.md`。

**2.1 前 120 字键比对**（编号 + 标题 + 正文前 120 字）：

```
before parsed entries: 289  unique: 289
after  parsed entries: 290  unique: 290
LOST  (in before, not after): 0
NEW   (in after, not before): 1
   NEW: DEV-0424 fix(tooling): DEV_LOG 拆分脚本方向性 bug 修复 …
DUP within after (count - unique): 0
```

**2.2 全文比对**（编号 + 标题 + **完整正文**，去首尾空白）：

```
FULL-BODY before=289 after=290  LOST=0  NEW=1
```

**2.3 原始 `## [` header 多重集**（覆盖不被 `ENTRY_RE` 解析的复合 header）：

```
raw '## [' headers before=296 after=297
raw header multiset equal: False
   DIFF: ## [DEV-0424] …  0 -> 1      ← 仅此一条新增
```

**2.4 口径说明**：已交付产物 raw header 297 = 解析条目 290 + 7 个复合 header（`## [DEV-0257..0262]`、`## [DEV-0176b]`~`## [DEV-0176f]`、`## [DEV-0142~0145]`），后者不被 `ENTRY_RE` 识别、作为前一条目正文的一部分被**逐字保留**。丢失 0 / 重复 0。**成立**。

---

## 复核项 3 · 幂等 → **成立**（含限定条件）

**3.1 连续两次 `--force`**（同一分钟窗口）：

```bash
cp -r 仓内产物 /tmp/devlog_review/idem/
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/idem --force --verbose   # ×2
```

实际输出：

```
run 1: MD5(DEV_LOG.md)=5a65a0ba619a140e2352a405e971630a
       MD5(DEV_LOG_INDEX.md)=b9b536b6ef8981368f2ba0f1f9289a6d
       MD5(archive-DEV-0392_DEV-0074.md)=4643209c9becd43d4253b29db8ba0133
run 2: MD5(DEV_LOG.md)=5a65a0ba619a140e2352a405e971630a
       MD5(DEV_LOG_INDEX.md)=b9b536b6ef8981368f2ba0f1f9289a6d
       MD5(archive-DEV-0392_DEV-0074.md)=4643209c9becd43d4253b29db8ba0133
```

**3.2 跨分钟窗口（第 3 次，sleep 62 后）**：

```
run 3: MD5(DEV_LOG.md)=5a65a0ba619a140e2352a405e971630a   ← 不变
       MD5(DEV_LOG_INDEX.md)=9663ce40ed5ac0833101a7cf457bb9c1   ← 变
       MD5(archive-DEV-0392_DEV-0074.md)=8769db0c213ef74bc2be8fc2f490ef81   ← 变
```

差异**仅**来自 header 内嵌的 `datetime.now()` 时间戳（`最后更新 …` / `于 … 从 … 切出`）。逐行 diff 验证：

```
diff <(grep -v '最后更新' DEV_LOG_INDEX.md) <(grep -v '最后更新' 仓内/DEV_LOG_INDEX.md)
→ INDEX BODY IDENTICAL (except timestamp)
diff <(grep -v '于 2026' docs/devlog/archive-*.md) <(grep -v '于 2026' 仓内/archive-*.md)
→ ARCHIVE BODY IDENTICAL (except timestamp)
diff DEV_LOG.md 仓内/DEV_LOG.md → DEV_LOG IDENTICAL
```

**3.3 归档文件名稳定性**：三次运行均为 `archive-DEV-0392_DEV-0074.md`（与仓内一致）。✓

**限定条件**：索引与归档的 **md5 逐字节不变** 仅在**同一分钟窗口**内成立；跨分钟会因内嵌时间戳而变化。DEV-0424 条目写的「md5 逐字节不变」措辞偏强，实为「正文逐字节不变」。**成立**（附此限定）。

---

## 复核项 4 · 可回滚 → **成立**

```bash
# 仓内产物拷入 /tmp，删归档并把其内容并回主文件
python3 - <<'PY'
# parse_entries(DEV_LOG.md) + parse_entries(archive) → 合并 → 删归档 → 计数
PY
```

实际输出：

```
BEFORE rollback: main=33 archive=257 total=290
AFTER  rollback: main=290 archive=0  total=290
LOST after rollback: 0   NEW: 0
```

条目总数与原始一致，零丢失零新增。**成立**。

---

## 复核项 5 · 排序确定性 → **不成立**

本项要求「结果与输入顺序无关」。拆成两层分别复算：

### 5.1 排序函数本身 → 成立

```python
# 仓内 290 条真实条目，8 组不同 shuffle 喂入 sort_entries()
sort_entries() order identical across 8 shuffled inputs: True  (distinct orderings=1)
```

`sort_entries()` 的全序键 `(日期, 编号数值, 标题, 正文摘要)` 确实与输入顺序无关。

### 5.2 端到端脚本输出 → **不成立**（真实缺陷）

构造 8 条**同日**条目，两种输入顺序分别喂给脚本：

```bash
# det2/a: 输入 DEV-0101..DEV-0108（升序物理顺序）
# det2/b: 输入 DEV-0104,0105,0107,0108,0103,0106,0101,0102（乱序）
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/det2/{a,b} --force --keep 3
```

实际输出（`--keep 3`，归档段两者**完全一致**）：

```
a ARCHIVE headers: DEV-0105 / 0104 / 0103 / 0102 / 0101
b ARCHIVE headers: DEV-0105 / 0104 / 0103 / 0102 / 0101     ← 一致
a MAIN headers: 0101 0102 0103 0104 0105 0106 0107 0108 0107 0106   ← 10 个 header，7 条重复
b MAIN headers: 0104 0105 0107 0108 0107 0106                   ← 6 个 header，重复集不同
```

全局重复检查：

```
a: 2×DEV-0107  2×DEV-0106  2×DEV-0105  2×DEV-0104  2×DEV-0103  2×DEV-0102  2×DEV-0101   1×DEV-0108
b: 2×DEV-0107  2×DEV-0105  2×DEV-0104  1×DEV-0108  1×DEV-0106  1×DEV-0103  1×DEV-0102  1×DEV-0101
```

⇒ **两种输入顺序产出不同的主文件，且两者都含重复条目**。这是**内容损坏**，不仅是顺序漂移。

### 5.3 根因定位

`split_devlog.py` 修复版 L185-197：

```python
def extract_preamble(text, entries):
    head = text[: entries[0][0]] if entries else text
```

调用点 L250：`preamble = extract_preamble(text, entries)`，此时 `entries` **已被 L238 `sort_entries()` 重排**。`entries[0]` 是**最新**条目，其 `start` offset 只有在「最新条目恰好物理位于文件首条」时才等于 preamble 边界。否则 `text[:entries[0][0]]` 会把中间若干**完整条目**当作 preamble 一并保留，随后 `keep_entries` 又重新写出它们 ⇒ 同一条目出现两次。

实测确认：

```python
original first entry start offset: 15   (num: DEV-0101)
sorted[0] num: DEV-0108  its start offset (into ORIGINAL text): 1034
=> text[:srt[0][0]] would swallow 7 original entries as 'preamble'
```

### 5.4 两种现实触发路径（均已实测复现）

**触发 A — 新条目追加在文件末尾**（自然的书写习惯）：

```bash
# 已有 DEV-0100(10-10) / DEV-0099(10-09)，追加 DEV-0101(12-01) 到文件底部
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/appendbot --force --keep 2
```

输出 `DEV_LOG.md`（全文）：

```
 4  ## [DEV-0100] existing entry
 8  ## [DEV-0099] older existing entry
12  > **本文件只保留最近 2 条 DEV 记录（上限 2 条 / 120KB）。**
16  ## [DEV-0101] brand new entry appended at bottom
19  ## [DEV-0100] existing entry        ← 重复
```

全局重复：`2×DEV-0100`、`2×DEV-0099`。

**触发 B — 最新条目位于归档文件内**（`--force` 的常态路径！`collect_entries()` 先读归档再读主文件，再统一排序）：

```bash
# 归档内放一条日期最新的 DEV-0099(12-01)
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/xfile --force --keep 2
```

输出 `DEV_LOG.md` 头部：

```
1  # DEV_LOG
3  > **本文件只保留最近 2 条 DEV 记录        ← 句子被截断的垃圾残片（归档文件 offset 误用于主文件文本）
5  > **本文件只保留最近 2 条 DEV 记录（上限 2 条 / 120KB）。**
```

⇒ preamble 被污染。

**触发 C — 日期继承路径同样顺序相关**（条目既无「时间」也无标题内嵌日期时）：

```python
A=DEV-0002(有时间)  B=DEV-0001(无任何日期)  C=DEV-0003(有时间)
input [A,B,C] -> sorted ['DEV-0002', 'DEV-0003', 'DEV-0001']
input [B,A,C] -> sorted ['DEV-0002', 'DEV-0001', 'DEV-0003']
input [C,B,A] -> sorted ['DEV-0002', 'DEV-0001', 'DEV-0003']
```

结果随输入顺序变化。仓内当前 290 条**全部**有可解析日期（6 条无「时间」但有标题日期），故此路径今日不触发。

### 5.5 为什么已交付产物没被污染

本仓书写惯例为**新条目置顶**（git 历史逐条验证：`git log --format=%h -- DEV_LOG.md` 每个 commit 的首个 header 均为当次最新）。置顶时 `entries[0][0]` 恰好 == preamble 边界，缺陷不显形。实测置顶路径干净：

```bash
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/app2 --force --keep 2
→ MAIN: DEV-0101 / DEV-0100（各 1 次，无重复）
```

仓内产物经 `/tmp/devlog_review/idem/` 连续三次 `--force`，`DEV_LOG.md` md5 恒为 `5a65a0ba…` 且与仓内**逐字节相同** ⇒ 已交付产物本身未被污染。

### 5.6 结论

**不成立**。本项的验收目标是「结果与输入顺序无关」，而端到端结果**确实**随输入顺序变化，且变化伴随**条目重复**与 **preamble 截断**。排序键本身无罪（5.1 成立），真实缺陷在 `extract_preamble()` 使用了**重排后**条目的 **start offset** 去切**重排前**文本这一处。

**修复方向**（供参考）：`extract_preamble()` 应使用「**原始顺序**下第一条目的 start offset」而非 `entries[0][0]`；或在 `parse_entries()` 时额外记录「该条目在原文件中的物理序号」，preamble 取物理序号最小者的 offset。

---

## 复核项 6 · 日期兜底 → **成立**

仓内无「时间」字段的条目恰为 6 条：

```
DEV_LOG.md 无「时间」条目数 = 0
docs/devlog/archive-DEV-0392_DEV-0074.md 无「时间」条目数 = 6
    DEV-0151 v1.0 T15.5 全局 listKnowledge + T16 旧数据迁移 (2026-09-06)
    DEV-0150 v1.0 T15 四入口真实工作台 (2026-09-06)
    DEV-0149 v1.0 T14 SK-01..06 受管能力包 + 旧 20 ID 去向 (2026-09-06)
    DEV-0148 v1.0 T13 SK-04/05/06 知识发布/复用/复查 (2026-09-06)
    DEV-0147 v1.0 T12 SK-03 inspection-materials 行动/运行/产物/验收 (2026-09-06)
    DEV-0146 v1.0 T11 SK-02 cve-impact-brief 有证据的判断 (2026-09-06)
```

全部经 `TITLE_DATE_RE` 兜底解析为 `2026-09-06`，落在归档中的**正确邻域**：

```
idx=234 DEV-0161  2026-09-08
idx=235 DEV-0151  TITLE:2026-09-06     ← 兜底生效
idx=236 DEV-0150  TITLE:2026-09-06
idx=237 DEV-0149  TITLE:2026-09-06
idx=238 DEV-0148  TITLE:2026-09-06
idx=239 DEV-0147  TITLE:2026-09-06
idx=240 DEV-0146  TITLE:2026-09-06
idx=241 DEV-0141  2026-09-06（原生「时间」字段）
idx=242 DEV-0140  2026-09-06
idx=243 DEV-0138  2026-09-06
```

既未堆到文件末尾，也未堆到边界，与原生同日的 DEV-0141/0140/0138 连成一段。**成立**。

---

## 复核项 7 · 说明块不堆积 → **成立**（受 5.2 缺陷制约）

**7.1 历史回归复现**：构造「50 条」与「49 条」并存的种子（`docs/devlog/archive-DEV-0423_DEV-0421.md` 截断链接残片），**原版**脚本跑一次：

```
OLD script → head-region blocks: 3     ← 堆积复现
```

**7.2 修复版**：

```
NEW script (force, keep=2) → head-region blocks: 1 ；WHOLE-FILE blocks: 1
NEW script 再跑一次        → head-region blocks: 1 ；WHOLE-FILE blocks: 1
```

**7.3 已交付产物**：仓内 `DEV_LOG.md` 头部（第一个 `## [` 之前）**只有一个**说明块：

```
3:> **本文件只保留最近 33 条 DEV 记录（上限 50 条 / 120KB）。**
4:> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0392_DEV-0074.md`](…)。
5:> 条目数超过 50 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。
```

（`grep -c '本文件只保留最近' DEV_LOG.md` = 2，其中第 2 处位于第 13 行，是 DEV-0424 正文中**引述历史 bug** 的正文，非说明块。）

**7.4 仓内产物连续三次 `--force`**：说明块恒为 1，`DEV_LOG.md` md5 恒定。**成立**。

**限定**：说明块去重本身有效；但在 5.4 触发 A/B 的输入形态下，preamble 会吞进旧块并每轮新增一块（`/tmp/devlog_review/pre2` 连续三轮后文件内出现 2 个说明块），故「不堆积」与 5.2 的缺陷同源。

---

## 复核项 8 · 索引全量 → **成立**

```bash
python3 - <<'PY'   # 统计索引数据行 vs 主文件+归档实际条目
PY
```

实际输出：

```
index data rows: 290
real parsed entries (main+archive): 290
index rows == real entries: True
index num order == sort_entries order: True
```

- 索引头部口径：`> 共 290 条（主文件 33 条 + 归档 257 条）；最后更新 2026-11-28 17:14。`
- 33 + 257 = 290 ✓ 与头部口径一致。
- 索引行顺序 == `sort_entries()` 全序 ✓。
- 文件物理 298 行 = 6 行表头 + 292 行表格（2 行表头 + 290 行数据），即「290 行」指**条目数据行**，与 AGENTS.md 措辞一致。

**成立**。

---

## 复核项 9 · `--force` 清理语义 → **成立**

**构造场景**：旧归档含一条**较新**条目 `DEV-0095`（2026-10-05），重算后应被分到**主文件段**（`--keep 3`），且旧归档文件名与新归档不同（`archive-OLDNAME_OLDNAME.md`）。

**修复版**：

```bash
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/force9c --force --keep 3 --verbose
```

实际输出：

```
· force9c  ✓ 5 条 → 主文件保留 3 条，归档 2 条 → docs/devlog/archive-DEV-0090_DEV-0080.md，清理旧归档 1 个
    removed_old_archives: ['archive-OLDNAME_OLDNAME.md']
MAIN   : DEV-0100 / DEV-0099 / DEV-0095      ← DEV-0095 已从旧归档迁至主文件段
ARCHIVE: DEV-0090 / DEV-0080
全局重复检查: 全部 1×（无重复）
```

旧归档被正确删除、**不产生内容重复** ✓。

**同场景跑原版**（对照，证明初版 bug 真实）：

```bash
python3 ~/.ai-usage/scripts/split_devlog.py.bak-20261128 --project /tmp/devlog_review/oldf9c --force --keep 3
```

实际输出：

```
· oldf9c  ✓ 5 条 → 主文件保留 3 条，归档 2 条 → docs/devlog/archive-DEV-0095_DEV-0090.md
    removed_old_archives: []                    ← 旧归档未删
docs/devlog/: archive-DEV-0095_DEV-0090.md  AND  archive-OLDNAME_OLDNAME.md   ← 两个归档并存
全局 raw header 总数: 8（5 条唯一条目）
```

原版确实因「只比对『新归档』key」而删不掉旧归档、导致重复 —— 与实现侧所述初版 bug（条目 289 → 526 重复）同源。修复版已修正。

**另一佐证**：原版 `--force` 在 HEAD 状态上产出 `34 + 262 + 244 = 540` 个 raw header（对应 289 条唯一条目），即明确的重复放大。

**成立**。

---

## 复核项 10 · 归档降序 → **成立**

```python
# 逐条解析日期（时间字段 → 标题内嵌日期兜底），检查相邻是否存在日期升序
```

实际输出：

```
MAIN   : 33 entries, date-ascending violations: 0 ；无日期条目: 0
ARCHIVE: 257 entries, date-ascending violations: 0 ；无日期条目: 0
```

同日并列的编号次序（应降序）：

```
MAIN   : same-date adjacent pairs=26, num-ascending-within-tie violations=0
ARCHIVE: same-date adjacent pairs=218, num-ascending-within-tie violations=0
```

主文件 ↔ 归档边界：

```
main  last entry: DEV-0393 2026-11-17
archive first   : DEV-0392 2026-11-17
boundary main_last >= archive_first : True
```

历史倒流已归正（对照 `HEAD`：旧归档首条 DEV-0420 = 2026-11-21，晚于旧主文件末条 DEV-0195 = 2026-09-16 ⇒ 旧态倒流确实存在；新态 `archive-DEV-0392` 起于 2026-11-17 ≤ 主文件末条 2026-11-17）。**成立**。

---

## 复核项 11 · 门禁 → **成立**

```bash
cd /Users/duke/Documents/hotspot
python3 scripts/generate_meta.py --check ;  echo "exit=$?"
python3 scripts/harness_analyze.py --check >/dev/null 2>&1 ; echo "exit=$?"
.venv/bin/ruff check backend/ scripts/
```

实际输出：

```
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
exit=0

harness_analyze --check exit=0

All checks passed!
ruff exit=0
```

**AGENTS.md 口径行逐项核对**：

| AGENTS.md 声明 | 实测 | 结论 |
|---|---|---|
| 主文件当前 **33 条** | `ENTRY_RE` 解析 33 条 | ✓ |
| 主文件 **≤120KB** | `DEV_LOG.md` = 121,545 B = 118.7 KiB < 122,880 B | ✓ |
| 索引 **290 行 = 全量** | 索引数据行 290 = 33 + 257 | ✓ |
| 归档 **1 个文件 257 条** | `docs/devlog/` 仅 1 个 archive 文件，解析 257 条 | ✓ |

（AGENTS.md 行文用 `archive-*.md` 通配，未硬编码归档文件名，故未受第 12 项文件名不一致影响。）

**成立**。

---

## 复核项 12 · 仓外脚本可维护性风险 + DEV-0424 登记如实性

### 12.1 风险本身是否需在仓内留痕 → **成立**

仓外脚本（`~/.ai-usage/scripts/split_devlog.py`）不在任何版本控制内，换机 / 重装 `~/.ai-usage` 不会带上修复版；且它同时承担 DEV_LOG 主文件 / 索引 / 归档三个仓内受控产物的生成 —— 一旦回退到旧版即会**反向归档最新条目**（本批已实证）。我同意需在本仓留痕。

**DEV-0424 风险① 原文核对**：

> ①脚本位于仓外（`~/`），**不在本仓版本控制内** —— 换机/重装 `~/.ai-usage` 不会带上修复版，建议把脚本纳入仓内 `scripts/` 或在 README 注明来源与版本；

登记**如实且完整**（含触发条件 + 具体建议）。→ **成立**。

### 12.2 DEV-0424 是否如实登记了其它已识别风险

| 已识别风险 | DEV-0424 登记位置 | 独立复算 | 子结论 |
|---|---|---|---|
| 编号复用 **21 条** | 风险④ | 290 条 / 269 个唯一编号 → 重复**出现次数** = 21，涉及 **20** 个不同编号（`DEV-0179`~`DEV-0197` 连续 19 个 + `DEV-0416`） | **成立**（按「重复出现次数」读成立；按「被复用的编号种类」读应为 20，措辞有歧义） |
| **7 个**复合 header 不被 `ENTRY_RE` 解析 | 风险④ | 实测恰好 7 个：`DEV-0257..0262`、`DEV-0176b/c/d/e/f`、`DEV-0142~0145` | **成立** |
| `--force` 会重写归档 | 风险③ | 实测 `--force` 确实重写归档文件（文件名随边界条目变化） | **成立** |
| 条目顺序变更但内容零改动 | 风险② | 全文比对 LOST=0 / NEW=0 ✓ | **成立** |
| 脚本位于仓外、需仓内留痕 | 风险① | 见 12.1 | **成立** |

### 12.3 DEV-0424 条目中与已交付产物**不一致**之处（未登记 / 陈旧）

以下 5 项数字/文件名与**实际提交物**不符（实现侧复算用的是「先拆 → 再补写 DEV-0424 条目」的**中间态**，而最终产物是**补写后重拆**的结果）：

| DEV-0424 声明 | 已交付产物实测 | 判定 |
|---|---|---|
| 「主文件由 52 条降至 **34 条**」 | 主文件 **33** 条（DEV-0424 条目本身入主文件后又挤出一条） | **不成立** |
| 「归档由 1 个文件 244 条重整为 1 个文件 **255 条**」 | 归档 **257** 条（解析口径） | **不成立** |
| 「全量 **289 条**零丢失零重复」 | 全量 **290** 条（289 + DEV-0424 自身） | **不成立** |
| 「归档文件名稳定为 `archive-DEV-0390_DEV-0074.md`」 | 实际文件为 **`archive-DEV-0392_DEV-0074.md`** | **不成立** |
| 「md5 逐字节不变（`f1a8b82…` / `773371c…` / `f4eb889…`）」 | 仓内实测 `5a65a0ba…` / `5c7b96bd…` / `82a60f9e…`。`f1a8b82`/`f4eb889` 可复现于**补写 DEV-0424 之前**的中间态；`773371c` 在对中间态索引做 2026-11-01..28 × 24h × 60m 的**全量时间戳暴力枚举**下**无法复现**（无任何命中） | **不成立** |

**外加 1 处断言为假**：

> ④…索引行数与条目数口径差异**已在 DEV_LOG_INDEX.md 头部注明**

实测 `DEV_LOG_INDEX.md` 头部全文：

```
# DEV_LOG 全量索引

> 共 290 条（主文件 33 条 + 归档 257 条）；最后更新 2026-11-28 17:14。
> 由 `~/.ai-usage/scripts/split_devlog.py` 生成。
> `DEV_LOG.md` 保留最近 33 条全文，其余见 `docs/devlog/`。
```

对头部区域做关键词检索 `复合 / 编号复用 / 口径差异 / ENTRY_RE / 重复` → **无任何命中**。⇒ **不成立**。

### 12.4 仓内两份文档互相矛盾

`AGENTS.md`（**准确**）：33 条 / 290 行 / 归档 1 文件 257 条 / 归档文件名用通配。
`DEV_LOG.md` 的 DEV-0424 条目（**陈旧**）：34 条 / 289 条 / 归档 255 条 / `archive-DEV-0390_DEV-0074.md`。

两份文档对同一事实给出不同数字，违反本仓「spec 漂移禁止」纪律（AGENTS.md 根文件明列）。

### 12.5 12 项结论

**风险①（仓外脚本需留痕）已如实登记 → 成立**；四项已识别风险的登记内容**均成立**；但 DEV-0424 条目自身的 5 处数字/文件名 + 1 处「已在索引头部注明」断言 **不成立**，且**未登记**本批引入/遗留的 5.2 preamble offset 缺陷。

---

## 必须修复项

### 【必修 1】`extract_preamble()` 的 offset 语义错误（对应复核项 5）

`split_devlog.py` L185-197 + 调用点 L250：

```python
def extract_preamble(text, entries):
    head = text[: entries[0][0]] if entries else text   # ← entries 已重排；offset 属原始文本
```

`entries[0]` 是**排序后最新**条目，其 start offset 只有在最新条目物理位于文件首条时才等于 preamble 边界。否则：
- preamble 吞入整条条目 → 同一条目在主文件重复出现；
- 最新条目位于**归档文件**内时（`--force` 常态路径，`collect_entries()` 先读归档），归档文件的 offset 被误用于主文件文本 → preamble 被截断成垃圾残片；
- 说明块随重复运行累积。

已交付产物因本仓「新条目置顶」书写惯例而幸免，但下一次追加到底部、或最新条目落在归档内即触发。

**建议修复**：preamble 边界改用「**原始物理顺序**下第一条目的 start offset」（例如 `parse_entries()` 时记录物理序号，或在排序前先保存 `min(e[0] for e in entries)` 的原始切片起点），并补一条针对「输入顺序 ≠ 物理降序」与「最新条目在归档内」的回归用例。

### 【必修 2】DEV-0424 条目数字与断言须对齐已交付产物（对应复核项 12.3 / 12.4）

需修正 DEV-0424 条目中的：34→33、255→257、289→290、归档文件名 `DEV-0390`→`DEV-0392`、md5 三元组；并在 `DEV_LOG_INDEX.md` 头部补上 DEV-0424 风险④承诺的**口径差异说明**（290 条为 `ENTRY_RE` 解析口径；文件内 raw `## [` 计数为 297，差 7 条为复合 header）。或反向修订 AGENTS.md —— 但 AGENTS.md 当前口径与产物一致，应以 AGENTS.md 为准修订 DEV-0424。

### 【建议 3】`--force` 幂等口径写进脚本 docstring

现 docstring 与 DEV-0424 均称「md5 逐字节不变」，实为「同一分钟内不变 / 正文逐字节不变」。建议把时间戳来源（`archive_header` / `index_header` 内嵌 `datetime.now()`）显式说明，或改为可注入时间戳以便测试确定性。

### 【建议 4】仓外脚本纳管

风险①已登记，建议进一步落地：把 `split_devlog.py` 复制进 `scripts/`（受 `scripts/AGENTS.md` 与 `harness_analyze` 管辖），`~/.ai-usage` 侧改为软链/薄壳，消除「修复版只存在于单机」的不可复现风险。

---

## 复核操作留痕

- 全部沙箱位于 `/tmp/devlog_review/`（`sbx` / `idem` / `det2` / `pre2` / `pre3` / `stack` / `force9` / `force9b` / `force9c` / `oldf9c` / `oldf2` / `oldforce` / `appendbot` / `app2` / `xfile` / `rollback`）。
- 未在仓内创建任何文件（除本复核文件）；未执行 `git add/commit/stash/checkout/reset`。
- 复核前后 `git status --porcelain` 一致：`M AGENTS.md` / `M DEV_LOG.md` / `M DEV_LOG_INDEX.md` / `D docs/devlog/archive-DEV-0420_DEV-0188.md` / `?? docs/devlog/archive-DEV-0392_DEV-0074.md`。

---

# 修复复验（2026-11-28）

- **复核对象**：实现侧对「必修 1 / 必修 2 + 建议项 1 / 建议项 2」的处置
- **复算基准**：`/Users/duke/.ai-usage/scripts/split_devlog.py`（mtime 17:30，md5 `de4a65b74f913f462232a30e14753ce6`）+ 工作树产物（实测，非采信摘要）
- **复算范围**：仅复算必修 1 / 必修 2 + 建议项 1 / 建议项 2，不重做 12 项完整复核
- **沙箱**：`/tmp/devlog_review/{fixA,fixB,det3,idem2,notecheck,synth,nonforce}`；仓内未落新文件

## 复算结论速览

| 复项 | 结论 |
|---|---|
| 必修 1 · `extract_preamble()` offset 语义 | **成立** |
| 必修 2 · 索引头部口径说明（脚本自动生成） | **成立** |
| 必修 2 · DEV-0424 条目数字/文件名对齐 | **不成立**（md5 三元组 + 主文件字节数 2 处不符） |
| 建议项 1 · docstring 幂等口径 | **成立** |
| 建议项 2 · 脚本留仓外是否阻断 | **不构成阻断项**（附理由 + 建议留痕方式） |
| 门禁复跑 + git status | **成立** |

---

## 必修 1 · `extract_preamble()` offset 语义 → **成立**

### 1.1 代码层复核

修复版 `split_devlog.py` L187-206：

```python
def extract_preamble(text, entries):
    ...
    if not entries:
        return text
    head = text[: min(e[0] for e in entries)]      # ← 最小 start offset
```

调用点 L263：`preamble = extract_preamble(text, main_entries)`，且 L230-232 新增：

```python
# 主文件**原始**解析结果：preamble 边界必须取自主文件本身，
# 不能用重排后或跨文件混合的 entries（offset 语义不一致会吞条目 / 截断文本）
main_entries = parse_entries(text)
```

两处修改均对上我上轮指出的根因：①offset 语义由「重排后首条目」改为「原始文本中 start offset 最小者」；②新增 `main_entries` 独立变量，避免 `--force` 路径下 `collect_entries()` 返回的**跨文件混合集合**（含归档文件的 offset）被误用于切主文件文本。**结构上已闭合。**

### 1.2 独立复现触发路径 A（新条目追加到底部，非置顶）

```bash
mkdir -p /tmp/devlog_review/fixA && cd /tmp/devlog_review/fixA
# 种子：DEV-0100(10-10) / DEV-0099(10-09)，随后把 DEV-0101(12-01) 追加到文件底部
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/fixA --force --keep 2 --verbose
```

实际输出：

```
· fixA   ✓ 3 条 → 主文件保留 2 条，归档 1 条 → docs/devlog/archive-DEV-0099_DEV-0099.md
--- resulting DEV_LOG.md ---
 3  > **本文件只保留最近 2 条 DEV 记录（上限 2 条 / 120KB）。**
 7  ## [DEV-0101] brand new entry appended at bottom
10  ## [DEV-0100] existing entry
--- global dup check ---
   1 ## [DEV-0101] brand new entry appended at bottom
   1 ## [DEV-0100] existing entry
   1 ## [DEV-0099] older existing entry
```

上轮此处为 `2×DEV-0100`、`2×DEV-0099` 重复 + preamble 被旧块污染；现**重复 0**、preamble 干净（仅 1 个说明块，无残片）。**成立**。

### 1.3 独立复现触发路径 B（最新条目位于归档文件内 —— `--force` 常态）

```bash
mkdir -p /tmp/devlog_review/fixB/docs/devlog && cd /tmp/devlog_review/fixB
# 种子：归档 archive-DEV-0080_DEV-0070.md 内含最新条目 DEV-0099(2026-12-01)
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/fixB --force --keep 2 --verbose
```

实际输出：

```
· fixB   ✓ 5 条 → 主文件保留 2 条，归档 3 条 → docs/devlog/archive-DEV-0085_DEV-0070.md，清理旧归档 1 个
--- resulting DEV_LOG.md ---
 3  > **本文件只保留最近 2 条 DEV 记录（上限 2 条 / 120KB）。**
 7  ## [DEV-0099] NEWEST entry (in archive)
10  ## [DEV-0090] main older entry
--- global dup check ---
   1 ## [DEV-0099] NEWEST entry (in archive)
   1 ## [DEV-0090] main older entry
   1 ## [DEV-0085] main oldest entry
   1 ## [DEV-0080] archive entry
   1 ## [DEV-0070] archive oldest
```

上轮此处 preamble 被截断成垃圾残片（`> **本文件只保留最近 2 条 DEV 记录` 半句）；现 preamble 完整、**重复 0**、条目数 5 条正确（主 2 + 归档 3）。**成立**。

### 1.4 连带复算：排序确定性（上轮复核项 5 的子结论）

用 3 组**同日**条目、不同输入顺序喂给脚本（`/tmp/devlog_review/det3/{a,b,c}`）：

```
input A: DEV-0101..DEV-0108      input B: DEV-0104,0105,0107,0108,0103,0106,0101,0102
input C: DEV-0107,0108,0103,0105,0101,0104,0102,0106

### a MAIN: DEV-0108 / DEV-0107 / DEV-0106     ### b MAIN: DEV-0108 / DEV-0107 / DEV-0106     ### c MAIN: 同
### a ARCHIVE (archive-DEV-0105_DEV-0101.md): DEV-0105/0104/0103/0102/0101   （b、c 完全一致）

=== MAIN order A vs B vs C ===     MAIN IDENTICAL across 3 input orders
=== ARCHIVE order A vs B vs C ===  ARCHIVE IDENTICAL across 3 input orders
=== global dup check A ===  8 条全部 1×（零重复）
```

上轮此处为「两种输入顺序产出不同的主文件，且两者都含重复条目」；现**输出完全一致且零重复**。

### 1.5 真实数据回归（修复未破坏上轮已成立的性质）

```bash
# 工作树 DEV_LOG.md + archive 对比 HEAD 全量
```

实际输出：

```
FULL-BODY before=289 after=290 LOST=0 NEW=1     ← NEW 为 DEV-0424 自身
MAIN date-asc violations=0   ARCHIVE=0
boundary main_last(2026-11-17) >= archive_first(2026-11-17): True
index rows: 290
```

无损 / 降序 / 边界 / 索引全量 全部保持。

### 1.6 非 force 路径未受影响

```bash
python3 ~/.ai-usage/scripts/split_devlog.py --project /tmp/devlog_review/nonforce --verbose
```

实际输出：

```
· nonforce   条目数 33 <= keep 50，无需拆分
md5 三件套前后完全不变（ae627f37 / 4e6afd57 / 7684d396）
归档未被触碰（仍只有 archive-DEV-0392_DEV-0074.md）
```

### 1.7 合成数据场景复算（DEV-0424 测试验证段 ⑤）

```bash
# 7 条 keep=3 + 种子带旧残片 archive-DEV-0420_DEV-0187.md 截断链接
```

实际输出：

```
MAIN   : DEV-0007 / DEV-0006 / DEV-0005   （最新 3 条）
ARCHIVE: archive-DEV-0004_DEV-0001.md → DEV-0004/0003/0002/0001   （最旧 4 条）
旧残片 archive-DEV-0420_DEV-0187 链接：0（已清除）
说明块数（preamble region）：1
```

**必修 1 结论：成立。**

---

## 必修 2 · 索引头部口径说明（脚本自动生成）→ **成立**

### 2.1 生成逻辑复核

修复版 L306-322：

```python
index_total = len(index_entries)
# 口径说明：raw header 数与解析条目数的差异（复合/字母后缀 header 不被 ENTRY_RE 识别）
raw_total = sum(len(re.findall(r"(?m)^##\s*\[", e[4])) for e in index_entries)
extra = raw_total - index_total
note = ""
if extra > 0:
    note = ("> 口径说明：raw `## [` header 共 ... 个 = 解析条目 ... + ... 个复合/字母后缀 header …")
index_header = (... + note + "\n")
```

说明由**脚本生成**而非手工维护 ⇒ 每次重写索引都随实际数据重算，不会与产物脱节。

### 2.2 独立重算（从 HEAD 状态全新跑）

```bash
git show HEAD:DEV_LOG.md > notecheck/DEV_LOG.md
git show HEAD:docs/devlog/archive-DEV-0420_DEV-0188.md > notecheck/docs/devlog/
python3 ~/.ai-usage/scripts/split_devlog.py --project notecheck --force
```

实际输出（索引头部）：

```
> 共 289 条（主文件 34 条 + 归档 255 条）；最后更新 2026-11-28 17:32。
> 由 `~/.ai-usage/scripts/split_devlog.py` 生成。
> `DEV_LOG.md` 保留最近 34 条全文，其余见 `docs/devlog/`。
> 口径说明：raw `## [` header 共 296 个 = 解析条目 289 + 7 个复合/字母后缀 header（形如 `DEV-0257..0262` · `DEV-0176b`），不被脚本 `ENTRY_RE` 识别，作为前一条目正文被逐字保留；另有编号复用条目（同一编号多条不同记录），编号不唯一，定位请用标题+时间。
```

独立重算 `raw = 33 + 264 = 297`、`parsed = 33 + 257 = 290`、`extra = 7` ⇒ 与工作树索引头部声明的「raw `## [` header 共 **297** 个 = 解析条目 **290** + **7** 个复合/字母后缀 header」**逐项吻合**。

### 2.3 二次重写后说明仍在（脚本每次重写索引）

```bash
python3 ~/.ai-usage/scripts/split_devlog.py --project notecheck --force   # 再跑一次
grep -c '口径说明' DEV_LOG_INDEX.md
```

实际输出：`1`（说明块仍在，数字仍正确）。

**必修 2 之「索引头部口径说明」结论：成立。**

---

## 必修 2 · DEV-0424 条目数字/文件名对齐 → **不成立**

工作树实测（不采信摘要）：

```
DEV_LOG.md: parsed=33 raw=33 bytes=122121 md5=ae627f37b4d6ca7146849786df42ac26
docs/devlog/archive-DEV-0392_DEV-0074.md: parsed=257 raw=264 bytes=740237 md5=7684d396f740e9bdbcfa80b216eef8af
DEV_LOG_INDEX.md: 索引数据行 = 290 md5=4e6afd5713a12e2815348923413d8e77
主文件+归档 parsed = 33 + 257 = 290 ；raw = 33 + 264 = 297
```

逐项比对：

| DEV-0424 声明 | 工作树实测 | 结论 |
|---|---|---|
| 主文件 **33 条** | 33 | ✓ |
| 归档 raw header **264** = 解析 **257** + 7 复合 header | 264 = 257 + 7 | ✓ |
| 全量 **290 条** | 290 | ✓ |
| 归档文件名 `archive-DEV-0392_DEV-0074.md` | 一致 | ✓ |
| 「关联文件」「关联」段归档名 DEV-0392 | 一致 | ✓ |
| 回滚条目总数 **290** | 290 | ✓ |
| 索引行数 **290** | 290 | ✓ |
| 主文件 **121,545 B** | **122,121 B** | ✗ **不符** |
| md5 `5a65a0b…` / `2983031…` / `7e5d447…` | `ae627f37…` / `4e6afd57…` / `7684d396…` | ✗ **不符** |

### md5 三元组的可复现性分析（重要区分）

对 2026-11-01~28 全月 × 24h × 60min 做**时间戳单变量暴力枚举**：

```
ts=2026-11-28 17:30: index=2983031  archive=7e5d447    ← 与 DEV-0424 声明一致
ts=2026-11-28 17:31: index=4e6afd5  archive=7684d39    ← 与工作树一致
```

⇒ 声明的 index/archive md5 **可复现**，但对应的是 **17:30** 生成时刻；工作树文件头时间戳是 **17:31**（`最后更新 2026-11-28 17:31` / `于 2026-11-28 17:31 切出`）。即**声明值与已提交产物差一个时间戳分钟**。

DEV_LOG.md 的 `5a65a0b…` 则**不是**任何分钟变体可复现 —— 因为 DEV-0424 条目本身就在 DEV_LOG.md 内，条目正文引用主文件自身 md5 构成**自指**（改条目即改文件 md5），数学上无法自洽。

### 字节数 121,545 B 的来源

`121,545` 是**上轮**复核时（修复前、DEV-0424 条目改写前）工作树 DEV_LOG.md 的实测体积；条目改写后文件增长到 122,121 B，但条目内的字节数未同步。

### 是否构成阻断

**构成轻度阻断**，理由：

- 「测试验证」段是本批的**证据链**，其数字与已提交产物不一致 = 证据不可复现，违反 AGENTS.md「spec 漂移禁止」；
- 字节数与 md5 均为**字节中性可改**项（实测 `len("121,545 B") == len("122,121 B") == 9`，替换后文件体积不变 ⇒ 改字节数不触发体积漂移）；
- md5 三元组建议改为**可复现表述**：直接引用工作树实测值 `ae627f37… / 4e6afd57… / 7684d396…`，或明确标注「生成时刻 17:30 的一次运行实测」；DEV_LOG.md 自身的 md5 建议**不再自引**（改为引用同分钟沙箱复算结果，或干脆只声明「连续两次 `--force` 同分钟内三文件 md5 逐字节不变」这一可复现性质 + 实测值）。

**注**：本项**不影响** DEV_LOG / DEV_LOG_INDEX / archive 三份产物的内容正确性（1.5 已复算无损 / 降序 / 索引全量），仅是条目内**声明文字**与产物脱节。

---

## 建议项 1 · docstring 幂等口径 → **成立**

修复版 docstring L8-10：

```
  - **幂等**：重复运行不会二次切分、不会重复写归档
    （注：归档文件头与索引头内嵌生成时间戳，故**跨分钟**复跑字节会变；
      条目内容、顺序、归档边界在同分钟内逐字节一致）
```

已明确注明跨分钟字节会变 + 同分钟内逐字节一致的边界。**成立**。

---

## 建议项 2 · 脚本留仓外是否阻断本批提交 → **不构成阻断项**

### 判断

**不阻断**，但建议补一处**低成本留痕**。

### 理由

1. **本批的仓内产物已自洽且可复现**：三份产物（DEV_LOG.md / DEV_LOG_INDEX.md / archive）内容正确、无损、可回滚、幂等（1.4 / 1.5 / 2.2 已复算）。脚本留仓外不改变这些产物的正确性。
2. **风险已被如实登记**：DEV-0424 风险① 已写明「脚本位于仓外（`~/`），**不在本仓版本控制内** —— 换机/重装 `~/.ai-usage` 不会带上修复版，建议把脚本纳入仓内 `scripts/` 或在 README 注明来源与版本」。这正是 AGENTS.md 要求的「须在仓内留痕」的实质满足。
3. **纳管是架构决策，不属本批范围**：把一个**跨项目通用工具**（`~/.ai-usage/scripts/` 下已有 `probe_models.py` / `redact_secrets.py` 等同族工具）塞进本仓 `scripts/`（127 个项目专用脚本、受 `scripts/AGENTS.md` 与 `harness_analyze` 管辖）会产生职责错位 —— 该脚本的消费方不止 hotspot 一个项目。仓内 `scripts/` 的定位是「本项目专用自动化」，与「个人跨项目工具集」不同域。
4. **本仓无「脚本指纹」约定**：仓内现有治理（`generate_meta.py` / `harness_analyze.py`）不覆盖仓外脚本，强行纳管会引入新的门禁维护成本，收益不匹配本批。

### 建议的低成本留痕（不纳管脚本本体，只加漂移检测）

在 AGENTS.md 口径行或 DEV-0424 风险①补一句**脚本指纹**，使「修复版是否还在」可被静态核对：

```
脚本修复版指纹：split_devlog.py md5=de4a65b74f913f462232a30e14753ce6（2026-11-28 修版）；
指纹不符即表示脚本已被替换，须重新复核后再运行拆分。
```

实测当前脚本 md5 = `de4a65b74f913f462232a30e14753ce6`。此为**建议项**，不阻断提交。

---

## 门禁复跑 → **成立**

```bash
cd /Users/duke/Documents/hotspot
python3 scripts/generate_meta.py --check ;  echo "exit=$?"
python3 scripts/harness_analyze.py --check >/dev/null 2>&1 ; echo "exit=$?"
.venv/bin/ruff check backend/ scripts/ ; echo "exit=$?"
git status --porcelain
```

实际输出：

```
OK: ARCHITECTURE.md matches code ({"jobs": 48, "collectors": 19, "routers": 87, "services": 138, "core_routers": 66})
OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
exit=0

harness_analyze --check exit=0

All checks passed!
ruff exit=0

 M AGENTS.md
 M DEV_LOG.md
 M DEV_LOG_INDEX.md
 D docs/devlog/archive-DEV-0420_DEV-0188.md
?? docs/devlog/archive-DEV-0392_DEV-0074.md
?? reviews/B-devlog-split-fix.md
```

git status 与预期 **6 项完全一致**（含本复核文件）。**成立**。

### AGENTS.md:28 口径行核对

```
- **DEV_LOG 三层结构**（2026-11-24 起；2026-11-28 修脚本方向性 bug）：`DEV_LOG.md` 只保留最近条目全文（当前 33 条 / ≤120KB）；
  全量索引见 `DEV_LOG_INDEX.md`（当前 290 行 = 全量）；历史条目归档在 `docs/devlog/archive-*.md`（当前 1 个文件，解析条目 257 条）。
  …（**方向已修正**：主文件保留最新、归档承接最旧；脚本 2026-11-28 修版，仓外 `~/`，原版备份 `.bak-20261128`）
```

| AGENTS.md 声明 | 实测 | 结论 |
|---|---|---|
| 主文件 33 条 | 33 | ✓ |
| 主文件 ≤120KB | 122,121 B = 118.7 KiB < 122,880 B | ✓ |
| 索引 290 行 = 全量 | 290 | ✓ |
| 归档 1 个文件，解析条目 257 条 | 1 个文件 / 257 条 | ✓ |
| 方向已修正 | 主文件最新 → 归档最旧 | ✓ |

**AGENTS.md 口径行与产物完全一致。成立。**

---

## 最终整体结论

### **仍需修复**（1 项，轻度）

**必修 2 残留：DEV-0424 条目「核心变更 / 测试验证」段 2 处数字与已提交产物脱节**

1. **主文件体积**：「121,545 B」→ 工作树实测 **122,121 B**（差 576 B，为条目自身改写所致）。**字节中性可改**（`len("121,545 B") == len("122,121 B")`），替换后体积不变。
2. **md5 三元组**：「`5a65a0b…` / `2983031…` / `7e5d447…`」→ 工作树实测 **`ae627f37…` / `4e6afd57…` / `7684d396…`**。其中 index/archive 两个值**可复现于 17:30 时刻**（工作树文件头为 17:31），DEV_LOG.md 自身的 md5 因**自指**不可自洽 —— 建议不再自引主文件 md5，改为引用沙箱同分钟复算值或仅声明幂等性质 + 实测值。

修正后本批即可收口。

### 已闭合项（不再需要处理）

- **必修 1 `extract_preamble()` offset 语义** —— 代码结构已闭合；触发路径 A / B 独立复现均**重复 0 + preamble 干净**；排序确定性 3 组输入顺序输出**完全一致**；真实数据无损 / 降序 / 边界 / 索引全量回归**无退化**；非 force 路径不受影响。
- **必修 2 之索引头部口径说明** —— 已改为脚本自动生成，独立重算逐项吻合，二次重写后仍在。
- **建议项 1** —— docstring 已注明跨分钟边界。
- **建议项 2** —— **不构成阻断**；建议追加一行脚本指纹（当前 md5 `de4a65b74f913f462232a30e14753ce6`）以获得漂移检测能力，但可留作后续批次。
- 三道门禁 exit 0；git status 6 项与预期一致。

### 提交建议

修正上述 2 处数字（均为行内替换、无结构影响、无门禁影响）后，**可安全提交**。当前状态若直接提交，唯一遗留问题是 DEV_LOG.md 中一处**证据文字**与产物不符 —— 内容无误、但可复现性受损。
