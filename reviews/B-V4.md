# B-V4 独立复核（F5）

- **复核对象**：v0.9.0 V4 批次（DEV-0465，呈现层静默失败可见 + feedback 死域回收）
  - 前端：`frontend/src/components/settings/RuntimeVisibilityCard.tsx` / `.test.tsx`、`FeatureGatesCard.tsx` / `.test.tsx`、`SettingsPage.tsx`、`frontend/src/api/settings/core.ts`、`frontend/src/components/secnews/feed/DigestCard.tsx` / `.test.tsx`、`frontend/src/api/knowledge.ts`（`Digest` 类型）、`frontend/src/lib/i18n/messages.{zh-CN,en-US}.ts`、`frontend/src/components/knowledge/KnowledgeHubPage.tsx` / `.test.tsx`、`frontend/src/shell/menuOf.ts`、`frontend/src/routes/ROUTE_REGISTRY.md`
  - 后端：`backend/api/agent_engine_api.py`、`backend/services/digest_service.py`、`backend/repository/digest_repo.py`、`backend/repository/migrations/148_digests_summary_mode.sql`、`backend/services/hub_stats_service.py`、`backend/api/_registry_extensions.py`、`backend/extensions/__init__.py`、`backend/services/profile_service.py`、`backend/repository/migrations/149_drop_feedback_domain.sql`、`scripts/retention.json`、`backend/tests/test_digest_narrative_p063.py`、`test_hub_stats.py`、`test_feature_gates.py`
  - 文档：`docs/HOTSPOT_SECURITY_AI_WORKBENCH_PRD.md` §6、`docs/CHANGELOG.md`、`DEV_LOG.md` DEV-0465、`docs/ARCHITECTURE.md`、`AGENTS.md` / `CLAUDE.md`
- **复核时间**：2026-12-02（Asia/Shanghai）
- **复核视角**：只看仓库原文与只读命令输出，不采信 PRD/CHANGELOG/DEV_LOG 结论，逐项自算。

## 复核方法（只读命令）

```bash
git status --short; git log --oneline -5; git tag --points-at HEAD
git --no-pager diff --stat; git --no-pager diff -- backend/config/feature_gates.toml \
  backend/services/profile_service.py frontend/src/routes/ROUTE_REGISTRY.md
.venv/bin/python3 scripts/generate_meta.py --check
.venv/bin/python3 - <<'PY'   # _wiki_mainline_counts() + hub_stats()
from backend.services.hub_stats_service import _wiki_mainline_counts, hub_stats
PY
.venv/bin/python3 - <<'PY'   # agent_engine router 最小 TestClient 冒烟 (不启动 app/迁移)
from backend.api.agent_engine_api import router
PY
sqlite3 -readonly backend/hotspot.db "SELECT name FROM sqlite_master WHERE name IN ('digests','feedback_events','user_memory')"
sqlite3 -readonly backend/hotspot-warm.db "SELECT name FROM sqlite_master WHERE name IN ('digests','feedback_events','user_memory')"
sqlite3 -readonly backend/hotspot-warm.db "PRAGMA table_info(digests)"
ls backend/repository/migrations/*.sql | wc -l
find llm-wiki-2.0/items -mindepth 2 -name '*.md' | wc -l
.venv/bin/python3 -m pytest backend/tests/test_digest_narrative_p063.py \
  backend/tests/test_hub_stats.py backend/tests/test_feature_gates.py -q --tb=short
.venv/bin/python3 -m pytest backend/tests/ --collect-only -q | tail -3
cd frontend && npx vitest run            # 全量
cd frontend && npx vitest run <4 个相关组件测试>
# Grep: feedback_api|feedback_service|feedback_repo|user_memory_service|user_memory_repo|/api/feedback
#       summary_mode|digest_no_input|digest_llm_unavailable|digest_llm_failed
#       v1_outbox|last_id|/api/events
```

---

## 逐项结论

### A. 可见性真实有效（RuntimeVisibilityCard / FeatureGatesCard / status API）

**结论：成立**

