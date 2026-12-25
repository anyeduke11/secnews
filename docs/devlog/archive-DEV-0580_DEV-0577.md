# DEV_LOG 归档：DEV-0580 ~ DEV-0577

> 由 `~/.ai-usage/scripts/split_devlog.py` 于 2026-12-24 11:47 从 `DEV_LOG.md` 切出。
> 内容完整保留；如需回滚，把本文件内容并回 `DEV_LOG.md` 即可。

## [DEV-0580] 2026-12-18 · FR-13 阅读回流接 v1 知识主表 + FR-12 研判队列 AI 质检入口

- **时间**: 2026-12-18 22:00–23:55
- **类型**: 功能修复（v0.11.0 遗留收尾：FR-13 阅读回流复活 + FR-12 角色质检前端消费）
- **关联文件**: `backend/services/attention_events_service.py`、`backend/api/knowledge_items.py`、`backend/services/knowledge_item_view_service.py`（新）、`backend/tests/test_attention_events.py`、`backend/tests/test_attention_events_service.py`、`backend/tests/test_knowledge_api_contract.py`、`frontend/src/components/v1/V1PrototypeKnowledgeCard.tsx`、`frontend/src/components/v1/V1PrototypeKnowledgeCard.test.tsx`（新）、`frontend/src/api/advice.ts`、`frontend/src/components/sentinel/advice/AdviceQueuePanel.tsx`、`frontend/src/components/sentinel/advice/AdviceQueuePanel.test.tsx`
- **问题描述**: ① **FR-13**：生产知识已迁到 `v1_knowledge` 主表、旧 `knowledge_items` 为 0 行。阅读事件写入前用 `knowledge_item_exists()` 检查父条目是否存在——只查旧表 → v1 条目的 view/dwell/favorite 事件被挡在门外（`attention_events` 恒 0 行，学习回路永远空转）；孤儿事件判定/清理也只关联旧表，会把全部 v1 事件当孤儿；深读接口 `GET /api/knowledge/items/{id}` 只查旧表 → v1 条目 404；v1 知识卡上没有深读入口。② **FR-12**：后端已有 advice 角色 × advisor-qa 质检端点（`POST /api/v1/advice/{id}/qa`，B5 已落），前端无入口。
- **实现思路**: ① `attention_events_service`：`knowledge_item_exists()` 查旧表或 `v1_knowledge`（缺表按「无此来源」容错，旧测试库未迁移 102 不炸）；孤儿判定抽 `_orphan_where(conn)`（两表都不存在才判孤儿），`list_orphan_events` / `cleanup_orphan_events` 共用；`maybe_create_sm2_review` **仍只给旧表建复习卡**（`review_enrich` 尚未接 v1，给 v1 建卡会出无标题孤儿复习卡），v1 阅读事件照常写入 attention_events（回流主目标）。② 深读回退放 service 层（api 层禁直调 repository 且单文件 ≤150 行守卫）：新 `knowledge_item_view_service.get_v1_item_view()` 把 v1 行投影成旧 `KnowledgeItem` 形状（`content` 取 `v1_knowledge.body`，`content_tier` 按正文是否非空给 `full`/`stub`，缺表 `sqlite3.OperationalError` 返回 None）；`api/knowledge_items.get_item` 旧表查无后回退 v1。③ 前端 v1 知识卡加「深读」链接（`/knowledge/deep-read/{id}`，`data-testid=v1-knowledge-deep-read`）。④ `advice.ts` 加 `AdviceQaResult` / `qaAdvice()` / `body.qa`；`AdviceQueuePanel` 加「AI 质检」按钮（`data-testid=advice-qa`，`qaBusyId` 防重入）、行内结果卡（verdict 三态 `pass/needs_fix/reject` 中文映射、issues 列表、error 中文映射；失败不改草稿状态；刷新后回退 `body.qa` 展示）。
- **核心变更**: 见关联文件；后端新增 6 条测试（`test_attention_events.py` 1 条 v1 事件 201 + `test_attention_events_service.py` 3 条 v1 存在/孤儿判定/SM-2 不建卡 + `test_knowledge_api_contract.py` 2 条回退契约），前端新增 `V1PrototypeKnowledgeCard.test.tsx` 2 用例 + `AdviceQueuePanel.test.tsx` 4 条 QA 用例（按钮/成功 verdict/失败降级/body.qa 回显；全量 937 = 931 + 4 + 2）。
- **测试验证**（全部本机实跑）:
  - **定向**：`.venv/bin/python -m pytest backend/tests/test_attention_events.py backend/tests/test_attention_events_service.py backend/tests/test_knowledge_api_contract.py -q` → **41 passed**
  - 前端全量：`npx tsc --noEmit` → 0 错；`npx vitest run` → **131 files / 937 tests 全绿**；`npx vite build --logLevel error` → rc=0
  - `test_api_layer_guard.py` → **4 passed**（`knowledge_items.py` 127 行 ≤150、service 层承载 repository 访问）
  - **全量**：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,265 passed / 5 skipped / 598.84s**
