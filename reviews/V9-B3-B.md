# V9-B3 独立复核 — 视角 B（`git diff` 删除面 / 回归面 / 守卫有效性）

- 复核人: 独立只读 reviewer（视角 B）· 日期 2026-12-03
- 被审: V9-B3（资讯雷达页 `/`）工作区未提交改动 + 3 个新增文件
- 约束遵守: 除本文件外未修改仓内任何文件；变异测试全部在 `/tmp/v9b3B/` 副本内进行
- 立场: 不采信 DEV-0471（`DEV_LOG.md:7-42`）与 `docs/CHANGELOG.md` V9-B3 段的结论，所有计数/状态自行复算

## 结论速览

| # | 断言 | 判定 |
|---|------|------|
| 1 | 删除行全部正当、无残留消费者、无越界改动 | **成立**（sentinel.css 唯一"删除"是 EOF 换行伪影） |
| 2 | 10 个令牌消费者计数（DEV_LOG:29 声称值） | **成立**（逐项复算一致；派单序列把 `--sn-cat-fin` 写成 1，DEV_LOG 原文是 5） |
| 3 | shell.css 转发块无悬空（按"名字有定义"口径） | **成立**（35 条全部命中 tokens.css 且至少一个 plain `:root`） |
| 3b | 「同类漂移已机械化补齐」的完整性 | **不成立** — 检查域内仍有 12 处作用域级 IACVT，守卫放行且 DEV-0471 未披露（见 B2） |
| 4 | 守卫能拦住 B2 漂移 | **成立**（B2 shell.css 回放 → 红，列出 21 项；M1/M2/M3 变异全按预期） |
| 5 | DEV-0167 轮询只读、无自激、生命周期正确 | **代码层成立**，**测试锁不成立**（变异证明红线被破全绿，见 B1） |
| 6 | 测试有效性（Rule 9） | 大体扎实，8 处空断言/名实不符（见建议 S7-S10） |
| 7 | 四门复跑（116 files / 791 tests / tsc / build / generate_meta） | **成立**，与声称逐项一致 |
| 8 | git 卫生 | **不成立**（`_v9shots/` 3.7MB 与 `workspace/` 3 个 tmp 文件未被 ignore 覆盖，见 B3） |

---

## 逐条结论

### 1. 删除行全量审计

复现命令：

```bash
git diff --numstat -- frontend/src/            # 删除行统计
git diff -- frontend/src/components/sentinel/sentinel.css | grep '^-' | grep -v '^---'
git diff -- frontend/src/shell/shell.css | grep -c '^-'   # 27 (- 首行含 ---)
```

实际输出：

```
8   0   frontend/src/api/knowledge.ts
58  4   frontend/src/components/sentinel/SentinelHomePage.test.tsx
41  3   frontend/src/components/sentinel/SentinelHomePage.tsx
120 1   frontend/src/components/sentinel/sentinel.css
32  27  frontend/src/shell/shell.css
```

逐文件判定：

- **`knowledge.ts`：0 删除行**，纯新增 `listDigests()`（`frontend/src/api/knowledge.ts:380-386`）。后端契约核对成立：`backend/api/digests.py:23-31` 为 `GET ""` + `limit: Query(20, ge=1, le=100)` + `return {"items": …, "total": len(items)}` → 新增注释「total 是截断后条数」与代码一致，`limit=100` 合法。
- **`sentinel.css`：唯一删除行 = EOF 换行伪影**。实际输出（`git diff` 原文）：

  ```
  -@media (min-width:1100px){.sentinel .wb-cards{grid-template-columns:repeat(3,minmax(0,1fr))}}
  \ No newline at end of file
  +@media (min-width:1100px){.sentinel .wb-cards{grid-template-columns:repeat(3,minmax(0,1fr))}}
  ```

  被删行与紧随的新增行逐字符相同，`-` 仅因原文件末尾无换行。**真实删除 0 行，`.wb-cards` 规则未被删**，"整段删除"是 unified diff 尾部对齐 + `\ No newline` 伪影。行数佐证：HEAD=394 → NOW=513（净 +119 = +120−1）。
