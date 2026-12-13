# v0.11.0 B5 独立复核 R3 — 商业诚实性与定价素材-代码一致性

- 复核对象：commit 区间 `8b38791..HEAD`（HEAD=e6863248，2026-12-13）中付费/MCP/定价相关面
- 复核视角：商业诚实性（对外声称 vs 代码/活库实况）与定价素材-代码一致性
- 复核方式：只读（读码 + grep + sqlite 只读查询 + 本机活实例只读 curl + pytest/vitest 复跑）；未修改任何文件
- 结论速览：**切分表锁表对照成立（6/6 行实测一致）；「registry 实测 21 行」「配置导出口径一致」两项声称在活实例上不成立；「买断」售卖形态属未裁决写成已定**。建议 owner 处理 P1/P2/P3/P4 后再视为「过审就绪」。

---

## ① 可复现问题清单

### P1（中高）「买断」售卖形态属未裁决写成已定

- 落点：`docs/v0.11.0/PRICING_PAGE_DRAFT.html:54`（「买断制，一台机器一份授权」）、`:82`（「PRO · 买断 + 14 天全功能试用」）、`:66`（「没有订阅账单绑架」）、`:109`（「低于一次咨询时薪的一次性买断」）
- 依据：`docs/v0.11.0/V0.11.0_PRD.md:352` D16 行——议题栏写明「买断 vs 年订阅；价位；渠道」，决策内容仅为「本版只出素材与切分表，价位留观察窗后定」。**形态（买断 vs 订阅）并未拍板**。
- 复现：
  ```
  grep -rn "买断" /Users/duke/Documents/hotspot/docs/ /Users/duke/Documents/hotspot/reviews/ | grep -v PRICING_PAGE_DRAFT
  ```
  实际输出仅 1 处命中：PRD:352（选项列）。全仓无任何决策台账记录「买断」已选定。
- 对照：价位本身处理诚实（`:108`「定价即将公布」，FR18_SPLIT_REVIEW.md:83 检查项未打勾）；但形态是同一决策的另一半，却已写死进对外素材。若观察窗后改订阅，素材构成虚假宣传。
- 建议：owner 明确裁决「买断」是否在 D16 范围内一并定死；未定则将素材改为「一次性买断或订阅，随正式版公布」类措辞。

### P2（中高）「registry 实测 21 行」与活库/活实例实测 23 行不符

- 落点：`docs/v0.11.0/FR18_SPLIT_REVIEW.md:56-57`（「registry 实测 21 行——dsh_* 2 残留已由 seed prune 自动收敛」）
- 实测（活库，本次复核）：
  ```
  sqlite3 /Users/duke/Documents/hotspot/backend/hotspot.db "select count(*) from mcp_tool_registry;"
  → 23
  sqlite3 ... "select name from mcp_tool_registry where name like 'dsh%';"
  → dsh_analyze / dsh_session
  ```
- 实测（活实例 127.0.0.1:8000，带本机 token 只读 GET）：
  ```
  curl -H "X-Hotspot-Token: <local>" localhost:8000/api/settings/mcp/config
  → tools: read 16 + write 7 = 23，read 列表含 dsh_analyze/dsh_session
  ```
- 根因：prune 只发生在 `mcp_tool_registry_seed()` 启动期（`backend/api/mcp_config.py:157`），而 seed 在 `paid_locked()` 为真时整体跳过（`backend/main.py:125-126`）——**过期态实例永不自动收敛**。DEV-0561（`DEV_LOG.md` 头部条）自己也如实写「活库 23 行待下次后端重启 seed 自动收敛 21」，与本送审文档 §3 的现在时「已自动收敛」相互矛盾；「21」实测来自 `backend/tests/test_fr18_mcp_tools.py` 的 temp_db 隔离库（fixture），非活库。
- 影响：送审物声称的「实测」口径与 owner 在活实例上能复现的数字不一致；FR-18 验收「配置导出与 mcp_integration.md 口径一致」当前实况为**不一致**（见 P3 佐证：导出口径 23，mcp_integration.md 写 21）。

