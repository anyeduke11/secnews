# 附录：全站走查原始日志（2026-12-05）

> 本文件是《全站功能走查与代码审计报告》（FULLSITE_AUDIT_2026-12-05.md）的逐页走查证据日志，内容为走查过程中的实时记录原文（含走查中段的临时结论与后段更正，如 F-23 对 F-01 的更正）。六份独立审查原文与 52 张截图在本机 `dev_data/audit_20261205/`（gitignore，未入仓）。

# 全站走查证据日志（隔离实例 8766/8898，2026-12-05）

> 环境：后端 `HOTSPOT_PORT=8766` + 前端 `8898`（`dev_data/audit_20261205/audit.env`），数据 = 生产库只读备份副本（主库 11,386 条 hotspots，integrity ok），wiki/data/engine 目录全部隔离；调度器关闭、启动追抓关闭。
> 前置指纹：`evidence/prod_manifest_before.json`（hotspot.db sha256 ae440b34… / warm 1b736d5b… / llm-wiki-2.0 7,986 文件 / workspace 14 文件 / data 4,432 文件）。
> 视口 1440×900（V9 demo 桌面基准档）。控制台读取能力不可用 → 以「后端访问日志非 2xx + 页面可见错误态」为错误证据。
> 自动化注意：Playwright 定位器点击在本应用频繁 3s 超时（元素未被遮挡、可见可用），坐标点击正常 → 判定为 IAB 自动化可达性判定问题，**不计为产品缺陷**。

## 进度（36 真实页）

| # | 路径 | 状态 | 截图产物（call_ 前缀） |
|---|---|---|---|
| 1 | `/` | ✅ 首屏+DOM | e1717df7 (DOM), c92b08bc |
| 2 | `/work` | ✅ 两 tab | 8fb3be83 / a16f07a5 / bdd52557(full) |
| 3 | `/knowledge` | ✅ | 96103154 |
| 4 | `/knowledge/import` | ✅（经「新建知识库」进入） | 42b384f8 |
| 5 | `/knowledge/process` | ✅ | 2ad03808…990c55a6 |
| 6 | `/knowledge/compile` | ✅ | 2ad03808…2a247af5 |
| 7 | `/knowledge/compound` | ✅ | 889f093f…15583789 |
| 8 | `/knowledge/imported` | ✅ | 889f093f…04ca3f94 |

## 已坐实发现（走查侧）

### F-01 首页隐藏二级导航 →「历史」页全站零入口（P1，IA）
- 证据：`frontend/src/shell/MenuNav.tsx` `shouldShowSubTabs = showSubTabs && bandItems.length > 0 && pathname !== '/'`；`/` 的 ARIA 快照 URL 集合只有 `/ /work /knowledge /settings /secnews/pipeline /action /quality/rejection`，无 `/history`。
- 静态引用统计（`tools/route_refs.py`，排除路由表/menuOf/测试）：`/history` 仅 1 处（`components/sentinel/feed/FeedControls.tsx`，而该组件挂在孤儿页 `/secnews/feed`）；`/secnews/feed` `/secnews/knowledge` `/secnews/analyze` `/secnews/observability` `/knowledge/khub` `/knowledge/heatmap` **0 引用**；`/reader/:id` 仅自引用。
- 影响：36 个真实页面中至少 7 个只能手敲 URL；资讯雷达的「采集管道」只能靠侧栏心跳卡链接进入。

### F-02「今日」口径在同一屏内互相矛盾（P1，可信度）
- 首页「今日情报闭环进度」：01 发现 36 / 02 解读 0 / 03 沉淀 **4949** / 04 行动 93 / 05 输出 1 —— 标「今日」但 4949 是累计 publish 数（与侧栏管线漏斗 publish 4949 同值）。
- 「今日收录」三个值并存：侧栏卡 **91 篇**（全站常驻）/ 首页大卡 **36**（今日新增情报）/ 工作台「今日情报 **162**（滚动 24h 收录）」。
- 首页右栏「AI 抽取 **今日** 5052 条」与知识库「编目条目 5052」同值 → 5052 是累计总量，被标成「今日」。

