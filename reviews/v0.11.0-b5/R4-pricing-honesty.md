# v0.11.0 B5 独立复验 R4 — 定价素材/诚实性回改三态结论

- 仓库：`/Users/duke/Documents/hotspot`，HEAD=`34ce78d5`（fix 复核 R1/R2/R3 回改），对照前态 `e6863248`
- 视角：商业诚实性与定价素材-代码一致性（延续 R3）；只读复验（读码 + diff + 活库 sqlite 只读 + 活实例只读 curl + pytest/vitest 复跑），除本文件外未改动任何文件
- 原报告：`reviews/v0.11.0-b5/R3-pricing-honesty.md`

## 结论速览

| R3 问题 | 复验结论 |
|---|---|
| P1 买断写成已定 | **已修复** |
| P2 「实测 21 行」完成时态失真 | **已修复（文档层面）；实况仍 23（如实登记，收敛依赖一次非锁定态重启）** |
| P3 默认装机卡片 0 工具 | **已修复（代码+测试层）；活实例为旧进程，需重启后线上复验** |
| P4 免费「建议生成」歧义 | **已修复** |
| P5 §1 路径引用 /footer/信源措辞 | **已修复** |
| P7 注释残留 23 | **已修复** |
| P8 19 路概括 | **已修复（勉强达标，见 N4）** |
| 新问题 | N1-N3（低）+ N4（措辞口径提示），见文末 |

---

## ① 逐项复验（文件:行号 + 复现 + 实际输出）

### P1「买断」→ 已修复

- 复现：`grep -n "买断\|永久\|即将" docs/v0.11.0/PRICING_PAGE_DRAFT.html`
  实际输出仅 4 处：`:54` 「付费形态（买断或订阅）待定」、`:72` 「FREE · 永久」、`:82` 「PRO · 14 天全功能试用（付费形态待定）」、`:109/:110` 「定价即将公布…（买断 / 订阅）将由作者裁决公布（D16：本版只出素材与切分表，价位留观察窗…）」。
- 「买断」全部落在「待定/裁决」语境；`:66` 「没有订阅账单绑架」整句已删；`:110` 显式引用 D16 原文口径，与 `V0.11.0_PRD.md:352` 一致。
- 「FREE · 永久」核对：D12=a+b 已决（PRD:348），免费层永续属已裁决内容，**不构成未决写已定**。
- 残留检查（特别复验①）：另发现两处弱表述——`:110` 「原则：不高于一次咨询时薪，升级内含」中的「升级内含」是尚未裁决的付费权益政策，虽挂在「原则」下仍属向前承诺（N3，极低）。

### P2 活库 23 行如实化 → 已修复（文档层）

- 复现（活库）：`sqlite3 backend/hotspot.db "select count(*) from mcp_tool_registry;"` → **23**（含 dsh_analyze/dsh_session，与 §3 新表述一致）。
- `FR18_SPLIT_REVIEW.md:56-62`：完成时态改「活库实测仍 23 行（2026-12-13 复跑确认）；seed prune 收敛 21 要等下次非锁定态后端启动（main.py `not paid_locked()` 分支，expired 态不 seed/prune）」；`:80-81` 导出对照加注「活库未收敛前 config 口径为 23，收敛后复跑」。
- `PROGRESS.md:55` 新增 ⑤ 登记该观察（B6 活库复验一并核），`DEV-0562` 已入册。声称与实况一致。
- 注：定价页 `:87` 仍写「21 个工具」——以代码清单 MCP_TOOLS=21（权威真源，实测复核 `total 21`）为准成立；活库 23 行属未收敛数据，已登记。**不构成虚假**。

### P3 清单读面 ungated 迁移 → 已修复（代码层；活实例待重启）

- 复现：`backend/api/mcp_settings_api.py:76-107` 新 `GET /api/settings/mcp/tools`（registry-first，空表回退代码清单 + note 如实 + server_enabled）；注册于 `_registry_core.py:63`（「ungated: extensions.mcp=false 仍可达」）；前端 `intelligence.ts:159` 切端点，`MCPSettingsCard.tsx:112-115` server_enabled 优先、三态徽章（null=状态未知，消除 R2 指出的「虚显已启用」）。
- 测试：`.venv/bin/python3 -m pytest backend/tests/test_fr18_mcp_tools.py -q` → **8 passed**（含清单端点/回退/OpenAPI 逐位配对守卫）；`cd frontend && npx vitest run src/components/settings/MCPSettingsCard.test.tsx` → **13 passed**。§4 声称数字复跑吻合。
- 活实例复验受限：当前 127.0.0.1:8000 进程为本 commit 之前启动（`/api/health` version 0.8.12、旧代码），新端点实测 404 E_NOT_FOUND——属预期（修复以重启生效），**B6 重启后需做一次活实例走查**（N1）。

### P4 对照表补 Copilot 行 → 已修复且与锁表一致（特别复验②）

