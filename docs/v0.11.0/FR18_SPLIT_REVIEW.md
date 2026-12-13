# FR-18 定价页素材 — 切分表与代码实测复核（待 owner 过审）

> PRD FR-18 验收：「定价页素材评审通过 owner；切分表与 FR-16 锁定逻辑一致
> （免费层能力=代码实测）；MCP 卡片组件测试 ≥2；配置导出与
> mcp_integration.md 口径一致」。
> **本文 + `PRICING_PAGE_DRAFT.html` 是送审对象；「评审通过」只能由 owner 给出，
> 实现侧不自评。** 复核基线：HEAD=34ce78d5（R4 三视角复验 2026-12-13 全回，
> N1 量化见 §6；R1-R3 基线 FR-14/18 commit）。

## 1. 切分表 vs 代码锁定逻辑对照（D12=a+b）

锁定真源：`backend/license/gate.py _LOCKED_PREFIXES`（expired 态生效；GET 一律
放行；`paid_locked()` 实时判定，P95 口径见 DEV-0551）。

| 能力（设计方案 §6.3） | 表内声明 | 代码实测（2026-12-13） | 一致性 |
|---|---|---|---|
| 资讯采集/质量门禁/研判队列 | 免费✅ | `/api/refresh* /api/intel* /api/v1/advice*` 写面不在锁表（实测前缀：advice 路由 = `/api/v1/advice`，采集触发 = `/api/refresh`；`/api/collect*` 不存在） | ✅ 一致 |
| 知识库/LLM-Wiki/复习 | 免费✅ | `/api/knowledge* /api/annotations /api/wiki/*` 不在锁表 | ⚠ 见边界① |
| 行动链（审批/run/回执） | 免费=只读浏览 | `cases/actions/runs/proposals/artifacts` 写锁、GET 通 | ⚠ 见边界② |
| Pi agent 执行体 | 免费❌ | `/api/agents /api/agent-engine` 写锁 | ⚠ 见边界③ |
| MCP 21 tools | 免费❌ | `/api/mcp` 写锁 + SSE 挂载期判定（main.py） | ⚠ 见边界④ |
| 告警闭环 ack | 免费=浏览 | `/api/observability/alerts` 仅 POST 锁 | ✅ 一致 |

## 2. 待 owner 裁决边界（4 项，含观察池 N-2 复验）

**边界① `POST /api/wiki/write` 的域归属**（观察池 N-2 原案）
- 现状：HTTP 直连写面（知识库域，免费层可用）；同时 `wiki_write` 是 MCP 21 tools
  家族成员（付费面）。两条路一个动作，价格语义不对等。
- 选项：(a) wiki_write 保留免费（「知」域写=免费是本版本主张，MCP 卖的是
  **接入方式**不是能力本身）；(b) HTTP 面也锁（付费墙后移，免费层写知识库消失）。
- 代价：a=付费面叙事需强调 transport/集成价值；b=与 §6.3「知识库✅免费」冲突，
  需改设计方案。建议维持 a（表不动），但**定价页文案不得写「Wiki 写入付费」**。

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
  registry 现状：**活库实测仍 23 行（含 dsh_analyze/dsh_session，2026-12-13
  复跑确认）**；seed prune 收敛 21 要等下次**非锁定态**后端启动才执行
  （main.py:126 `not paid_locked()` 分支，expired 态不 seed/prune——R3-P2
  登记观察）；收敛语义由 test_seed_prunes_stale_on_startup 钉，空表读面
  回退代码清单（note 如实声明）。
- 启停：每行 role=switch → `PUT /api/settings/mcp/tools/{name}/enabled`；
  registry 持久化，**暴露面重启后生效**（与全局 toggle 同时序语义，UI toast
  注明）；新测试 2 用例（成功 PUT+乐观更新 / 失败回滚+提示）。
- 配置导出：`build_mcp_config_payload`（stdio 含服务端推导 cwd + sse url）—
  与 `docs/mcp_integration.md` 口径抽查一致（§4 复跑）。

## 4. 复跑命令

```bash
# 锁表实测（本文 §1 数据源）
.venv/bin/python3 - <<'PY'
from backend.license.gate import _LOCKED_PREFIXES
for p, ms in _LOCKED_PREFIXES.items(): print(p, sorted(ms))
PY
# MCP registry 与清单一致 + 过滤 fail-open
.venv/bin/python3 -m pytest backend/tests/test_fr18_mcp_tools.py -q   # 10 passed
cd frontend && npx vitest run src/components/settings/MCPSettingsCard.test.tsx  # 13 passed
# 导出 vs mcp_integration.md 对照（注意: 活库 seed 未收敛前 config 口径为 23,
# 收敛 21 需一次非锁定态重启 — R3-P2; 对照应在重启收敛后复跑一次）
curl -s localhost:8000/api/settings/mcp/config | python3 -m json.tool
grep -n "mcpServers\|backend.mcp_stdio_main\|/mcp/sse" docs/mcp_integration.md | head
```