### F-03 简报正文渲染与可读性缺陷（P2）
- `/work` 今日简报：markdown 一级标题以纯文本出现在段落里（`# 工作流日报 2026-12-05 (第 4 期)`），其下小节却是 h4 —— 标题层级渲染不一致。
- 正文外泄内部 ULID：`最老case RHGFU4JL53DRA6QSRDEGLKHQOK已挂起2122.5小时，最老advice ZHGGYZ4772C4AGHHRXKMIFNZJP滞留134.6小时`；`signal→case 分诊时延: P50 138918.0 / P90 138918.0 秒 (样本 1)`（样本 1 也报 P50/P90）。
- 行动清单每条 `match 0.00`（4/4 可见项全为 0），与「match_score 阈值 0.5」口径矛盾。

### F-04「本周行动」SLA 队列不可读（P1）
- 标题即哈希：`漏洞修复: 01866e1cc7d1fa29477817ef304c75 (critical)`、`建议响应: emergency`（英文枚举名）；8/8 全部 `overdue`，卡片上只有「处理」没有「关闭/豁免/延期」。

### F-05 采集内容质量问题直接进入用户界面（P1，相关性）
- HackerNews 条目摘要 = 元数据原文：`Article URL: … Comments URL: … Points: 1 # Comments: 0`；该文本出现在首页「今日一句话」与「受管信号」面板。
- 24H 流 52 条「待读」里过半为消费电子/财经/游戏（IT之家：三折叠手机、AppleCare 调价、国信证券 B 浪反弹、比特币暴跌…），安全从业者信噪比低。
- 同一事件重复出现：Shkreli P=BQP 两条（两源）、Anthropic 回应限速（监管雷达 + 待读）、Bill Gates（次级重点 + 待读）、YouTube（中英两版）→ 跨源事件聚合/去重未生效或未开启。

### F-06 内部术语与原始 ID 外泄到 UI（P2）
- 首页右栏：`受管信号 (v1.0 能力区块)`、`material:mat765d67ea2bcb24f7b650e397 · unverified`、原始 ISO 时间 `2026-12-02T04:27:42+00:00`、50 个「立项」按钮；「情报待确认」20 个按钮的可访问名称是 `查看情报 df333de601dd4e658a305dbeec22912b`。
- 「今日 SIGNAL 0 条」与下方「受管信号」50 条并存 —— 两种「信号」概念同名。
- 知识域页可见文案：`C4 · HOTSPOT 独立方案 知识/执行按钮组（与 dsh-SecNews P3 并列竞争）`（dsh 已于 2026-11-24 整体退役）；`SOUL 画像`；概念名后缀 `(Skill 资产)`（skills 域已删）。
- 侧栏管线漏斗用英文阶段名 raw/refine/link/structure/publish/deduped/archived/unknown，并靠 tooltip 解释「统计对象与管线实际读写对象不同」。
- 页脚硬编码 `本地运行 · 无云端依赖`（实际调用云端 LLM）与 `每 30 分钟自动采集`（不反映实际调度状态）。

### F-07 知识域 4 页 75% 同构（P2，IA）
- `/knowledge/import|process|compile|compound` 共用 KnowledgeLayout 头部（主路径 2 卡 + 4 领域卡 + 快捷模式 6 按钮 + 知识展示入口），独有内容全部在首屏折叠线以下；4 页在二级导航条上均高亮「知识总览」。
- `/knowledge` 首页主按钮「**新建知识库**」实际行为 = 跳转 `/knowledge/import`，不存在新建流程（误导性 CTA）。
- `/knowledge` 指标瓦片「质量 24h = 7346」无单位无口径。
- `/knowledge/process` 知识图谱节点标签大量重叠、`(Skill 资产)` 后缀。
- `/knowledge/imported`：原始 ISO 时间戳 `2026-12-04T11:46:41.415790+00:00`、类型标签重复 `手动收藏 · 手动收藏`、段落截断残留 `— dev`；「实时资讯」里混入 Apple Watch 皮肤刺激/《极限竞速》/GTA 等与安全无关条目。
- `/knowledge/compound`：学习路径「暂无学习计划」、掌握度「暂无掌握度数据。请先编译知识库。」（两块核心区皆空）；创作日历渲染 **370 个「×」删除按钮**；ARIA 快照 2,090 行。

