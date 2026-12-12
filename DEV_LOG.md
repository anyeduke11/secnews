

> **本文件只保留最近 14 条 DEV 记录（上限 14 条 / 120KB）。**
> 全量索引见 [`DEV_LOG_INDEX.md`](DEV_LOG_INDEX.md)；历史条目见 [`docs/devlog/archive-DEV-0539_DEV-0537.md`](docs/devlog/archive-DEV-0539_DEV-0537.md)。
> 条目数超过 14 或体积超过 120KB 时运行 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md` 重新拆分。

## [DEV-0553] 2026-12-13 · v0.11.0 B4 FR-17：签名降级交付（D10=b）三文档 + 豁免登记

- **时间**: 2026-12-13 03:50–04:05
- **类型**: 文档交付（v0.11.0 B4，PRD FR-17；D10=b 裁决=未签名 DMG 降级交付+豁免登记，签名/公证留 v1.0.0）
- **关联文件**: `docs/v0.11.0/SIGNING_RUNBOOK.md`（新）、`docs/v0.11.0/INSTALL_UNNOTARIZED.md`（新）、`reviews/V0.11.0-FR17-EXEMPTION.md`（新）
- **问题描述**: DMG 无签名/公证，干净机 Gatekeeper 拦截即产品第一印象崩坏（R3）；D10=b 要求本版交付「可安装说明+演练文档+豁免登记」而非实际公证。
- **实现思路**: 三件套——① 签名流程 runbook（codesign 自底向上签 PyInstaller 树 → notarytool submit → log 下载 → staple → spctl 验证，六步序列 + entitlements 最小集 + v1.0.0 执行清单）；② 未签名安装说明（3 步：拖入 Applications → 右键打开绕过 Gatekeeper → curl /api/health 验证，FAQ 含「本地运行 ≠ 数据不出域」诚实声明）；③ 豁免登记表（构建可重复性引用 build_v5_dmg.sh 既有基线 0.9.0 267MB，本批零改动；干净机 checklist 3.1–3.8 待 owner 执行）。**外部事实纪律**：Apple 文档核实失败（developer.apple.com 域校验拒绝 + 搜索后端 401，写于 2026-12-13），runbook 顶部与豁免文件均标「未证实」+ 执行时官方复核要求，不按记忆伪造命令细节。
- **核心变更**: 纯文档三件，零代码；FR-17 的 B4 退出条件（安装说明+豁免登记+演练文档过审）由本批交付，notarized DMG 干净机双击留 v1.0.0。
- **测试验证**（实测）: 三文件行数与引用路径存在性核对（build_v5_dmg.sh / desktop/ 产物名 grep 命中）；豁免 checklist 3.1–3.8 均为可执行断言格式；`git status` 确认未触碰构建脚本。
- **潜在风险**: ① runbook 命令序列未经真机验证（无 Apple Developer 账号），v1.0.0 执行时须逐步官方文档复核——已在文档内显式声明；② 右键打开绕过步骤随 macOS 版本演进可能变化（Tahoe 系实测口径未知）；③ 干净机走查 checklist 依赖 owner 环境，未执行则 B6 发布门 FR-17 按「豁免登记成立」口径认。
## [DEV-0552] 2026-12-13 · v0.11.0 B4 FR-9：Pi 受控写回白名单 + 告警闭环（升级 job + 存量 90 条处置）

- **时间**: 2026-12-13 04:05–04:40
- **类型**: 功能实现（v0.11.0 B4，PRD FR-9 / C5 / 断点 6；D12 付费「行」域同源）
- **关联文件**: `backend/agent_engine/write_ops_registry.py`（新）、`backend/agent_engine/config.py`（+write_ops_env 字段 + write_ops_path property）、`backend/agent_engine/agentdir.py`（ensure_agent_dir 物化/清残留）、`backend/agent_engine/supervisor.py`（_env 两态注入）、`backend/scheduler/jobs/maintenance.py`（+alert_ack_sla_job）、`backend/scheduler/jobs/__init__.py` + `backend/scheduler/job_registration.py`（注册 +58）、`backend/tests/test_fr9_writeback.py`（新 15 用例）、`backend/tests/test_feature_gates.py`（add_job 57→58）、`scripts/fr9_alert_triage.py`（新）、`.gitignore`（+data/fr9-triage/）、`agent-engine/src/writeback.ts`（新）、`agent-engine/src/config.ts` / `agent-engine/src/main.ts`（装配）、`agent-engine/tests/writeback.test.ts`（新 13 用例）
- **问题描述**: registry 强制 GET-only（C5），agent 无法 ack 告警/确认情报/登记 artifact；告警链「零闭环」（断点 6）——活库 observability_alerts critical 90 条全未 ack（PRD 写 263 为 12-10 快照，实测漂移 281 总量=90 critical+191 warn），且无超时推动机制。
- **实现思路**: (1) **第二注册面与 GET 红线完全隔离**——`write_ops_registry.py` 平行模块，不改 `add_endpoint` 任何断言；op 形态二选一（恰一 `{id_param}` 模板 / 无占位静态），method 恒 POST，body 参数逐条允许列；防注入双保险=Python `render_path` 与 TS `renderPath` 同一 `^[A-Za-z0-9_-]{1,64}$` 各自校验（id 值域先例：registry 两侧 GET 过滤）。(2) **默认关三闸**：`AGENT_ENGINE_WRITEBACK` 未显式 =1 → agentdir 不物化且清残留（防开关翻转后引擎读旧名单）、supervisor 从子进程 env 移除两键（判定源唯一）、引擎 `loadWriteOps` 自闸（误留文件也返回空表）；注册另需 `AGENT_ENGINE_TOOLS` 点名 builtin_act（六层 fail-closed 不放松，PRD §4.2）。(3) **引擎侧 writeback.ts 仿 builtins.ts**：performWrite 回环闸+redirect manual+3xx 拒+64KB 上限；审计 kind:"writeback" 落同一 gateway-audit.jsonl，请求体/响应原文不进审计（GW-4）。(4) **升级 job**：alert_ack_sla_job（每小时，+25min 错峰）扫 critical 未 ack ≥24h → detail.escalated_at 防刷屏（同 isoformat 比较，DEV-0550 R1 P3-1 纪律；首版 async 体直调 sqlite 被 D-3 守卫 test_async_sqlite_guard 全量抓红，同步段重构为内嵌 def + `asyncio.to_thread`，先例 threshold_check_job）+ record_audit(alert.escalation) + dispatch(source=alert_ack_sla)；jobs 57→58。(5) **存量处置走「标注」路线**：`scripts/fr9_alert_triage.py` 确定性归类（boundary_violation→drill_test 补打 drill=1；p95→test_load；error_rate 按 12-08 R1 崩塌分界→llm_outage/collector_errors；未知 metric 拒跑不静默归类），默认 dry-run，--apply 前全字段快照到 data/fr9-triage/（gitignored），--rollback 完整还原；不删行。
- **核心变更**: 白名单 3 op（alerts.ack / intel.confirm / artifact.register，全部映射既有已鉴权 POST 端点）；config/agentdir/supervisor 三处集成；引擎 config.ts/main.ts 三闸装配；告警 UI 侧既有 AlertsPanel+ActiveAlertsBanner 复用 ack API 零改动（FR-9「UI 告警列表+ack」由 v0.7 既有面满足）；drill 打标源头既有（HOTSPOT_DRILL=1 → fire_alert detail.drill）。
- **测试验证**（实测）: 后端 `test_fr9_writeback.py` → **15 passed**（3 op 注册/openapi 真实路由存在性/声明校验/防注入 ≥2 组/物化 roundtrip 0600/fail-closed 读回/开关翻转清残留/supervisor 两态/GET 红线不污染/升级 job 3 用例）；`test_feature_gates.py` → 49 passed（add_job=58 钉值）；引擎 `vitest run` → **91 passed**（既有 78+writeback 13）· `tsc --noEmit` 0 错 · `npm run build` 过；drill v0810 **4/4** + v0811 **6/6** 全 PASS（写回面落地后红线回归）；`generate_meta --fix` jobs 57→58 + `--check` OK（7/7）；triage 副本库 apply→rollback 往返验证（90→0→90）后活库 --apply：**critical 未 ack 90→0**，acked_by=fr9-triage 90 行，detail.drill=1 1 行，快照 `data/fr9-triage/fr9-triage-snapshot-2026-12-12-202756.json`；后端终局全量 → **5,181 passed / 5 skipped**（461.94s；5,166 + fr9 15 用例）；PRD 263→实测 281/90 漂移登记于 PROGRESS。
- **潜在风险**: ① builtin_act 真启用仍需 operator 同时设 WRITEBACK=1 + TOOLS 点名，默认部署零变化（有意 fail-closed，B6 试用数据后再评估放开）；② triage 归类是规则判定非逐条人工复核——快照+rollback 保证可逆，acked_by 区分人工 ack；③ escalation dispatch 无 channel 配置时空转（返回 dispatched:0，job 语义仍是打标+审计，提醒可见性等 B5 FR-10/告警渠道配置联调）；④ `alert_ack_sla_job` 与阈值 job 同走 dispatch 通道，channel 若配 webhook 会有 24h 周期重发（escalated_at cooldown 每 24h 放行一次，防刷屏语义）；⑤ PRD 数字 263 漂移需在 PROGRESS/B6 复核口径统一（登记观察池）。
## [DEV-0551] 2026-12-13 · v0.11.0 B4 FR-16 许可与试用机制（Ed25519 离线激活 + 付费面锁定）

- **类型**: 功能实现（v0.11.0 B4 第一 FR，D11=a / D12=a+b 落地）
- **关联文件**: 新建 `backend/license/{__init__,license_service,gate}.py`、`backend/api/license_api.py`、`scripts/license_issue.py`、`backend/tests/test_fr16_license.py`、`frontend/src/api/license.ts`、`frontend/src/components/settings/LicenseCard.{tsx,test.tsx}`；改 `backend/main.py`（中间件+MCP 装配）、`backend/api/_registry_extensions.py`、`backend/core/routers.py`、`backend/requirements.txt`、`frontend/src/components/settings/SettingsPage.tsx`
- **问题描述**: 付费产品收费载体缺失（PRD FR-16）——无许可状态、无试用口径、过期后「行」域无锁定。
- **实现思路**:
  - 状态存储用 settings KV 单键 `license.v1`（先例 llm_degraded_mode：运行时可变状态不建新表不占迁移号；亦避免与 feature_gates.toml「开关」语义混淆）。命名显式避开 FR-3 的 `advice_trial_tier`（语义无关）。
  - 三态机: trial（首启懒起算 14 天全功能）/ active（Ed25519 验签 + 机器绑定 + 有效期）/ expired（试用尽且无有效 license、license 过期、或**时钟回拨超 300s 宽限**且无有效 license）。回拨口径：不猜哪边时钟真——无 license 用户锁付费面并提示校准（reason=clock_rollback 可解释）；持有效 license 者不受回拨误伤（签发链为准）。
  - 付费面锁定 = 中间件单点（非散布 21 个 handler）: `LicenseGateMiddleware` 锁表与 PRODUCT_DESIGN §6.3 切分表逐行对齐（cases/actions/runs/agents/agent-engine/mcp 写方法 + alerts POST=ack），GET 全免、「研判域」写面（intel/advice confirm）按免费层放行——口径注记进 gate.py 头注释，FR-18 定价页素材须与此一致。402 + 统一错误 envelope（code/retryable/trace_id/version + locked_domain/reason）。
  - 中间件顺序: add 在 TokenAuth 之前（Starlette 后加者在外）→ 许可判定位于 Host/token 守卫**内侧**，未认证探不到状态；`HOTSPOT_LICENSE_ENFORCE=0` 逃生阀（token 三态先例）。
  - MCP 锁定在**装配层**: lifespan expired → 不挂 /mcp/sse（外部 agent 404 不崩溃）+ 日志明示 withheld；/api/mcp 写面同锁表覆盖。
  - 机器指纹: ioreg IOPlatformUUID → /etc/machine-id → 弱兜底（warning 落日志），首次计算固化 settings（换机需重新申请激活码，「君子锁」强度 D11=a 已认）。
  - 签发链: `scripts/license_issue.py keygen|issue`，私钥 `~/.hotspot-license/ed25519.pem`（0600，**永不入库**——PRD 红线）；仓库内 `PUBLIC_KEY_B64` 当前为**空占位**（activate 显式报「公钥未配置」不静默放行），owner 发布前 keygen 后替换常量并入 B6 发布清单。
  - cryptography 此前仅传递依赖进 lock（crypto.py 已在隐式 import，干净机 install 有 ImportError 风险，R2 调研风险④）→ requirements.txt 显式声明。
  - 前端: `/api/license` 客户端 + LicenseCard 挂 设置→个人画像（OnboardingReplayCard 后，真实分区实证）——三态徽标/倒计时/机器指纹一键复制/激活码输入；state 形状校验（非法响应走错误态不猜徽标）。
- **核心变更**: 新许可包 + 2 端点（core 白名单 +1，routers 84→85）+ gate 中间件挂载 + MCP 装配判定 + 签发 CLI + 许可卡。
- **测试验证**（实测）: `test_fr16_license.py` → **20 passed**（三态/验签 4 拒因/回拨 3/gate 402+免费域直通+逃生阀/锁表钉值/生产装配/P95 均 200 次 <100ms/CLI 签发契约——fixture 与脚本各写各的漂移由末例抓出：keygen 写 PKCS8 PEM 而 issue 曾按 raw seed 读，`load_pem_private_key` 修正 + 签发→验签→激活 E2E 实测 blob 302B/tampered 拒）；LicenseCard.test → **6 passed**；结构守卫 layering/cycle/api_layer/large_file → 17 passed；settings 组 25 files/121 passed；前端全量 **918 passed** · `tsc --noEmit` **0 错**；后端全量 **5,181 passed / 5 skipped**（461.94s，终局轮；5,146 基线 + fr16 20 用例，与首轮 5,166@19 用例算术链吻合）；`generate_meta --check` OK（routers 85/core 75）。
- **潜在风险**: ① 活库首启即起算 trial（今天 12-13 起算 → **12-27 到期**），owner 须在到期前 keygen+自签发激活，否则行链 API 被自家锁——已列 B6 发布清单硬步骤；② 试用起算点为「后端进程首次读许可状态」，非 DMG 首装——单机自用口径可接受，定价页文案勿写成「装机起算」；③ 删库重装重置 trial（settings KV 与 DB 同生命周期）——「君子锁」已认，FR-18 宣传口径须一致；④ PUBLIC_KEY_B64 空占位期间 activate 恒拒——发布前替换是收口门槛；⑤ MCP stdio 入口（mcp_stdio_main）不经主 app lifespan，锁定仅覆盖 SSE 挂载面——stdio 直启属开发者路径，登记观察池。
## [DEV-0550] 2026-12-13 · v0.11.0 B3 复核 R1 回改（FR-7 窗口格式 + my_decision 回填 + 向导两处 + 文档口径）

- **类型**: 复核回改（B3 双 reviewer R1 发现处置，先例 DEV-0548 单立条目；R2 无失败项仅 2 观察）
- **关联文件**: `backend/services/knowledge_reuse.py`、`backend/tests/test_fr7_adoption_boost.py`、`frontend/src/api/v1.ts`、`frontend/src/components/v1/caseDetail/RecallKnowledgeSection.{tsx,test.tsx}`、`frontend/src/components/sentinel/onboarding/OnboardingWizard.{tsx,test.tsx}`、`PROJECT.md`、`scripts/AGENTS.md`、`backend/tests/test_fr8_read_surface.py`、`DEV_LOG.md`（DEV-0549 命令口径修正）
- **问题描述**（R1 `reviews/v0.11.0-b3/R1-链正确性.md`）: P3-1 FR-7 窗口 SQL 阈值用 `datetime('now','-30 days')` 空格格式，与写侧 isoformat `…T…+00:00` 逐字节比较 `'T'>' '` → 阈值日历日窗口外行恒误判窗内（窗口虚增 ~24h）；P3-2 「已决以徽标替代」仅内存态，刷新后按钮重现（声明不成立）；P3-3 向导④全不选静默跳过保存；P2-1 末步文案「设置 → 系统」分区不存在（实为「个人画像」）；P3-4 PROJECT/scripts AGENTS prose 数字漂移（core 73、迁移 150）；P3-5 DEV-0549「107 passed」命令口径写宽（glob 字面实跑 134）。另 86fc9979 已修 P1-1 两项（卫生白名单 + e2e 覆盖层预置），CI e2e-smoke 转绿实证。
- **实现思路**: ① 窗口比较两侧同格式——cutoff 在 Python 侧 `(now(tz utc)-30d).isoformat()` 参数绑定，禁 SQL 表达式跨格式比较（根因是格式而非逻辑，测试播种同步改生产 isoformat 并加边界钉值用例钉死）；② my_decision 由 `auto_recall_for_case` 读时回填（复用同连接单查 `WHERE case_id=?`，不新增端点、不加 api→repo 依赖），前端 `decisions[k.id] ?? k.my_decision` 显示层回填（新决策优先，后端幂等 UPDATE 兜底）；③ 步④去 `length>0` 条件——空选=显式清空（后端本就支持空数组）；④ 文案改「个人画像」；⑤ prose 数字对齐 AST 反推值（槽位外不受 --check 覆盖，登记观察池防再漂）。
- **核心变更**: boost 窗口参数化 + `_case_decisions()` + 候选 `my_decision` 字段（docstring 更新）；RecallKnowledgeSection / v1.ts 类型 + 回填；向导两处；测试 fr7 5→8 用例（新增窗口边界/回填/无 id 兼容）、wizard 5→6、recall-section 3→4。
- **测试验证**（实测）: `test_fr7_adoption_boost.py` → **8 passed**；fr8+fr7 → 13 passed；knowledge_reuse 域 `-k "knowledge_reuse or case_relation"` → 4 passed；前端 `vitest run src/components/v1/caseDetail/ src/components/sentinel/onboarding/` → **14 passed**；`tsc --noEmit` 0 错；转义污染 grep 全 0；后端全量 `pytest backend/tests/`（ignore e2e_live）→ **5146 passed / 5 skipped**（519.37s；5,143 基线 + fr7 新增 3 用例，exit 0 无 failed）；CI @86fc9979：全 job success（backend/e2e-smoke/frontend/backend-core-only/agent-engine）。
- **R2 轮复验修正**（`reviews/v0.11.0-b3/R2轮复验.md`，4/5 成立 + F-1）: F-1 上条「命令口径修正」组合仍失真——正确 107 = `fr8+test_agent_engine.py+b1`（三文件实测复现），DEV-0549 已按此再修；C1 `_recent_adoption_counts` 同根因的两处「近 30 天」查询（`get_reuse_stats`.recent_30d / case ledger CASE WHEN）本轮一并改用 `_adoption_cutoff()`（空格残留 grep=0，31 passed 覆盖两函数既有断言，边界钉值由 fr7 复用）；C2 test_fr8「恰 10」→「恰 11」+ `ten_endpoints`→`eleven_endpoints` 残尾清除。

- **潜在风险**: 窗口修复对存量数据零影响（只改读判定）；若历史 adopted_at 存在非 isoformat 脏值，将按字节序落窗（更保守，不会误放大窗口）；my_decision 增加一次同 case 查询（<1ms 级，v1_knowledge_adoptions 有索引列）。R2 观察项 OBS-1（老用户首见向导）并入 owner 干净机走查；OBS-2 与 P3-4 同类 prose 漂移本轮一并修。
## [DEV-0549] 2026-12-13 · v0.11.0 B3 复用+首印象：FR-8 读取面 3→11 + FR-7 adoption→boost + FR-15 首启向导

- **时间**: 2026-12-13 02:15–03:10
- **类型**: 功能实现（v0.11.0 B3 全批三 FR，代码面）
- **关联文件**: `backend/agent_engine/tools_registry.py`（白名单 3→11）、`backend/api/run_receipt_api.py`（新 45 行）、`backend/api/intel_api.py`（+GET /detail）、`backend/services/intel_service.py`（+get_item）、`backend/services/run_service.py`（+get_receipt）、`backend/services/knowledge_reuse.py`（adoption→boost）、`backend/core/routers.py` + `backend/api/_registry_extensions.py`（+1 router）、`backend/tests/test_fr8_read_surface.py`（新 5 用例）、`backend/tests/test_fr7_adoption_boost.py`（新 5 用例）、`backend/tests/test_agent_engine_b1.py`（清单钉值 3→11）、`frontend/src/api/v1.ts`（+RecallDecision）、`frontend/src/components/v1/caseDetail/RecallKnowledgeSection.tsx`（三动作）+ 新测试、`useCaseDetailMutations.ts`、`CaseDetail.tsx`、`frontend/src/components/sentinel/onboarding/`（OnboardingWizard + onboardingModel + 两测试，新）、`frontend/src/shell/AppShell.tsx`（挂载）、`frontend/src/components/settings/OnboardingReplayCard.tsx`（新）+ `SettingsPage.tsx`、`frontend/src/components/sentinel/SentinelActionPage.test.tsx`（3 处预置向导完成态）、文档数字（CLAUDE/PROJECT/README/ARCHITECTURE routers 83→84）
- **问题描述**: PRD B3 三条——FR-8 builtin_fetch 仅 3 端点，agent 读不到 intel/case/run/alert/advice 态势（断点 C4）；FR-7 knowledge_reuse 服务全实现零真实调用、run 完成后无「经验是否可复用」出口、采用与召回排序无连接（断点 5）；FR-15 装完直接满屏专业界面零引导（付费产品第一印象）。
- **实现思路**: (1) **FR-8 只扩白名单不放松红线**——GET-only/静态路径/双保险过滤全部不动；run 详情/回执原路径是 `/{run_id}` 模板不可登记，故新建独立前缀 `/api/v1/run-receipts?run_id=`（避开与 `/{run_id}` 的注册顺序契约纠缠，先例 alert v2 顺序坑）；**自查发现 run.list 需 action_id 而引擎无 action 可见面（鸡生蛋）**→ 补登 `action.list`（GET /api/v1/actions?case_id=，链闭环 case→action_id→run）；新端点遵守 api→repo 冻结守卫（改经 RunService.get_receipt service 收口）。(2) **FR-7 boost 语义钉「只排序不放宽门槛」**——auto_recall 文本达标的候选才叠加近 30 天 adopted 计数（+1/条封顶 +3），reasons 带「近30天人工采用 ×n」保持诚实可解释；表缺失空表兜底（召回不因新依赖炸）。三动作（采用/跳过/拒绝）复用既有 POST /knowledge/{id}/adopt decision 枚举零新端点，decided_by='owner'（单机即 owner，验收口径=非 demo_user）。(3) **FR-15 向导=覆盖层非新路由**（壳纪律），五步全部复用既有 API 零新端点（org-profiles / llm-health / interests），③步直接消费 llm/health 的 providers[*].stats_7d.success_rate（PRD「实时显示各 provider 成功率」单一数据源，禁前端复刻判定）；可跳过可重入（localStorage + /settings 重播卡派发事件，不静默抹历史完成态）；desktop 零改动——首启 setup→主窗加载 web 向导自然衔接。
- **核心变更**: routers 83→84（run_receipt_api，白名单+注册+parity 无关——新端点非前端消费）；白名单 registry 3→11 且生产 app openapi 存在性守卫（指向不存在路径即红）；活库 demo adoption 行 outcome_note 标注（保留不删）；后端新 10 用例、前端新 12 用例。
- **测试验证**（实测）: `test_fr8_read_surface.py`+`test_agent_engine.py`+`test_agent_engine_b1.py` → **107 passed**（2026-12-13 复验轮逐组合实测钉死；`test_agent_engine*` 全 glob 为 134）（含 11 端点钉值+禁模板断言）；`test_fr7_adoption_boost.py` → **5 passed**（提升/封顶/不放宽门槛/窗口/非 adopted 五语义）；关联域抽查 `test_intel_api + test_v2_run_receipts + test_kl_pipeline + test_advice_api` → 48 passed；后端全量 `pytest backend/tests/` → **5143 passed / 5 skipped**（471.83s，-x 无中断）；前端 `vitest run` → **910 passed**（基线 898+12）· `tsc --noEmit` 0 错；drill v0810 **4/4** + v0811 **6/6** 全 PASS（引擎 spawn 物化链自动带新端点）；`generate_meta --check` OK（7/7 文档）；parity 存量 15 条 MISS 无新增；活库冒烟：intel/detail 200 真实行、run-receipts 404/200（真实 rcpt）、api_layer 守卫（run_receipt_api 45≤150、intel_api 125≤150）。
- **潜在风险**: ① action.list 的 run 链依赖用户先建 action，引擎空库时 run.list 恒空——如实属「态势」语义非 bug；② boost 为读时实时计算（无日批），「次日排序变化」验收在实现上更强（采用后立即可见），B6 复核按「变化可见」口径认；③ 干净机 onboarding 5 步**走查 checklist 未做**（需真实新环境，留 B6 前 owner）；④ FR-7 真实 adoption ≥3 与 FR-6 生产 run 同为观察窗/恢复窗项，本轮只收机制面（两层制）。
## [DEV-0548] 2026-12-13 · v0.11.0 B2 复核 R1 双视角回改（sweep 保护人工回退 + 终态映射诚实 + 文档数字清扫）

- **时间**: 2026-12-13 01:15–01:50
- **类型**: 复核回改（B2 双 reviewer R1 轮发现的处置，先例 DEV-0543/0544 单立条目）
- **关联文件**: commit `bd53892d`（兼容视角 P1-P6）+ `df6e906f`（链正确性 P1-P6）+ 本批 N1-N4（README.md / PROJECT.md / CLAUDE.md / `approvalModel.test.ts`）+ `reviews/v0.11.0-b2/round1-*.md`
- **问题描述**: R1 双 reviewer 判链的失败态/终态派生不成立（P1 revert_auto 被 6h sweep 覆写=阻断级；P2 action done 集用不存在值 `completed`；P3 rejected action 过闸假 done 污染审计；P5 run failed/plan rejected/judgment retracted 误标 ready/done；P6 advice allowed_actions 契约滞后 escalate）+ 兼容面 backfill 脚本自动确认漏标 source。
- **实现思路**: (1) sweep 循环开头对 `status_source=='human'` 直接 continue（不确认/不归档/不计溢出）——「人工动作不可被机器撤销」落为可执行分支，对照组 NULL 存量仍自动确认（不矫枉过正）；(2) 三态映射与库内真实状态机逐一对齐（action 7 态真值取 action_service、run 取 run_service._RUN_ALLOWED_ACTIONS、plan 信封 draft/approved/rejected），终局态在**显示与步执行两侧同步**改 failed/抛 ApprovalFlowError——只改显示不改 advance 会留「按钮可点必 409」误导；(3) P4（start 两步非原子的 running-无-run 残留）flow 层无法代偿，如实给运维指引后进观察池；(4) 守卫测试用「删除修复行→测试变红」的突变实验验证有效性（R2 reviewer 在 /tmp 副本实测两组形态均被抓住）。
- **核心变更**: 新增回归 5 用例（终态映射 1、rejected 阻断+审计计数 1、sweep 保护 1、其余见 bd53892d）；`_ensure_material` 幂等复用台账 hash；`approvalModel.test.ts` fixture 死值 escalated→confirmed+case_id；README services 138→154、PROJECT repo 数/迁移叙述、CLAUDE 51→50 repo 文件数清扫。
- **测试验证**（实测）: 后端全量 **5,133 passed / 5 skipped / 0 failed @456s**（R2 兼容 reviewer 独立复跑同数 5,133@528s）；前端 125 files / **898 passed**；tsc 0；`test_approval_flow` 10 passed；meta --check OK。
- **潜在风险**: 守卫为白名单制（清单外新增自动确认文件不会被捕获）——docstring 已自述约定，依赖 review 时补清单；parity 存量 15 条 MISS 观察池未动（B5 处置）。
## [DEV-0547] 2026-12-13 · v0.11.0 B2-FR-5 审批一屏：六步流服务+API+stepper（8跳→1屏，escalate 退役 410）

- **时间**: 2026-12-13 00:55–01:25
- **类型**: 功能实现（v0.11.0 B2 第三批，FR-5 行链贯通主件）
- **关联文件**: `backend/services/approval_flow_service.py`（新 348 行）、`backend/api/approval_flow_api.py`（新 70 行）、`backend/api/advice_api.py`（escalate→410，149 行）、`backend/api/_registry_extensions.py`、`backend/core/routers.py`、`backend/tests/test_approval_flow.py`（新 8 用例）、`scripts/check_v1_endpoint_parity.py`、`frontend/src/api/advice.ts`、`frontend/src/components/sentinel/work/ApprovalStepper.tsx`（新）+ `approvalModel.ts`（新）+ 两测试、`AdviceQueuePanel.tsx`（立项按钮改 adopt）、`WorkbenchPage.tsx`（挂载）
- **问题描述**: PRD FR-5——advice→生产 run 之间 8 个人工 API 跳（confirm/escalate/create_judgment/publish/create_action/approve/start/plan×2）零自动化，验收要求「单屏 ≤2 次人工跳转走完全链；每步三态 + 审计留痕 100%」。
- **实现思路**: (1) **状态从库中沿链派生而非新表**——`flow_state()` 沿 advice.case_id → judgment_repo.list_by_case → action_repo.list_by_case(judgment_id 过滤) → run_repo.list_by_action → ExecutionPlanService.get 只读推导六步三态，无会话态、刷新/重入可恢复，且天然诚实（显示的是库内实况）；(2) 人工闸收为六步：①adopt(=confirm+escalate 幂等组合) ②case 回执（纯校验步，立 Case 是 adopt 的 receipt 非独立端点）③judgment generate+publish 一步 ④action generate+approve 一步 ⑤start+plan/generate 一步 ⑥plan approve——非决策动作并入相邻闸，跳数 8→6 且每步单按钮；(3) 研判走 `judgment_service.create_with_ai` 直达链而非 proposal 账本链（后者产物非 v1 judgment，复核前已定稿）；(4) **证据诚实**：锚定情报先登记 `v1_materials` 台账（`_ensure_material`，已登记则复用台账 hash）再作 evidence_materials 引用——judgment 校验链 `_validate_evidence_hashes` 要求 material 存在且 hash 匹配，杜绝编造；(5) 审计每步成功与失败都写 `audit_log`（`flow.stepN.<key>.done/failed`，复用 observability `record_audit` dict 直传避免双重序列化）；(6) 端点净减：新增 GET flow + POST flow/advance，**同批退役 `POST /advice/{id}/escalate`（410 E_RETIRED，judgment generate 先例）**，前端立项按钮改走 adopt（幂等、保留 AC-09 重试语义、testid 不变）；(7) LLM 降级透传：`ExecutionPlanGenerationError` 是 HotspotException 子类，API 层先 `except HotspotException: raise` 保持原语义（400/503），其余步内异常才归 424。
- **核心变更**: 六步流 service+API 上线（routers 82→83、services 153→154，generate_meta --fix 同步 7 文档）；escalate 端点 410；parity EXPECTED +2；前端 ApprovalStepper 挂 /work（DailyCockpit 后）、escalateAdvice client 移除。
- **测试验证**（实测）: `pytest backend/tests/test_approval_flow.py` → **8 passed**（全链六步真实状态机 + 台账 hash 断言 + 审计 6 条 + 失败留痕 + 409 前置守卫 + 410/404/400）；后端全量 `pytest backend/tests/` → **5,128 passed / 5 skipped** @463s（基线 5,121+7 新增，0 退步）；前端 `vitest run` → **898 passed**（基线 888+10 新增）；`tsc --noEmit` 0 错；守卫：api_layer（advice_api 149≤150、approval_flow_api 70）、large_file、core_routers_completeness 4 passed、generate_meta --check OK；`check_v1_endpoint_parity.py` flow 两端点 [OK]（存量缺失 15 条 = skill-registry 9 / codegarden 4 / dsh 1 / trends 1，均为已退役域 EXPECTED 表未清，HEAD 前即 miss、非 CI 门，已列观察池）。〔复核 R1/R2 回改后本文件用例数与基线刷新见 DEV-0548：10 用例 / 全量 5,133〕
- **潜在风险**: (1) flow 链的 judgment/action/run 取「链上第一行」，同 case 多 judgment 时只推进最新一条（claim_type 唯一索引限制下影响面小），多并行链留 B3 评估；(2) ⑤步 plan 起草失败标本步 failed 后，人工兜底仍走既有 `POST /runs/{id}/plan` 手表单，stepper 不吞该路径；(3) 生产全链（活库真实 LLM）尚未跑通——FR-6「≥1 条生产 run」验收待 B1 LLM 供应恢复窗口走查，机制面已被 test_full_chain 钉住。
## [DEV-0546] 2026-12-13 · v0.11.0 B2-FR-4 研判队列批量处置 + 自动确认留痕可回退

- **时间**: 2026-12-13 00:35–01:05
- **类型**: 功能实现（v0.11.0 B2 第二批）
- **关联文件**: `backend/repository/migrations/160_intel_status_source.sql`（新增）, `backend/repository/intel_repo.py`（_COLUMNS+update_status 加 status_source）, `backend/services/intel_service.py`（confirm/reject/archive 落 source + 新 `revert_auto`）, `backend/api/intel_api.py`（`POST /items/batch`）, `backend/scheduler/jobs/maintenance.py`（auto 路径 4 处标源）, `backend/services/workbench_pilot_service.py`（pilot 确认标 auto）, `backend/tests/test_intel_api.py`（+4 用例）, `frontend/src/api/intel.ts`（batchDisposition + 类型）, `frontend/src/components/v1/panels/IntelQueuePanel.tsx`/.test.tsx（批量条/回退区 +2 用例）, `frontend/src/config/async-state-allowlist.json`（静默 catch 登记 41→42）, `docs/ARCHITECTURE.md`（migrations 156→157）
- **问题描述**: FR-4 研判队列三缺口（B2 底账）：① 381+ 情报积压靠单条 confirm/reject 逐条点击，无批量端点（advice_api 仅 generate-batch、intel_api 全单条）；② 自动确认（tick conf≥0.9）与人工确认无区分——PRD §7「循环日只认人工动作、自动确认不计入」无字段支撑，demo :224「自动确认留痕可回退」不可实现；③ 「确认→建议端到端」需人工路径可高效清积压。
- **实现思路**（技术决策原因）:
  - 留痕选**新列 status_source**（auto|human|NULL=存量不可回溯）而非复用 created_by：created_by 是「谁建的」（agent 提取），与「谁定的状态」两个事实正交；NULL 显式表达「无法回溯」，UI 对 NULL 不显示徽标不可 revert——诚实口径，不回填伪造来源。
  - 批量端点 `POST /items/batch`（≤50）逐条循环复用单条服务函数而非 SQL 批 UPDATE：reject 的 dislike 负反馈 + advice dismiss 联动是逐条语义（FR-P0-08 教训），批 UPDATE 会静默丢联动——慢一点换语义正确。单条失败只记该条 results（fail-soft 整批），响应 ok_count/fail_count 可数。
  - `revert_auto` 守卫 = confirmed ∧ auto 才放行，回退后 source='human'（回退本身即人工研判动作，计入循环日）；API 批量路径 source 恒 human——auto 只能由 tick/pilot 传参产生，客户端无法伪造 auto。
  - 前端 auto 回退区数据源=confirmed 列表（limit 50 对齐后端批量口径）过滤 status_source='auto'；静默 catch 按仓规登记 allowlist（辅助面失败降级为隐藏该区，主队列 error 态不受影响）。
- **核心变更**: 批量 confirm/reject/archive/revert 端点 + 队列 UI 多选批量条 + 自动确认徽标区可逐条回退；循环日口径落字段。
- **测试验证**（均本轮实测）:
  - 后端新增 4 用例（batch 混合部分结果/批量留痕 human+revert 守卫/参数校验 400×3/service 级 auto→revert→再确认→二次 revert 拒）→ `test_intel_api.py` 8 passed；`-k "intel"` → 118 passed。
  - 前端新增 2 用例（批量条出现+调用断言/auto 区只含 auto 行+revert 调用）→ IntelQueuePanel 7 passed；`vitest run` → **123 files / 888 passed**（+2 零倒退）；`tsc --noEmit` 0 错；asyncStateAllowlist 守卫过。
  - meta：`generate_meta.py --fix` migrations **156→157**，`--check` OK（7/7 文档同步）。
  - 全量后端（含迁移 160 全量应用面）：`pytest backend/tests/ -q` → **5,121 passed / 5 skipped / 466.10s**（5,112+4 intel 用例 +5 DEV-0545 用例，零倒退）。
  - 活库：`init_db()` 应用 160（schema_version 含 160_intel_status_source、PRAGMA 见 status_source 列）；当前 draft 积压 42 条 = 观察窗「<30%」before 值。
- **潜在风险**:
  - 存量 confirmed 行 status_source=NULL 不可回退（诚实不可回溯），发布说明需披露；新 auto 确认自本 commit 起才有留痕。
  - batch 上限 50/次 + reject 联动 advice dismiss：大批量驳回会连带 dismiss 大量建议（设计内，与单条同语义），研判队列 UI 已提示失败条数。
  - FR-4「14 天 ≥10 天有人工研判」是观察窗指标（B6 复核），本轮只交机制面。
## [DEV-0545] 2026-12-13 · v0.11.0 B2-FR-6 机制面：run tick meta 落账 + budget 列接线（C12）+ drill 演练脚本适配引擎新边界


- **时间**: 2026-12-13 00:20–00:50
- **类型**: 功能实现（v0.11.0 B2 首批，FR-6 机制侧三件）
- **关联文件**: `backend/scheduler/jobs/maintenance.py`（run_auto_execute_tick_job 返回 dict）, `backend/repository/run_repo.py`（`_budget_from_envelope` + set_execution_plan COALESCE 接线）, `backend/tests/test_run_auto_execute.py`（+3 job 层用例）, `backend/tests/test_execution_plan.py`（+2 budget 用例）, `scripts/drill_v0810_t3.py`（T3-tools 工作根迁 workspace + allowedPaths 显式声明）, `docs/v0.11.0/PROGRESS.md`（B1 收口+B2 底账）
- **问题描述**: ① `run_auto_execute_tick_job()` 返回 None → `ensure_instrumented` 只在 dict 返回时落 `job_runs.meta_json`（jobs/_runtime.py:127），run tick meta 316 条全 NULL，K2「行动有回执」不可观测（同形态教训=advice tick 108 条，DEV-0446 已修而 run tick 漏网）。② C12：`v1_runs.budget_tokens/budget_seconds` 建表（101 :54-55）后无任何写入入口（run_service 恒 None，repo/api 只透传）。③ FR-6 验收基线 `drill_v0810_t3.py` T3-tools 场景 FAIL（HTTP 400）——12-02 引擎边界收紧（64712369：`resolveSessionCwd` 要求会话 cwd 在 repoRoot 内且不在 protected 树；写路径走 `AGENT_ENGINE_ALLOWED_PATHS`）后演练脚本仍把 /var/folders 临时目录当会话工作根，越界即 400；属既有欠账（stash 到干净 HEAD 复现一致），首次被 FR-6 验收暴露。
- **实现思路**（技术决策原因）:
  - job 返回 `{attempted,done,failed,skipped,errors}`：业务性 failed（单条 run 执行未成功）不置 errors——否则 job_runs 被业务噪音刷红，与 advice_tick fail_count 先例一致；tick 本体未捕获异常返回 `errors=1` 的 dict 且不冒泡（instrument 记 ok=False，不吞成假成功也不炸调度循环）。
  - budget 接线落点选 `RunRepository.set_execution_plan` 单点（service 三处 submit/approve 调用全覆盖），SQL 用 `COALESCE(?, col)` 防后续无 plan 信封重写冲掉已接线值；派生源只取审批信封（D15=b 最小写面，禁止另造预算配置）：seconds=`plan.total_timeout_sec`（执行体实际消费的总预算，schema 默认 600），tokens=`agent_engine.agentdir.MAX_TOKENS`（引擎会话 maxTokens 同源常量，函数内惰性 import 避免 repo→agent_engine 模块级耦合；取不到返回 None 不臆造）。
  - drill 适配选「工作根迁 `workspace/drill-t3-<pid>/` + `AGENT_ENGINE_ALLOWED_PATHS` 显式声明」而非放宽引擎策略：红线语义（deny-all 负向 + 白名单阳性对照）不变，且 sandbox profile 的 `_write_paths` 本就同源 allowed_paths（sandbox.py:41），macOS 层与引擎层一次声明同时满足。
- **核心变更**: run tick 每轮 meta 可观测（FR-6「run tick meta 100%」）；budget 两列自信封接线（FR-6「budget 两列非 NULL」机制面）；T3-tools 演练恢复（「drill 25/25 回归」基线）。
- **测试验证**（均本轮实测）:
  - 新增 5 用例：job 层 3（dict 结构断言/业务 failed 时 errors=0/异常路径 errors=1 不抛）+ budget 2（信封派生 900/4242 与 MAX_TOKENS、无 plan 信封 COALESCE 保旧值、submit+approve 端到端非 NULL）→ `test_run_auto_execute.py 14 passed`、`test_execution_plan.py 24 passed`。
  - 关联集 `-k "run or execution or plan or receipt"` → **457 passed / 48.92s** 全绿。
  - 演练实测：`drill_v0810_t3.py` → T3-①②③④ **4/4 PASS**（修复前 T3-① FAIL HTTP 400）；`drill_v0811_t3.py` → B1-①~⑥ **6/6 PASS**（含 B1-⑥ legacy 四项复跑）。
  - 根因隔离证据：stash 本轮全部改动后 T3-tools 仍 400 → 既有欠账，非本轮引入。
- **潜在风险**:
  - budget 接线只影响新写入；历史 run 两列保持 NULL 不回溯（观测口径以本 commit 后新增轮次为准，与 FR-6 验收「新增轮次 100%」一致）。
  - 信封 `total_timeout_sec` 异常（≤0/非数）时整对派生返回 None（不清旧值）——信封经 pydantic schema 校验（ge=1），生产路径不会出现。
  - `workspace/drill-t3-*` 残留目录不自动清理（gitignored，与既有 drill 临时目录同策略）；FR-6「≥1 条生产 run 三件套」仍待活库执行（依赖 FR-4/5 链路与 owner 审批动作），本条只收机制面。
## [DEV-0544] 2026-12-13 · v0.11.0 B1 R2 轮复核落盘与 N1/G1 连锁修复（pilot escalate 目标联动 + case_id 伴生修正）


- **时间**: 2026-12-12 23:55–2026-12-13 00:30
- **类型**: 复核闭环（R2 轮修订复验）+ 复核回改
- **关联文件**: `reviews/v0.11.0-b1/round2-recheck.md`（新增，R2 轮原始结论存档+处置表）, `reviews/v0.11.0-b1/SUMMARY.md`（追加 R2 轮结论/N1/G1/口径处置、观察池 +2）, `backend/services/workbench_pilot_service.py`（confirmed_ids 联动 + case_id 伴生修正）, `backend/tests/test_workbench_pilot_trial.py`（新增 3 用例）, `DEV_LOG.md`（DEV-0543 口径注记）, `docs/v0.11.0/PROGRESS.md`（基线/状态刷新）
- **问题描述**: R2 轮独立复验判「修订兑现成立」但留两条连锁——**N1（中等）**：DEV-0543 的 P2 修正让 pilot 对 trial 草稿跳过 confirm，但 action 阶段仍 `escalate(advice_ids[0])`；画像按 `created_at DESC` 迭代时首条若是 trial，escalate 抛 `is draft, only confirmed can be escalated`，本可立项的 confirmed 草稿被静默吞掉，全 trial 场景也报错而非显式留人工。**G1**：P2 修正零自动化测试，仅靠 reviewer 探针实证。另 R2 轮独立复算 DEV-0543 记录口径 +1（164→165、18→19，方向为少记非虚报）。
- **实现思路**（技术决策原因）:
  - N1 修法选「confirm 循环同步维护 `confirmed_ids`」而非「escalate 前重查状态」：循环里 confirm 成功即追加，零额外 DB 读，且 escalate 目标与 skip 决策同源单点，不会再漂移；无 confirmed 但有草稿 → `skipped detail=all_trial_pending_manual`（三态语义：skipped≠error，FR-3 低相关的定位就是留人工研判，pilot 不应制造假失败）。
  - advice 阶段 `artifact_id` 改 `(confirmed_ids or advice_ids)[0]`：有可立项草稿时展示/锚定已确认者，全 trial 时仍回锚草稿（徽标语义不变）。
  - **伴生修正**：新回归测试暴露 `res.case_id = escalate(...).get("id")` 恒取到**草稿主键**而非 Case 主键（escalate 返回回填后的草稿 dict，Case id 在 `case_id` 字段，advice_service.py:234/727 佐证）——属修复前既有语义错误，非本轮引入；改为 `.get("case_id")`。消费面核对：仅 `scripts/ablation_workbench.py` 统计 case_id 覆盖率，真实 Case id 只会更正确，无钉旧语义的测试。
- **核心变更**: pilot 链 escalate 目标改为 `confirmed_ids[0]` + 全 trial 显式 skip；`res.case_id` 语义修正；R2 轮报告落盘（存档 reviewer 原文，实现侧只加处置列）；DEV-0543 口径以复算数为准注记。
- **测试验证**（均本轮实测）:
  - 新增 `test_workbench_pilot_trial.py` 3 用例：混合（trial 在前 + confirmed）→ action=escalated、case_id=真实 Case ULID、trial 保持 draft 无 case_id、confirmed 回填 case_id；全 trial → skipped=all_trial_pending_manual 不报错、case_id=None；无草稿 → no_advice 不变（回归对照：修复前混合场景 action 必为 error）。
  - 单文件 3 passed；`test_workbench_pilot_trial + retry + test_advice_trial_tier` → **16 passed / 2.99s**。
  - 关联集 `-k "pilot or advice"` → **104 passed / 15.21s**（全绿）。
  - 全量后端 `pytest backend/tests/ -q` → **5,112 passed / 5 skipped / 496.22s**（5,109+3，零倒退）。
  - 守卫：`generate_meta --check` OK（7/7 文档）；workbench_pilot_service 436 行（<800）；ruff 干净。前端零改动，基线 123 files/886 passed 不动。
- **潜在风险**:
  - 全 trial 的热点在 pilot 链中 action 恒 skipped——按设计留人工（B2 FR-4 研判队列是其出口）；若观察窗内 all_trial_pending_manual 占比高，说明 relevance judge 过严，属 FR-3 阻断率指标监控范围。
  - `res.case_id` 历史演练 run 记录里存的可能是草稿 id（修正后新数据才真）；不回改历史 v1_runs（演练产物，非生产数据）。
  - R2 轮 nit（compute_live_state 直断、fallback_note 混合成因）入观察池/B2 顺带项，见 `round2-recheck.md` 处置表。
## [DEV-0543] 2026-12-12 · v0.11.0 B1 双 reviewer 独立复核与回改（trial×AI 语义修正 + pilot 不代确认低相关）

- **时间**: 2026-12-12 23:25–23:50
- **类型**: 独立复核闭环（实现与验证分离）+ 复核回改
- **关联文件**: `reviews/v0.11.0-b1/round1-correctness.md`（新增）, `round2-compat-data.md`（新增）, `SUMMARY.md`（新增，逐条处置表）, `backend/services/advice_service.py`（judged 语义 + fallback_note）, `backend/services/workbench_pilot_service.py`（低相关不代确认）, `backend/services/llm_degraded_mode.py`（三态分列 indeterminate）, `frontend/src/shell/DegradedBanner.tsx`/`.test.tsx`、`frontend/src/api/llmHealth.ts`（无法确认文案）, `backend/tests/test_advice_trial_tier.py`（+3 组合用例）, `test_llm_degraded_mode.py`（+1）, `test_advice_provider.py`（失败不覆盖改真语义）, `frontend/.../AdviceQueuePanel.test.tsx`（provider 断言）, `scripts/register_llm_degraded.py`（新增 CLI）, `docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md`（§3.2 spec 漂移修正）, `159_advice_provider.sql`（注释修正）
- **问题描述**: 按仓规派两名无上下文只读 reviewer 复核 cc9cc959+bca1287d。R1（正确性/防作弊）判两点**不成立**：① trial 与 AI 相关性判定组合语义双向偏离设计文档且零测试——AI 明确判无关时字面分 [0.3,0.5) 仍生成 trial（推翻语义否决），且生产主路径（tick/pilot 恒注入 relevance_caller）走的正是未测路径；② pilot 无条件 confirm 全部草稿，trial 草稿绕过人工研判，低相关徽标形同虚设。另有 P3-P8 小项（留痕文案 <0.5 失真/设计文档 trial_low_relevance 值域静默漂移/过时 contextvar 注释×3/register_degraded_mode 无入口/不可判得谎报全断/失败不覆盖测试名不副实）。R2（兼容/数据盘）基本成立，指出活库 159 未落（运维时序）与 381 条历史阻断整体过期的一次性数据效应需显式声明。
- **实现思路**（技术决策原因）:
  - trial 语义收敛为「**字面兜底档**」而非「独立否决推翻档」：relevance_caller 成功返回即构成 AI 语义判定（judged=True）——判无关 → blocked（设计文档「明确无关不生成」），判相关 → allowed 无标；仅无 caller 或判定异常走字面三态（≥0.3 trial / <0.3 blocked）。pilot 路径经此修正天然不再产 trial（其 relevance 恒成功），judge_error 场景才产——再叠加 pilot 跳过 confirm 低相关草稿的双保险。
  - 不可判得（routing=None/degraded_unknown）单列 `indeterminate`：active 仍 True（降级一等状态须可见），但横幅文案分列「无可用通道」（确证）vs「健康状态无法确认」（存疑），兑现「不臆测」承诺。
  - 注册入口走 `scripts/register_llm_degraded.py` CLI 而非 router（单用户机器 owner 自助；observability_router 行数豁免余量仅 1 行，禁扩）。
- **核心变更**: 复核 8+5 项逐条处置（表见 `reviews/v0.11.0-b1/SUMMARY.md`）；观察池 2 条（预置画像删除复活→并入 FR-15 验收；digest provider 列→并入 B5-FR-14）；活库处置：init_db 应用 159（provider 列已落）。
- **测试验证**（均本轮实测）:
  - 全量后端：`pytest backend/tests/ -q` → **5,109 passed / 5 skipped / 483.51s**（5,105+4：trial 组合 3 + degraded indeterminate 1，零倒退）。
  - 关联集：`-k "pilot or advice or tick or suppress or degraded"` → **164 passed / 16.54s**；trial+provider+degraded **18 passed**；suppression+service **32 passed**。（R2 轮复核独立复算为 165/19，方向为少记 1——记录早于最后 1 个 degraded 用例落盘，口径修正见 DEV-0544）
  - 前端：`vitest run` → **123 files / 886 passed**（+1 用例：indeterminate 文案；+2 provider 渲染断言）；`tsc --noEmit` 0 错。
  - reviewer 独立复算吻合项：5,105/5、69、5/6/23、123/885、meta 153/156、活库 org_profiles=3/158 已应用/种子幂等、迁移无 INSERT——**未发现伪造通过**。
- **潜在风险**:
  - **381 条历史阻断整体过期（R2-P2，设计内一次性效应）**：预置包使 active 画像集 1→3，按既有覆盖过期规则旧记录全部失效；后端重启后 tick 将对最近 24h 窗口情报重新生成（≤10 条×3 类/tick，其中低相关档带标注、不进 pilot 自动确认）。这正是 FR-3 要解锁的对象，但用户盘中「已挡」区历史可解释性变化须在发布说明披露。
  - pilot judge_error 时仍产 trial 草稿（落人工队列），属设计内逃生门。
  - FR-2 豁免注册待 owner 执行 `scripts/register_llm_degraded.py --reason --basis`（活库未注册，横幅现走实时判定）。
## [DEV-0542] 2026-12-12 · v0.11.0 B1-FR-2 AI 降级一等状态 + provider 产出标注（D17=a）

- **时间**: 2026-12-12 22:55–23:20（收口回归 23:17）
- **类型**: 功能实现（v0.11.0 B1 第二批）
- **关联文件**: `backend/services/llm_degraded_mode.py`（新增）, `backend/services/observability_llm_health.py`（degraded_mode 透传）, `backend/repository/migrations/159_advice_provider.sql`（新增）, `backend/services/ai_hub/usage.py`（record_llm_call 线程局部 provider 快照）, `backend/services/advice_service.py` + `backend/repository/advice_repo.py`（provider 列读写）, `backend/services/deep_read_service.py`（真实快照优先于 router 推导）, `backend/tests/test_llm_degraded_mode.py`（新增 5）, `backend/tests/test_advice_provider.py`（新增 6）, `backend/tests/test_deep_read_service.py`（+1）, `frontend/src/api/llmHealth.ts`（新增）, `frontend/src/shell/DegradedBanner.tsx`/`.test.tsx`（新增 5）, `frontend/src/shell/AppShell.tsx`（横幅挂载）, `frontend/src/api/advice.ts` + `AdviceQueuePanel.tsx`/`.test.tsx`（provider 展示）, 数字文档 ×6（generate_meta --fix）
- **问题描述**: FR-2（全版本最高风险 R1）——12-08 后 LLM 供应崩塌（7 日 ok%：pi 36.8 / agnes 49.5 / sensenova 43.0，无通道达 80%），诊断根因=90s 子进程超时×上游 401/429；且无全站降级可见性（用户面对静默失败）、AI 产出无 provider 溯源（深度阅读 provider 还是 router 推导值非实际值）。D17=a：降级是一等产品状态。
- **实现思路**（技术决策原因）:
  - **降级模式注册**（新 `llm_degraded_mode.py`）：`active` = 实时全通道 routing 不可用 或 settings 键 `llm_degraded_mode` 有未撤销注册记录；判定唯一来源 = `llm_health_snapshot` 的 route_gate 结论（前端不复刻阈值，v0.10.0 R4 双口径教训）；`register_degraded_mode()` 落 owner 豁免机器可读留痕（reason/basis/registered_at/metrics 快照，可撤销）。health 响应顶层新增 `degraded_mode`（只增字段向后兼容）。
  - **全站横幅**（新 `shell/DegradedBanner.tsx`，挂 SentinelShell 主列顶部，NAV4 四菜单恒可见，不新增一级入口）：低频轮询 5min；全通道不可用与部分受限文案分列（诚实区分）；「收起」仅本会话不持久化；读取失败 fail-quiet 不臆测降级。
  - **provider 产出标注**：`record_llm_call` 成功（ok=True）时写**线程局部**快照 `(provider, model)`——不用 contextvar 的原因：`advice._default_ai_caller` 经 `asyncio.run` 起新 loop，协程内 contextvar.set 不回传外层同步上下文；loop 跑在调用线程上，线程局部可正确跨该边界。安全前提：读取方在生成返回后「立即」读、中间无 await/线程切换（advice/deep_read 均满足，同线程协程交错安全）。advice：生成前 clear、每画像轮后读，落 `advice_drafts.provider`（迁移 159，可空=如实缺标注，注入 caller 不伪造）；deep_read：真实快照优先，mock/旁路回落原 router 推导（原链路语义不破）。
  - **「100% provider 标注」精确口径**（防过度承诺）：按产出物落库列覆盖**决策链两件套 advice_drafts + deep_reads**（用户据以行动的持久化 AI 产出）；所有 AI 调用（含 digest/评分/过滤）provider 本就 100% 落 `llm_usage_log` 可逐条溯源；digest 已有 `summary_mode` 覆盖降级原因侧，其 provider 列登记为观察池候选（见收尾第三段），不在本批冒险扩表。
- **核心变更**: 后端 5 改 2 增 + 迁移 159 + 测试 12 新用例；前端 3 改 2 增 + 测试 5 用例；数字文档 services 152→153 / migrations 155→156 由 --fix 写回。无新依赖、无 gateway.py 改动（行数余量 17 行保留）。
- **测试验证**（均本轮实测）:
  - 全量后端：`pytest backend/tests/ -q` → **5,105 passed / 5 skipped / 517.51s**（FR-3 基线 5,093 + degraded 5 + provider 6 + deep_read 1，零倒退，skipped 未增）。
  - 新增用例：`test_llm_degraded_mode.py` **5 passed**（含「全通道拒→snapshot 顶层 active=true」）；`test_advice_provider.py` **6 passed**（含 asyncio.run 边界锁定测试、注入 caller 不伪造、失败不覆盖）；`test_deep_read_service.py` **23 passed**（+1 真实快照优先）。
  - 相关过滤集：`-k "deep_read or llm_health or usage or observability or provider or advice or degraded"` → **337 passed / 31.27s**。
  - 前端：`tsc --noEmit` 0 错；`vitest run` → **123 files / 885 passed**（+DegradedBanner 5 用例）；横幅组件测试 5 ≥ spec 要求 2。
  - 守卫：`test_large_file_guard/api_layer/repo_root_hygiene/service_cycle` → **22 passed**（含 degraded 测试文件）；`generate_meta --check` → OK（57/19/82/**153**/72/**156**/21 + AGENTS.md 7/7）。
- **潜在风险**:
  - 「≥1 通道 7 日成功率 ≥80%」未达成（外部供应未恢复）→ 按 D17=a 走「降级模式显式注册 + owner 豁免」路径；注册动作 `register_degraded_mode()` 机制可用已测，但**豁免记录尚未对活库执行**——待 owner 签字确认 reason/basis 后落库（本条即登记待办）。
  - provider 快照依赖「生成后立即读」约定，未来若有产出物在生成与读取之间引入 await/线程切换，需改用显式返回值传递（已在 usage.py 注释声明约束）。
  - 横幅轮询 5min：降级翻转可见延迟 ≤5min（可接受，健康页即时）。
## [DEV-0541] 2026-12-12 · v0.11.0 B1-FR-3 画像供给与门禁三态化落地（D14=d，含 B0 根卫生修复随批）

- **时间**: 2026-12-12 22:40–23:00（收口回归 23:00）
- **类型**: 功能实现（v0.11.0 B1 首批）+ 交付链止血收尾
- **关联文件**: `backend/repository/migrations/158_advice_trial_tier.sql`（新增）, `backend/services/advice_service.py`（TRIAL_THRESHOLD + 三态分支）, `backend/repository/advice_repo.py`（_COLUMNS/INSERT 补列）, `backend/scheduler/jobs/advice_tick.py`（trial_generated 观测位）, `backend/services/org_profile_service.py`（PRESET_PROFILES + ensure_preset_pack）, `backend/main.py`（启动种子接线）, `backend/tests/test_advice_trial_tier.py`（新增 4 用例）, `backend/tests/test_advice_service.py` / `test_advice_auto_tick.py`（适配三态语义）, `frontend/src/api/advice.ts`（low_relevance 类型）, `frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx`/`.test.tsx`（低相关徽标）, `docs/ARCHITECTURE.md`（migrations 154→155）, `docs/v0.11.0/PROGRESS.md`（新增）, `secnews（原hotspot）功能完善沟通记录.md`→`docs/secnews-功能完善沟通记录.md`（git mv，修 B0 CI）, `reviews/v0.11.0-observation/baseline.md`
- **问题描述**: FR-3（断点1）——行链供给卡在画像饥饿：org_profiles 仅 1 条 → 381 条 advice 100% no_relevant_profile 阻断 → advice_auto_tick 恒空转。D14=d 裁决：不降阈值（MATCH_THRESHOLD=0.5 保留），加预置画像包补供给 + 门禁三态化（blocked/trial/allowed）+ onboarding 引导（联动 FR-15，本批未做）。
- **实现思路**（技术决策原因）:
  - 三态化落点唯一在 `generate_for_intel` 相关性闸门：`score<MATCH_THRESHOLD` 且无 AI 语义判定时，`score≥TRIAL_THRESHOLD(0.3)` 走 trial（照常生成三行 + `low_relevance=1`，K3 学习回路可见），`score<0.3` 才落 `no_relevant_profile` 阻断记录。trial 不落阻断 → `active_suppression` 仍为 None，可正常研判。阈值本身不降——trial 是「带标注生成」不是「确信生成」（R6 相关性风险）。
  - 预置画像包**不在迁移 INSERT**，改应用启动幂等 `ensure_preset_pack()`（先例 `mcp_tool_registry_seed`，main.py:117 段后，fail-soft 只告警不阻断）。根因：OrgProfile.id 受 pydantic `^[A-Z2-7]{26}$`（ULID，v1_0_models.py:482）约束——迁移版曾用非法小写 id 使所有 `row_to_model` 读 active 画像路径抛 ValidationError（24 failed + 38 分钟异常慢）。改启动种子 + 合法 ULID 哨兵 id（`PRESETCLOUDINTERNETPROF222`/`PRESETMANUFACTURINGPRF2222`）后域测试恢复 8.4s。迁移 158 最终仅保留 `ALTER TABLE advice_drafts ADD COLUMN low_relevance INTEGER NOT NULL DEFAULT 0`。
  - 行业范围（owner 2026-12-12 拍板）：互联网/云服务 + 离散制造 2 个预置包（叠加既有支付画像 = 3 个）。
  - 前端 API 层无字段裁剪，`_row_to_draft` 已透传 low_relevance；AdviceQueuePanel 在「匹配 x.xx」后条件渲染「低相关」徽标（trial 区间才显示）。
- **核心变更**: 后端 6 文件改 + 迁移 158 新增 + 测试 3 文件（1 新增）；前端 3 文件；docs 3 文件（含 git mv 修 B0 根卫生）；无新依赖。
- **测试验证**（均本轮实测）:
  - 全量后端：`.venv/bin/python3 -m pytest backend/tests/ -q` → **5,093 passed / 5 skipped / 479.38s**（基线 5,089 + 本批新增 4 = 5,093，无倒退，skipped 未增）。
  - B1 域五件套：`pytest test_advice_trial_tier.py test_advice_service.py test_advice_auto_tick.py test_advice_suppression.py test_advice_api.py` → **69 passed / 8.39s**（修复前 24 failed / 38 分钟）。
  - 结构守卫四类：`pytest test_large_file_guard.py test_api_layer_guard.py test_repo_root_hygiene.py test_service_cycle_guard.py` → **17 passed**（advice_service 768 行 < 800 上限）。
  - 前端：`npx tsc --noEmit` → 0 错；`npx vitest run` → **122 files / 880 passed**（基线 879 + 新增低相关用例 1）；AdviceQueuePanel.test.tsx 单文件 **12 passed**。
  - 架构数字：`generate_meta.py --check` → OK（57 jobs / 19 collectors / 82 routers / 152 services / 72 core_routers / **155 migrations** / 21 mcp_tools；AGENTS.md 7/7 + 版本一致性）。
  - 活库：`ensure_preset_pack()` 幂等（首跑 seeded=2，二跑 seeded=0）；`org_profiles`=3；迁移 158 已应用（`PRAGMA table_info(advice_drafts)` 含 low_relevance）。
- **潜在风险**:
  - FR-3「tick 连续 7 日 generated>0」属 B1 观察窗验收，需后端持续运行积累，本批不阻断（留 B6 窗满复核）。
  - onboarding 引导补画像（FR-15 联动）本批未做，留 B3。
  - 预置画像为通用模板，真实相关性提升需活库 tick 实测验证（阻断率 <50% 待观察）。
## [DEV-0540] 2026-12-11 · v0.11.0「知行合一」下一代设计交付：产品设计方案 + PRD + 可交互原型三件套（含四轮独立复核回改）

- **时间**: 2026-12-11（草案 draft.1；复核 R1-R4 同日闭环）
- **类型**: 产品设计文档交付（本轮只写文档/原型，不改代码）
- **关联文件**: `docs/v0.11.0/V0.11.0_PRODUCT_DESIGN.md`（新增，323 行）, `docs/v0.11.0/V0.11.0_PRD.md`（新增，452 行）, `docs/v0.11.0/v0.11.0-frontend-demo.html`（新增，1238 行）, `reviews/v0.11.0-design-round3.md`（新增）, `reviews/v0.11.0-design-round4.md`（新增）, `DEV_LOG.md`, `DEV_LOG_INDEX.md`
- **问题描述**: v0.10.0 之后需下一代版本设计。owner 2026-12-10 四项裁决：①商业预期=独立开发者付费产品（显式推翻「单人内部工具」假设，登记 D9，单机单用户架构不变）；②主攻=四线并进大版本（行链供给 + Pi 扩面 + 学习回路 + 商业交付，拆小批次独立验收）；③命名=v0.11.0 开发版（v1.0.0 保留发布节点）；④v0.10.0 遗留（FR-2/3/4/8/9/10，B0/B2/B4/B5 未执行）并入新版重排。产品主张：证明「知能驱动行」+ 成为可售卖产品。
- **实现思路**（技术决策原因）:
  - 三件互相对齐：设计方案 11 章 → PRD 十二章 FR-1~FR-18（每条：问题/需求/可数验收/依赖）→ demo 6 视图；PRD §11.1 四线×FR 映射 + §11.2 来源→FR 映射保证双向追溯；设计 §3.0 FR-1/FR-2 为横切前置，其余 16 条全落四线内。
  - 事实底座 = 三份只读探索 + 活库实测（`backend/hotspot.db` 176MB；`data/hotspot.db` 与根 `hotspot.db` 为 0 字节占位）：知链 K1 7.53%（102/1,354）达标、溯源 99%、kl 队列排空，但 LLM 供应 12-08 后塌陷；行链断点在供给（org_profiles 1 条 → 381 条 advice 100% no_relevant_profile 阻断）、advice→run 8 个人工 API 跳、v1_runs 9 条全演练、adoption 仅 1 条 demo；Pi 缺口 C4-C12（fetch 3 端点/registry 禁写回/TLP 799 全 AMBER/llm_pi_service 旁路 C8/budget 未接线 C12）；商业线 MCP 21 tools 已存在默认开但零可见性 = 现成付费卖点。
  - 关键口径裁定：**生产 run（D15）= `trigger_source∈{system,user}` ∧ `idempotency_key` 非 `drill-*`/`v2-live-*`**（因 v1_runs 中无 `trigger_source='drill'` 行，演练标识只在 idempotency_key，v2-live 5 条 trigger_source 均为 system）；**AI 成功率三口径分列**（gateway chat 12-10 单日 7.6%=18/236；llm_usage_log 单日 pi 9.3%=17/183；7 日 pi 55.3%=757/1,369 / sensenova 42.7%=584/1,368）；回执率如实 5/9=55.6%（样本全演练）。以上口径在 PRD §7 唯一表、设计对应句、demo 展示三处一致。
  - demo 沿用 v0.10.0 壳（单文件/三态主题 token 对齐 `tokens.css`/232px NAV4 侧栏/toast 状态机/noscript 兜底），新增行链漏斗（画像解锁三态翻转）、六步审批 stepper（8 跳→1 屏）、学习回路面板、onboarding 5 步（可跳过可重入）、许可三态卡（trial/active/expired→只读降级）、MCP 卡（21 tools 与 `backend/api/mcp_types.py` MCP_TOOLS 逐一对应）。
- **核心变更**: 三件新文档 + 两份复核报告；无代码改动、无迁移、无新依赖。
- **测试验证**:
  - Playwright 交互回归（`/tmp/v011demo/check.mjs`，Chromium）：**16 项 PASS、JS errors NONE**（修复前后各跑一次、均全绿）。覆盖：onboarding 5 步 / 漏斗解锁 / stepper 6 步→生产 run / K2 KPI 更新 / adoption 写入 / fetch 3→10 / knowledge 视图 / attention 趋势 / dead letters 处置 / settings 视图 / 许可过期锁定+激活 / 告警 ack / 主题轮换。
  - 独立复核四轮（无上下文只读 reviewer，实现与验证分离）：R1 不成立（4 阻塞+13 非阻塞）→ 修复 → R2 不成立（2 阻塞+13 非阻塞）→ 修复 → R3 不成立（2 阻塞+3 非阻塞；11 项已通过）→ 修复 → **R4 成立**（5 处修复逐项符合；附录 A 9 条命令全部 exit=0；`trigger≠drill` 口语简写 3 处已顺手清零）。报告落盘 `reviews/v0.11.0-design-round3.md` / `round4.md`。
  - 活库复算（`sqlite3 -readonly backend/hotspot.db`）：org_profiles=1；advice_suppressions `no_relevant_profile|381`；v1_runs=9（5 v2-live/system + 4 drill；生产 run=0）；receipt 5/9、artifact 8/9；adoptions=1（demo_user 2026-09-07）；attention_events=0；alerts 263/acked 0；llm_usage_log 7 日 pi 757/1369、sensenova 584/1368、agnes 1747/3954。
  - 三件行数：设计方案 323 行 / PRD 452 行 / demo 1,238 行。
- **潜在风险**:
  - 文档为草案（draft.1，待 owner 批准）；FR-1~FR-18 全部未实现，批次 B0-B6 未开工。
  - 决策台账 D9-D17 九项待 owner 拍板（D9/D15 已给建议值：独立开发者付费产品 / D15=b）。
  - PRD 附录 A 数字依赖活库时点，采集运行会造成漂移（K1 1,354→1,353 已实证），复跑须记录时点。
  - 旧任务遗留：v0.10.0 工作树 206/207 文件未 commit（用户未要求）；本轮同样未 commit。
- **追加（2026-12-12 · D9-D17 九项决策已决）**: owner 逐项拍板（决策卡含代价/风险），全部落 PRD §10.2 台账并标「已决」：
  - D10 = **b**（推翻初稿建议 a）：签名/公证维持留 v1.0.0，v0.11.0 按「未签名 DMG + 安装说明 + 豁免登记 + 流程演练文档」降级交付；FR-17/O7/B4/R3/v1.0.0 门预备清单连带修订。
  - D11 = **a**（本地 Ed25519+离线激活码，b 为售卖通道演进）；D12 = **a+b**（知免费/行付费 + 14 天试用→只读降级）；D13 = **b**（等效检查+豁免登记，c 列 v1.0.0 后）；D14 = **d**（预置画像包+引导+门禁三态化）；D15 = **b**（最小写面：情报回写/artifact 登记）；D16 = **本版只出素材**、价位观察窗后定；D17 = **a**（降级一等产品状态）。D9 已于 2026-12-10 裁决。
  - 文档回改：PRD 26 处（台账「建议」列改「决议」、FR-17/FR-11 需求与验收按已决重写、B4/B5/R3/v1.0.0 门预备/§11.2 映射、版本升 draft.2 + 附录 B draft.2 行）；设计方案 8 处（§6.4 按 D10=b 重写，D11-D17 表述改「已决」）；demo 5 处（D13/D10 状态卡改已决口径）。
  - 复验：三件 grep 无「待裁决」残留（仅 FR-12 业务含义的「建议」2 处，非决策项）；Playwright 16 项 PASS、JS errors NONE（决策回改后复跑）。
  - 决策落账独立复核两轮闭环：R1 判「不成立」（7 项：PRD §0/§2 旧签名口径、O7「双击可装」、demo 引用 draft.1、设计方案头部 draft.1 与「可签名 DMG」、§3.2「建议方案」、未决措辞残留、R6→R3 编号）→ 修复 13 处 → R2 判「成立」（7 项逐项符合、零残留、未引入新矛盾）。报告落盘 `reviews/v0.11.0-decisions-round1.md` / `round2.md`。
