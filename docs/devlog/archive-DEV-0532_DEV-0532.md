# DEV_LOG 归档：DEV-0532 ~ DEV-0532

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-13 00:44 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0532] 2026-12-08 · 多模型闸门 + 分阶段录入（agnes-3.0-pro 单点判准入，通过后并发加工）

- **类型**: 功能开发（新链路）+ 配置变更（模型路由 / 代理默认）+ 重构（scheduler 拆分）。
- **关联模块**: `intel_gate:verdict` · `intel_gate:enrich` · `proxy:ai_egress` · `scheduler:intel_gate`。
- **关联设计**: `docs/audit/MULTI_MODEL_STAGING_GATE_2026-12-08.md`（新增，先设计后实现）。
- **PRD**: `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §2.4 追加本批权威说明。
- **问题描述**: 旧链路只有一条宽判据（「与安全/AI/技术相关」），消费电子、硬件导购全部放行，过滤靠事后打标；`hotspots` 里 81% 落在 `intel_domain='other'`。同时缺「判准入」与「加工成型」两个阶段位，无法回答「读者愿意看的比例」。
- **实现思路（第一性原理）**: 把「值不值得看」和「说了什么 / 对我有什么用」拆成三个独立角色 —— S1 闸门单选 allow/reject（agnes-3.0-pro），通过后 S2 结构化与 S3 导读**互不依赖 → 并发**。闸门是加工前置，故串行；不新建表，复用 `hotspots` 行上的两个状态位承载阶段，避免再造一套「双本体」。
- **核心变更**:
  - `backend/repository/migrations/154_hotspot_gate_enrich.sql`（新）: `hotspots` 加 14 列（gate_* / enrich_*）+ 2 索引；列名刻意避开 `quality_flags`（后者是质量检查标记，语义不同）。
  - `backend/services/llm/model_router.py`: 新增 `ModelTier.GATE`；`_route_from_config` 改为**精确任务键优先于档位键**（否则 `gate_verdict` 会被 `t1_score` 的档位 override 劫持）。
  - `config/llm.yaml`: 新增 `gate_verdict` / `enrich_struct` / `enrich_brief` 三条 override（均 agnes-3.0-pro）；agnes 各任务模型由 3.0-flash 切 3.0-pro，并加 `extra_request_body.reasoning_effort: "none"`。
  - `backend/services/intel_gate_service.py`（新）: `judge_one` / `structure_one` / `brief_one` / `enrich_one` / `run_gate_batch` / `run_enrich_batch` / `claim_*` / `save_*` / `list_items` / `reset_item` / `pipeline_counts`。失败语义刻意与采集热路径相反：**闸门失败落 `error` 不放行**（避免「模型挂了 → 噪声全进」），S2/S3 单路失败降 `partial` 保留另一路产物；10 分钟租约可重领。
  - `backend/api/intel_gate_api.py`（新）: 4 路由 `/status` `/items` `/run` `/items/{id}/retry`，零 SQL（SQL 留 service 层，守 `test_api_layer_has_no_direct_sql`）。`_registry_extensions.py` + `core/routers.py` 无条件注册（闸门属资讯链路勤劳件，不该被扩展 gate 关掉）。
  - `backend/scheduler/job_registration.py`（新，586 行）: 原 `_register_*` 七个方法逐字搬出为 `JobRegistrationMixin`；`scheduler.py` 803 → 262 行。新 job `intel_gate` 每 10 分钟（`HOTSPOT_GATE_BATCH`=20 / `HOTSPOT_ENRICH_BATCH`=8）。
  - `scripts/generate_meta.py`: jobs 计数改为 `schedule.py` + `job_registration.py` **两文件合计**（拆分后否则反查成 0，假绿）。
  - `backend/services/ai_hub/proxy_bridge.py`（新）: `proxy_for(url)` 单点，`gateway.py` / `service.py` 11 处 httpx 接入；本批**补齐** `image_service.py` 2 处 + `pool.py` 1 处（此前仍直连，与 `/api/proxy` 声明的 `proxy_covers_ai_egress: true` 不一致）。
  - `backend/api/proxy.py`: 新增 `default_mode` + `proxy_covers_ai_egress` 字段；`backend/proxy_config.py` 的 `DEFAULT_MODE = "builtin"` 即「默认开启」的代码真源（不依赖本机 gitignored 的 `proxy_config.json`）。
  - 前端: `api/intelGate.ts`（新，含 `STAGE_LABEL` 人话映射）、`components/sentinel/work/IntelPipelineCard.tsx`（新，四段计数 + 成型率 + 样例 + 手动推进）、`WorkBriefTab.tsx` 顶部挂载、`sentinel.css` 样式、`ProxySettings.tsx` + `api/settings/security.ts` 明示「AI 出口也走此代理」。
- **测试验证**:
  - 全量 pytest（排除 5 个依赖容器网络/socket 的环境文件）: **4976 passed / 5 skipped / 0 failed**（895.38s，最终基线；较初版 4970 净 +6 = 复核修复新增 4 条 + 并发/backlog 各 1 条）。
  - 前端: `tsc --noEmit` 0 错；**118 文件 / 850 passed**（新增 `IntelPipelineCard.test.tsx` 5 条）。
  - 行数门禁: AI 出口判定挪进 `proxy_config.ai_egress_all_via_proxy()` 并压缩注释，`hotspot_repo.py` / `api/proxy.py` 现 **1578 / 148 行**（均在限内），两条守卫转绿。
  - 定向: `test_intel_gate_service.py` **12 passed**；`pytest -k "image or pool or proxy or intel_gate"` **95 passed**；`test_proxy_builtin_fallback.py` **47 passed**（含本批新增 2 条守卫）。
  - 新增守卫: `test_ai_hub_egress_all_go_through_proxy_bridge` 扫源码断言 ai_hub 每个出站 httpx 都带 `proxy=_proxy_for(...)`，防声明漂移。
  - 静态门: `ruff check backend/` 全绿；`generate_meta --check` OK（57/82/150/72/19/151/21）；前端 `tsc --noEmit` 0 错。
  - **真实 HTTP 端到端**（服务 `HOTSPOT_DISABLE_SCHEDULER=1 python run.py`，真实 agnes 云端）:
    - `POST /api/intel-gate/run {"gate_limit":24,"enrich_limit":6,"window_hours":48}` → `{"gate":{"claimed":24,"allowed":20,"rejected":4,"error":0},"enrich":{"claimed":6,"ready":6,"partial":0,"failed":0}}`，**47.8s**。
    - 封闭性抽验: IT之家 20 条 → allowed 2 / rejected 18（小米手机、家电、游戏、汽车全部筛除）；arXiv 批次 allowed 28 / rejected 2。
    - 加工产物抽验: `enrich_payload` 含 title_zh / summary / key_points / entities / severity / tags / confidence；`enrich_brief` 为「说了什么 + 对我意味着什么 + 可做什么」三段式导读。
    - 计量口径: `allowed` **不复位** `is_hidden`（该列还被质量检查 / semantic_reject 共用）；`rejected` 才置 1（打标隐藏、不删行、可回溯）。
    - **复核修复后复跑**（同一服务、真实云端）: `{"gate_limit":10,"enrich_limit":4,"window_hours":48}` → `{"gate":{"claimed":10,"allowed":8,"rejected":2,"error":0,"skipped":0},"enrich":{"claimed":4,"ready":4,"partial":0,"failed":0,"skipped":0}}`，**32.5s**；并发对照: 第二个请求 `{"claimed":0,...,"skipped":1}`（让行生效，未重复消费）。
    - `GET /api/intel-gate/status` 现返回 `gate.backlog`: **9368**（超 7 天、自动调度不领取的历史存量），与 `pending=10877` 分列。
    - `GET /api/proxy/settings` → `default_mode: "builtin"`（默认开启）/ `proxy_covers_ai_egress: false`（默认 provider 为 pi 子进程，如实否认全覆盖）。
  - 模型选型实测（48 条标注，17 allow / 31 reject）: agnes-3.0-pro 精确率 0.89 / 召回率 0.94 / 0 错误 / 均 2.4s；`2.5-pro-theta|beta` 10 条后 429、10 并发仅 4/10 → 不作默认。`reasoning_effort=none` 后 1.3s / 17 tokens；不传则 reasoning 吃光 max_tokens → content 空串（生产 `semantic_filter` 33% 失败率根因）。
- **潜在风险**:
  1. 闸门结果**尚未回写 `intel_items`**；`intel_extraction` 仍按既有条件跑，未按 `gate_status='allowed'` 前置 → 两条链路并行，尚未串成「先判后提」。
  2. 工作台「今日简报」正文**仍未消费** `enrich_brief`，本批只落地流水线状态卡与样例展示。
  3. `t3_summary` 指向的 `deepseek-v4.1-flash` 在当前套餐**权限拒绝**（旧配置缺陷，未修，继续影响深度阅读链）。
  4. `semantic_filter` 仍走 `t1_score` → pi 子进程超时路径，本批只新建旁路闸门，未替换旧路径。
  5. 闸门只覆盖 `hotspots` 不覆盖 `intel_items`；存量 pending **10877 条**（其中超窗 backlog 9368），按 20 条/10 分钟 ≈ 91 小时，未做额度预算评估。
  6. 导读存在**过度演绎**：如「HN 仅 1 分的工具贴」被写成「建议立即压测」，需下批在 BRIEF_PROMPT 增加置信度门槛。
  7. 调度为 `max_instances=1` + `coalesce=True`，单轮超 10 分钟会跳过下一轮（当前 24 条 47.8s，余量充足，存量清仓期需观察）。
- **独立复核（`reviews/B-0532.md`，无上下文 reviewer）发现并已修复的 6 项**:
  1. **重采复活已筛除条目（最高风险）**: `hotspot_repo.upsert_many` 的 `ON CONFLICT` 里 `is_hidden = excluded.is_hidden` 只按 `quality_flags` 单向推导，不看 `gate_status` —— 同 URL 重采会把 `rejected` 条目恢复可见，而它又不在 `claim_batch` 集合里 → 「隐藏失效 + 永不重判」。修法: `_HIDDEN_FLAGS` 纳入 `semantic_reject`; `ON CONFLICT` 改为 `CASE WHEN excluded.is_hidden=1 OR gate_status='rejected' OR quality_flags LIKE '%semantic_reject%' THEN 1 ELSE 0 END`。回归: `test_recollect_does_not_resurrect_gate_rejected` / `..._semantic_reject` **通过**。
  2. **`reset_item` 放回可见却不重扫**: 复位 `is_hidden=0` 但不清 `semantic_checked` 标记 → 语义门永不重扫。修法: 重置时摘掉 `semantic_checked` / `semantic_reject`（保留 `no_published_at` 等事实性标记）。回归: `test_reset_item_clears_semantic_flags` **通过**。
  3. **空 JSON 记成 ready**: 模型返回 `{}` 时 `_normalise_struct` 补出全空字段，被 `enrich_one` 判为成功。修法: 结构化结果必须含 `title_zh`/`summary`/`key_points` 之一，否则记 `empty_struct` 走 `partial`。回归: `test_empty_struct_json_is_not_ready` **通过**。
  4. **超窗存量永久卡死**: `claim_*` 带 168h 硬窗口 → 实测 **9186/10877** 条待判条目永不处理，而 `pipeline_counts` 仍算「待判别」，工作台数字永不下降。修法: `window_hours` 改为「仅限制自动调度」的显式参数（`None`=不限，供人工清仓）；新增 `gate.backlog` 单列超窗存量；前端显示「待判别 N · 历史存量 M」。回归: `test_backlog_counts_out_of_window_pending` **通过**。
  5. **`proxy_covers_ai_egress` 假声明**: 该字段原写死 `true`，但默认 provider 是 `pi` 子进程（`subprocess.run` 自行出网，不经代理）。修法: 改为按实际 default_provider 计算（`pi`/`ollama` → `false`）；前端对应显示限定文案。实测接口返回 **`ai_egress: false`**。
  6. **YAML `temperature`/`max_tokens` 是死配置**: ai_hub `generate` 只透传调用点参数，不读 `task_overrides`，故 `enrich_brief.temperature: 0.3` 实际恒为 0.0。修法: 闸门服务新增 `_task_knob()` 真实消费 override。回归: 全套 83 passed。
- **复核期间并行发现并修复（主 agent 自查）**: `run_gate_batch` / `run_enrich_batch` 领取仅 `SELECT`、无原子性 —— 手动 `/run` 与每 10 分钟 job 并发会重复领同一条、重复计费。修法: 非阻塞 `_BATCH_LOCK`（后来者直接让行，不排队堆积）+ 返回值新增 `skipped` 区分「让行」与「队列真空」。**真实 HTTP 并发验证**: 第一请求 `claimed:6`，3 秒后第二请求返回 `skipped:1`（未重复消费）。