### F-08 KPI 表（工作台·能力验证）（P2）
- K2 建议覆盖率近 7 日 0.0%~12.5%，目标 ≥70%；K3 可执行度单元格 `0.000/1`（数值与分子分母无分隔）。

## 启动期观察（后端日志）
- `backend.services.process_supervisor | supervisor started %s: %s` —— 日志占位符未格式化（lazy logging 参数缺失）。
- `migration numbering gap: files cover 1..150 but missing 066, 067, 068, 069`（已知，信息级）。
- 启动即对外发 HEAD 请求拉 MITRE STIX bundle（`Connection reset by peer` → 回落本地缓存）：关闭调度器/追抓后仍有启动期出网。
- `GET /api/health` 在 `HOTSPOT_DISABLE_SCHEDULER=1` 下返回 `status: degraded`（scheduler not started）。

## 待办走查
/knowledge/v1 /knowledge/review /knowledge/heatmap /knowledge/khub /knowledge/library /knowledge/graph /history /settings /report /maint /quality /action(3) /cases/:id /action/events /secnews(feed,pipeline,knowledge,analyze,analytics,observability) /tags /extract /search /deep/:type/:id /reader/:id + 16 条重定向 + 首页交互（搜索/时间范围/筛选/导入URL/点赞点踩收藏/深读/AI解读）+ 响应式 900/560 档

---

## 第二批走查（12:28–12:37）追加发现

### 进度更新：已完成 16/36
| # | 路径 | 状态 | 截图产物 |
|---|---|---|---|
| 9 | `/knowledge/v1` | ✅ | db8832c3…85f4eda7 |
| 10 | `/knowledge/review` | ✅（空态；截图超时 1 次） | — |
| 11 | `/knowledge/heatmap` | ✅（空态） | a73c4a0a…4f2b5855 |
| 12 | `/knowledge/khub` | ✅ | 7df72451…6814b9ba |
| 13 | `/knowledge/library` | ✅ | 24962c67…015ebb90 |
| 14 | `/knowledge/graph` | ✅ + 节点点击 | a91dc637…481c6484 / 8c74347d…3d711333 |
| 15 | `/history` | ✅ | 32e4398f…9fe6f495（首张 926d5f79 主区空白） |
| 16 | `/settings` 总览 + 8 区段 | ✅ | b2d2d807 / 98bc26f9 / ecaf32d2 / 06c5c23b |

### F-09 知识域页面携带开发/调试文案（P1，内容）
- `/knowledge/khub`：徽标 `数据源: /api/knowledge/hub-stats (真实端点)`、`generated 2026-12-05 04:29`（UTC 无时区标注，顶栏时钟为 12:29 本地）、`知识主线占比 2.04% knowledge_ 103 / md 5056`（表名外泄）。
- `/knowledge/library`：徽标 `数据源: /api/knowledge/items (真实端点)`；描述「knowledge_items 镜像 (wiki-first 单一事实源)…掌握度列取 SM-2 库内代理值」；筛选值是英文枚举 security/ai/finance…；动作列「深读 → 行动」竖排折成三行；重复条目「扫地僧模型…」×2。
- `/knowledge/graph`：`未选择节点 — 关联条目来自 /api/knowledge/concepts/{slug} 的 items 字段。`、`wiki 引用：local_wiki_ref 为空`；「近 7 天更新概念 168 / 近 30 天更新概念 168」全部相同（指标失真）；关联条目里有标题为 **「You don't have any lists yet.」**（Cubox 占位串被当成知识条目，域 dev）。
- `/knowledge/v1`（`components/v1/V1Prototype.tsx` 原型直接上线）：`路径: knowledge` 调试标签、卡片可见裸 ULID `3PPHXQHHGSC4GP5UTQIP4S5RSF`、正文为未渲染 markdown（`## 要点 …`）、`采用: total=0· 近 30 天 0` 调试格式、区块标题「走查 3 路径说明」。
- `/knowledge/khub` 仍链接已退役的「知识画布 /knowledge/canvas」（点击被重定向回图谱）。

