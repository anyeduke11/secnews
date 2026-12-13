# FR-18 定价页素材 — 切分表与代码实测复核（待 owner 过审）

> PRD FR-18 验收：「定价页素材评审通过 owner；切分表与 FR-16 锁定逻辑一致
> （免费层能力=代码实测）；MCP 卡片组件测试 ≥2；配置导出与
> mcp_integration.md 口径一致」。
> **本文 + `PRICING_PAGE_DRAFT.html` 是送审对象；「评审通过」只能由 owner 给出，
> 实现侧不自评。** 复核基线：HEAD=FR-14 commit（2026-12-13 实测）。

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
.venv/bin/python3 -m pytest backend/tests/test_fr18_mcp_tools.py -q   # 8 passed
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