- **`.sn-radar-num-sm`：前提不成立**。复现：`git diff -- frontend/src/ | grep sn-radar-num-sm` → 无输出；`git grep -n -- "sn-radar-num-sm" HEAD -- frontend/src` → 无命中；工作区全量 `grep -rn` → 无命中。该类名在本仓任何版本都不存在，谈不上删除。
- **`shell.css`：27 条删除行全部是被证伪的悬空转发行**，逐条都有对应替换（14 条转发块 + 13 条 paper 覆盖块，条数与 `git diff` 一致），不存在"只删不补"。删除的 7 项空壳消费者复算（**自行 grep，含 `.css` / `.tsx` / `.ts` / `.html`，不排除 `.mimosa`**）：

  ```bash
  grep -rn --include="*.css" --include="*.tsx" --include="*.ts" --include="*.html" \
    "-sn-blue-dim\|-sn-cyan\|-sn-gold\|-sn-cat-trend\|-sn-cat-gov\|-sn-cat-vuln\|-sn-cat-enterprise" frontend/
  ```

  实际输出仅 2 行，且都是 `shell/shell.css:40-41` 里解释删除动作的注释本身 → **7 项消费者数 = 0，删除正当**。**判定：成立**。
- **B2 删 `--sn-cat-vc` / `--sn-cat-git` 且消费者仍在**：复现 `git show HEAD:frontend/src/shell/shell.css | grep -c "sn-cat-vc\|sn-cat-git"` → `0`（B2 确实删掉了这两条转发）；消费点 `frontend/src/components/sentinel/sentinel-graph.css:75` `.sentinel .kg-f-vc{--kg-c:var(--sn-cat-vc)}`、`:76` `.sentinel .kg-f-git{--kg-c:var(--sn-cat-git)}` 存在；本批 `shell.css:55/56` 恢复转发到 `--color-startup` / `--color-github`（tokens.css:168/171 亮、307/310 暗、414/417 纸，三主题齐）。**判定：成立**。
- **`SentinelHomePage.tsx` 3 条删除**：react import（加 `useRef`）、useQuery import（加 `invalidate`）、`<main className="maincol">` → 加 `ref={feedRef}`。全部为必要接线，无顺手改无关代码。**`SentinelHomePage.test.tsx` 4 条删除**：import 加 `within`、`hotspotCalls` 过滤器改写、一条既有用例的点击选择器从全局改为 `within(getByTestId('feed-must-read'))`（原因成立：雷达带复用同一条 lead，全局选择器会双命中）。均服务于本批，未见越界。
- **Rule 3 结论**：本批删除面 100% 属于「修被证伪的转发」与「新页面接线」，无相邻重构、无格式化顺手改。**成立**。

### 2. 消费者计数复算（不抄实现者）

复现命令（工作区 + HEAD 双跑，git grep 天然排除未跟踪的 `.mimosa` 产物）：

```bash
cd frontend/src && for n in --sn-line --sn-line-strong --sn-mint-dim --sn-mint-soft \
  --sn-red-dim --sn-cat-sec --sn-cat-fin --sn-cat-vc --sn-cat-git --sn-accent; do
  echo "$n $(grep -rho "var($n)" --include='*.css' . | wc -l)"; done
```

实际输出（工作区，即本批修复后）：

```
--sn-line 74   --sn-line-strong 55   --sn-mint-dim 15   --sn-mint-soft 3   --sn-red-dim 5
--sn-cat-sec 1 --sn-cat-fin 5        --sn-cat-vc 1      --sn-cat-git 1     --sn-accent 19
```

与 DEV_LOG:29 声称逐项一致（10/10）。**与派单给我的序列（74/55/15/3/5/1/1/1/1/19）在 `--sn-cat-fin` 上一致性破裂：派单写 1，实测与 DEV_LOG 原文都是 5** — 差异是派单把 `--sn-cat-sec`/`--sn-cat-fin` 的数值顺序写反，非实现侧虚报。**判定：成立**。

补充复算（同 HEAD 对照，供回归影响面参考）：HEAD=70/50/14/3/5/1/5/1/1/18 → 本批新增消费 4/5/1/0/0/0/0/0/0/1（新页样式自身），故 B2 回归的实际受害面 179 处（HEAD 口径 174），DEV_LOG「>170 处」成立。

### 3. 转发块完整性