### P3（中）默认配置下 MCP 卡片工具清单为 0，「21 tools 清单 + 逐工具启停」卖点未 surfaced

- 落点：`frontend/src/api/settings/intelligence.ts:159`（getMCPTools → GET `/api/mcp/tools`）；`backend/config/feature_gates.toml:6`（`mcp = false`，只控制 `/api/mcp/*` 调试路由）；`backend/api/_registry_flags.py:67`（`is_extension_enabled("mcp")` 才注册）
- 实测（活实例，默认 gate）：
  ```
  curl ... localhost:8000/api/mcp/tools → 404 E_NOT_FOUND
  ```
- 后果：`MCPSettingsCard.tsx:104-113` 三个请求各自 `.catch(() => null)`，tools=[] → 卡片渲染「共 0 个工具 / 工具清单 · 0」，逐工具 switch 不存在。定价页（`PRICING_PAGE_DRAFT.html:87`）与 PRD FR-18 宣称的「21 tools 清单、逐工具可启停」在**默认出厂设置的设置页里看不到**（SSE 实际暴露面不受此 gate 影响，但用户侧「产品化 surfaced」的验收目标落空）。FR18_SPLIT_REVIEW §4 的复跑命令（curl `/api/settings/mcp/config` 可用，但 `GET /api/mcp/tools` 需先开 `extensions.mcp`）未声明此前置。
- 建议：或默认放开 `/api/mcp/tools` 的注册（清单读取），或卡片回退消费 ungated 的 `/api/settings/mcp/config` tools 字段，并把该时序写进送审文档。

### P4（中）免费列「研判队列：建议生成」与已锁的「情报流研判建议卡」并存

- 落点：`PRICING_PAGE_DRAFT.html:75`（免费列「研判队列：情报确认、建议生成、告警浏览」）
- 代码实况：
  - 免费侧成立：`POST /api/v1/advice/generate`（`backend/api/advice_api.py:27,57`）不在 `_LOCKED_PREFIXES`，expired 可用 ✅
  - 冲突侧：`frontend/src/components/action/CopilotCards.tsx:5`（「情报流研判建议卡 → judgment_draft」）→ `POST /api/proposals/draft-judgment`（`backend/api/run_ledger_api.py:71`，prefix `/api/proposals`）∈ 锁表 → **expired 后同一界面上带「研判建议」字样的起草动作会 402**。
- 文档一致性：FR18_SPLIT_REVIEW.md:33-39（边界②）已如实登记该问题并建议「定价页写明『试用过期后审批与提案创建即锁』」——但 `PRICING_PAGE_DRAFT.html` 正文**没有**这句话；「建议生成」四字在免费列的表述仍与情报流建议卡的用户感知冲突。属边界②裁决未落素材。
- 建议：owner 裁决边界②后，在免费列把「建议生成」限定为「建议生成（研判队列）」并在 PRO/边界说明加一句「Copilot 起草与提案创建属付费面」，或将该卡文案改名。

### P5（低）FR18 §1「代码实测」路径引用不可逐字复现

- 落点：`docs/v0.11.0/FR18_SPLIT_REVIEW.md:16`（「`/api/collect*` / `/api/intel*` / `/api/advice*` 写面不在锁表」）
- 实测：
  - `/api/collect*`：**不存在任何该前缀路由**（`grep -rn 'APIRouter(prefix' backend/api/ | grep collect` 空）；采集触发实际是 `POST /api/refresh`（`backend/api/refresh.py:20`，不在锁表 ✅ 结论不受影响）
  - advice 前缀实际为 `/api/v1/advice`（`advice_api.py:27`、`advice_qa_api.py:19`、`approval_flow_api.py:24`），非 `/api/advice*`（结论不变，`startswith('/api/v1/actions')` 不命中）
- 性质：引用路径为凭印象书写；「实测」列的严谨度打折，与本文自我定位（「切分表与代码实测」）不符。

### P6（低）定价页版本字符串与活产品版本漂移

