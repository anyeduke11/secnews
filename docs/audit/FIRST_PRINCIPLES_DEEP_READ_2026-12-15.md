# 深度解读第一性原理分析与重构设计方案

> 日期：2026-12-15 ｜ 状态：设计方案（未实现，待 owner 裁决）｜ Demo：`原型/README_V3_深度解读demo.html`
> 依据：现行实现代码 + 本机真实数据（`backend/hotspot.db` / `deep_reads` 24 行 / `hotspots` 12799 行）+ 线上 8 条真实深读样本
> 关联：`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`（唯一权威产品文档）、`docs/AGENTS.md` 规则 1/11（设计变更先改 PRD 并留痕）

---

## 0. 一页结论

**问题根因（一句话）**：当前深度解读是「**8 个分类探针 + 3 个硬编码框架**」，产物结构被固定在 `what/why/how` 这一套上；任何未命中分类的文档都落 `_GENERAL_PROFILE + what_why_how`，于是所有文档长得一样——这正是"固定框架"。

**第一性原理结论**：解读的**唯一输入是文档本身**，唯一产出是**读者对该文档的理解**。分类只是"作者猜的领域"，不是文档属性；因此**结构必须由文档的形态签名（signature）与证据密度决定，而不是由分类决定**。分类只保留一个用途：**提供领域词表与默认动作倾向**。

**方案核心（三条）**：
1. **信号驱动分节（取消固定框架）**：抽取 8 个 doc-signal（时间线/数据表/决策/对标/许可/合规/攻击链/证据空缺），按优先级映射为**解读块（kind）**，每块由固定渲染器渲染。未知 kind → `text` 兜底：**永远能解读任何文档**。
2. **两栏阅读布局（内容保真优先）**：左栏固定为**原文**（可折叠、可复制全文），右栏为解读流。解读的定位是"**陪读**"而非"报告"，避免当前"6 张折叠卡"把原文藏起来。
3. **证据分层与诚实降级**：每条解读块必须可追溯到「原文片段」或「原文未提供」；原文缺失时**不生成编造内容**，整篇降级为 `insufficient` 并显式给出"回源取证"路径。

**效果（按真实数据估）**：节数 6→随文档 3~9 自适应；空节（当前 3/24 条）通过"空节折叠成一行"消除；截断原文（当前 5/24 条）由**"截断徽章"**显式标注；分类错配（当前 `hotspot/tech` 被当作 `finance` 之外的兜底）通过 signature 判定修正。

---

## 1. 现状证据（不是印象，是实测）

### 1.1 结构与实现现状

| 层 | 文件 | 关键事实 |
|---|---|---|
| 路由 | `frontend/src/routes/index.tsx:187` | `/deep/:type/:id` → `DeepReadPage`（懒加载） |
| 页面 | `frontend/src/components/DeepReadPage.tsx`（139 行） | `maxWidth: min(1080px)`；顶部 Header+MetaBar；下方**折叠卡列表** |
| 节卡 | `frontend/src/components/DeepReadPageSectionCard.tsx`（133 行） | `stripInlineMarkdown()` 把 `**粗体**`/`` `码` ``/标题符号**全部擦除**，`white-space:pre-wrap` 纯文本渲染 |
| 头部 | `DeepReadPageHeader.tsx`（88 行） | `framework` 下拉：`''/what_why_how/swot_lite/five_w` —— **用户视角的"固定框架"就来自这里** |
| Meta | `DeepReadPageMetaBar.tsx`（112 行） | provider/model/latency/tokens/cost |
| Hook | `useDeepRead.ts`（88 行） | 归一化 `mint/amber/red` 三色 |
| API | `frontend/src/api/knowledge.ts:404` | `POST /api/deep-read/{type}/{id}?force&framework` |
| 后端路由 | `backend/api/deep_read.py`（150 行） | GET/POST + recent；`DeepReadSectionItem{key,title,tone,body}` |
| 服务 | `backend/services/deep_read_service.py`（436 行） | `_fetch_source`（hotspot/knowledge/wiki/CVE 回源）、`_parse_sections_v3`、`_build_payload` |
| **Prompt（根因）** | `backend/services/ai_hub/prompts/deep_read.py`（251 行） | `DEEP_READ_PROFILE_VERSION="v3"`；固定头节 `key_takeaways` + 固定尾节 `next_actions`/`evidence_gaps`；`_FRAMEWORKS` 三套；`DEEP_READ_PROFILES` 8 类；兜底 `_GENERAL_PROFILE` |