复现：`/tmp/v9b3B/blocks2.py`（把 tokens.css 按顶层块切段：`:root`#A/21、`:root[dark]`/113、`:root`#C/236、`:root[paper]`/371、`:root`#E/478、`@media`/502+）+ `/tmp/v9b3B/audit.py`（逐字移植守卫的 `definedNames` / `bareRefs` 逻辑）。

实际输出摘要：

```
shell.css --sn-* var 转发 35 条 → SHELL_UNRESOLVED= 0
全部 css 中无 fallback 的 var(--x) 未定义项 = ['--layer-accent', '--layer-color']（均在 index.css）
FILES(css)=11 DEFINED=246 USED_distinct=146 USED_occ=1310  检查域 4 文件 DANGLING=0
```

- 按「名字在任一 `.css` 有定义」口径：**无悬空，成立**；tokens.css 侧还额外确认每个转发目标都落在至少一个 plain `:root` 块（故四主题都不会因"仅暗色块定义"而失效），`--bg-warning`(L196 暗/336 亮/443 纸)、`--color-info`(L162 族) 亦齐全 —— 即本批**保留未改的 `--sn-amber-dim` / `--sn-blue` 两条不是漏网**。
- DEV_LOG:23/28 的 `FILES 11 / DEFINED 246 / DANGLING 2` 我复算完全一致；仅 `USED` 一项：按守卫的注释跳过规则得 **146**，不跳注释得 148 —— 声称的 148 混入了只在注释里出现的名字（含守卫自身 doc 里的 `--sn-dot` 示例）。属计数口径瑕疵，不影响结论。
- **但同一检查域内存在 12 处「名字有定义、作用域不对」的裸引用**（详见 3b / 阻断 B2）：`--sn-bg-panel` ×9、`--sn-sans` ×3，二者**只在 `components/settings/settings-shell.css:26/33` 的 `.settings-shell{}` 内定义**，而 `.settings-shell` 是 `.sentinel` 的**后代**（不是祖先）→ 在 `.sentinel` 子树内它们仍是 guaranteed-invalid。

### 3b / 4. 守卫有效性变异测试（关键）

取证路径：`/tmp/v9b3B/mut/`（11 个 `.css` + 守卫原样复制 + 独立 `vitest.config.ts`(environment=node) + `node_modules` 软链），**未改动仓内任何文件**。基线：`Test Files 1 passed / Tests 2 passed`（与仓内 vitest 日志里 `✓ src/shell/shell-tokens.test.ts (2 tests)` 等价，harness 保真成立）。

| 变异 | 操作 | 期望 | 实际输出 | 判定 |
|------|------|------|----------|------|
| M1 | 检查域内注入无 fallback `var(--sn-fake-xyz)` | 变红 | `AssertionError: expected [ Array(1) ] to deeply equal []`；`Tests 1 failed \| 1 passed` | **变红 ✓** |
| M2 | 注入带 fallback `var(--sn-fake-xyz, #fff)` | 不误报 | `Tests 2 passed` | **不误报 ✓** |
| M3 | 把检查域正则改成 `/\/NOPE\/[^/]+\.css$/` | 第一条用例拦住静默通过 | `FAIL … > 检查域非空 (路径规则失效时不得静默通过)`；同时第二条**独自通过**（`1 failed \| 1 passed`）—— 证明「检查域非空」确是防空转的唯一保险 | **成立 ✓** |
| M4 | 用 `git show HEAD:…/shell.css`（即 B2 原版）覆盖副本 | 变红并列出 B2 全部悬空 | `expected [ …(21) ]` → `--sn-cat-vc <- sentinel-graph.css:75`、`--sn-cat-git <- sentinel-graph.css:76`、`--border-default <- shell.css:35` … `--paper-tag-line <- shell.css:360`（共 21 项） | **成立 ✓（守卫能拦住本批要修的那次回归）** |
| M5 | shell.css 内注入裸 `var(--sn-bg-panel)`（真定义在 `.settings-shell` 作用域） | 观察是否漏报 | `Tests 2 passed` — **漏报** | **守卫口径盲区坐实** |