- 落点：`PRICING_PAGE_DRAFT.html:122`（footer「hotspot v0.11.0」）
- 实测：`backend/version.py:190` `APP_VERSION = "0.8.12"`；活实例 `GET /api/health` → `"version":"0.8.12"`；`gate.py:79` 402 envelope 亦回 0.8.12。v0.11.0 是批次代号，非当前发布版本号；素材若先于版本 bump 发布则版本失配（generate_meta 版本一致性校验锚的是 0.8.12）。

### P7（低）代码注释残留「当前 23」旧口径

- `backend/api/mcp.py:4、:59`（docstring「数量以 MCP_TOOLS 为准, 当前 23」）与 `backend/mcp_stdio_main.py:53`（「seeding ... 当前 23」）——实际 MCP_TOOLS=21（14 读 + 7 写），`mcp_types.py:5`、`mcp_config.py:10,15` 均已改 21。运行时数字为动态（不受影响），属注释漂移；恰与 P2 的 23 混淆同源。
- 复现：`grep -rn "当前 23\|当前 23）" backend/api/mcp.py backend/mcp_stdio_main.py`

### P8（信息项）「19 路安全/AI 信源」概括过泛

- `PRICING_PAGE_DRAFT.html:53`：collectors=19 实数吻合（`scripts/generate_meta.py --check` → `collectors: 19`），但采集器含 finance / startup / bid / tech / gdelt / openbb 等非安全非 AI 源（`backend/collectors/`）；「安全/AI 信源」为营销概括。与本页自设的「诚实声明」标准比略松，不构成虚假（有安全/AI 为主的大头），供 owner 酌情收敛措辞。

### 未构成问题、但登记核过的点（诚实性核查通过）

1. **「本地运行 ≠ 数据不出域」**（`PRICING_PAGE_DRAFT.html:59-61`）：存在、不夸大；与 ai_hub env-only 凭据口径（CLAUDE.md 架构规则）一致。
2. **「即将公布」未被写成具体价格**（`:108-109`）：无任何数字；FR18 §5 检查项「定价区间占位符」未打勾，处理合规。
3. **mailto 占位**（`:114-115`）：`OWNER@example.invalid` + 页面自注「本页为静态素材：提交动作在正式版接入表单服务」——如实声明，无虚假承诺。
4. **「重启后生效」文案**（`MCPSettingsCard.tsx:74,161,218,241`；`mcp_settings_api.py:43-44,95`）：UI 三处 + 后端 note 两处一致；全局 toggle UI 文案「已保存 (重启后生效)」较后端实况（旗标即时、transport 重启）偏保守，无过度承诺。
5. **无「云端同步」暗示**：定价页与卡片均未出现；全仓无遥测上传代码路径（backend *.py 无 opentelemetry import，`telemetry_window_job` 为本地保留清理）。
6. **降级模式声明有实现**：`backend/services/llm_degraded_mode.py` + `observability_llm_health.py` + 前端 `OnboardingWizard.tsx:122,216`、`ProviderHealthPanel.tsx`、`DigestCard.tsx` 消费 degraded_mode——「界面明确标注」基本落地（覆盖面广度属 D17=a 持续项）。
7. **trial 14 天**：`backend/license/license_service.py:39` `TRIAL_DAYS = 14`，与素材一致；且 DEV-0551 风险②已警示「勿写成装机起算」，素材未违犯。
8. **Ed25519 离线激活**：`license_service.py:1,124-130` 属实；注意 `:43` 当前为开发占位密钥对（DEV-0551 风险④，发布前须替换——属发布门槛，非素材虚假）。

---

## ② 独立重做的切分对照表

方法：从 `backend/license/gate.py:31-43` 抄出 `_LOCKED_PREFIXES` + alerts 特例，用 `locked_rule(path, method)` 纯函数对 21 个 MCP 工具的 `fastapi_path × method` 逐一实算（命令）：

```
.venv/bin/python3 - <<'PY'
from backend.api.mcp_types import MCP_TOOLS
from backend.license.gate import locked_rule
for t in MCP_TOOLS: print(t['name'], t['method'], t['fastapi_path'], locked_rule(t['fastapi_path'], t['method']) or '-')
PY
```