### F-10 复习/热力图两页为空且无入口（P2）
- `/knowledge/review`：「暂无到期复习」（复习在册仅 2 条，知识条目 5052）；`/knowledge/heatmap` 标题「注意**力度**热力图」（疑似笔误）+「暂无注意力数据」。

### F-11 「历史资讯」数据层缺陷（P1）
- 同一卡片连续重复两遍：`GET /api/history/batches/21/items?limit=50` 返回 50 条里仅 36 个不同 URL（14 个 URL 各出现 2 次，id 不同）→ 入库未按 URL 去重；设置›数据与隐私「DIRTY DATA 100 = 50 重复 URL + 50 重复标题」互证。
- 批次断档：仅 11 个批次（第 21、20…15、10、9、6、5 批），第 21 批（11/23–11/30）仅 220 条，而此前每周 1,122–2,249 条；11/30 之后无批次 → 热层/温层边界造成「历史」少报。
- 首次截图主区域空白（DOM 已 769 行就绪、几何正常）→ 疑似重页面首绘延迟，证据不足，仅记录。

### F-12 设置页把需求文档/实现细节直接渲染给用户（P1，内容）
- 总览卡片标题即「**为什么需要这张仪表盘**」，正文为规格说明原文：「用途：这是 /settings 的首屏，不进入任何分类也能回答『系统还好吗』: 4 张子状态卡 … 共 11 个一眼可读的体检项。打不开会怎样: … 用户习惯契合: 齐兵 Vercel / Linear / Notion 控制面板里的"单屏 glance"模式 — 工程师打开 dashboard 0.5 秒可确认系统健康 …」（「齐兵」疑为「对齐」笔误）。
- 个人画像：「切换模式会同时标记简报已读 (PRD §4.2)」「偏好写入 localStorage 'hotspot-theme'。P2 新增纸面版」。
- 知识管理·运行态：`v1_runs` / `agent_engine` / `pi_executor_enabled` / `execution_runner` / `POST /api/agent-engine/start` / `AGENT_ENGINE_TOKEN` / `agent-engine/dist/main.js（缺失需先 pnpm build）` / `pid 69371`。
- 情报源管理：「(经 useRefreshInterval 写入 localStorage 并同步后端采集频率)」；开关可访问名 `toggle quality.strict_mode`、输入框名 `quality.category_keywords.ai`；门禁复选框 `gate schema` 与 `gate AuthorVerification` 命名风格不一；按钮「为什么没有开关?」。
- 快速跳转卡副标题直接是查询参数 `cat=profile / cat=ai / cat=sources / cat=notify / cat=tasks`。

### F-13 设置页结构与口径问题（P2）
- 数据源数量三处不一：侧栏「源在线 36 / 38」vs 设置「数据源健康: 共 58 源」（活跃 18 + 观察 20 + 禁用 2 = 40，余 18 无归属）。
- 「自动刷新」卡片同时出现在「个人画像」与「情报源管理」；「轮询策略」整类只有 1 张「采集调度」卡；「定时任务」整类只有「任务失败面板」。
- 「数据与隐私」无任何隐私项（TLP/出站/脱敏/PII），只有数据库维护。
- 拒收日志里出现真实安全事件被拒收：「香港券商盈立证券遭安全事件，部分用户电话号码及邮件信息外泄」（门禁假阴性）。
- 「数据库维护」可清理日志 151,987 条（wiki_events 76,552 / ai_scores 29,455 / llm_usage_log 26,490 / job_runs 20,271…）。

---

## 第三批走查（12:38–12:56）追加发现

