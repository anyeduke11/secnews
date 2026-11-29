# B-P2 独立复核

- 仓库：`/Users/duke/Documents/hotspot`（只读复核；除本文件外未修改任何实现/测试/文档文件，未执行任何 git 写操作）
- 复核方式：只读源码原文 + 自行复算（`grep`/`wc`/`git show`/`git check-ignore`/本地 sqlite 只读查询）+ 实跑门禁与测试
- 结论词汇：`成立` / `不成立（附复现命令 + 实际输出）` / `无法判定（附缺口）`
- spec 锚点：`docs/v0.8.10/V0.8.10_IMPLEMENTATION_PLAN.md`「# P2（情报链）」段（C1~C6 + G1），逐条从仓库现状复核，不采信文档结论

## 复核范围与方法

核验对象：`140_intel_items.sql`、`backend/domain/enums.py`、`backend/domain/models.py`、`backend/repository/intel_repo.py`、`backend/config/intel_skills/`（4 模板）、`backend/services/intel_service.py`、`backend/scheduler/jobs/maintenance.py::intel_extraction_job` + `scheduler.py`/`extensions` 注册、`backend/api/intel_api.py` + `_registry_extensions.py` + `core/routers.py`、前端 `api/intel.ts` + `components/v1/panels/IntelQueuePanel.tsx(.test)` + `SentinelHomePage.tsx` 接线、`test_intel_service.py`/`test_intel_api.py`/`test_db_diet.py`/`test_feature_gates.py`、`scripts/retention.json`、`DEV_LOG.md`/`DEV_LOG_INDEX.md`、`PROGRESS.md`、`docs/v0.8.10/V0.8.10_PRD.md` 与权威 `docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md`、`docs/ARCHITECTURE.md`。

实跑命令与结果：

```
# 后端定向测试
.venv/bin/python3 -m pytest backend/tests/test_intel_service.py backend/tests/test_intel_api.py backend/tests/test_db_diet.py -q
  => 26 passed, 1 warning  (4.65s)
.venv/bin/python3 -m pytest "backend/tests/test_feature_gates.py::TestJobGating::test_registered_job_count_matches_scheduler" -q
  => 1 passed, 1 warning  (3.67s)

# 静态门禁
.venv/bin/python3 -m ruff check backend/            => RUFF_EXIT=0 「All checks passed!」
.venv/bin/python3 scripts/generate_meta.py --check  => META_EXIT=0
   OK: ARCHITECTURE.md matches code ({"jobs": 50, "collectors": 19, "routers": 88, "services": 140, "core_routers": 67})
   OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
   OK: AGENTS.md 版本一致性校验通过 (version.py 单一真源)
.venv/bin/python3 scripts/harness_analyze.py --check => HARNESS_EXIT=0 (skills 17 / errors 0 / warnings 5 / waivers 5)

# 前端只读验证
cd frontend && npx tsc --noEmit              => TSC_EXIT=0（无类型错误输出）
cd frontend && npx vitest run src/components/v1/panels/IntelQueuePanel.test.tsx
  => VITEST_EXIT=0  Test Files 1 passed (1) / Tests 5 passed (5)

# 数字自算
ls backend/repository/migrations/*.sql | wc -l          => 137   （HEAD 基线 git ls-tree … | grep -c '\.sql$' => 135）
grep -c '^## \[DEV-' DEV_LOG.md                          => 33    （HEAD 基线 31）
wc -c DEV_LOG.md                                         => 134694（HEAD 基线 120135）
grep -c '^| \[DEV-' DEV_LOG_INDEX.md                     => 294   （HEAD 基线 292）
```

## 逐项结论表