| # | tool | method | path | 锁命中（expired） |
|---|------|--------|------|------|
| 1 | search_hotspots | GET | /api/hotspots | -（GET 放行） |
| 2 | get_hotspot | GET | /api/hotspots/{id} | - |
| 3 | list_favorites | GET | /api/favorites | - |
| 4 | search_knowledge | GET | /api/knowledge/items | - |
| 5 | get_personal_profile | GET | /api/profile | - |
| 6 | add_favorite | POST | /api/favorites | - |
| 7 | remove_favorite | DELETE | /api/favorites/{id} | - |
| 8 | add_annotation | POST | /api/annotations | - |
| 9 | update_knowledge_item | PATCH | /api/knowledge/items/{id} | - |
| 10 | wiki_search | POST | /api/wiki/search | - |
| 11 | wiki_read | GET | /api/wiki/read | - |
| 12 | wiki_graph | GET | /api/wiki/graph | - |
| 13 | db_trace | POST | /api/wiki/trace | - |
| 14 | wiki_write | POST | /api/wiki/write | -（边界①如实） |
| 15 | kl_enqueue | POST | /api/mcp/kl/enqueue | **/api/mcp** |
| 16 | kl_status | GET | /api/mcp/kl/status | - |
| 17 | kl_retry | POST | /api/mcp/kl/retry | **/api/mcp** |
| 18 | list_proposals | GET | /api/proposals | -（GET 放行） |
| 19 | list_runs | GET | /api/v1/runs | - |
| 20 | list_artifacts | GET | /api/v1/artifacts | - |
| 21 | list_cases | GET | /api/v1/cases | - |

域级对照（FR18_SPLIT_REVIEW §1 六行）与我的复算：**6/6 行结论一致**——

| 文档 §1 行 | 我的复算 | diff |
|---|---|---|
| 采集/门禁/研判队列 免费；`/api/collect* /api/intel* /api/advice*` 不在锁表 | 结论一致（`/api/intel` ✅、`/api/v1/advice` ✅、采集触发实为 `/api/refresh`） | **P5**：`/api/collect*` 不存在、advice 前缀写错一档 |
| 知识库/LLM-Wiki 免费；knowledge/annotations/wiki 不在锁表 | 一致（上表 10-14 全 `-`） | 无 |
| 行动链写锁、GET 通 | 一致（proposals/cases/actions/runs/artifacts 写锁；18-21 GET 通） | 无 |
| Pi 写锁 | 一致（/api/agents、/api/agent-engine 在锁表） | 无 |
| MCP 写锁 + SSE 挂载期判定 | 一致（/api/mcp 锁 kl 两写；main.py:125 判定存在）；但「21」在活实例为 23 | **P2/P3** |
| alerts 仅 POST 锁 | 一致（`frozenset({"POST"})`，ack 路由 POST /api/observability/alerts/{id}/ack，`observability_metrics_api.py:96`） | 无 |

MCP 面补充观察（文档未量化）：21 个工具里仅 2 个（kl_enqueue/kl_retry）底层 HTTP 路径落锁；其余 19 个工具的能力经 HTTP 直连对 expired 用户仍可达（属「知」域设计）。故「MCP 21 tools 免费❌」仅在 **transport 层**为真（SSE 不挂载 + stdio 另论），卖的是接入方式——与边界①「MCP 卖的是接入方式不是能力本身」的论证一致，文档方向诚实；但若定价页把「21 tools」整体描述为付费后才能用的「能力」，语义上夸大了付费墙。现行素材措辞（「暴露给你的 AI Agent」）尚属 transport 口径，判定为**不构成虚假，但与 P4 一并提请 owner 注意**。

## ③ 必查项逐条结论