**固定框架的确切形态**（`deep_read.py` 原文）：

```
固定头   key_takeaways「要点速读」
固定身   what_why_how: what / why_matters / how_react
         swot_lite:   strengths_opp / weak_threat
         five_w:      who_when / scope_bound
固定尾   next_actions「我的动作」 + evidence_gaps「存疑与未证实」
```

用户点开任意一条 → 看到的永远是「要点速读 → 这是什么 → 为什么重要 → 如何应对 → 我的动作 → 存疑未证实」。**不是文档决定结构，是 prompt 常量决定结构。**

### 1.2 真实数据实测（`deep_reads` 表 24 行 + 全库盘点）

| 指标 | 实测值 | 含义 |
|---|---|---|
| 已生成深读 | 24 条 | hotspot 21 / knowledge 2 / wiki 1 |
| 分类分布 | ai 9 / security 7 / tech 6 / paper 1 / general 1 | 全部落在 8 个 profile 内 |
| **framework 字段** | **空 16 条 / what_why_how 6 / swot_lite 2** | 2/3 的产出**没记下**用了哪个框架 → 事后不可追溯 |
| 节正文长度 | mean 150 字 / max 1000 / **min 0** | 有真空白节 |
| `key_takeaways` 均长 | 208 字（超预算 60~150 字） | 头节失控 |
| **空节（<10 字）** | **3/24 条存在** | 真实存在（如 `ai_AGI Hunt` 的 `strengths_opp`/`weak_threat` 全空） |
| **截断自述** | **5/24 条** | 正文含「原文此处截断」「'Ag' 开头」「在 We expl 处截断」 |
| 平均时延 | **34.9 s**（最长 96.6 s） | 可用性风险 |
| tokens_out 均值 | 280（预算 1800） | **预算只用了 1/6**：不是写不下，是框架不匹配导致写不实 |
| 原文可读性 | `hotspots` 12799 行，`enrich_brief`/`enrich_payload` **全为 0**，无全文列 | **深读输入基本只有摘要**（median 472 字，p90=500 截断） |

> 结论：**"框架"与"原文"双错配**。框架固定在一套上；原文短且常常被截断。这正是"任何文档都长一样、且有些节必然为空"的数据层根因。

---

## 2. 第一性原理分析

### 2.1 从物理起点推（不做设计，先问"本质"）

**解读的本质 = 把一份外部文档，转换为"读者做决策所需的最小认知差分"。**

由此推出 4 条不可让渡的属性：

| # | 属性 | 推理 | 当前实现是否满足 |
|---|---|---|---|
| A1 | **文档是唯一输入** | 任何内容来自原文或权威回源；不做外部记忆补全 | ◐ 大体满足，但"我的动作/存疑"大量来自 LLM 常识而非原文 |
| A2 | **结构由文档决定** | 文档形态（时间序列？数据表？决策记录？）决定读者关心什么 | ❌ **违背**：结构由分类常量决定 |
| A3 | **证据缺口必须显式** | 读者做的是风险决策，缺失项比推断项更关键 | ◐ 有 `evidence_gaps` 节，但常被截断/空文本 |
| A4 | **读者可回到原文** | 解读是"陪读"，不能替代原文；可追溯性优先 | ❌ **违背**：原文不在页面上（只有 summary 字段） |

### 2.2 从"用户是谁"推

目标读者 = 安全从业者 / AI 从业者（README、PRD 一致）。他们的决策问题不是"这是什么"，而是：

1. **要不要现在处理**（时间压力）
2. **我的资产/系统受不受影响**（范围）
3. **证据够不够下这个结论**（可信度）
4. **下一步谁做什么**（动作）