守卫的三条实质优点：只判无 fallback（零误报）、有"检查域非空"元断言（M3 证明其必要且有效）、B2 回放必红（M4）。
守卫的两条盲区（都在检查域内、都有真实样本）：
1. **作用域盲**：定义域=src 全部 `.css` 不分选择器 → `--sn-bg-panel` / `--sn-sans` 共 12 处裸引用放行（M5 + 仓内实测）。
2. **域外盲**：`.ts/.tsx` 内联 style 不扫 → `components/sentinel/action/stageStyles.ts:46`、`components/sentinel/action/CaseStage.tsx:59` 的裸 `var(--sn-bg-panel)` 同样不可见（`git log -S` 追溯到 `b6a4814` 2026-11-11，非本批引入）。

### 5. DEV-0167 自激禁令 + 轮询生命周期

复现命令与输出：

```bash
grep -rn "triggerRefresh" frontend/src --include=*.ts --include=*.tsx
→ hooks/useHotspotData.ts:3 (import) / :210 (唯一调用, 在 refresh() 内)
→ api/hotspots.ts:101 (定义)  其余 3 处是注释
grep -n "refresh(\|refetch(\|invalidate(" frontend/src/components/sentinel/SentinelHomePage.tsx
→ 185 await refresh();      # collectNow, 唯一 POST /api/refresh 业务入口
→ 199 void refetch(); 200 invalidate('feed:'); 201 reloadPipe();   # 轮询回调
→ 131 handler: () => void refetch()   # SSE collect_done, 既有
```

- 轮询回调三件事全部只读：`refetch()` = `useHotspotData.ts:199-203` 清页缓存重取第 1 页（GET）；`invalidate('feed:')` 只失效缓存；`reloadPipe()` = `shell/pipe.tsx:95 reload = () => fetchPipe()`（GET `/api/sources/health`，`pipe.tsx:116`）。**`triggerRefresh` 的可达路径唯一**：`collectNow`（`SentinelHomePage.tsx:184-188`）→ 仅作为 `onCollect` 传给 `FeedEmptyPanel`（`:284`），即用户显式点「立即采集」。**成立**。
- `FeedRadar.tsx` 全文 `grep -n "setInterval|triggerRefresh|postJSON|refresh("` → **0 命中**；三块组件取数全走 `useQuery` + GET（`FeedRadar.tsx:90/91/217`），「重试」按钮 `onClick={reload}`（`:65`）。**成立**。
- `setInterval` 生命周期（`SentinelHomePage.tsx:203-207`）：effect 依赖数组 `[collectMinutes]`，回调经 `readRefreshRef` 取最新闭包 → **定时器不随每次渲染重建**；cleanup `window.clearInterval(t)` 存在 → **卸载即停**。**成立**（写法瑕疵见 S2）。
- **但这条红线没有任何测试锁**（阻断 B1）。变异取证（`/tmp/v9b3B/fe/` = frontend 全量副本 + node_modules 软链，仓内未动）：

  ```bash
  # 把轮询回调的 void refetch(); 改成 void refresh();  (= POST /api/refresh, 正是被禁的自激)
  cd /tmp/v9b3B/fe && npx vitest run src/components/sentinel/SentinelHomePage.test.tsx \
      src/components/sentinel/feed/FeedRadar.test.tsx
  → Test Files 2 passed (2) / Tests 45 passed (45)
  npx vitest run            # 全量
  → Tests 1 failed | 790 passed (791)
    FAIL nav4_shell.test.tsx … Error: ENOENT '/private/tmp/v9b3B/docs/UNIMPLEMENTED.md'
  ```

  唯一失败是**副本路径伪影**（该用例越出 `frontend/` 去读仓库根 `docs/UNIMPLEMENTED.md`，见 S6），与本变异无关。**结论：把 DEV-0167 红线踩破，本批 791 道门全绿** —— 与 B2「四门照不出 CSS 漂移」是同一类"实现说修好了、门证不了"的状态。

### 6. 测试有效性抽查（Rule 9）

