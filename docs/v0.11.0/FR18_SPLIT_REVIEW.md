# FR-18 定价页素材 — 切分表与代码实测复核（待 owner 过审）

> PRD FR-18 验收：「定价页素材评审通过 owner；切分表与 FR-16 锁定逻辑一致
> （免费层能力=代码实测）；MCP 卡片组件测试 ≥2；配置导出与
> mcp_integration.md 口径一致」。
> **本文 + `PRICING_PAGE_DRAFT.html` 是送审对象；「评审通过」只能由 owner 给出，
> 实现侧不自评。** 复核基线（**2026-12-26 刷新**）：HEAD=01fbabde；`backend/hotspot.db`
> 只读实测（`mode=ro`）+ 默认 gate 下 `backend.main.app.openapi()` 实测；R4 三视角
> 历史结论（2026-12-13，HEAD=34ce78d5）保留用于对照，N1 状态见 §6。

## 1. 切分表 vs 代码锁定逻辑对照（D12=a+b）

锁定真源：`backend/license/gate.py _LOCKED_PREFIXES`（expired 态生效；GET 一律
放行；`paid_locked()` 实时判定，P95 口径见 DEV-0551）。

| 能力（设计方案 §6.3） | 表内声明 | 代码实测（2026-12-26 复跑） | 一致性 |
|---|---|---|---|
| 资讯采集/质量门禁/研判队列 | 免费✅ | `/api/refresh* /api/intel* /api/v1/advice*` 写面不在锁表（`locked_rule` 实测均 None；advice 路由 = `/api/v1/advice`，采集触发 = `/api/refresh`；`/api/collect*` 不存在） | ✅ 一致 |
| 知识库/LLM-Wiki/复习 | 免费✅ | `/api/knowledge* /api/annotations /api/wiki/*` 不在锁表 | ⚠ 见边界① |
| 行动链（审批/run/回执） | 免费=只读浏览 | `cases/actions/runs/proposals/artifacts` 写锁、GET 通（`GET /api/proposals` → None） | ⚠ 见边界② |
| Pi agent 执行体 | 免费❌ | `/api/agents /api/agent-engine` 写锁（`/api/agents` 另由 410 垫片整体退役，见 §6 N1 附注） | ⚠ 见边界③ |
| MCP 21 tools | 免费❌ | `/api/mcp` 写锁 + SSE 挂载期判定（`main.py:125` `paid_locked()` 时不挂载） | ⚠ 见边界④ |
| 告警闭环 ack | 免费=浏览 | `/api/observability/alerts` 仅 POST 锁 | ✅ 一致 |

> **服务层兜底（F-02，2026-12-26 复核）**：`require_paid_domain` 有两处调用——
> `advice_service.adopt`（域=`cases`）与 `approval_flow_service.advance`
> （域=`approval_flow`）。这两条是免费域前缀内的付费动作，靠服务层先判后动，
> 与上表「行动链免费=只读」一致。定价页免费层「建议生成」指 `advice/generate*`、
> `confirm`、`dismiss`（不锁），而 `adopt`（升格立项）属付费面——已按此在
> 定价页免费卡加注「Copilot 起草与提案创建属付费面」（R3-P4 处置）。

## 2. 待 owner 裁决边界（4 项，含观察池 N-2 复验）

**边界① `POST /api/wiki/write` 的域归属**（观察池 N-2 原案）
- 现状：HTTP 直连写面（知识库域，免费层可用）；同时 `wiki_write` 是 MCP 21 tools
  家族成员（付费面）。两条路一个动作，价格语义不对等。
- 选项：(a) wiki_write 保留免费（「知」域写=免费是本版本主张，MCP 卖的是
  **接入方式**不是能力本身）；(b) HTTP 面也锁（付费墙后移，免费层写知识库消失）。
- 代价：a=付费面叙事需强调 transport/集成价值；b=与 §6.3「知识库✅免费」冲突，
  需改设计方案。建议维持 a（表不动），但**定价页文案不得写「Wiki 写入付费」**。
- **owner 裁定（2026-12-28，对自动审查 item 11）= a（解锁）**：知识库写免费 — MCP
  卖的是接入方式不是能力。落地结果：`_LOCKED_PREFIXES` **不含** `/api/wiki/write`
  （MCP 写工具绕锁修复只保留 `/api/favorites` `/api/annotations` `/api/knowledge/items`
  三个新前缀 + 既有 `/api/mcp`）；守卫测试
  `test_mcp_non_get_tools_locked_or_exempt` 把 `wiki_write` 列进独立的「免费写豁免」
  名单 `_MCP_FREE_WRITE_EXEMPT`（与只读豁免 `_MCP_READ_POST_EXEMPT` 分开），
  `locked_rule("/api/wiki/write", "POST") is None` 由 `test_locked_rule_table_pinning` 钉死。