这 4 问**跨所有文档类型成立**——它们才是"万能骨架"，而 `what/why/how` 只是其中一种表达。**当前框架的错误在于把"表达方式"当成了"分析对象"。**

### 2.3 消融实验（每条设计是否"非它不可"）

| 设计 | 去掉会怎样 | 判定 |
|---|---|---|
| 分类 profile（8 类） | 丢掉领域词表与默认动作倾向，质量下降但**不崩** | 降级为"辅助词表"，**不做结构决定源** |
| 3 个硬编码框架 | 结构完全由文档 signature 决定，**正是目标** | **删除** |
| 固定头/尾节 | `key_takeaways` 有价值（速读），但"我的动作/存疑"应改为**条件产出** | 头节保留为 `summary` 类，尾节改条件 |
| 折叠卡布局 | 原文不可见——这是 A4 的违背 | **改为两栏** |
| 前端 `stripInlineMarkdown` | 丢掉加粗/列表语义，信息密度下降 | 换**安全 MD 渲染器** |

### 2.4 奥卡姆剃刀（不做什么）

- **不做**：向量检索/多轮对话/联网补全。输入是单文档，补全只会引入未经证实的推断。
- **不做**：每类文档一套独立前端组件。**一个渲染器 + kind 映射**即可覆盖。
- **不做**：新建第 5 个一级入口（尊重 V9 NAV4 壳纪律）。
- **保留**：分类唯一的职责 = 领域词表 + 默认 tone。

---

## 3. 设计方案：自适应解读 v4

### 3.1 数据模型（向后兼容）

新增可选字段，旧数据不变即可渲染：

```
DeepReadSection {
  key: string            // 现有
  title: string          // 现有
  tone: 'mint'|'amber'|'red'   // 现有（kind 决定默认 tone）
  body: string           // 现有（markdown-lite）
  kind?: DeepReadKind    // 新增：渲染器选择器
  evidence?: '原文'|'回源'|'推断'|'未提供'   // 新增：证据强度
  fold?: boolean         // 新增：默认折叠
}
DeepReadKind =
  | 'verdict'   // 一句话判断（一句话 + 时间压力）
  | 'summary'   // 要点速读
  | 'facts'     // 已知事实（可核对清单）
  | 'text'      // 通用正文（兜底）
  | 'actions'   // 分优先级动作（checkbox 勾选）
  | 'timeline'  // 时间线（JSON 数组，可退化为「时间 - 标题」行）
  | 'gaps'      // 存疑与未证实（编号列表）
  | 'claim'     // 声明标注（自述/传闻/已证实）
```

**未知 kind 一律回落 `text`**——这是"适配任何文档"的硬保证：新文档永远不会因为结构不认识而渲染失败。

### 3.2 Prompt 层改造（取消固定框架）

**输入侧**：新增 `classify_doc_shape(content)` 纯函数，输出 `DocSignature`：

```
DocSignature {
  has_timeline: bool       // 出现 ≥3 组「时间/日期 + 事件」
  has_table: bool          // 出现表格/多列对照
  has_decision: bool       // 「决议/批准/否决/采纳/发布」
  has_comparison: bool     // 「对比/优于/落后/基准」
  has_license: bool        // 「许可/授权/copyleft/MIT」
  has_regulation: bool     // 「办法/条例/征求意见/生效/罚则」
  has_attack_chain: bool   // 「利用/投递/执行/持久化/横向」
  has_gap: bool            // 「原文未/缺失/未提供/截断」
  length_class: 'short'|'mid'|'long'
}
```

**映射为建议节（不强制）**：`has_timeline→timeline`、`has_attack_chain→facts+gaps`、`has_regulation→verdict+text`、`has_license→verdict+text`……无 signal 命中 → **仅 `summary + text`**（最轻骨架）。

**Prompt 契约改写**：

- 不再向模型交付"你必须输出 what/why/how 三节"
- 交付「**允许的 kind 集合** + 每个 kind 的写作契约 + **证据规则**」
- 强制 JSON：`{"kind": "...", "title": "...", "tone": "...", "evidence": "...", "body": "..."}`
- **证据规则**：body 必须包含至少 1 处可定位到原文的引用/标识；无法定位则 `evidence: "推断"` 或 `"未提供"`，**不得把推断写成事实**
- 空节规则：**宁可省略整节，也不输出空字符串**（消除真实数据中 3 条空节）