- **潜在风险**: ① SM-2 复习转化对 v1 条目仍未开（`review_enrich` 未接 v1），属已知缺口留待后续；② 深读前端页面是否按 id 命中回退路径只由契约测试覆盖，**未做真实浏览器走查**；③ 活库 `attention_events` 仍为 0 行（后端未重启，要等 FR-13 事件真正开始写入需 P0-6 重启）。
## [DEV-0579] 2026-12-18 · FR-2 24h 灾难性失败判据：近期全断不再被 7 日均值掩盖 + 健康面并列展示

- **时间**: 2026-12-18 16:00–23:55
- **类型**: 功能修复（FR-2 降级模式增强；路由门禁 + 观测面）
- **关联文件**: `backend/services/llm_usage_stats.py`、`backend/services/ai_hub/route_gate.py`、`backend/services/llm_degraded_mode.py`、`backend/services/observability_llm_health.py`、`backend/tests/test_provider_health_routing.py`、`backend/tests/test_llm_health_api.py`、`backend/tests/test_observability_llm_health.py`
- **问题描述**: 12-08 后 LLM 供给崩塌（pi 成功率 9.3%），但既有门禁只看 7 日失败率与 5m 窗口：某 provider 只要过去 7 日累计仍 ≥20% 成功率就放行，近期连续 100% 失败要被拖到 7 天后才降级；健康面也只有 `stats_7d`，看不出「最近全断」。需要「近 24h 灾难性失败」判据：失败率 ≥80%（样本 ≥4）或连续失败 ≥5 次即排除（pi 同样适用），并在健康面与 7 日指标并列展示。
- **实现思路**: `llm_usage_stats` 的 30s 缓存由单条扩为 `_CACHES = {"7d", "24h"}`，抽出 `_aggregate(hours, label)`；SQL 补 `id` 列并按 `occurred_at ASC, id ASC` 计算每 provider 的连续失败数 `consecutive_failures`；新增 `provider_stats_24h()` 与 `is_recently_unusable(agg, failure_rate=0.8, min_samples=4, consecutive_limit=5)`（常量 `RECENT_FAILURE_RATE` / `RECENT_MIN_SAMPLES` / `CONSECUTIVE_FAILURE_LIMIT` / `RECENT_WINDOW_HOURS=24`，样本不足不判）。`route_gate` 先算 24h 再算 7d，命中则 `reasons.append("24h")`；响应新增 `recent_24h_degraded` 键；异常兜底分支加 `_retry_recent_24h_degraded()`（失败即 False，绝不抛出）。`llm_degraded_mode.compute_live_state` 把「`routing.allowed` 但 24h 不可用」的 provider 从 usable 归入 unavailable（惰性 import 保持本模块零硬依赖，异常不改判）。`observability_llm_health.llm_health_snapshot` 每 provider 补 `stats_24h` 与 `routing.recent_24h_degraded`（取同一门禁判定，不另算）。
- **核心变更**: 见关联文件；测试侧修 3 处在途失败：`test_blocks_provider_with_24h_disaster_even_if_7d_ok` 原数据 4/14=28.6% 违反自身「7d 不达标」前置 → 补 20 次 72h 前成功使 7d 4/24<20%；`test_24h_thresholds_need_enough_samples_or_streak` 两阶段原数据被 7d 规则先命中 → 补 72h 前成功压 7d 到 13% / 4.8%，使 `reasons` 恰为 `["24h"]`；`test_llm_health_api.py` routing 字段集合加 `recent_24h_degraded` 并逐字段断言。
- **测试验证**（全部本机实跑）:
  - `.venv/bin/python -m pytest backend/tests/test_provider_health_routing.py backend/tests/test_llm_health_api.py backend/tests/test_observability_llm_health.py -q -p no:randomly` → **47 passed**
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed（修 route_gate import 排序 + llm_usage_stats `__all__` RUF022 排序）
  - **全量**：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,265 passed / 5 skipped / 598.84s**