**边界② proposals 前缀过度锁定**（观察池 N-2 同案）
- 现状：`/api/proposals` 全写方法锁——但 `copilot-draft / draft-judgment / failed`
  等子路径是**草稿留痕写**（非「行动」本身），expired 态连草稿都写不了。
- 选项：(a) 维持整前缀锁（简单、防绕行）；(b) 拆出草稿子路径白名单（expired 可
  起稿不可成事）。
- 代价：b 需守卫测试同步 + 防「草稿→绕过审批直跑」新漏洞面。建议 a + 定价页
  写明「试用过期后审批与提案创建即锁」。

**边界③ Pi「❌」与 GET 可读**
- 现状：expired 后 `/api/agents` GET 仍通（列表可读），与表内「免费❌」措辞差
  一档。
- 建议：表措辞改「免费=只读（执行体不可用）」或维持 ❌+定价页按「不能跑」讲。
  功能语义无冲突（执行写面全锁），属文案精度问题。

**边界④ stdio MCP 旁路**（DEV-0551 风险⑤既登记）
- 现状：`python -m backend.mcp_stdio_main` 直起不经 HTTP 中间件/lifespan，
  expired 判定对它不生效（单机产品：能开终端的人本来就能改 KV——威慑价值有限）。
- 选项：(a) stdio 入口加 `paid_locked()` 检查（一行，启动拒绝）；(b) 维持豁免+
  诚实声明（本机物理控制=信任边界外）。
- 建议 a（与 SSE 语义一致，成本极低），owner 定。

## 3. MCP 卡片（已实现面，FR-18 组件测试口径）

- 清单：GET **/api/settings/mcp/tools**（ungated 读面，R2-P1-1 回改——原
  /api/mcp/tools 属 extensions.mcp 调试门默认 false，设置卡 404 断链）。
  registry 现状（**2026-12-26 活库只读实测：21 行，全部 enabled=1，无 dsh_\* 残留**）：
  R3-P2 登记的 23 行已随一次非锁定态重启按 seed prune 收敛（许可 `state=active`
  非锁定，`main.py:125` `not paid_locked()` 分支已执行）。
- 默认 gate 可解析率（**2026-12-26 复跑：21/21**，read 14 + write 7）：
  构造 `backend.main.app.openapi()` 逐条校验 `MCP_TOOLS` 的 `fastapi_path+method`
  → 全部存在；`test_mcp_default_exposure.py` 2 passed、`test_fr18_mcp_tools.py`
  10 passed。D-05=①（4 个 MCP router 升 core）已使「16/21」成为历史。
- 启停：每行 role=switch → `PUT /api/settings/mcp/tools/{name}/enabled`；
  registry 持久化，**暴露面重启后生效**（与全局 toggle 同时序语义，UI toast
  注明）；新测试 2 用例（成功 PUT+乐观更新 / 失败回滚+提示）。
- 配置导出：`build_mcp_config_payload`（stdio 含服务端推导 cwd + sse url）—
  与 `docs/mcp_integration.md` 口径抽查一致（§4 复跑）。

## 4. 复跑命令（2026-12-26 实测版本）

```bash
# 锁表实测（本文 §1 数据源；2026-12-26 复跑输出 9 前缀 + alerts 仅 POST）
.venv/bin/python3 - <<'PY'
from backend.license.gate import _LOCKED_PREFIXES, locked_rule
for p, ms in _LOCKED_PREFIXES.items(): print(p, sorted(ms))
print("GET /api/proposals:", locked_rule("/api/proposals", "GET"))
PY
# MCP 默认可解析率（D-05=①；2026-12-26 实测 21/21，paths 346 / ops 395）
.venv/bin/python3 - <<'PY'
from backend.main import app
from backend.api.mcp_types import MCP_TOOLS
paths = app.openapi()["paths"]
ok = sum(1 for t in MCP_TOOLS
         if t["fastapi_path"] in paths and t["method"].lower() in paths[t["fastapi_path"]])
print(f"resolvable {ok}/{len(MCP_TOOLS)}")
PY
# 活库 registry 收敛（只读；2026-12-26 实测 21 行全 enabled=1）
sqlite3 "file:backend/hotspot.db?mode=ro" \
  "select count(*), sum(enabled) from mcp_tool_registry;"
# 守卫测试（2026-12-26 复跑：10 + 2 + 29 passed）
.venv/bin/python3 -m pytest backend/tests/test_fr18_mcp_tools.py -q
.venv/bin/python3 -m pytest backend/tests/test_mcp_default_exposure.py -q
.venv/bin/python3 -m pytest backend/tests/test_fr16_license.py -q
# 前端 MCP 卡片
cd frontend && npx vitest run src/components/settings/MCPSettingsCard.test.tsx
# 导出 vs mcp_integration.md 对照（registry 已收敛 21 后复跑）
curl -s localhost:8000/api/settings/mcp/config | python3 -m json.tool
grep -n "mcpServers\|backend.mcp_stdio_main\|/mcp/sse" docs/mcp_integration.md | head
```