`FeedRadar.test.tsx` 13 用例总体扎实：数值断言而非存在断言 —— 闭环五步逐条 `toEqual(['01 发现','12','sn-progress-chip is-done'])`、分类柱高 `toEqual(['100%','43%','29%'])`（7/3/2 归一，换数据必红）、`kl:publish` 缺失回落 `kl:archived`、`limit` 失守仍 ≤3 且断言请求串含 `time_range=7d`/`limit=3`、UTC/本地日界用 `2020-01-01T00:00:00Z` 与 `todayIso()` 混排锁死、非 http(s) 降级为纯文本（`javascript:alert(1)`）。**这些是"业务逻辑变了会失败"的断言。**

空断言 / 名实不符清单（具体用例名）：

1. `FeedRadarOverview · 信号卡与 radar 卡 > 核心信号卡: 外链白名单 + AI 解读按钮跳转深读 + 来源时间` —— 用例名含「来源时间」，但全文**没有任何 `.sn-signal-meta` 断言**；把 `{lead.source} · {relTime(...)}`（`FeedRadar.tsx:161-163`）改成硬编码或删掉，本用例仍绿。
2. `FeedRegRadar > 监管条目点击打 view 埋点` —— 只断 `beacon` 被调 1 次 + URL=`/api/interest/signals`，**不断 payload 里的 item id 与 type='view'**；埋点打错条目/打错类型不会红（而 payload 恰是 DEV-0167/K3 学习回路关心的东西）。
3. `FeedSourceAlert > 失联与延迟同时报出, 「重试」只调 reload 不发采集请求` —— `usePipe` 被整体 `vi.mock`（`:33-35`），所以「reload 是只读 GET」这半句被 mock 顶替，断言实际只覆盖「组件自己不 POST」；该用例对 DEV-0167 的证明力弱于其文字承诺（真正锁 POST 的是 `SentinelHomePage.test.tsx:710-765` 既有 4 处 `callsWith(...,'POST')` 断言）。
4. `管道快照无 funnel → 五步降级为只依赖 stats/告警/简报` —— 只断 `rows[1][1]`/`rows[2][1]` 两个 0，未断 `is-current`/`is-done` 类名在降级态是否正确（done/current 判定是本批声明的核心口径）。
5. **`SentinelHomePage.test.tsx` 本批 0 个新增用例**（`git diff | grep -E "^\+\s*(it|describe)\("` → 空），58 行新增全是 fixture / fetch 路由 / 选择器改造；且 `grep -n "sn-overview|sn-reg-card|sn-radar|sn-source-alert|sn-daily-progress"` → **0 命中**。即：owner 侧写进 DEV-0471 的「渲染门 `mode !== 'scan'`」这条设计决策、`feedRef` 滚动锚点、三块在页内的实际挂载，**一条断言都没有**——现有 32 用例只是"容忍"了新块存在（因为 mock 补了新端点），不是验证它。
6. `hotspotCalls()` 新增 `!u.includes('intel_domain=compliance_regulatory')` 过滤（测试 diff:218-227）—— 排除理由（雷达自取一份快照与主列翻页口径无关）说得通，但副作用是：将来若主列真的误发合规域查询，"首条调用/调用次数"类断言会**静默失明**。
7. `FeedSourceAlert` 第一条用例把 `container.innerHTML === ''` 当健康态断言 —— 若整条组件因 props 取数失败而抛错未挂载，此断言同样成立（假阴性风险低，但与「三条件是『或』」的后半段相比，前半段证明力弱）。
8. `无头条 → 信号卡空态文案, 不渲染解读按钮` 里 `expect(container.querySelector('.sn-signal-card')?.textContent).toContain('暂无条目')` —— `.sn-signal-card` 与 `.sn-signal-card-empty` 同时命中同一节点，等于把上一行的存在断言重复了一遍（非错误，但冗余）。

### 7. 门禁复跑

```bash
cd frontend && npx vitest run     → Test Files 116 passed (116) / Tests 791 passed (791)   VITEST_EXIT=0
cd frontend && npx tsc --noEmit   → TSC_EXIT=0
cd frontend && npx vite build --logLevel error → BUILD_EXIT=0（仅 caniuse-lite 6 个月旧提示）
python3 scripts/generate_meta.py --check → META_EXIT=0
  OK: ARCHITECTURE.md matches code ({"jobs":56,"collectors":19,"routers":93,"services":147,"core_routers":73})
  OK: AGENTS.md 数字一致性校验通过 (7/7 文档) / 版本一致性校验通过
```