| 项 | 结论 | 证据 / 复现 |
|---|---|---|
| C1 `140_intel_items.sql` 表结构/索引 | 成立 | 迁移含 `id`/`intel_domain`/`item_type`/`anchor_hotspot_id UNIQUE`/`hotspot_ids`/`signal_ref`/`payload`/`confidence`/`match_score`/`match_reasons`/`status`/`created_by`/`reject_reason`/`created_at`/`updated_at`；索引 `idx_intel_items_status_domain(status, intel_domain)` 与 `idx_intel_items_created(created_at DESC)`。枚举列 `status/created_by/item_type` 为 TEXT 且**不写 SQL CHECK**（注释明示由 service 层校验，与 `v1_signals` 同范式 —— 与 spec「service 层校验」一致）。迁移文件计数自算 137（基线 135，P2 +1）。 |
| C1 enums `IntelItemType/Status/CreatedBy`（from_str、`__all__`） | 成立 | `IntelItemType` 4 值（vulnerability/threat_intel/compliance_regulatory/security_tech，`other` 不开放）/`IntelItemStatus` 4 值（draft/confirmed/rejected/archived，状态机 draft→confirmed/rejected→archived）/`IntelItemCreatedBy` 2 值（agent/human）；三者 `from_str` 对非字符串或未知值均抛 `InvalidParamException`；三枚举均列入 `__all__`（enums.py:242-244）。 |
| C1 `IntelItem` model | 成立 | `backend/domain/models.py:147` `class IntelItem(BaseModel)`，字段与表列对应，与 spec 一致。 |
| C2 `intel_repo.py` 方法与写入提交语义 | 成立 | 含 `insert`/`get`/`list_items`/`count_by_status_domain`/`update_status`/`update_payload`/`exists_for_anchor` + 候选查询 `list_hotspot_candidates`；写方法内部自行 `commit()`（自提交语义，docstring 明示）。 |
| C2 `intel_skills/` 四模板存在且分域字段齐全 | 成立 | 四文件存在：`vulnerability.md`(23 行)/`threat_intel.md`(24)/`compliance_regulatory.md`(23)/`security_tech.md`(21)，均含 JSON 输出硬约束（「只输出/只包含 JSON」）与分域字段清单。 |
| C2 `intel_service.py` 提取/轮询/JSON/实体校验/other 跳过/锚点幂等/状态机/驳回 dislike 容错/patch 仅 draft | 成立 | 轮询默认 `poll_interval`/`max_polls`；`extract_payload` 解析失败降级 None；`validate_entities` 校验 CVE(`CVE-\d{4}-\d{4,}`)/ATT&CK(`T\d{4}`)/IOC/日期，非法剔除；`other` 域建草案直接 `return None`；`exists_for_anchor` 锚点幂等；`_require_draft` 非 draft 抛 `ConflictException`(409)；`reject` 联动 `record_signal("dislike")` 包 `try/except` 仅 `warning`；`patch_payload` 经 `_require_draft` 仅 draft。 |
| C2 `intel_extraction_job` + scheduler 注册 + extensions 归属 | 成立 | `maintenance.py:83` 每轮 `limit=10`、`max_polls=45`、`poll_interval=1.0`（≤45s）、`cutoff=now-2h`、`is_extension_enabled("agent_engine")` 前置守卫；仅 `item is not None` 时 `created+=1`；`scheduler.py` 以 `id="intel_extraction"` 每 1h 注册并经 `_is_job_enabled` 过滤；`extensions` 的 `JOB_TO_EXTENSION` 将 `intel_extraction` 归属 `agent_engine`。 |
| C3 `/api/intel` 五端点语义与错误码；≤150 行；全部 `asyncio.to_thread` | 成立 | `intel_api.py` 71 行；端点 `GET /items`(19)、`POST /items`(37,201)、`POST /items/{id}/confirm`(51)、`POST /items/{id}/reject`(58)、`PATCH /items/{id}`(66)；`grep -c asyncio.to_thread => 5`；错误码经 `exceptions.py`：`InvalidParam→400 / NotFound→404 / Conflict→409`，handler 以 `exc.status_code` 输出。 |
| C3 `_registry_extensions` 无条件注册 + `core/routers` 白名单 | 成立 | `_registry_extensions.py:88-90` 注释「无条件 core — 引擎关闭时人工路径仍可用」并 `include_router(intel_api.router)`；`core/routers.py:72` 白名单含 `"intel_api"`。 |
| C4 前端 `intel.ts` / `IntelQueuePanel` / 接线 / 测试 | 成立 | `api/intel.ts` 有 `listItems/confirmItem/rejectItem/patchItem` 与类型；`IntelQueuePanel.tsx` 实现右栏折叠摘要(rail-mod)+抽屉(fixed)，含 payload 字段、匹配理由、确认/驳回带原因；`SentinelHomePage.tsx` 在 `SignalPanelCompact` 之后于 `aside.rail` 挂载并传 `intelDomain`；`tsc --noEmit` exit 0、`vitest` 5/5 passed。（次要偏差见缺口 2） |
| C5 测试覆盖意图 + job 计数 | 成立 | `test_intel_service.py` 覆盖 成功/超时/非 JSON/实体剔除/锚点幂等/驳回 dislike 容错/patch 修正/人工创建/候选过滤 —— 变更业务逻辑即失败；`test_intel_api.py` 覆盖 5 端点 + 409/400/404 状态机；末端定向运行 **26 passed**；`test_feature_gates` job 计数断言 **1 passed**。 |
| C6 `retention.json` 登记 `intel_items` | 成立 | `scripts/retention.json` 含 `intel_items` 条目（证据层 keep）；`test_db_diet.py` 要求 retention 覆盖所有物理表，定向运行通过。 |
| C6 `DEV-0428` 与 `DEV_LOG_INDEX.md` 一致性（编号唯一/口径自算） | 成立 | `DEV_LOG.md` 与 `DEV_LOG_INDEX.md` 各仅 1 处 `DEV-0428`（唯一）；自算主文件 33 条目 / 索引 294 行（HEAD 基线 31 / 292，P1+P2 各 +1）。编号一致性成立。**但** 主文件体积已超阈值（见缺口 1）。 |
| C6 `PROGRESS.md` 追加 P2 | 成立 | `PROGRESS.md:35` 已追加「v0.8.10 P2 情报链（2026-11-29, DEV-0428）」整段，含交付项、G1、数字与门禁。 |
| C6 `docs/v0.8.10/V0.8.10_PRD.md` 与权威 PRD P2 状态与代码一致 | 成立 | `V0.8.10_PRD.md:226` 标「代码与门禁已交付 2026-11-29（DEV-0428）… G1 当前无法判定」；权威 `HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md:49` 同口径（routers 87→88 / services 139→140 / jobs 49→50 / 迁移 136→137）+ `:577` 记录 429 fail-loud 风险；与代码实测数字一致。 |
| C6 `docs/ARCHITECTURE.md` 数字与 `generate_meta.py --check` 一致 | 成立 | `meta --check` 实算 `jobs 50 / collectors 19 / routers 88 / services 140 / core_routers 67` 且报告 7/7 文档一致、版本一致（exit 0）。 |
| G1 引擎失败 fail-loud（不造伪情报/不写半截行/job 不报错返回 None/日志可见） | 成立 | `extract_payload` 对 session `status=="error"`/超时/非 JSON 走 `logger.warning` 并返回 `None`；`create_draft_from_hotspot` 见 `None` 即 `return None` 不 insert（无半截行，insert 前实体已校验+单次 commit）；job `item is not None` 才计数、失败只 `logger.info("created/N")`/`logger.error` 不 raise。代码层 fail-loud 属实。 |
| G1 环境证据（sensenova 429 / 四域会话 error / `intel_items` 0 行）可从仓库复现 | 无法判定（附缺口） | dev 数据库 `backend/hotspot.db` 被 `.gitignore:112` 忽略（`git check-ignore -v backend/hotspot.db => .gitignore:112:hotspot.db`），非仓库内文件；`docs/v0.8.10/` 下无 G1 演练会话日志/原始证据文件，仅有 P2 段/PRD/DEV_LOG 的叙述。本机本地库 `SELECT COUNT(*) FROM intel_items` 恰为 0 且表存在（支持性观察），但该库不入库，仓库外复现者无法得到同一证据；429 与会话 error 更无日志可核。按规则不得替实现侧背书 → 无法判定。 |