## 5. 定价素材送审清单（owner 过审用 · 2026-12-26 送审版，逐项打勾）

- [ ] §1 表定稿（**边界①已裁 a（解锁，2026-12-28）；边界②③④仍待裁决**，见 §2；裁决结果写回后本表才可定稿）
- [ ] 价位形态（D16=观察窗后定价）：素材已留「定价即将公布」+「买断 / 订阅待裁决」，
      未写任何价位与权益承诺（N3 已删「升级内含」）
- [ ] 诚实声明文案：① 单机事实 ②「本地运行 ≠ 数据不出域」原文保留并补「pi 网关
      脱敏 / TLP 只覆盖 pi 出站，三云直连不经网关」实测边界 ③「故障显式可见」
      按 D-02/D18 措辞（已删「降级模式产品化」提法）
- [ ] 意向收集形态：当前 `mailto:` 指向仓库已有 owner 公开邮箱
      `anyeduke11@users.noreply.github.com`（SECURITY.md 已公开），**是否同意对外
      使用请 owner 确认**；如换表单服务需另接
- [ ] 与 onboarding（FR-15，5 步）/设置页许可卡（FR-16，三态 + 激活码）话术一致性
- [x] ~~§6 N1 决策卡（默认门 MCP 暴露 16/21）~~ → **已由 D-05=① 解决**，
      2026-12-26 复测 21/21，仅剩 owner 关单

## 6. N1 决策卡状态与 R4 其余注记落点

### N1：MCP 默认门暴露缺 5 工具 —— **代码侧已由 D-05=① 解决（2026-12-23 落地，2026-12-26 复测）**

历史事实（2026-12-13 记录，保留对照）：MCP server 本体（`feature.mcp`）默认开，但其
handler 依赖路由——`mcp_adapters`（get_personal_profile / add_favorite）与
`mcp_phase5_tools.kl_router`（kl_enqueue/status/retry）——随 `extensions.mcp`
（默认关）不注册；fastapi-mcp 对解析不到的 op id 静默丢弃 → 默认暴露面 16/21。

R4 建议 (b)（启动期差集 `logger.warning` + 守卫用例）已落地；随后 **D-05=①**
被 owner 采纳（PRD §10.2 draft.6）：4 个 MCP router（`mcp` / `mcp_adapters` /
`mcp_agent_tools` / `mcp_phase5_tools`）升为无条件 core（`core_routers` 79），
`extensions.mcp` 降为纯兼容键。

**2026-12-26 复测（本文 §3 + §4 命令）**：默认 gate 下 21/21 可解析（14 read + 7 write），
活库 registry 21 行无残留；`test_mcp_default_exposure.py` 2 passed。
**N1 结论：代码侧已关闭，剩 owner 关单动作**（决策台账 §10.2 已记 D-05=①）。

### R4 其余注记落点

- **N2**（R4-api N2 与 R4-honesty N2 合并）：未收敛窗卡片渲染 dsh_* 2 行、点击
  必 404——**2026-12-26 实测已自愈**（registry 21 行无 dsh_*），观察池⑤按此关闭。
  备份加固（读面按 MCP_TOOLS 名集过滤）仍可选，不单立条目。
- **N3**：`PRICING_PAGE_DRAFT.html`「升级内含」原则句 = 未裁决付费权益写成
  承诺 → **2026-12-26 已删**（价格段改为「价位留观察窗后定；不写未裁决的权益承诺」）。
- **N4**：「以安全/AI 为主」严口径约五五开——不构成不实；2026-12-26 按近 30 日
  活库类目分布（tech 2,739 / ai 1,318 / paper 1,132 / security 467 / github 384）
  把对外措辞改为「安全 / AI / 科技为主」（定价页 sub 行已改）。
- **N5**：`PUT /api/settings/mcp/enabled` 与 `/mcp/tools/{name}/enabled` 不在
  `_LOCKED_PREFIXES`（expired 可翻转 MCP 启停配置）→ 并入边界④裁决记录：④裁 a
  （stdio 加 paid_locked）则自动无害；裁 b 则本面须同时入锁表。**状态：仍待 owner 裁决。**