新文件确已入网：`✓ src/components/sentinel/feed/FeedRadar.test.tsx (13 tests)`、`✓ src/shell/shell-tokens.test.ts (2 tests)`、`✓ src/components/sentinel/SentinelHomePage.test.tsx (32 tests)`。**与声称的 116 files / 791 tests 完全一致，0 失败 0 跳过。判定：成立。**

### 8. git 卫生预检

```
 M DEV_LOG.md  M DEV_LOG_INDEX.md  M docs/CHANGELOG.md
 M frontend/src/api/knowledge.ts  M …/SentinelHomePage.test.tsx  M …/SentinelHomePage.tsx  M …/sentinel.css  M frontend/src/shell/shell.css
?? _v9shots/                                    ← 本批约定排除
?? docs/SENTINEL_V9_产品设计PRD_实现版.md        ← 本批约定排除
?? docs/sentinel-v9-linked-demo.zip             ← 本批约定排除
?? docs/devlog/archive-DEV-0457_DEV-0453.md     ← 应入库（docs/devlog 现有 26 个被跟踪文件，归档是仓库资产）
?? frontend/src/components/sentinel/feed/FeedRadar.{tsx,test.tsx}  ?? frontend/src/shell/shell-tokens.test.ts  ← 应入库
?? workspace/intel-20261202T1108Z.json  ?? workspace/tmp_ai_brain_fry.html  ?? workspace/tmp_fetch_article.py
```

- 三个约定排除项**都未被 `.gitignore` 覆盖**：`git status --short --ignored` 的 `!!` 名单里没有它们；`git check-ignore -v workspace/tmp_fetch_article.py` → exit 1（**未被忽略**）。`_v9shots/` 实测 18 个 png / **3.7MB** → 任何 `git add -A` / `git commit -a` 外加通配会一次性把 3.7MB 二进制与临时脚本带进提交。**判定：不成立（存在实际入库风险，见 B3）**。
- `workspace/` 仅跟踪 `.gitkeep`（`git ls-files workspace` → 1 行），这 3 个文件是其它会话（Pi 引擎 / 演练）产物，与本批无关 → 不得进入本次提交。
- 无 `dist/`、`__pycache__`、`.pyc` 混入工作区变更；`frontend/{dist,coverage,test-results}` 存在但已被忽略（未出现在 status）。
- 仓内另有 `frontend/src/components/sentinel/.mimosa/`（5 文件 / 104K hook-state 产物）由 `.gitignore:50` 的 `.*/` 规则忽略 → 不会入库，但注意该规则"忽略一切隐藏目录"过宽，会连带吞掉将来任何 `.well-known` 类目录，与本批无关，仅记录。

---

## 必须修复（阻断项）

**B1（高）— 新增轮询的 DEV-0167 红线无测试锁**
`frontend/src/components/sentinel/SentinelHomePage.tsx:197-207`。把轮询回调 `void refetch()` 改成 `void refresh()`（= POST /api/refresh 自激，正是本批文字上三令五申禁止的那件事），`SentinelHomePage.test.tsx` + `FeedRadar.test.tsx` 45/45 全绿、全量 790/791 绿（唯一失败为副本路径伪影）。这是本批唯一新增的"周期性自动行为"，却是四门唯一照不出来的部分——与 B2 的教训同构。
最小修复：在该测试文件加一例 `vi.useFakeTimers()` + `advanceTimersByTime(30*60_000)`，断言 `callsWith(fetchMock,'/api/refresh','POST')` 仍为 0 且 `/api/hotspots` GET 计数增加；顺带可锁 `collectMinutes` 变更后不重建定时器（`setInterval` spy 次数）。

**B2（高）— 守卫「同类漂移」口径不完整：检查域内仍有 12 处作用域级 IACVT，未修也未挂账**
按本批自设口径（`shell/*.css` + `components/sentinel/*.css` 的裸 `var()` 必须有定义）复算确实 DANGLING=0；但把"定义"理解为"该名字在任何 `.css` 出现过 `--x:`"会漏掉作用域，实测残留：