## 总判定

**可收口（阻塞项：无）**

- C1~C6 全部关键项据仓库现状与实跑复算均 **成立**；后端定向 `26+1 passed`、`ruff` exit 0、`generate_meta --check` 7/7 exit 0、`harness --check` exit 0（0 error）、前端 `tsc` exit 0 + `vitest` 5/5 均通过。
- G1 代码层 fail-loud 经源码与实现路径核验 **成立**（失败即 `None`、不 insert、不 raise、日志可见）；G1 的「环境侧证据」按仓库可复现口径判 **无法判定（缺口）**，此判定不构成不可收口——前提是记录如实（`V0.8.10_PRD.md`/权威 PRD/`PROGRESS.md` 均如实写「G1 当前无法判定」，未夸大 PASS）。
- 收口附带一条文档维护缺口（见缺口 1），属仓库自身维护规则触发项，不影响代码正确性与本批交付内容；建议由 owner 决定是否随收口一并执行。

## 缺口清单

1. **`DEV_LOG.md` 体积超阈值（文档维护项）**：`wc -c DEV_LOG.md => 134694` 字节（HEAD 基线 120135），已越过 AGENTS.md 声明的「≤120KB」阈值（条目数 33 < 50）。按 AGENTS.md「体积超 120KB 时运行 `split_devlog.py`」的规则应跑仓外拆分脚本；同时 AGENTS.md 文案「当前 31 条」已与实际 33 条脱节。建议 owner 触发一次 split 并更新口径。此项不阻断 P2 代码交付。
2. **C4 测试与 spec 描述的字面差异（非功能问题）**：spec C4 描述 `IntelQueuePanel.test.tsx` 使用「`vi.mock` api + `MemoryRouter` + `ToastProvider`」，实际测试仅用 `vi.mock`（组件本身不依赖路由/Toast）。功能上测试有效（5/5 全绿），仅与 spec 文字表述有此出入，供记录。
3. **G1 环境证据不可从仓库复现（无法判定项）**：`backend/hotspot.db` 被 `.gitignore` 忽略、无演练会话日志入库，sensenova 429 / 四域会话 error / `intel_items 0 行` 只能依赖实现侧叙述；仓库内无独立证据文件可复核。若要 G1 转为可判定，需将演练输出（脱敏后的会话状态/日志摘要）作为归档文件入库。