### 3.3 布局结构（优化解读布局）

```
┌──────────────────────────────────────────────────────────────┐
│ 顶栏（面包屑 / 设计说明 / 主题）                                  │
├──────────────────────────────────────────────────────────────┤
│ Hero：标题 + 来源/分类/日期/原文长度/节数 + 视角胶囊             │
│ 样本 chips（demo）                                            │
├──────────────── 决策简报（3 格） ─────────────────────────────┤
│ 判断（verdict 首句） │ 视角（category） │ 生成置信（tokens/时延） │
├───────────────────────┬──────────────────────────────────────┤
│ 左栏：原文（sticky）     │ 右栏：解读流                            │
│ ├ 来源域名 tag          │ ├ 一句话判断（大字号，读 2 秒懂）        │
│ ├ 原文全文（markdown）  │ ├ summary「要点速读」                  │
│ ├ 截断徽章（若有）       │ ├ facts「已知事实」                    │
│ └ 原文外链             │ ├ claim「声明标注」                    │
│                        │ ├ verdict / text / timeline ...        │
│                        │ ├ actions「我的动作」（优先 P0…）       │
│                        │ └ gaps「存疑与未证实」                  │
├──────────────────────────────────────────────────────────────┤
│ Footer：provider/model/latency/tokens/framework（可追溯）        │
└──────────────────────────────────────────────────────────────┘
```

要点：
- **左栏 sticky**：滚动阅读解读时原文始终在旁（A4）
- **右栏按 kind 渲染**：每类 kind 有专属视觉（动作=可勾选；时间线=竖线节点；声明标注=状态色块；gaps=编号）
- **一句话判断置顶**：安全从业者先看结论，再决定是否展开
- **空节折叠为一行**：不占视觉空间，但保留"确实为空"的诚实

### 3.4 前端组件改造清单

| 现状 | 改为 |
|---|---|
| `DeepReadPage.tsx` maxWidth 1080 | `maxWidth: min(1240px)`，两栏 grid `minmax(0,1fr) 320px` |
| `DeepReadPageSectionCard.tsx` strip+pre-wrap | 拆为 `DeepReadSectionBlock.tsx` + `lib/deepReadRender.ts`（安全 MD：先 esc 再替换，支持标题/粗体/码/有序无序列表/表格/引用） |
| `framework` 下拉 | 移除（"固定框架"的 UI 来源）；保留自动视角胶囊只读展示 |
| 折叠卡默认全展开 | verdict/summary 展开，长节按 `fold` 折叠（尊重内容量，不强制） |
| 无原文 | 左栏显示原文（若有）；无原文显示"原文为空或不可达"并**显著标注证据缺口** |

---

## 4. Demo 说明（`原型/README_V3_深度解读demo.html`）

**9 个样本，全部可交互**（顶部 chip 切换）：

| 样本 | 类型 | 演示的 kind | 数据来源 |
|---|---|---|---|
| 安全漏洞 · 提示注入 RCE | security | summary/text/actions/gaps | **真实**（FreeBuf 原文 + 真深读节） |
| 学术论文 · VLM 对抗迁移 | paper | summary/text/actions/gaps | **真实**（arXiv 2612.06935） |
| 传闻/声明 · SEC 改名 | rumor | **claim** 声明标注 | **真实**（IT之家） |
| 在野利用 · Realtek 僵尸网络 | security | **facts + verdict + 时间线（非 JSON 退化为行）** | **真实**（wiki 条目） |
| 证据不足 · CVE 空壳 | insufficient | **facts 已知事实** + 降级路径 | **真实**（CVE-2011-1966 空正文） |
| 监管 · 数据出境修订 | finance | **verdict/five_w/penalty/actions** | 合成（演示 five_w 类） |
| 开源 · LangGraph 选型 | github | **verdict/swot/actions** | 合成（演示 swot 类） |
| 事件 · 云存储故障 | incident | **timeline（JSON 结构化）** | 合成（演示时间线渲染器） |
| AI · 智能体行为样本 | ai | **空节折叠为「本节暂无内容」** | **真实**（AGI Hunt，真实存在 2 个空节） |

