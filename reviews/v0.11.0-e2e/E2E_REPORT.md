# v0.11.0 E2E 报告（PLAN §8 六场景）

- **执行时间**：2026-12-13 09:42–09:55（本地）
- **执行者**：无上下文独立 agent（未参与实现）；只读实现文件，唯一写入 = 本报告与 /tmp 临时文件
- **隔离环境**：
  - 服务器 A：`HOTSPOT_DB_PATH=/tmp/v0110_e2e/fresh.db`（全新空库，验证「干净机」）端口 8765
  - 服务器 B：`HOTSPOT_DB_PATH=/tmp/v0110_e2e/hotspot.db`（活库 `backend/hotspot.db` 的 sqlite3.backup 副本）端口 8766
  - 两进程均 `HOTSPOT_DISABLE_SCHEDULER=1`、`HOTSPOT_WARM/COLD_DB_PATH` 指向 /tmp、`HOTSPOT_API_TOKEN=`（显式空 = 关鉴权，仅测试实例；活实例 :8000 鉴权不受影响）
  - python 一律 `.venv/bin/python3`；跑毕已 kill（8298/8299），8765/8766 无监听残留
- **活库保护**：活库由 owner 进程（pid 77347，lsof 核实持有 `backend/hotspot.db` + WAL）全程独占写入；本测试所有写路径均指向 /tmp 副本。活库文件哈希在测试期间有变化（70d7…→7c60…），mtime 09:49:45 与 owner 进程写入一致，非本测试所为。
- **私钥卫生**：激活码经 `python3 scripts/license_issue.py issue` 用 `~/.hotspot-license/ed25519.pem` 现场签发（340 字节 blob 存 /tmp），私钥内容未进入本报告与任何日志。
- **回归基线（本轮实测）**：前端 `npx tsc --noEmit` exit 0；`npx vitest run` **130 files / 931 tests 全绿**；后端定向 pytest（approval_flow 10 + degraded/provider/license/writeback/receipts 57）全绿；`scripts/generate_meta.py --check` OK（58 jobs / 19 collectors / 86 routers / 156 services / mcp_tools 21）。

---

## 场景 1 · 干净机 onboarding —— **成立**

- **前置**：服务器 A（全新空库，无 org_profiles 存量）。向导为纯前端 localStorage 门（键 `hotspot:onboarding.v1`，`frontend/src/components/sentinel/onboarding/onboardingModel.ts:9,49-51`），无后端 onboarding API（设计即「零新端点」，DEV-0549）；本场景在 API 层驱动向导实际调用的每个端点，UI 层以组件测试为证据。
- **步骤与实测**：
  1. 步骤①诚实声明：静态文本（OnboardingWizard.tsx，`onboarding-step-welcome`），无 API。
  2. 步骤②画像：`GET /api/org-profiles` → 空库启动后**已含 2 个预置画像**（`PRESETCLOUDINTERNETPROF222` / `PRESETMANUFACTURINGPRF2222`，status=active；`org_profile_service.py:206-231` 经 `main.py:139-141` 启动幂等 seed）→ **用户画像 ≥1 成立**。自建：`POST /api/org-profiles {"name":"E2E测试画像",...}` → **HTTP 201**，返回 id `TU2ZIZWX4P45A6QCIFYEEJNP47`。
  3. 步骤③通道检查：`GET /api/observability/llm/health` → 200，`providers=['pi']`，`degraded_mode.usable_providers=['pi']`（OnboardingWizard llm 步数据源，`llmHealth.ts:35`）。
  4. 步骤④兴趣：`GET /api/settings/interests` → `{domains:[], valid_domains:[10 项]}`；非法域 `{"domains":["vulnerability","ai-security"]}` → **400 INVALID_PARAM 并列出合法值**；合法 PATCH `{"domains":["vuln_research","ai_security"]}` → 200 `{status:ok, old_domains:[], domains:[...]}`，回读一致。
  5. 步骤⑤完成跳 `/work`（`onboarding-step-triage`）。