- `--sn-bg-panel`（唯一定义 `frontend/src/components/settings/settings-shell.css:26`，位于 `.settings-shell{}` 内）裸消费于
  `frontend/src/components/sentinel/sentinel-graph.css:55`（`.sentinel .kg-graphsvg{background:var(--sn-bg-panel)}`）、`:59`（`.sentinel .kg-canvas`）、`:92`、`:96`，
  `frontend/src/components/sentinel/sentinel-action.css:124`、`:138`、`:170`、`:277`、`:407`；
- `--sn-sans`（唯一定义 `settings-shell.css:33`）裸消费于 `frontend/src/components/sentinel/sentinel.css:337`（`.sentinel .flash-head h2{font-family:var(--sn-sans)}`）、`sentinel-action.css:116`、`:400`。

`.settings-shell` 是 `.sentinel` 的后代而非祖先，故在知识库图谱页/行动页里这 12 处仍是 guaranteed-invalid → `background` 退化 transparent、`font-family` 退化 initial。同类问题也活在 `.ts/.tsx` 内联 style：`components/sentinel/action/stageStyles.ts:46`、`components/sentinel/action/CaseStage.tsx:59`（守卫域外）。
这批引用不是本批引入（`git log -S` → `b6a4814` 2026-11-11），但 DEV-0471 把"同类漂移"宣布为已由守卫补齐、挂账只登记 index.css 2 项（`DEV_LOG.md:40`），属**修一半 + 未 fail-loud**。
最小修复（二选一，都不越 Rule 3）：① 在 `shell.css` 的 `.sentinel` 转发块补 `--sn-bg-panel:var(--bg-card); --sn-sans:var(--font-sans);` 两行（与既有 `--sn-bg-lift` 同源，无新色值）；② 若判定越界，则把上述 12 + 2 处按文件:行号写进 DEV-0471 挂账，并把守卫注释里的口径明确成"仅名字级、不分选择器作用域"，防止下一批把它当成完整防线。

**B3（中）— 提交面未收口：约定排除项与无关临时产物都在未忽略状态**
`_v9shots/`（18 png / 3.7MB）、`workspace/intel-20261202T1108Z.json`、`workspace/tmp_ai_brain_fry.html`、`workspace/tmp_fetch_article.py` 均 `git status` 可见且 `check-ignore` 判为未忽略。收口提交必须走显式路径（含 `docs/devlog/archive-DEV-0457_DEV-0453.md`），或先把 `_v9shots/`、`workspace/*`（保留 `.gitkeep`）补进 `.gitignore`。

---

## 建议但不阻断

- **S1** `shell.css:45/46`：`--sn-mint-dim` 与 `--sn-mint-soft` 现转发到同一个 `var(--mint-dim)`（tokens.css:141 无 `--mint-soft` 正典）。本批一边删 7 项零消费者空壳，一边留了一个同名异义的重复别名（DEV_LOG:24 已自认"5 项目标名改回"含此项）。建议后续要么删 `--sn-mint-soft`（3 个消费点改用 `--sn-mint-dim`），要么在 L1 补真 `--mint-soft`，别留两个名一个值。
- **S2** `SentinelHomePage.tsx:197-202`：`readRefreshRef.current = () => {...}` 在 render 体内赋值 = render-phase 副作用；并发渲染下被丢弃的渲染可能覆盖 ref。建议移入 `useEffect(() => { readRefreshRef.current = fn })` 或包 `useCallback`。行为上当前可用，不阻断。
- **S3** 轮询用 `refetch()` 会把分页重置回第 1 页（`useHotspotData.ts:199-203` 清 pageData + `setPage(1)`）。与 SSE `collect_done` 路径同语义（既有设计），但定时器会在**没有采集事件**时周期性打断用户翻页。建议 `page === 1` 才 refetch，或只 `invalidate('feed:')`。
- **S4** `SentinelHomePage.tsx:341` 文案「SSE 已连接 · 每 {collectMinutes} 分钟自动采集」与本批轮询"只读、不触发采集"并存，易被读成前端在自动采集（实际是后端 APScheduler）。建议改成「后端调度每 N 分钟采集 · 页面到点只读刷新」。另：`collectMinutes` 只在 `:104` 从后端 `interval_minutes` 写入，`Math.max(…,1)*60_000` 的兜底合理。
- **S5** 文档-实现漂移：`DEV_LOG.md:15` 把闭环五步写成「raw / refine / link / structure / publish」，实现渲染的是「发现 / 解读 / 沉淀 / 行动 / 输出」（`FeedRadar.tsx:104-110`，`funnel` 只取 `kl:link`/`kl:publish`/`kl:archived`）。按根 AGENTS「spec 漂移禁止：同 commit 修正文档或代码」，本条应随批改掉措辞。
- **S6** `frontend/src/routes/__tests__/nav4_shell.test.tsx` 的「UNIMPLEMENTED 台账」用例读仓库根 `docs/UNIMPLEMENTED.md`（越出 `frontend/`），在 frontend 被单独复制/裁剪的环境下必红（实测 `ENOENT /private/tmp/v9b3B/docs/UNIMPLEMENTED.md`）。非本批引入，建议改显式 repo-root 解析或加 skip 说明。
- **S7-S10** 测试断言补强见「逐条结论 6」第 1/2/3/4/5/6 项：`--sn-signal-meta` 未断、埋点 payload 未断、`mode !== 'scan'` 渲染门零断言、`hotspotCalls` 过滤带来的失明。其中 **第 5 项（首页 0 新增用例）建议随批补 1-2 例**，其余可挂账。
- **S11** 守卫可再加一条低成本元断言：`expect(allCss.length).toBe(11)`（或在注释里写死当前基线），使"新增 .css 文件"必然显式表态，避免将来检查域悄悄扩大/缩小。