### 进度更新：29/36 已走查
| # | 路径 | 截图产物（call_ 前缀） |
|---|---|---|
| 17 | `/action` | defb70f0 / b0bf4fcd / a7ed679f(9fa1dd54, d8ff20df) |
| 18 | `/action/overview` | 04d2bfdb |
| 19 | `/action/console` + 选案件 | 434c419c / 48f84420 |
| 20 | `/cases/DG2U5ZY42PQNAD7BJFWWWIOM5R` | 46301e2b(8fb3edca, d4478722) |
| 21 | `/action/events` | f291513e(d9f9c2dd) |
| 22 | `/report` | f291513e(b4ba7033) |
| 23 | `/maint` | d4e9d28a(ae74bad9) |
| 24 | `/quality` | d4e9d28a(9fc53ba4) |
| 25 | `/secnews/pipeline` | 81ca682a(709203b3) |
| 26 | `/secnews/analytics` | 81ca682a(f57d2b8e) |
| 27 | `/secnews/feed` | bc12211b |
| 28 | `/secnews/observability` | （截图超时） |
| 29 | `/secnews/knowledge` | （截图超时） |
| 30 | `/secnews/analyze` + 研判实测 | fc057511 / 7bb9f65e / 85a38aa1 |

### F-14 【P0·根因已定位】默认 Provider 切到非商汤后，门禁/评估请求把 Agnes 密钥发往商汤端点 → 7 天 99.8% 失败 + 凭据外泄
- 代码：`backend/services/ai_hub/service.py:314,331-335`（`gate_detect`）与 `:259-273`（`evaluate`）— provider 与 key 按解析结果取（当前 settings.kv `llm.default_provider="agnes"`），但非 ollama 分支一律调 `_call_sensenova_detect/_eval`，二者把 base_url / model 写死为 `"sensenova"`（`:385,:420`）。
- 实测：`POST /api/llm/evaluate` 返回 HTTP 200 `{"provider":"sensenova","quality_score":null,"verdict":"","summary":"","key_points":[],"ok":true}`，界面「深度研判」只显示 `score:` 空白，无加载态无报错。
- 库证：`gate_detect` 近 7 天 3,497 次 / 失败 3,490；其中 `401 Unauthorized for url https://token.sensenova.cn/v1/chat/completions` 1,838 次 —— 请求头携带的是 `AGNES_API_KEY`。
- 影响：① `llm_ai_generated` 扣 30 分门从未触发；② `/secnews/analyze` 深度研判功能事实不可用；③ **Agnes API key 已被反复发往第三方端点，修复后应立即轮换**；④ 设置页「默认 LLM Provider」下拉提供 8 个选项，但 AIService 实际只支持 ollama 或商汤端点（UI 承诺 > 实现）。
- 修复：`_call_sensenova_*` 改为按 `p` 取 `_base_url(p)`/`_eval_model(p)`，或把 provider 能力矩阵做实；失败必须 `ok:false`；对「同场景连续 N 次全败」告警并熔断。

### F-15 设置总览「COLLECT 24h」恒为 0（P1·根因已定位）
- `backend/services/health_query_service.py:183-197` 查询温库 `collection_runs` 的 `AVG(duration_ms)`/`MAX(fallback_count)`，但该表列为 `id category started_at finished_at status item_count fallback_count error_msg`（无 `duration_ms`）→ 每次抛 `no such column: duration_ms` 被 except 吞成 WARNING，面板显示 `0 / 成功率 0.0% / 平均 0 ms`。温库该表 48,051 行。