- **可重入**：组件测试实测通过（vitest 全绿）——`OnboardingWizard.test.tsx:57`「已有 done 记录不再展示; 重播事件可重开 (可跳过可重入)」、`:74`「五步走完…末步写 done」、`:106`「自建画像 → createProfile 被调」；`/settings` 重播卡 `OnboardingReplayCard.tsx` 派发 `hotspot:open-onboarding` 事件。
- **判定**：**成立**（5 步 API 面全部可用、画像 ≥1、重入逻辑有绿测）。未用真浏览器，向导渲染本身由 6 条组件测试覆盖。

## 场景 2 · 行链全链 —— **无法判定**（HTTP 全链，AI 通道环境性不可用）；链体逻辑服务层 **成立**

- **前置**：服务器 B（活库副本，含 4 画像）。
- **步骤与实测**（脚本 /tmp/v0110_e2e/chain.sh，逐条 curl）：
  1. `POST /api/intel/items`（domain=vulnerability）→ **201**，id `2bfeb2…12bd`；错误域 `vuln_research` → 400 并列合法值。
  2. `POST /api/intel/items/{id}/confirm` → **200**（draft→confirmed）。
  3. `POST /api/v1/advice/generate` × 3 次 → **均 200 但 `{"items":[],"failed":false}`**：`llm_usage_log` 实证 `pi timeout after 90s`（01:45:10 / 01:47:21），agnes/sensenova/ollama/qwen/openai 全部「breaker open / 7d 失败率 ≥20% skipped」（serverB.log 09:45-09:47）；ollama 探针 ConnectError refused（本机未起）。**链在此断开，后续 ④⑤⑥ 无法 HTTP 驱动**。
  4. 链体逻辑独立验证：`.venv/bin/python3 -m pytest backend/tests/test_approval_flow.py -q` → **10 passed**，含 `test_full_chain_six_steps`（intel→confirm→advice→flow advance 六步 ①adopt②case③judgment④action⑤run⑥plan 走真实状态机，注入 ai_caller）。
  5. 尾段独立 HTTP 验证（adoption 回执，无需 AI）：`POST /api/v1/cases`（缺 question → 422 校验诚实）补 question 后 200（id `V2FTJ3…33K`）；对 retracted 词条 adopt → **409 E_CONFLICT「requires published/deprecated」**（不伪造）；对 published 词条 `DCC6TSAJ…AN7G` adopt → 200（adoption id=2），`GET …/reuse` → `{total:1, by_decision:{adopted:1}, recent_30d:1}`。
  6. 三件套：run+artifact+receipt 仅引擎执行路径落 `v1_run_receipts`（`runner.py:454-476`）；本次无 run 产出，**无法实测**；测试层 `test_v2_run_receipts.py` 绿。
- **判定**：**无法判定**——HTTP 全链未走通的原因是本机无可用 AI 通道（pi 90s 超时、其余 provider 断路），非行链状态机缺陷；服务层全链与尾段回执均绿。补测条件：任一 provider 真实可用后重跑 chain.sh。
- **登记缺陷 D1（本场景暴露，见文末）**：AI 全失败时 generate 返回 `failed:false`，违背 fail-open 契约。

## 场景 3 · AI 降级 —— **无法判定**（后端旗标环节成立，横幅渲染与 provider 标注缺活数据实证）