---

## 我无法判定的缺口

1. **浏览器像素 / 层叠生效取证不可用**：三主题（默认亮 / dark / paper）下 `--sn-*` 的实际渲染色、`≤900` 侧栏抽屉、`560` 档 topbar、以及 paper 覆盖块改 `--red` 后的观感，均无法验证。DEV-0471 挂账 2 自陈同样缺口（`Browser is not ready`）。**特别是 B2 那 12 处 IACVT 的实际视觉后果（图谱卡是否真透明）只能由源码作用域推断，未经渲染确认。**
2. **取值语义正确性无客观判据**：`--sn-cat-vc→--color-startup`（与既有 `--sn-cat-startup` 经 tokens.css:96 最终同值）、`--sn-cat-git→--color-github` 是否即设计意图、`--sn-mint-soft` 该不该与 `--sn-mint-dim` 合并，属设计裁决，我不判。
3. **demo zip 对账未复算**：本视角不重跑层叠复算器，DEV-0471 里 demo 字面值类（16px 圆角、`min-height:226px`、24px 标题、`.sn-ghostbtn`/`.sn-progress-chip` 次级几何、以及"渐变→纯色""9px→10px""白字→`--sn-lime-ink`"三处对 owner 裁决的可见性例外）留待视角 A / owner 复核，尤其 `DEV_LOG.md:32` 自陈的「这是对 owner『以 demo 为准』裁决的一处可见性例外，请 owner 复核」我没有裁决权。
4. **后端 `GET /api/secnews/stats` 返回 `new_today` / `top_categories` 的字段可得性**未做线上实数据核对（只确认 `frontend/src/api/secnews.ts:158` 存在该函数、以及 `DEV_LOG` 所指 `secnews_dashboard.py` 消费面）；若线上该端点字段名不同，闭环「发现」步与 radar 数字会静默为 0（现有测试全用 mock，照不出来）。
5. **DEV-0167 之外的历史批次状态**未审（本批仅覆盖 5 modified + 3 untracked）。

## 复核方法与可复现资产

- 只读命令 + 副本变异：`/tmp/v9b3B/mut/`（CSS 树 + 守卫 + 独立 vitest 配置）、`/tmp/v9b3B/fe/`（frontend 全量副本，node_modules 软链）
- 复算脚本：`/tmp/v9b3B/audit.py`（守卫逻辑移植）、`/tmp/v9b3B/blocks2.py`（tokens.css 主题块归属）、`/tmp/v9b3B/counts.py`（定义域/引用域计数）、`/tmp/v9b3B/snscan.py`（跨作用域 `--sn-*` 扫描）
- 门禁日志：`/tmp/v9b3B/vitest.log`、`tsc.log`、`meta.log`、`build.log`、`m4.log`