- **潜在风险**: ① 24h 判定直接读 `llm_usage_log` 实时表，若供应商突抖（4 次样本里 4 败）会快速排除 24h，恢复靠 24h 窗口滑出或样本重新转好——阈值可由常量调；② `consecutive_failures` 在 7d 聚合里也计算，订单按 `occurred_at ASC, id ASC` 依赖 `occurred_at` 统一格式（活库异常格式 0 行已核）；③ 活库 `llm_usage_log` 近 24h（UTC ISO 口径，2026-12-19 00:05 查询）0 ok / 91 条，重启后需观察 24h 判据是否按预期把 pi 等排除。
## [DEV-0578] 2026-12-18 · P0/P1/P2 修复批次收尾（P0-3 版本守卫 + P0-4 pi --model 接线 + P0-5 通道快照 + P1-3 optional 下限 + P2-1/2/3/4）

- **时间**: 2026-12-18 16:30–23:55
- **类型**: 缺陷修复 + 门禁补强 + 文档/卫生整理（计划：`docs/superpowers/plans/2026-12-18-p0-p1-p2-remediation.md`）
- **关联文件**: `scripts/generate_meta.py`、`backend/tests/test_version_header_guard.py`（新）、`AGENTS.md`（头部版本日期恢复）、`backend/services/llm_pi_service.py`、`config/llm.yaml`、`backend/tests/test_llm_pi_accounting.py`、`scripts/probe_llm_channels.py`（新）、`docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-18.md`（新）、`backend/requirements-optional.txt`、`frontend/src/components/settings/OpsRunsPanel.test.tsx`、`docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`、`~/.ai-usage/scripts/split_devlog.py`（仓外）、`DEV_LOG_INDEX.md`
- **问题描述**: 2026-12-18 修复计划列 P0/P1/P2 共 12 任务 52 步，其中多项未落地：① P0-3 `generate_meta.py::check_agents_version` 找不到版本头时静默返回空列表 → 版本门禁空转，AGENTS.md 头部版本日期被删也不报错；② P0-4 旁路 `llm_pi_service.call()` 的 argv 未传 `--model`，pi 永远用 `~/.pi/agent/settings.json` 的默认模型（其上游 TCP 443 不可达 → 每次 60s 超时）；③ P0-5 无全通道健康快照存档；④ P1-3 `requirements-optional.txt` 缺 crawl4ai 0.9.6 真实依赖下限（crawl4ai 0.9.0 元数据要求旧 pillow/pyopenssl 与 lock 冲突）；⑤ P2-1 `OpsRunsPanel.test.tsx` 断言抢跑竞态；⑥ P2-2 `DEV_LOG_INDEX.md` 94,373 B 超 40KB 目标；⑦ P2-3 `FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md:5` 指向已改名的 `docs/AGENTS.md`；⑧ P2-4 `.mimosa/hook-state` 378MB 含 13 个陈年 baseline（其中 3 份含 `.env` 明文副本）。
- **实现思路**: 逐项按计划落地：① `check_agents_version` 匹配不到版本头改为返回错误（`validate_agents_version` 不再空转），新增 `test_version_header_guard.py` 用临时副本缺头/有头两用例钉住；恢复 AGENTS.md 头部版本日期。② `llm_pi_service` 新增 `_resolve_model()`（env `HOTSPOT_PI_MODEL` > `config/llm.yaml` `pi.models.score` > 空串；空串不下传保持旧行为；配置读失败降级旧行为），argv 在 prompt 前拼 `--model <model>`，usage 记录 `model=_resolve_model() or _BIN`；`config/llm.yaml` pi.models.score 填 `qwen-token-plan/qwen3.8-flash`（实测 stopReason=stop / 正文非空 / 2.07s 最快）。③ 新 `scripts/probe_llm_channels.py`（`--pi-models` / `--bypass` / `--all`，隔离临时 DB 不写活库，只输状态码/耗时，不喷提示词与密钥），实跑 `--all` 2/3 可用并存档 `docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-18.md`；`register_llm_degraded.py --status` 读出 `available=false / usable_providers=[] / registered=null`（**是否注册留 owner 签字，未代签**）。④ `requirements-optional.txt` 加 `crawl4ai>=0.9.6`、`pyOpenSSL>=26.5.1` 下限并写注释；`pip install --dry-run -r backend/requirements-optional.txt` 无冲突（解析到 crawl4ai-0.9.6 / pyOpenSSL-26.5.1 / nltk-3.10.4 / patchright-1.64.4 / playwright-1.66.1）。⑤ OpsRunsPanel 测试改用 `waitFor(() => screen.getByText('失败 1'))` 等数据态。⑥ 改 `~/.ai-usage/scripts/split_devlog.py` `build_index()` 为三列（编号/时间/标题，标题截 30 字）并重建索引：94,373 → **35,584 字节**（441 条时重建，加入 DEV-0577~0580 后 445 条）。⑦ 改指向根 `AGENTS.md`。⑧ 删除 13 个 7 天前 `*.baseline`（378M → 5.1M，当前会话状态保留）。
- **核心变更**: 见关联文件；计划文件 47/52 步勾选（余 5 步为 owner 项：P0-5 Step 3 签字、P0-6 重启补跑 4 步）。
- **测试验证**（全部本机实跑）:
  - `python3 scripts/generate_agent_docs.py --check` → rc=0；`python3 scripts/generate_meta.py --check` → OK（jobs 58 / collectors 19 / routers 86 / services 157 / core_routers 76 / migrations 169 / mcp_tools 21，含版本头校验）
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed
  - `.venv/bin/python -m pytest backend/tests/test_version_header_guard.py backend/tests/test_llm_pi_accounting.py -q` → **16 passed**
  - 探针：`.venv/bin/python scripts/probe_llm_channels.py --all` → `(pi 默认)` 60.01s timeout FAIL；`qwen-token-plan/qwen3.8-flash` OK 1.77s / 2.35s；汇总 2/3 可用（前一快照 1.27s / 1.24s）
  - `register_llm_degraded.py --status` → `{active:true, available:false, indeterminate:false, usable_providers:[], registered:null, checked_at:2026-12-18T15:43:39+00:00}`
  - P1-3：`pip install --dry-run -r backend/requirements-optional.txt` → `Would install Crawl4AI-0.9.6 nltk-3.10.4 patchright-1.64.4 playwright-1.66.1 pyOpenSSL-26.5.1`（无冲突）；`pip-audit -r backend/requirements.lock` → 0 漏洞；`pip check` 仍列 3 条旧元数据冲突（crawl4ai 0.9.0 / pyopenssl 26.3.0，计划明言不动 venv，按计划「明确豁免并写理由」）
  - P2-1：`npx vitest run src/components/settings/OpsRunsPanel.test.tsx` 连跑 **10 轮 → 10/10 绿（每轮 5 passed）**
  - P2-2：`wc -c DEV_LOG_INDEX.md` → **35,584**；条目 445（主文件 14 + 归档 431）
  - P2-4：`du -sh .mimosa/hook-state` → 378M → **5.1M**
  - 前端全量：`npx tsc --noEmit` 0 错、`npx vitest run` 131 files / 937 tests 全绿、`npx vite build --logLevel error` rc=0
  - **全量**：`.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` → **5,265 passed / 5 skipped / 598.84s**