### F-16 行动区（/action、/action/overview、/action/console、/cases/:id）
- `/action` 标题「今日行动」下「判读待办 50 PENDING」全部为 **64–68 天前**的条目；勾选「完成」后行内变「已完成」但计数仍 50。页脚「指挥台见 /action/console」是纯文本不是链接；副标题仍写「在上方指挥台推进」（拆子路由后已不在同页）。
- Case 标题直接取信号原文：`Article URL: https://arxiv.org/abs/2611.41407 Comments URL: … Points: 1 # Co`；生产库里混入演练/夹具案件：`P4 演练(breach|readonly): 执行边界验证`×3、`C11 live verify 2`、`dsh-redteam-model…`×2。
- 场景化建议 14 条全部 `匹配 0.00 · 待你审`；「生成建议」需手填 **情报 ID**。AI 副驾四卡需手填「锚点 ID」才能点「AI 起草」。
- `/action/overview` 的「工作流总览」默认折叠，仅剩 8 个事项且全部 `待批准 0 / 运行中 0 / 待验收 0`。
- 唯一有运行的案件：`V2 线上闭环验证 #1~#5` 5 次运行同在 2026-12-02T15:38:58 同一秒创建（K2 退出条件 `auto_run_7d ≥ 5` 由一次性演练满足，与数据层 reviewer 独立结论一致）。
- `/cases/:id`：`已加载后端数据 · revision 1 · allowed_actions: claim, close, edit, archive`、`走查 3 路径:`、`plan_hash: 5144cbdfc898…`、SK-02/03/04/05 代号；召回知识命中关键词含 `10`（把 "Windows 10" 的数字当关键词）；「关闭事项」按钮被压成竖排四字；「生成行动 (SK-03)」仅支持解析出 CVE 编号的案件，其余案件按钮可点但只能报错；详情页每数秒轮询 aggregate + knowledge，同时另有 SSE 连接。

### F-17 其余页面
- `/action/events` 通稿审核：11 个事件类型卡片标题即枚举名（`evt_data_breach`…），待审合计 152 条、已过 0、驳回 0（从未被人审过）。
- `/report` 日报：「116 篇报道」= AI 63 / **安全 2** / 科技 33 / 金融 3 / GitHub 9 / 论文 6（安全类占 1.7%）；条目标题出现抓取残片 `Posted on December 4, 2026 at 5:03 PM`。
- `/maint`：「超窗口 >21 天 151,987 行」从未清理（与数据层 reviewer P1-2 一致）；与 `/settings?cat=data` 功能重叠。
- `/quality`：只有一个标签的 tablist；16 个门禁用英文内部名；`pipeline 0% 0/54 通过 平均扣分 67.39`。
- `/secnews/pipeline`：「源健康矩阵 **72** 源」（第 4 个源总数：36/38、58、72）；多源离线 3–5 个月（微步在线 801 次 2026-08-14 起、雪球 2026-07-08 起）。
- `/secnews/analytics`：从工作台「发行统计 · 分发效能 · 渠道漏斗」链接进来，页面标题却是「安全分析」；CVE 热力图 12 周全空；「CVE 收录 (近期) 50 数据源: /api/cve/recent」。
- `/secnews/feed`：**头条 = 「英伟达大跌！官宣10-Q报告延迟」**（新浪财经）；「官方每日简报」markdown 未渲染（`**Agent 安全**是…`）；`daily · 2026-12-05T00:00:43.418193+00:00`；两个「全部」筛选按钮。
- `/secnews/observability`：26 条未 ack 的 `[critical] api.p95_latency_ms`（最高 22,397ms）与 `api.error_rate_pct 100.0`。
- `/secnews/knowledge`：「复习到期 · 10」vs `/knowledge/review`「暂无到期复习」vs `/knowledge` 瓦片「到期复习 0」三处矛盾；CVE 标签 `CVE-2026-114938`（6 位序号，非法 CVE 编号未被校验）。
- `/secnews/analyze`：标题「深度研判 (LLM · ai_hub)」。