## 5. owner 过审清单（送审时逐项打勾）

- [ ] §1 表定稿（边界①-④裁决结果写回后）
- [ ] 定价区间占位符处理（D16=观察窗后定价——本版素材留「即将公布」还是内部参考价）
- [ ] 诚实声明文案（本地运行≠数据不出域原文 + AI 降级模式 R1 如实）
- [ ] 意向收集形态（纯 mailto / 本地表单落 advice_suppressions 类留痕 / 外链）
- [ ] 与 onboarding（FR-15）/设置页许可卡（FR-16）话术一致性
- [ ] §6 N1 决策卡（默认门 MCP 暴露 16/21——解绑 or 豁免+如实）

## 6. R4 复验残余（N1 决策卡 + 注记落点）

R4 三视角（`reviews/v0.11.0-b5/R4-*.md`）判定：数据面全修复、诚实面通过（附注）、
api 面通过带一条 P1 尾账 N1。N1 复现命令与实测（`resolvable: 16/21`）见
R4-api-chain.md §2。

### N1 决策卡：MCP 默认门暴露缺 5 工具

事实：MCP server 本体（`feature.mcp`）默认开，但其 handler 依赖路由——
`mcp_adapters`（get_personal_profile / add_favorite）与 `mcp_phase5_tools.kl_router`
（kl_enqueue/status/retry）——随 `extensions.mcp`（默认关，契约「只控 /api/mcp/*
调试路由」`mcp_config.py:55`）不注册；fastapi-mcp 对解析不到的 op id **静默丢弃**
→ 默认暴露面 16/21，而 ungated 卡片宣称 21 全启用。

已落地（本 commit）：R4-api 建议 (b)——`enabled_operation_ids(..., app=)` 启动期
差集 `logger.warning`（`mcp_registry_service.py`），守卫用例 ×2（gate 关态命中
5/21 / 全开态零告警）；静默丢弃变响，测试对 gate-off 态不再失明。

- **选项 A**：handler 路由解绑 extensions.mcp（复核者建议 a，语义最正确）
  - 做法：mcp_adapters + kl_router 注册移入 core 无条件段（CORE_ROUTERS +2、
    EXTENSION_ROUTERS["mcp"] -2、`test_core_routers_completeness` 双向镜像同步、
    `generate_meta --fix` core_routers 76→78；routers 总数 86 不变）。
  - 收益：出厂默认 21/21 如实；契约文字不再自相矛盾；付费卖点数字与卡片一致。
  - 代价/风险：常开 HTTP 面 +2 路由 5 端点（/api/profile、/api/favorites/by-hotspot、
    /api/mcp/kl_*）；kl_* 前缀在 /api/mcp/* 之下，须把契约改写为「调试面=mcp.router
    一族，handler 另论」，前缀语义仍含混（迁 /api/kl-tools/* 则改已导出外部 agent
    配置与 fastapi_path 声明，动面更大）。
- **选项 B**：显式豁免 + 如实显示（最小改动）
  - 做法：注册不动；卡片/文档标注「默认 16，开 extensions.mcp 后 21」；启动差集
    告警已保不无声；决策台账登记为已知边界行为。
  - 收益：零 HTTP 面扩张；文案一处改完。
  - 代价/风险：FR-18「21 tools 可配可导出」的卖点数字仅在调试门开后成立；
    §1 表「MCP 21 tools」行须同步改口径。
- **建议**：A（不动前缀，仅改写契约文字）——handler 是 MCP 本体依赖而非调试面，
  常开代价为 5 个本机回环端点，与既有 core 面同级。owner 若拒绝常开面扩张则取 B，
  并须同步改 §1 表与卡片文案。

### R4 其余注记落点

- **N2**（R4-api N2 与 R4-honesty N2 合并）：未收敛窗卡片渲染 dsh_* 2 行、点击
  必 404——并入 PROGRESS 观察池⑤（非锁定态重启 seed prune 自愈），一行加固可选
  （读面按 MCP_TOOLS 名集过滤），不单立条目。
- **N3**：`PRICING_PAGE_DRAFT.html:110`「升级内含」原则句 = 未裁决付费权益写成
  承诺 → 并入 §5 过审清单第 2 项（D16 定稿时一并处理）。
- **N4**：「以安全/AI 为主」严口径约五五开——不构成不实；对外物料若收紧改
  「安全/AI/科技为主」（观察池，非阻断）。
- **N5**：`PUT /api/settings/mcp/enabled` 与 `/mcp/tools/{name}/enabled` 不在
  `_LOCKED_PREFIXES`（expired 可翻转 MCP 启停配置）→ 并入边界④裁决记录：④裁 a
  （stdio 加 paid_locked）则自动无害；裁 b 则本面须同时入锁表。