- **潜在风险**: ① P0-6（重启 + 观察一轮 tick + 确认 LLM 真实出文）与 P0-5 Step 3（降级注册签字）仍属 owner 动作，未执行前活库仍是 `llm_usage_log` 24h（UTC ISO 口径，2026-12-19 00:05 查询）0 ok / 91、`attention_events` 0 行、8000 端口无监听；② 探针 `--all` 的 `(pi 默认)` 通道 60s 超时是用户 pi 默认配置问题，本计划刻意未改 `~/.pi/agent/settings.json`；③ `pip check` 3 条旧冲突的豁免仅属「不动 venv」策略，升级主环境后应复核归零；④ `split_devlog.py` 修改在用户级目录（仓外），需与 `~/.ai-usage` 保持一致。
## [DEV-0577] 2026-12-18 · 规则文件漂移处置 owner 选 C 落地（P0-2）：gortex 块改名 + Design Skills 精简 + 恢复「实现与验证分离」

- **时间**: 2026-12-18 22:00–23:55（工作区改动成形于此前会话，本轮核对、验证并补登记）
- **类型**: 规则/文档治理（零生产代码改动）
- **关联文件**: `AGENTS.md`、`CLAUDE.md`（同源生成）、`docs/_AGENTS.gortex.md`、`docs/_CLAUDE.gortex.md`（由 `docs/AGENTS.md`、`docs/CLAUDE.md` 改名）、`docs/audit/RULES_ABLATION_2026-12-17.md`（§7.1 owner 裁决记录）、`scripts/AGENTS.md`、`backend/services/AGENTS.md`、`README.md`、`PROJECT.md`、`docs/ARCHITECTURE.md`
- **问题描述**: 2026-12-17 规则消融实验（DEV-0574）检出静态问题：① `docs/AGENTS.md` / `docs/CLAUDE.md` 的 gortex 自动块被 DSH 当作 `docs/` 目录指令整段注入，但 DSH 技能目录里没有任何 `/gortex-*` 技能（纯占注入位）；② `AGENTS.md`「Available Design Skills」表文字写「15 个设计族技能」而同一段 Tier 枚举实数是 17（与 `ls .agents/skills` 一致），且 `.agents/skills/` 被 gitignore、对不读该目录的会话无效；③ 共享规则块被压成 8 条时删掉了「实现与验证分离」。P0-2 要求 owner 在选项 A/B/C 间裁决。
- **实现思路**: owner 于 2026-12-18 选 **C**（见 `RULES_ABLATION_2026-12-17.md` §7.1）：保留 gortex 改名与 Design Skills 精简，**恢复第 2 条「实现与验证分离」**，共享块 9 条（8 + 恢复 1 条）——与用户级 PROTOCOL §4 形成「项目入口 + 用户级全文」两层，不删除任一处。未采纳的 P2（口径 3 处引用）/ P4（DEV_LOG 保留条数 50 vs 14 冲突）/ P6（7 条无增量规则压缩）/ P7（install.py 不加 user_rules）保持待拍板状态。
- **核心变更**:
  - `docs/AGENTS.md` → `docs/_AGENTS.gortex.md`；`docs/CLAUDE.md` → `docs/_CLAUDE.gortex.md`（内容保留，加 `_` 前缀避免目录指令自动加载）
  - `AGENTS.md` 共享规则块恢复第 2 条「实现与验证分离」（9 条）；「Available Design Skills」17 行表压缩为一行指针
  - `CLAUDE.md` 同名块由 `scripts/generate_agent_docs.py --fix` 重新生成（不手改），两文件规则差异 = 0
  - 同步 `scripts/AGENTS.md`、`backend/services/AGENTS.md`、`README.md`、`PROJECT.md`、`docs/ARCHITECTURE.md` 的数字与 gortex 路径
- **测试验证**（全部本机实跑）:
  - `python3 scripts/generate_agent_docs.py --check` → `OK: AGENTS.md 与 CLAUDE.md 共享规则块一致`（rc=0）
  - `python3 scripts/generate_meta.py --check` → OK（7/7 文档数字一致性、版本一致性均通过）
  - 共享块实测 9 条（`grep` 核对 1–9）
  - `.venv/bin/ruff check backend/ scripts/` → All checks passed
- **潜在风险**: ① `docs/_AGENTS.gortex.md` 改名后 Cursor/Gortex MCP 是否仍扫描新文件名未经本机验证（Claude Code 不挂 Gortex MCP）；② 未采纳的 P2/P4/P6/P7 仍待 owner 拍板；③ 用户级 `~/.ai-usage/PROTOCOL.md` 与 `~/.trae-cn/user_rules` 本轮零改动。