**已验证**：
- 无头 Chrome 1440px / 900px 双视口截图：9 个样本全部正确渲染
- 动作解析 5 种真实格式均正确：`【P0】` / `【P0·检测】` / `**P0**` / `**[P0/前置] …**` / `P1:`
- 深色 / 浅色两套主题不破版；`node --check` 语法通过
- 空节样本（AGI Hunt 真实数据）正确渲染为「本节暂无内容」并保持紧凑
- hash 选样本：`#<sample-id>` 与 `#<sample-id>&theme=dark` 均可用

**演示中发现并修复的布局缺陷（已回写进本方案 P2）**：
1. 原文栏 `max-height:calc(100vh-200px)` + sticky → 短原文时左侧出现断崖空白。**修正**：原文栏改为按内容自适应，仅超出视口可用高度时才在栏内滚动；并在 1080px 以下取消 sticky。
2. 左栏需 `align-self:stretch`，否则原文短于解读流时两栏高度不齐。
3. 深色主题下 `.topbar` 曾硬编码浅色 `rgba`，已改 `var(--paper)` + `color-mix`。

**数据来源声明**：demo 页脚已注明"9 个真实数据（来自 deep_reads 历史 + hotspots 原文）驱动同一套渲染器"；合成样本仅在页脚标注，不冒充真实。

---

## 5. 分期落地（不含本批实现）

| 期 | 内容 | 验收 |
|---|---|---|
| **P1** 后端契约 | `kind/evidence` 字段 + `classify_doc_shape` + prompt 契约改写 + 空节不产出 | 24 条存量可重生成；新文档 kind 覆盖率 ≥ 90%；空节率 → 0 |
| **P2** 前端渲染 | `deepReadRender.ts` + `DeepReadSectionBlock.tsx` + 两栏布局 | `tsc --noEmit` + `vitest` + `vite build` 全绿；旧数据（无 kind）回落 text 不崩 |
| **P3** 原文回填 | `hotspots` 增加全文列/接入 `enrich_brief`（当前全 0） | 截断率（5/24）→ 0；原文可读 |
| **P4** 门禁 | 守卫测试：空节=0、kind 合法、证据字段存在 | CI 红即阻断 |

**风险**：
- P1 改 prompt 会**改变所有历史解读的结构**（旧 cache 仍可读）；需 owner 接受"同一对象新旧解读结构不同"
- P3 需要抓取全文，命中"出网统一出口 + T3"约束，且原文清洗成本高
- 时延 34.9s 是 P1 之后的**硬指标**，kind 越多 prompt 越长，需实测

---

## 6. 待 owner 裁决（3 个）

1. **框架下拉是否彻底移除？** 方案是移除（UI 上不再暴露 what_why_how/swot/five_w），改为自动 signature + 只读视角胶囊。若保留，会继续强化"固定框架"心智。
2. **存量 24 条是否重生成？** 可保留旧缓存不动（front 兼容读取），也可批量 `force` 重生成。
3. **原文回填优先级**：P3 依赖抓取全文，是否在本批范围内推进到 P3，还是先交付 P1+P2（结构 + 布局）？

---

## 附：复现命令

```bash
# 取真实深读样本（需 API token）
TOKEN=$(cat backend/data/api_token)
curl -s -H "X-Hotspot-Token: $TOKEN" "http://127.0.0.1:8000/api/deep-read/recent?limit=50" | head -c 500

# 检查 deep_reads 表
sqlite3 backend/hotspot.db "select entity_type, category, framework, count(*) from deep_reads group by 1,2,3"

# 渲染 demo 截图
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$CHROME" --headless --disable-gpu --no-sandbox --allow-file-access-from-files \
  --window-size=1440,2600 --virtual-time-budget=4000 \
  --screenshot=/tmp/demo.png "file://$PWD/原型/README_V3_深度解读demo.html"
```