### F-18 工具页 / 深读（13:00–13:03）
- `/tags`：标签类型为英文枚举（domain/category/framework/technique/source/cve），每行一个「删除」按钮；标题「TAG标签管理」。
- `/extract`：需手填「热点 ID / 知识条目 ID」才能触发提取（开发者工具页，无导航入口）。
- `/search`：「FIND统一搜索」；查询 `Suricata` → 热点 2（均 arXiv 论文）/ 知识条目 3（**不相关**：「21分钟 MySQL 入门教程」「cchardet · PyPI」「TencentEdgeOne/awesome-website-prompts…」）/ Wiki 正文 3（相关）→ 知识条目分词为 OR 匹配，噪声大。回车提交在自动化下未触发（未证实是否产品问题），点击「搜索」正常。
- `/deep/knowledge/051020a924de`（从检索结果进入）：**功能正常且质量好** —— 40.7s 生成（sensenova · deepseek-v4.1-flash · in 284 / out 334），输出「要点速读 / 这是什么 / 为什么重要 / 如何应对 / 我的动作(P0/P1/P2) / 存疑与未证实」，并识别出「原文正文为空…无法核验」。可改进：40s 等待期间无进度反馈；调试元数据（provider/model/token/耗时）直接展示在正文上方；正文按钮内容以 markdown 列表 `- ` 原样显示。
- 更正：`.sn-main` 不是内滚容器（全局 `scroll-behavior: smooth` 导致 scrollTo 异步，误判）；前端 reviewer 确认滚动容器是文档。

### F-19 旧路径重定向（20 条全部通过）
`/sentinel/settings→/settings?cat=general`、`/judge?x=1→/?x=1`（query 透传）、`/cases?status=open→/action?status=open`、`/judge/graph→/knowledge/graph`、`/garden|/todos→/action`、`/workbench|/intel|/category/ai→/`、`/knowledge/canvas→/knowledge/graph`、`/reviews→/knowledge/review`、`/quality/rejection→/settings?cat=ops`、`/secnews→/secnews/feed`、`/secnews/image→/settings?cat=models`、`/secnews/settings→/settings?cat=collection`、未知路径与已删域（/skills /secrets /sync /dashboard /crm）→`/`。无白屏、无错误边界。

### F-20 首页交互 + 响应式 + 收尾（13:21–13:31）—— 36/36 页面全部走查完成
- 顶栏交互（自动化注：视口顶部 y≈30 的坐标点击在本 IAB 不生效，改用定位器点击后正常，属自动化偏差非产品缺陷）：
  - 时间范围「3D」✅ → `aria-pressed=true`，「范围内 513 篇 · 第 1/6 页」。
  - 「筛选」✅ 展开面板「筛选资讯」：频道 全部 513 / AI 297 / AI 安全 / 网络安全 29 / 金融科技 7 / 创投 / GitHub / 技术圈；归域 不限域 513 / 合规监管 14 / 安全技术 157 / 漏洞 45 / 威胁情报 184（3 天内 AI 占 58%、网络安全 5.7%；「AI 安全/创投/GitHub/技术圈」四个 chip 无计数）。
  - 收藏 ✅（`收藏：…` → `取消收藏：… [pressed]`）、点赞 ✅（→ `取消点赞：… [pressed]`），状态即时翻转。
  - 「查看 AI 解读」✅ → 跳 `/deep/hotspot/security_FreeBuf_988eff27baeb`，命中 2026/12/4 的缓存解读（40.6s 生成）。
- 深读输入缺陷（P1）：解读正文自述「**原文此处截断**，组件名仅见 'Ag' 开头」「提供的原文仅这一句概述」→ 深读的输入是 ~200 字摘要而非全文。量化：`llm-wiki-2.0/items` 5,056 个 md 共 3.9MB，**中位数 574 B，89.1% < 1KB** —— 「知识库条目 5052」实为标题+短摘要的索引桩，不是全文库。
- 分类分布（首页 TODAY'S INTAKE 悬浮提示）：IT / 科技 4899 · 科技 / AI 3241 · 论文 1408 · **网络安全 718（6.3%）** · GitHub 项目 568。
- 响应式：560px ✅ 侧栏转抽屉（x=-232）、面包屑隐藏、汉堡按钮 + 底部四项导航条出现、卡片单列堆叠（截图 d115b064）；900px 档截图超时未能目视，DOM 显示底部导航已出现而侧栏仍在 x=0（是否双导航并存未证实）。
- `/knowledge/deep-read/:id`：外层仍套 KnowledgeLayout 头部（184 行，独有内容在折叠线下）；`/reader/:id`：徽标「批注: /api/annotations (真实端点)」，正文以纯文本显示 `# 标题`，条目 0.5KB 无正文。
- 自动化注：Playwright 定位器点击对本应用大部分按钮 3s 超时（元素可见、可用、未被遮挡），坐标点击在 y≥60 正常；截图在后台 pytest 期间频繁 30s 超时（7 页仅有 DOM 证据：/knowledge/review、/secnews/observability、/secnews/knowledge、/deep/knowledge/:id、/knowledge/deep-read/:id、900px 档）。