- 新行 `PRICING_PAGE_DRAFT.html:99`「情报流建议卡（Copilot draft-judgment，proposals 域）：免费=试用到期后锁定 / PRO=✔」。
- 独立复算（HEAD 代码）：`locked_rule("/api/proposals/draft-judgment","POST")` → 命中 `/api/proposals`（`backend/license/gate.py:37`，POST∈_WRITE_METHODS）✅；试用期内 paid_locked=False 不锁，「试用到期后锁定」措辞与三态语义精确一致。
- advice 行标注：`:76/:98`「（advice 域）」——`/api/v1/advice*` 实测不在锁表（全表 21 工具复算仅 kl_enqueue/kl_retry 命中 `/api/mcp`；advice/refresh/intel 均 `-`）✅。新行不与 §6.3 六行冲突（原「研判队列」行经域标注消除歧义，即 R3-P4 的裁决建议已进正文）。

### P5/P7 低项 → 已修复

- `FR18_SPLIT_REVIEW.md:16`：改「`/api/refresh* /api/intel* /api/v1/advice*`（实测前缀…`/api/collect*` 不存在）」——`backend/api/refresh.py:20 POST /api/refresh`、`advice_api.py:27 prefix=/api/v1/advice` 复核为真。
- `mcp.py:4/:59`、`mcp_stdio_main.py:53` 「当前 23」→「当前 21」✅。
- footer `:123`「hotspot v0.11.0（发布目标；当前开发基线 0.8.12）」——`backend/version.py:190 APP_VERSION="0.8.12"` 与活实例 health 返回一致，如实（特别复验③通过）。

### P8 信源措辞 → 已修复（达标但勉强，特别复验③）

- `:53` 改「19 路信源（安全/AI 为主）」。独立盘点 `backend/collectors/` 的 BaseCollector 子类 14 个：security/ai_security/ai/github/arxiv/tech/hn/reddit/telegram 可归安全-AI-技术向（9），finance/openbb/startup/gdelt/ossinsight 及标讯检索为泛资讯/金融向（5+）。「为主」按最宽松口径（安全+AI+科技）成立，按严口径（仅安全+AI）约五五开。判定：**不构成不实**，但若对外物料要扛「诚实声明」自设标准，建议改「安全/AI/科技为主」（N4）。

## ② 新问题清单（本轮引入或上轮未登记的残留）

- **N1（低，验证空洞非缺陷）**：P2/P3 修复均以「下次重启」为生效前提，活实例仍为旧进程（新端点 404、registry 23）。文档 §4/PROGRESS⑤ 已要求重启后复跑，但**无人背书「重启后一次通过」**——B6 活库复验时按 §4 三命令实测钉死。
- **N2（低，未登记边角）**：非锁定态重启后、seed prune 执行前的首次卡片加载，或任何未收敛窗口内，`/api/settings/mcp/tools` registry-first 返回 23 行 → 卡片渲染 dsh_analyze/dsh_session 两行 switch，点击必 404（PUT 端点按 MCP_TOOLS 白名单校验，`mcp_settings_api.py:121`）。前端已透传 detail（「unknown MCP tool」），无静默失败，但该「2 行不可用」窗口未在 FR18 §3/PROGRESS 登记——建议一行注记并入既有观察⑤。
- **N3（极低）**：`:110` 原则句含「升级内含」（付费权益未裁决项写成原则承诺）；owner 裁决 D16 时一并定稿或软化。
- **N4（口径提示）**：「以安全/AI 为主」的边界见上；不构成不实。
- **N5（既有观察的连带面，登记建议）**：付费面开关的 HTTP 写端点 `PUT /api/settings/mcp/enabled` / `PUT /api/settings/mcp/tools/{name}/enabled` 不在 `_LOCKED_PREFIXES`（前缀 `/api/settings` 不命中锁表）——expired 用户可自由翻转 MCP 启停配置；实际暴露面仍受 main.py 挂载判定与边界④（stdio）约束。若 owner 将④裁 a（stdio 加 paid_locked），本面自动无害；若裁 b，建议同时把「settings/mcp 写」并入④的裁决记录。**非回改引入**，R3 已隐性涉及，本轮显式登记。

## ③ 总判定（R3 原结论更新）

- 「切分表与 FR-16 锁定逻辑一致」：**成立**（21 工具级复算 + 6 行域级 + 新 Copilot 行，全部与 `locked_rule` 实测一致）。
- 「免费层能力=代码实测」：**成立**（P5 引用纠偏后，§1 各行路径可在代码中逐字命中；advice/refresh/intel 不在锁表为真）。
- 「MCP 卡片组件测试 ≥2」：**成立**（13 passed，FR-18 相关 ≥4 用例；后端 8 passed）。
- 「配置导出与 mcp_integration.md 口径一致」：**代码层成立，活实例暂不成立且已如实登记**（23→21 收敛依赖非锁定态重启；§4 注记要求重启后复跑——按两层制可接受，B6 必须闭环）。
- 「定价页素材未裁决写成已定」：**残留清零至 N3 一处原则句级别**；买断/价格/版本/信源四大项全部软化到裁决语境。
- 「定价页素材评审通过 owner」：仍属 owner 权限，**无法判定（合规——实现侧未自评）**。

### 最终建议

R3 的 P1-P8 回改全部核实落地，**复核链对本视角判定：通过（附注）**——附 N1（B6 重启后活实例三命令复跑钉数）、N2/N3/N5（一行注记级，随边界①-④ owner 裁决一并处置）、N4（可选措辞收敛）。无阻断项；`FR18_SPLIT_REVIEW.md` 头部「复核基线：HEAD=FR-14 commit」建议随下一版素材更新为 `34ce78d5`（极小 nit）。