- **(a) token 缺失红字**：`RuntimeVisibilityCard.tsx:91-101` 逻辑为「`!running` 时优先 `snap.last_error`，否则 `!tokenOk` → `AGENT_ENGINE_TOKEN 未配置（fail-closed 拒绝 spawn）`」。测试 `RuntimeVisibilityCard.test.tsx:33-41` 构造 `running=false, token_configured=false, entry_exists=true`（未给 `last_error`）并断言 `engine-not-running` 文案含 `AGENT_ENGINE_TOKEN 未配置`；实跑 5 例全过。
- **(b) 404 分支**：`:49-51` 将 `ApiError.status===404` 映射为 `notRegistered`，`:80-84` 渲染 `engine-route-missing`；测试 `:54-59` 用 404 响应断言含 `agent_engine`，通过。
- **(c) 10 个 gate**：`FeatureGatesCard.tsx:23-35` `GATE_DESCS` 恰 10 键且含 `agent_engine`；测试 `FeatureGatesCard.test.tsx:49-58` 断言 `getAllByRole('switch')` 长度 10，通过。
- **(d) status API 两字段**：`agent_engine_api.py:71-82` 在 `snap` 上补 `gate_enabled = is_extension_enabled("agent_engine")` 与 `pi_executor_enabled = bool(config.pi_executor_enabled)`。最小 TestClient 冒烟（仅挂 router，不启动 app）实测：
  ```
  status_code 200
  keys [..., 'gate_enabled', 'pi_executor_enabled', ...]
  gate_enabled True pi_executor_enabled True
  token_configured False running False last_error None
  ```
  与任务声明「token 缺失且后端 last_error 为 null」完全吻合，卡片在该真实响应形状下会走 token 红字分支。

### B. 摘要降级全链路一致性

**结论：成立**

- **migration 148 可应用**：`148_digests_summary_mode.sql` 仅 `ALTER TABLE digests ADD COLUMN summary_mode TEXT;`，合法。真实 WARM 库 `PRAGMA table_info(digests)` 已含 `summary_mode TEXT`（列序号 7）。`test_digest_narrative_p063.py` 经 `temp_db`（含迁移）跑通并断言 `summary_mode=="llm"`，证明迁移在临时库也能应用。
- **INSERT/UPDATE 列与参数一致**：`digest_repo.py:81-91` 列 7（id, period, summary, item_ids, created_at, summary_md, summary_mode），占位符 7，参数元组 7 项，一一对应；`ON CONFLICT` 更新段亦逐列对应。
- **API 原样返回**：`backend/api/digests.py` 各端点直接返回 repo 字典（`SELECT *` 含 `summary_mode`）；`POST /api/digests/generate` 测试断言 `item["summary_mode"]=="llm"` / `"llm_failed"` 均通过。
- **DigestCard 4 mode + null**：`DigestCard.tsx:12-16` 映射 `no_input/llm_unavailable/llm_failed`，`:62` 未知/`null` 回退 `feed.digest_no_llm`；`llm`（成功）因 `summary_md` 非空不显示降级条。`DigestCard.test.tsx` 5 例（llm 不告警 + 3 mode + null 回退）全过。
- **i18n 两语种各 +3 键**：`messages.zh-CN.ts:243-245` 与 `messages.en-US.ts:243-245` 各自新增 `digest_no_input/digest_llm_unavailable/digest_llm_failed`，`digest_no_llm` 保留。
- **回归断言**：`test_digest_narrative_p063.py:84` 断言 `llm`、`:109` 断言 `llm_failed`，另有 `:112-118` 无输入 `no_input`。

### C. feedback 死域删除完整性

**结论：成立**