## 质量门禁基线（本机实测，2026-12-05）
| 门禁 | 结果 |
|---|---|
| `npx tsc --noEmit` | exit 0 |
| `npx vitest run` | 115 文件 / **809 passed**（9.57s） |
| `npx vite build`（临时 outDir） | exit 0 |
| `ruff check backend/` | All checks passed |
| `generate_meta.py --check` | OK 56/19/92/147/72，AGENTS 7/7，版本一致 |
| `harness_analyze.py --check` | errors 0 / warnings 5 / waivers 5，exit 0 |
| 走查期间 API 非 2xx | 0（仅 1 次 422 为本人 curl 字段名写错） |
| 全量 pytest | **1 failed / 4,466 passed / 5 skipped**（527.81s，遇错即停故真实失败数 ≥1）：`test_t1_trigger.py::test_score_fallback_when_ai_scores_empty` |

## F-21 全量 pytest 间歇失败 — 根因已取证（13:36–13:60）
- 复跑 `backend/tests/test_t1_trigger.py` 13 次（模块级）：**2 次失败 / 11 次通过**（单测独跑 2/2 通过）。
- 根因证据（单测独跑后查其临时库 `pytest-of-duke/pytest-271/test_score_fallback_when_ai_sc0/test_t1_trigger.db`）：
  - `select provider,task,ok,count(*),avg(latency_ms) from llm_usage_log group by 1,2,3` → `pi|score|1|1|3525`
  - `select hotspot_id,score,reason from ai_scores` → `no-score|0.0|llm_service`
  - 即：该「单测」经 `pi` **真实出网调用了一次大模型**（`t1_raw_to_refine.py:298-303` `asyncio.run(llm_service.score(...))`，transport = `pi_transport.py:60` 子进程 `pi -p --mode json`），测试通过只因模型恰好返回 0.0；返回非零分则 `_get_latest_score == 0.0` 断言失败。
- 连带：`backend/tests/conftest.py:149-158` 的 T01 出网守卫只挂钩本进程 `socket.connect`，**管不到子进程**；其他测试是否同样真实出网未穷举（未证实）。

## F-22 CI 工作流文件损坏 — 本人复核（13:52）
- `.venv/bin/python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))"` → `ScannerError ... line 241, column 1`。
- 位置：`ci.yml:240` `echo "$AUDIT_OUT" | python3 -c "$` 之后的 Python 行顶格（缩进 0）；引入提交 `32895a4c`（2026-08-30）。
- `gh run list --limit 300`：共 80 次 = success 3 / failure 77；最后一次成功 `2026-08-19T03:24:35Z`（#32212036147）。
- `.agents/skills` 被 `.gitignore:50` `.*/` 忽略，`git ls-files .agents` = 0 → CI 修好后 `harness_analyze.py` 在干净 checkout 必红（审查报告 P0-2）。

## F-23 对 F-01 的更正（信息架构审查交叉核实，13:55）
- F-01 称「FeedControls 挂在孤儿页 /secnews/feed，/history 全站零入口」**有误**：`FeedControls` 实际由首页 `SentinelHomePage.tsx:32` 引入，其筛选面板底部 `.sn-filter-links`（`FeedControls.tsx:154-155`）含「采集管道」「历史资讯」两个链接。
- 更正后结论：首页隐藏二级导航属**低可见**（「历史」需点开「筛选」面板才能看到），不是零入口；真正零入口（仅 URL 直达）的是 8 页：`/knowledge/khub` `/knowledge/heatmap` `/reader/:id` `/secnews/feed` `/secnews/knowledge` `/secnews/analyze` `/secnews/observability` `/extract`（`review_ia_raw.md` 导航覆盖全量表）。