- **前置**：服务器 B。降级判定 SSOT `backend/services/llm_degraded_mode.py:52-79`；横幅组件 `frontend/src/shell/DegradedBanner.tsx:43`（`dm?.active && !dismissed` 才渲染，testid `ai-degraded-banner`，挂 AppShell 主列顶 `AppShell.tsx:77`，四菜单全站可见）。
- **步骤与实测**：
  1. 基线：`GET /api/observability/llm/health` → `degraded_mode.active=False, usable=['pi']`。
  2. 模拟通道失败（产品唯一登记入口）：`HOTSPOT_DB_PATH=/tmp副本 .venv/bin/python3 scripts/register_llm_degraded.py --reason "E2E 演练：模拟通道失败" --basis "v0.11.0 E2E 场景3"` → registered 落 settings。
  3. 再查 health → **`active=True`**，registered 含 reason/basis/registered_at，未撤销即生效 ✓。
  4. 恢复：`--revoke` → **`active=False, registered=None`** ✓（横幅出现/消失条件 dm.active 翻转已在 API 层闭环）。
  5. 横幅渲染：未起真浏览器；证据 = `DegradedBanner.test.tsx`（本轮 vitest 全绿套件内）覆盖 active/indeterminate/关闭分支。
  6. **输出 provider 标注**：代码链在（`advice_service.py:471-483` 生成前清快照、读 `get_last_llm_provider` 落 `advice_drafts.provider`；`test_advice_provider.py::test_real_chain_advice_lands_provider` 绿）；但活库副本现存 12 条 advice_drafts **provider 全为 NULL**，且本轮因 AI 不可用未能新造带标注行 → 线上真实标注**未证实**。
- **判定**：**无法判定**（子项：降级旗标 register→active→revoke 成立；横幅渲染、provider 标注活证据缺）。

## 场景 4 · 许可三态 —— **成立**

- **前置**：服务器 B（副本含活库 `license.v1` 行，trial_started_at=2026-12-13）。`HOTSPOT_LICENSE_ENFORCE` 未设（默认强制）。
- **步骤与实测**（全 HTTP，无重启——`gate.py` 每写请求实时算）：
  1. **trial 倒计时**：`GET /api/license` → `{state:"trial", trial_days_left:14, machine_id:"m-D383…", enforced:true}`；trial 态写请求放行（POST /api/v1/runs → 405 路由级响应，非 402）。
  2. **过期锁定**：UPDATE 副本 settings `license.v1` trial_started_at/max_seen → 2026-11-01（>14 天）→ `GET /api/license` → **`{state:"expired", reason:"trial_over", trial_days_left:0}`**；`POST /api/v1/cases` → **402**，信封齐全 `{code:"license_expired", retryable:false, message:"…请在 设置 → 个人画像 的许可卡输入激活码…", locked_domain:"/api/v1/cases", license_state:"expired", reason:"trial_over"}`；`POST /api/v1/runs` → 402；**GET /api/v1/cases → 200 不受锁**；研判免费域写不锁（POST /api/intel/items 非 402，返回业务 400「other 域不能创建情报」）。
  3. **离线激活**：`.venv/bin/python3 scripts/license_issue.py issue --machine m-D383BC48-… --days 365`（本机私钥签 ed25519，无外网）→ blob；`POST /api/license/activate` → **`{ok:true, state:"active", activated:true}`**。
  4. **全功能恢复**：`POST /api/v1/runs {}` → 405（已过许可门，与 trial 态基线一致）；`GET /api/license` → active。
- **判定**：**成立**。

## 场景 5 · Pi 态势 —— **成立**

- **fetch 端点 ≥8**：`.venv/bin/python3 -c "from backend.agent_engine import tools_registry as tr; print(len(tr.endpoint_ids()))"` → **11**（hotspots.list / knowledge.items / interest.weights / intel.items / intel.detail / case.list / action.list / run.list / run.receipt / alert.list / advice.drafts，`tools_registry.py:122-184`）；GET-only 在 `add_endpoint` 处强制（:64-66 非静态路径/带参数即拒）。
- **写回默认关**：`write_ops_registry.write_ops_enabled()`（env `AGENT_ENGINE_WRITEBACK` 未设）→ **False**；`agentdir.py:93-94`「默认关不物化; 关闭时清残留」；`test_fr9_writeback.py`（delenv/=0 断言）本轮实测绿。
- **TLP RED 拒发**：进程内 `outbound.prepare()`：RED/red → **OutboundBlocked「TLP:RED 内容禁止出站 (GW-3 fail-closed)」**，未知标签 PURPLE → ValueError，缺省按 AMBER、GREEN 放行；**HTTP 层**：`POST /api/agent-engine/v1/chat/completions {"tlp":"RED"}` → **403** `{code:"E_FORBIDDEN", tlp:"RED", message:"TLP:RED 内容禁止出站 (GW-3 fail-closed)"}`，`{"tlp":"PURPLE"}` → **422**；拒发同落审计（`agent_engine_gateway_api.py:80-95`，ok=False 路径）。
- **判定**：**成立**。