- **文件已删**：`git status` 显示 `D backend/api/feedback_api.py`、`D backend/services/feedback_service.py`、`D backend/repository/feedback_repo.py`、`D backend/services/user_memory_service.py`、`D backend/repository/user_memory_repo.py`、`D backend/tests/test_feedback_{api,service,analyzer}.py`。
- **无活引用**：全仓（backend/*.py + frontend + scripts）grep `feedback_api|feedback_service|feedback_repo|user_memory_service|user_memory_repo|/api/feedback|record_feedback|SIGNAL_LIKE|SIGNAL_DISLIKE` 仅命中：`extensions/__init__.py:66` 与 `test_feature_gates.py:65` 的注释、迁移 149 的说明、`test_repo_write_guard.py:71` 的 `feedback_log`（属 agent_memory 另一张表，非本域）。无生产/测试活引用。
- **注册一致**：`EXTENSION_ROUTERS["secnews"]` 已移除 `feedback_api`（`extensions/__init__.py:63-67`）；`_registry_extensions.py` 无 feedback 分支；`scripts/generate_meta.py --check` exit 0（93 routers / 147 services / 56 jobs / 19 collectors）。
- **profile_service 干净**：`profile_service.py` 已无 `record_feedback` / `SIGNAL_LIKE` / `SIGNAL_DISLIKE`（保留 `SIGNAL_READ/FAVORITE/SKIP/...`，属另一信号体系）。
- **迁移与台账**：`149_drop_feedback_domain.sql` DROP `feedback_events` / `user_memory`；`sqlite3 -readonly` 实测 HOT 与 WARM 两库均**已无**这两表；`scripts/retention.json` 无 `feedback` / `user_memory` 命中。
- **子项：删除前 0 行是否有据 → 无法判定**。两表已 DROP，`SELECT COUNT(*)` 不可复算；仅迁移注释 `149_...sql:5-6` 自称删除前 0/0，无法由当前仓库独立复核。**缺口**：需保留删除前取证输出（本次不存在）。

### D. #5 知识主线占比口径

**结论：成立**

- **分子/分母**：`hub_stats_service.py:36-51` 分子 `p.name.startswith("knowledge_")`，分母 `items_dir.rglob("*.md")` 全量。实测 `llm-wiki-2.0/items` 无子目录（`find -mindepth 2 -name '*.md' | wc -l = 0`），故 `rglob` 等价于声明中的 `items/*.md`。
- **实测值**：`_wiki_mainline_counts() → 77 / 4995`，`mainline_ratio = round(77/4995,4) = 0.0154`，即 **1.54%**，与声明一致（存量数随采集/入库漂移属正常，本次实测仍为 77/4995）。`hub_stats()` 实跑同样返回 `knowledge_mainline_md=77 / wiki_md_total=4995 / mainline_ratio=0.0154`。
- **逐源容错**：`hub_stats()` 每个源均经 `_safe(label, fn)` 包裹（含 mainline：`:111`），异常置 None 并 warning；`test_hub_stats.py:88-101` 断言队列源抛错时 `queue_pending=None` 且其余字段正常。
- **前端卡片与测试**：`KnowledgeHubPage.tsx:118-126` 渲染 `mainline_ratio` 百分比与 `knowledge_ N / md M`；`KnowledgeHubPage.test.tsx:51-53` 断言 `1.54%` 与 `knowledge_ 77 / md 4995`，全量 vitest 通过。

### E. 门禁与文档数字（拆分核对）

- **E-a 架构数字（93 routers / 147 services / 56 jobs / 19 collectors）→ 成立**。`generate_meta.py --check`：
  ```
  OK: ARCHITECTURE.md matches code ({"jobs":56,"collectors":19,"routers":93,"services":147,"core_routers":73})
  OK: AGENTS.md 数字一致性校验通过 (7/7 文档)
  META_EXIT=0
  ```
  PRD §6 行 623-625 / AGENTS.md / CLAUDE.md 中的 93/147/56 与之吻合。
- **E-b migrations 146 文件 → 成立**。`ls backend/repository/migrations/*.sql | wc -l = 146`；PRD §6 行 626 声明「146 文件（编号至 149，缺号 066–069）」自洽。
- **E-c pytest 4,956 passed / 5 skipped → 无法判定**。未重跑全量（声明为 562s 二次全量）；仅证：`--collect-only` = **4961 tests**（与 4956+5 自洽），本批定向 `test_digest_narrative_p063 + test_hub_stats + test_feature_gates` = **64 passed**。**缺口**：无独立全量 `4956 passed / 0 failed` 输出可复算。
- **E-d Vitest 767 passed / 114 文件 → 不成立**。复现 `cd frontend && npx vitest run` 实际输出：
  ```
  Test Files  114 passed (114)
       Tests  768 passed (768)
  ```
  文件数一致，**用例数文档 767 vs 实测 768（+1）**。属文档数字漂移，非功能失败。
- **E-e `77 / 4,995 = 1.54%` → 成立**（见 D 实测）。

### F. 范围纪律

**结论：成立**

- **无新增一级入口/新壳**：`frontend/src/shell/menuOf.ts` 未改（`LAYER_DEFS` 仍 3 层 data/work/settings；bandnav data 3 / work 5 / settings 2，合计 ≤10）；`frontend/src/routes/` 仅 `ROUTE_REGISTRY.md` 文档行更新（`git diff` 确认把 agent-engine 前端入口由「无」改为「有（设置→通用→运行态卡，V4-2）」），**无新增路由/页面/壳**。`RuntimeVisibilityCard` 挂载于 `SettingsPage.tsx:80` general 区段（内容区块，非新入口）。
- **无无关源码改动**：`git diff --stat` 43 文件，均为 V4 声明范围（前端卡/i18n/API 类型、后端 digest/hub_stats/agent_engine/profile、migrations 148/149、retention、测试）或随之更新的文档/AGENTS；`backend/config/feature_gates.toml` 仅 +2 行注释（说明 `pi_executor_enabled` 与卡片出口）；`profile_service.py` 仅 -49 行纯删除。
- **无 push / tag / --no-verify 痕迹**：HEAD 仍为 V3 提交 `4bdafa8`，`git tag --points-at HEAD` 为空；V4 变更全部未提交（工作树 52 条变更）。
- **披露（非源码，不计入不成立）**：工作树含与 V4 无关的未跟踪产物 `_v9shots/`、`docs/SENTINEL_V9_产品设计PRD_实现版.md`、`docs/sentinel-v9-linked-demo.zip`、`docs/devlog/archive-DEV-0445_DEV-0444.md`，建议勿随 V4 批次提交。

### V4-1 复核断言（menuOf 三菜单职责）

**结论：成立** — `menuOf.ts` 三主层 + 兼容别名 `normalizeLayer`；知识/行动域全部归 `work`，未引入第二套壳或新一级入口；bandnav 总数 3+5+2=10 ≤10。

### V4-5 复核断言（SSE 端到端由 v1.0 C11 已交付，本批无新代码）

**结论：成立** — `backend/api/events.py:34,46-53` 支持 `?last_id=N` 并回放 `v1_outbox`（`OutboxRepo().list_since`）；前端 `frontend/src/hooks/useSSE.ts` 与 `frontend/src/components/v1/__tests__/c11_aggregate_and_sse.test.tsx` 存在并消费；本批 `git diff` 未触碰 `events.py` / `useSSE.ts`，符合「无新代码」。

---

## 汇总

- **成立 10**：A、B、C、D、E-a、E-b、E-e、F、V4-1、V4-5
- **不成立 1**：E-d（Vitest 文档 767 vs 实测 768）
- **无法判定 2**：E-c（未重跑全量 pytest，仅 collect-only 4961 自洽）、C 子项（feedback 死表已 DROP，删除前 0 行不可复算）

**必须修复项**

1. **Vitest 计数漂移**：PRD §6 行 629、CHANGELOG、DEV-0465 均写「767 passed / 114 文件」，实测为 **768 passed / 114 文件**；请以复跑结果修正（低危，纯文档）。
2. **（建议）补删除前取证**：migration 149 声称 `feedback_events / user_memory` 删除前各 0 行，但表已 DROP 无法复核；建议在迁移/审计留痕中附上删除前 `SELECT COUNT(*)` 的真实输出，否则该断言只能算「已声明、不可验证」。
3. **（非阻断）工作树含无关产物**：`_v9shots/`、`docs/SENTINEL_V9_产品设计PRD_实现版.md`、`docs/sentinel-v9-linked-demo.zip` 与 V4 无关，提交前请排除。