| 必查项 | 判定 | 理由 |
|---|---|---|
| 1 定价页逐条验证 | **部分成立** | 诚实声明/19 路/14 门禁/SM-2/行动链只读/告警 ack/降级/无遥测/Ed25519 均对上代码；不成立点＝P1 买断未裁决、P2 21 口径、P4 建议生成歧义、P6 版本串、P8 概括 |
| 2 锁表对照属实性 | **成立（有 2 处引用瑕疵）** | 6/6 行复算一致；P5 路径引用不可逐字复现 |
| 3 四边界描述 vs 代码 | **成立** | ①wiki_write 不在锁表✅ ②draft 子路径存在且随前缀锁✅ ③GET 可读措辞差如实登记✅ ④stdio 无 paid_locked 检查（`mcp_stdio_main.py:45-51` 仅 is_mcp_enabled）✅ 均为「待裁决」语气，无未决写成已定；唯一例外即 P1 的「买断」（属 D16 而非四边界） |
| 4 MCP 过期锁定语义 | **成立（文档如实）** | main.py:125-131 expired 不挂载不 seed；stdio 旁路属实且 FR18 §2 边界④/DEV-0551 风险⑤已如实登记，建议 a 待 owner 定 |
| 5 用户可见文案诚实性 | **基本成立** | 「重启后生效」三处一致；无云端暗示；mailto 已注明静态素材；扣分＝P3（默认 0 tools 的清单面） |
| 6 交叉引用有效性 | **成立** | 抽查 10 处全部命中：DEV-0551（DEV_LOG:122，含 P95/风险⑤）✓、观察池 N-2（PROGRESS.md:56 + reviews/v0.11.0-b4/R3 与 SUMMARY 登记；注意落点是 PROGRESS 而非 observation/baseline.md，后者是 B0 测试基线）✓、D12=a+b（PRD:348）✓、D16（PRD:352）✓、§6.3（PRODUCT_DESIGN:262）✓、docs/mcp_integration.md（存在，14+7=21 口径，无 dsh 残留）✓、test_seed_prunes_stale_on_startup（test_fr18_mcp_tools.py:70）✓、D6=a/C05（FR14_DATA_HYGIENE.md:5,46,51）✓、build_mcp_config_payload/main.py 判定等代码引用 ✓、§4 测试数字复跑一致 ✓ |

复跑实测数字（与文档声称比对）：

```
.venv/bin/python3 -m pytest backend/tests/test_fr18_mcp_tools.py -q   → 5 passed   （文档 §4 称 5 passed ✓）
cd frontend && npx vitest run src/components/settings/MCPSettingsCard.test.tsx → 11 passed（文档 §4 称 11 passed ✓）
.venv/bin/python3 -m pytest backend/tests/test_fr16_license.py -q     → 20 passed（DEV-0551 口径 ✓）
.venv/bin/python3 scripts/generate_meta.py --check                    → mcp_tools: 21, collectors: 19 ✓
MCP_TOOLS 实测（Python 直数）                                        → 21（14 读 + 7 写）✓
MCP_TOOL_OPERATION_IDS 实测                                          → 21，无 dsh ✓
```

## 总判定

- 「切分表与 FR-16 锁定逻辑一致」：**成立**（域级 6/6 + 工具级 21 项复算一致）。
- 「免费层能力=代码实测」：**部分成立**（结论对，引用路径有 P5 瑕疵；「建议生成」有 P4 歧义待裁决）。
- 「MCP 卡片组件测试 ≥2」：**成立**（2 新用例，全卡 11 passed）。
- 「配置导出与 mcp_integration.md 口径一致」：**活实例不成立**（23 vs 21，P2；代码级 seed prune 修复属实但未在活库生效，且 expired 态永不收敛）。
- 「定价页素材评审通过 owner」：**无法判定**（本复核不代替 owner；素材存在 P1 未裁决写成已定 + P4 措辞缺口，未通过前不宜定稿）。
- 复核不通过项处置建议：P1、P2、P3、P4 修后再复核；P5-P8 可随素材定稿一并处理（P7 属代码注释一行改）。

已知盲区：活实例进程版本（health 报 0.8.12、进程早于今日 FR-18 代码启动与否不可考）——本文 P2/P3 的活实例实测以当前进程实际响应为准，与「重启后新代码」行为的分界已在文中注明。