## 场景 6 · 壳纪律 —— **成立**

- **一级入口恒 4**：`frontend/src/shell/menuOf.ts:26-29` LAYER_DEFS 恰 4 项（资讯雷达/工作台/知识库/设置），`PrimaryLayer` 类型联合即 4（:15）；守卫测试 `AppShell.test.tsx:251,263`「侧栏一级导航恒 4 项」`querySelectorAll('.sn-navicon') toHaveLength(4)` 本轮 vitest 实测绿。
- **无第 5 入口**：侧栏渲染源 = LAYER_DEFS；`/action` 等旧路由仅保留直达并归一工作台（`normalizeLayer`，menuOf.ts:33-39）；无导航项定义于四者之外（AppShell.test.tsx 全量断言绿）。
- **232px 侧栏 + 60px topbar**：`shell.css:113` `grid-template-columns:232px minmax(0,1fr)`；`:76` `--sn-topbar-h:60px`；窄屏抽屉档侧栏宽恒 232px（:318-321）。
- **回归**：`tsc --noEmit` exit 0；vitest 130 files / 931 tests 全绿。
- **判定**：**成立**。

---

## 缺陷登记（只登记，未修复）

- **D1（中）契约违背**：`POST /api/v1/advice/generate` 在 AI 通道全失败（pi 90s 超时 × 2 轮、其余 provider skipped）时返回 HTTP 200 `{"items":[],"failed":false}`——与 `advice_service.py:10` 自述「AI 失败 fail-open 返回 None，由 API 层呈现（`advice_api.py:69 failed: created is None`）」矛盾；服务端日志亦无「生成失败/不可解析」warning（serverB.log 09:43-09:47 全量核对）。后果：前端/用户无法区分「AI 挂了」与「确无相关建议」，恰是场景 3 横幅语义要覆盖的缺口。复现：副本库上任一通过相关性门槛的 confirmed 情报 POST generate。**未通过测试：来源（FR-2/E-03 fail-open 不变量 × advice 表面）、证据（3 次实测 + usage 日志）**→ 建议落点：并入既有验收（v0.11.0 E2E 场景 2/3 验收标准）。
- **D2（观察池）活库 schema 漂移候选**：活库副本上 `GET /api/health` `components.collectors={"ok":false,"error":"no such table: collection_runs"}`，而全新迁移库正常。未能在本预算内区分「副本时序」与「活库真缺表」，且不影响六场景判定 → 进观察池，建议 owner 在活库只读跑 `select name from sqlite_master where name='collection_runs'` 复核。

## 与仓库声称的对照

- PROGRESS/DEV_LOG 声称各批收口与本轮实测**无冲突**（许可、写回、TLP、壳、onboarding API 面全部按 spec 行为复现）；差异点仅 D1（fail-open 呈现）与场景 2/3 的活数据缺口（环境性）。
- `generate_meta.py --check` 独立复算通过，文档数字（58/19/86/156/21）与代码一致。

## 场景判定汇总

| # | 场景 | 判定 |
|---|---|---|
| 1 | 干净机 onboarding | **成立** |
| 2 | 行链全链（HTTP） | **无法判定**（AI 通道环境性不可用；服务层链绿） |
| 3 | AI 降级 | **无法判定**（旗标闭环成立；横幅/标注缺活证据） |
| 4 | 许可三态 | **成立** |
| 5 | Pi 态势 | **成立** |
| 6 | 壳纪律 | **成立** |

总判定：**4 成立 / 2 无法判定 / 0 不成立**；1 条中危契约缺陷（D1）、1 条观察池候选（D2）。补测条件：任一真实 AI 通道可用后重跑 /tmp/v0110_e2e/chain.sh 与 provider 标注取样。
