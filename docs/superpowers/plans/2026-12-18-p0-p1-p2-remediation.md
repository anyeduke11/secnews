# P0/P1/P2 修复实施计划 (2026-12-18)

> **状态**: 47/52 步已执行并勾选（2026-12-18/19，见文末执行结果表）；剩 5 步为 owner 待办（P0-5 Step 3 + P0-6 四步）。
> **执行方式**: 逐 Task 执行，每 Task 独立可验收；P0 未全绿前不开 P1。
> **关联**: `docs/audit/API_FULLSWEEP_2026-12-16.md`（D1/D2/D3/D5）· `docs/audit/DEP_UPGRADE_BATCH_2026-12-16.md` · `docs/audit/FRONTEND_REACT_ROUTER_MAJOR_UPGRADE_PLAN_2026-12-16.md` · `docs/audit/RULES_ABLATION_2026-12-17.md` §7

**Goal:** 让 LLM 供给链恢复出文、让 CI 门禁回到「真检查」状态、清掉生产依赖高危，并修掉已知的测试竞态与文档体量超标。

**Architecture:** 分三层推进——P0 先止血（门禁回绿 + 通道修复 + 规则漂移裁决）；P1 再做跨大版本依赖升级（react-router 7）与其配套的门禁升阻断；P2 收尾稳定性与卫生（测试竞态、索引拆分、陈旧引用）。

**Tech Stack:** Python 3.14 / FastAPI / pytest / SQLite；React 18 + TS 5 + Vite 5 + Vitest 2；pi CLI 1.10.0 + magpie 本地网关 (127.0.0.1:3425)。

---

## 0. 实测基线（2026-12-18 14:35–15:45，本机实跑）

所有验收数字以此为准，执行时若与基线不符先停下来查原因，不要直接往下走。

| 项 | 命令 | 实测结果 |
|---|---|---|
| 后端全量 | `.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider` | **5238 passed / 5 skipped**，598.26s，exit 0 |
| 前端全量 | `cd frontend && npx vitest run` | **931 passed / 130 files**，exit 0 |
| 类型 | `cd frontend && npx tsc --noEmit` | 0 错 |
| 构建 | `cd frontend && npx vite build --logLevel error` | rc=0 |
| 后端 lint | `.venv/bin/ruff check backend/ scripts/` | All checks passed |
| 架构数字 | `python3 scripts/generate_meta.py --check` | OK（jobs 58 / collectors 19 / routers 86 / services 156 / core 76 / migrations 169 / mcp_tools 21） |
| 指令单源 | `python3 scripts/generate_agent_docs.py --check` | OK |
| 资产 lint | `python3 scripts/harness_analyze.py --check` | errors 0 / warnings 5（均在 baseline 豁免） |
| 后端漏洞 | `.venv/bin/python -m pip_audit` 与 `-r backend/requirements.lock` | 均 **0 漏洞** |
| 前端漏洞 | `cd frontend && npm audit --registry=https://registry.npmjs.org` | 19 条（8 moderate / 6 high / 5 critical）；**仅生产依赖 2 条**（react-router high + react-router-dom moderate） |
| 依赖一致性 | `.venv/bin/python -m pip check` | **3 条冲突**（见 P1-3） |
| DEV_LOG 体量 | `wc -c DEV_LOG.md DEV_LOG_INDEX.md` | 52,549 / **93,768**（索引超协议 40KB 目标） |

### 0.1 已知红灯（本轮新发现，不在上表）

```
.venv/bin/python -m pytest backend/tests/test_api_layer_guard.py -q -p no:randomly
→ 1 failed, 30 passed
   test_api_layer_line_limit: assert 200 <= 198
```

原因：工作区已有未提交改动（`backend/api/security.py` 修 API_FULLSWEEP D2）让该文件从 198 行涨到 200 行，超过其豁免上限 198。**P0-1 必须先处理**，否则任何批次的全量门禁都是红的。

### 0.2 LLM 供给链实测（P0 核心证据）

证据只记状态码与耗时，不记任何密钥值。

| 通道 | 探测 | 实测 | 结论 |
|---|---|---|---|
| sensenova 直连 | `POST https://token.sensenova.cn/v1/chat/completions` | `429 resource pool tpm exhausted`；`GET /v1/models` = 200 | Key 有效，**额度耗尽** |
| agnes 直连 | `POST https://apihub.agnes-ai.com/v1/chat/completions` | TCP 443 **连接超时**（60s），DNS 解析正常（103.39.76.66） | **网络不可达** |
| magpie → agnes-3.0-pro | `POST 127.0.0.1:3425/v1/chat/completions` | `403 model agnes-3.0-pro is not one of the models ticked` | 网关未勾选该模型 |
| magpie → agnes/agnes-3.0-flash | 同上 | 60s **无响应** | 上游网络不通，与其直连超时一致 |
| magpie → glm-5.3-flash | 同上 | 200，1.06s | 可用 |
| magpie → discovery/qwen3.8-27b | 同上 | 200，0.64s | 可用 |
| pi 默认（agnes-3.0-flash） | `pi -p --mode json "Say exactly: OK"` | **180s 超时**，无 assistant 消息 | 落在不可达上游 |
| pi 指定 `nvidia/z-ai/glm-5.3-flash` | `pi -p --mode text --no-tools --model …` | 输出 `OK`，**6.36s** | 可用 |
| pi 指定 `qwen-token-plan/qwen3.8-flash` | 同上 | 输出 `OK`，**2.07s** | **最快可用** |
| pi 指定 `nvidia/qwen/qwen4-35b-a3b` | 同上 | 输出 `OK`，**9.52s** | 可用但慢 |
| pi 指定 `modelscope/deepseek-ai/DeepSeek-V4.1-Flash` | `pi -p --mode json --model …` | `stopReason=error`，content 为空 | **不可用** |
| pi 指定 `discovery-api-intern-ai-org/qwen3.8-27b` | 同上 | `stopReason=error`，content 为空 | **不可用** |
| pi 指定 `deepseek/deepseek-v4-flash` | 同上 | `stopReason=error`，content 为空 | **不可用** |
| ollama | `GET 127.0.0.1:11434/api/tags` | 连接失败 | 未运行 |

> **关键**: 上表「进程 rc=0 / `agent_settled`」**不等于出文**。pi 在上游失败时仍返回 rc=0，只在 assistant 消息里给 `stopReason=error`、`content=[]`。选型必须同时看 `stopReason` 与正文长度，不能只看退出码或耗时。

`llm_usage_log` 侧：最后一次成功是 **2026-12-10T04:40:19Z**；12-12 至 12-18 每日 `ok=0`；错误分布 `pi timeout after 90s` 1182 次、`agnes 403` 863 次。

**根因链（成立）**: `~/.pi/agent/settings.json` 的默认模型是 `agnes/agnes-3.0-flash` → 经 magpie 转发到 `apihub.agnes-ai.com` → 该主机 TCP 443 不通 → pi 每次卡到超时。而 `backend/services/llm_pi_service.py` 调用 pi 时**不下传 `--model`**（第 144–147 行 argv 中无该参数），所以永远用这个默认模型。

### 0.3 规则文件漂移（P0-2 待裁决）

工作区有未提交改动把根 `AGENTS.md` 共享规则从 **12 条压到 8 条**（删掉了「实现与验证分离」）、把 Design Skills 选型表削成一行、把 `docs/AGENTS.md` / `docs/CLAUDE.md` 改名为 `_AGENTS.gortex.md`。这三项正好对应 `RULES_ABLATION_2026-12-17.md` §7 中标注「待用户拍板」的 P1/P3/P5，而 DEV-0574 明写「规则文件零改动」。**当前既无 DEV 登记也无 owner 裁决留痕**。

同时 `AGENTS.md:3` 删掉了 `(2026-12-01, v0.8.12)`，导致 `scripts/generate_meta.py:112-114` 的正则匹配不到，`check_agents_version()` 直接返回空列表（第 415–427 行），**版本门禁静默变成空转**却仍打印「OK」。

---

## Global Constraints

- **ai_hub 红线**：不改 `backend/services/ai_hub/gateway.py::_try_order` 与 `backend/services/ai_hub/service.py::_resolve_provider`。P0-4 只动 `config/llm.yaml` 的 `pi.models` 与旁路模块 `backend/services/llm_pi_service.py`。
- **api 层行数**：`backend/api/*.py` ≤150 行；豁免清单**只许收缩**，禁止为了过门禁调大上限。P0-1 必须靠拆分解决。
- **arch 数字**：改完注册代码跑 `python3 scripts/generate_meta.py --fix`，禁止手改文档数字。
- **指令单源**：改根 `AGENTS.md` 共享块后必须跑 `python3 scripts/generate_agent_docs.py --fix`，再 `--check` 确认差异 0。
- **DEV_LOG**：每个批次收尾登记一条，编号取当前最大 +1（当前最大 `DEV-0574`）。条目超 14 条或超 120KB 时跑 `python3 ~/.ai-usage/scripts/split_devlog.py --project . --keep 14`。
- **活库只读**：除了明确标注「owner 执行」的重启/补跑任务，任何测试与脚本都不得写 `backend/hotspot.db`。
- **密钥**：任何步骤不得把 `.env` 里的值打印到终端或写入文件；探针只输出状态码与耗时。
- **no commit 约定**：本计划不包含 `git commit`；提交由 owner 决定。

## Review Focus

以下是「测试覆盖不到、但上线后最容易咬人」的点，每条已分配到具体 Task 的断言：

1. **pi 换模型后正文可能为空**——部分推理模型把内容全放 `reasoning_content`，`content` 为 `null`。pi 的 `parse_pi_jsonl_events` 只取 `type=="text"` 的段，若模型只回 reasoning，就会判成空输出。→ P0-4 必须有「正文非空」实测。
2. **`--thinking off` 与模型能力不匹配**——新模型若不支持 thinking 级别，pi 可能 rc≠0。→ P0-4 的探针要覆盖 rc 与 stderr。
3. **超时预算与真实延迟不匹配**——glm 单次 43s，若并发 2 路叠加冷启动会撞 90s 上限。→ P0-4 选型优先低延迟模型，并把超时改为可配。
4. **react-router 7 的 future flag 行为差异**——当前 vitest 已出现 `v7_startTransition` / `v7_relativeSplatPath` 警告，升级后行为变化可能在路由跳转与测试断言里暴露。→ P1-1 的 P1 预演先开 flag 跑全量。
5. **规则块压缩后复核门禁可能形同虚设**——若「实现与验证分离」被删而没人发现，后续批次会重新出现自评 PASS。→ P0-2 的裁决必须显式写明该条去留。

---

# P0 — 止血与门禁回绿

## Task P0-1: 门禁回绿（security.py 拆分 + D1/D2/D3 回归测试）

**Files:**
- Modify: `backend/api/security.py`（200 行 → ≤198 行）
- Modify: `backend/tests/test_api_layer_guard.py:45`（`"security.py": 198` 同步收缩）
- Create: `backend/services/security_entity_service.py`（承载 get_entity 的取数与异常语义）
- Create: `backend/tests/test_api_fullssweep_regressions.py`（D1/D2/D3 三条回归）
- Reference: `docs/audit/API_FULLSWEEP_2026-12-16.md` §2（D1/D2/D3 修复建议）

**Interfaces:**
- Consumes: `SecurityRepository.get_entity(entity_id) -> dict | None`
- Produces: `security_entity_service.get_entity_or_404(entity_id) -> dict`（不存在抛 `NotFoundException`，取数异常抛 `InternalException`）

- [x] **Step 1: 先复现红灯**

```bash
.venv/bin/python -m pytest backend/tests/test_api_layer_guard.py::test_api_layer_line_limit -q
# 期望：FAILED，assert 200 <= 198
```

- [x] **Step 2: 写 D2 回归测试（当前应通过，钉住语义）**

**必须注册异常处理器**：实测只 `include_router` 而不 `register_exception_handlers(app)` 时，`NotFoundException` 没有处理器，TestClient 会得到 500（误判为失败）。本轮实测加处理器后：D2 → 404、D1 → 200。

```python
# backend/tests/test_api_fullssweep_regressions.py
def _client(*routers):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.exceptions import register_exception_handlers
    app = FastAPI()
    register_exception_handlers(app)          # 缺这行会把 404 误判成 500
    for r in routers:
        app.include_router(r)
    return TestClient(app, raise_server_exceptions=False)


def test_missing_entity_returns_404_not_500(temp_db):
    from backend.api.security import router
    r = _client(router).get("/api/security/entities/nope-does-not-exist")
    assert r.status_code == 404, r.text
```

- [x] **Step 3: 把取数逻辑下沉到 service，让 api 文件回到 ≤198 行**

```python
# backend/services/security_entity_service.py
def get_entity_or_404(entity_id: str) -> dict:
    from backend.exceptions import InternalException, NotFoundException
    from backend.repository.security_repo import SecurityRepository
    try:
        row = SecurityRepository().get_entity(entity_id)
    except Exception as exc:
        raise InternalException(f"get entity failed: {exc}")
    if not row:
        raise NotFoundException(f"entity {entity_id} not found")
    return row
```

路由层改为三行：调用 service、返回 `{"ok": True, "item": row}`。**不要**把 `NotFoundException` 放进 `try` 内。

- [x] **Step 4: 写 D1 回归测试（当前应通过）**

```python
def test_cache_stats_returns_200(temp_db):
    from backend.api.cache import router
    r = _client(router).get("/api/cache/stats")
    assert r.status_code == 200, r.text
    assert "list_cache" in r.json()
```

- [x] **Step 5: 写 D3 回归测试（中文查询 + 非字符串 title）**

```python
def test_federation_search_tolerates_non_string_title(tmp_path, monkeypatch):
    from backend.services import federation_service as fs
    (tmp_path / "items").mkdir()
    (tmp_path / "items" / "x.md").write_text(
        "---\ntitle: 123\n---\n\nbody 安全\n", encoding="utf-8")
    monkeypatch.setattr(fs, "KNOWLEDGE_DIR", tmp_path)   # 模块级常量，必须 patch
    res = fs.search("安全")                               # 不得抛异常
    assert "results" in res and "total" in res
```

本轮已用等价脚本实测：`KNOWLEDGE_DIR` 指向临时目录、写入 `title: 123` 后 `search("安全")` 正常返回 `total=0`，不抛异常。

- [x] **Step 6: 同步收缩豁免上限（守卫要求“只许收缩”）**

拆分后实测行数假设为 N（例如 186），把 `_LINE_EXEMPTIONS["security.py"]` 从 198 改为 N。
注意 `test_line_exemptions_stay_valid` 要求“豁免值 > 150 且文件实测 > 150”——N 必须 >150 才可继续挂账；
若拆到 ≤150，则**删除**该条目。`_REPO_IMPORT_FREEZE["security.py"] = 1` **不动**：`_repo` 仍被 `list_entities` / `get_related` 使用，直调数保持 1。

- [x] **Step 7: 跑定向与全量**

```bash
.venv/bin/python -m pytest backend/tests/test_api_layer_guard.py \
  backend/tests/test_api_fullssweep_regressions.py -q -p no:randomly
# 期望：test_api_layer_guard 全部 passed（含 line_limit 与 line_exemptions_stay_valid）
.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider
# 期望：≥5241 passed / 5 skipped（5238 + 新增 3），0 failed
```

**验收**: `test_api_layer_line_limit` 与 `test_line_exemptions_stay_valid` 均通过；新增 3 条回归全绿；全量 0 failed。
**回滚**: `git checkout -- backend/api/security.py` 并删除新增两个文件（回到当前红灯态，不更差）。

---

## Task P0-2: 规则文件漂移处置（**需 owner 裁决，二选一**）

**背景**: 见 §0.3。这是本次计划里唯一「不能由 AI 自行决定」的任务。

## 决策卡：AGENTS.md 共享规则 12→8 条怎么处置

**选项 A：回退工作区改动，规则保持 12 条**
- 收益：与 DEV-0574「规则零改动、7 项待拍板」的结论一致；复核门禁不含歧义。
- 代价：放弃已写好的精简版；`docs/AGENTS.md` 改名也一并回退（DHS 会把 docs 下自动块当指令注入的问题重新出现）。
- 风险：低。回退即恢复已知可用状态。
- 依据：`DEV_LOG.md` DEV-0574「规则文件本身零改动」；`RULES_ABLATION_2026-12-17.md` §7 标注「待用户拍板」。

**选项 B：保留改动，补登记与裁决留痕**
- 收益：规则更短、注入成本更低；`docs/` 自动块不再被当指令加载。
- 代价：需要补一条 DEV 记录（DEV-0575）写明裁决依据，并更新 `RULES_ABLATION` 报告里「未执行」的表述，避免文档自相矛盾。
- 风险：中。「实现与验证分离」被删后，复核门禁只剩用户级 PROTOCOL §4 一处，弱模型/新会话可能不再执行。
- 依据：`RULES_ABLATION_2026-12-17.md` §7 P1/P3/P5 提案；本次实测 `generate_agent_docs --check` 仍为 OK。

**选项 C：折中——保留改名与 Design Skills 精简，恢复「实现与验证分离」一条**
- 收益：拿到两项确定收益（docs 不再被注入、规则更短），同时保住复核门禁。
- 代价：需要手工编辑共享块并跑 `--fix` 重新生成 `CLAUDE.md`，diff 比 A/B 略多。
- 风险：低。
- 依据：§0.3 实测；`docs/_AGENTS.gortex.md` 头部已写明「代理进入 docs/ 时不要当作 AGENTS 路由」。

**建议：C**，因为 A 会退回「docs 自动块被当指令注入」的已知问题，B 会删掉一条仍在用的门禁。

**Files（按选项 C 执行时）:**
- Modify: `AGENTS.md`（共享块恢复第 2 条）
- Regenerate: `CLAUDE.md`（`python3 scripts/generate_agent_docs.py --fix`）
- Create: `DEV_LOG.md` 新条目 `DEV-0575`
- Modify: `docs/audit/RULES_ABLATION_2026-12-17.md` §7 增加「已裁决」小节

- [x] **Step 1: 等 owner 回一个字母（A / B / C）**
- [x] **Step 2: 按选项执行改动**
- [x] **Step 3: 校验**

```bash
python3 scripts/generate_agent_docs.py --fix
python3 scripts/generate_agent_docs.py --check   # 期望 OK
python3 scripts/generate_meta.py --check         # 期望 OK
grep -cE "^[0-9]+\. \*\*" AGENTS.md              # 选项 C 期望 9（8 + 恢复的 1 条）
```

- [x] **Step 4: 登记 DEV-0577（按当前最大号 +1；原稿误记 0575，0575 已用于 P0-1）**（含时间/类型/关联文件/问题/思路/变更/测试/风险七项）

**验收**: `generate_agent_docs --check` 与 `generate_meta --check` 均 rc=0；`DEV_LOG.md` 出现 DEV-0575；`RULES_ABLATION` 报告不再声称「未执行」。
**回滚**: `git checkout -- AGENTS.md CLAUDE.md` 并删除 DEV-0575 段落。

---

## Task P0-3: 版本门禁空转修复

**Files:**
- Modify: `scripts/generate_meta.py:415-427`（`check_agents_version`）
- Modify: `AGENTS.md:3`（恢复 `当前状态 (YYYY-MM-DD, vX.Y.Z)` 形态）
- Create: `backend/tests/test_version_header_guard.py`

**Interfaces:**
- Produces: `check_agents_version() -> list[str]`，**头部缺版本声明时返回 1 条错误**（而不是空列表）

- [x] **Step 1: 写失败测试**

```python
def test_missing_version_header_is_an_error(gm, tmp_path, monkeypatch):
    doc = tmp_path / "AGENTS.md"
    doc.write_text("# T\n\n> **当前状态**：规则见下。\n", encoding="utf-8")
    monkeypatch.setattr(gm, "AGENTS_DOC_SOURCES", [doc])
    assert gm.check_agents_version(), "头部缺版本号必须报错，不能静默通过"
```

- [x] **Step 2: 跑测试确认它失败**

```bash
.venv/bin/python -m pytest backend/tests/test_version_header_guard.py -q
# 期望：FAILED（当前返回 []）
```

- [x] **Step 3: 改实现——匹配不到就报错**

```python
    if m is None:
        return [
            "AGENTS.md 头部缺 `当前状态 (YYYY-MM-DD, vX.Y.Z)` 声明 — "
            "该形态是版本门禁的锚点，缺失即视为门禁失效"
        ]
```

- [x] **Step 4: 恢复 AGENTS.md 头部版本号**

```markdown
> **当前状态 (2026-12-18, v0.8.12)**：现行规则核心见下；版本号与进度见 `PROGRESS.md`，历史状态 / 裁决沿革见 [`docs/AGENTS_HISTORY.md`](docs/AGENTS_HISTORY.md)。
```

- [x] **Step 5: 校验**

```bash
.venv/bin/python -m pytest backend/tests/test_version_header_guard.py -q   # 期望 1 passed
python3 scripts/generate_meta.py --check                                   # 期望 OK
```

**验收**: 新守卫测试 1 passed；`generate_meta --check` rc=0 且输出含「版本一致性校验通过」。
**回滚**: `git checkout -- scripts/generate_meta.py AGENTS.md` 并删除新测试文件。

---

## Task P0-4: pi 通道接线 `--model`（LLM 供给链核心修复）

**Files:**
- Modify: `backend/services/llm_pi_service.py:144-150`（argv 增加 `--model`）
- Modify: `config/llm.yaml:69-83`（`pi.models.score` 填实测可用模型）
- Create: `scripts/probe_llm_channels.py`（只读探针，输出状态码与耗时）
- Test: `backend/tests/test_llm_pi_accounting.py`（追加 2 条）

**Interfaces:**
- Consumes: `llm_service.config.providers["pi"].models.score`（已存在的配置读取链）
- Produces: `llm_pi_service.call(prompt)` 在配置了模型时下传 `--model <id>`；未配置时行为与现在完全一致

- [x] **Step 1: 写失败测试（argv 必须带 --model）**

```python
def test_pi_call_passes_model_when_configured(monkeypatch):
    import backend.services.llm_pi_service as svc
    captured = {}
    class FakeProc:
        returncode = 0; stdout = "OK"; stderr = ""
    def fake_run(argv, **kw):
        captured["argv"] = argv
        return FakeProc()
    monkeypatch.setattr(svc.subprocess, "run", fake_run)
    monkeypatch.setattr(svc, "_resolve_model", lambda: "modelscope/deepseek-ai/DeepSeek-V4.1-Flash")
    svc.call("ping")
    assert "--model" in captured["argv"]
```

- [x] **Step 2: 跑测试确认失败**

```bash
.venv/bin/python -m pytest backend/tests/test_llm_pi_accounting.py -q
# 期望：FAILED（argv 中无 --model）
```

- [x] **Step 3: 实现 `_resolve_model()` 与 argv 拼接**

```python
def _resolve_model() -> str:
    """pi 使用的模型：env HOTSPOT_PI_MODEL > yaml pi.models.score > 空串（保持旧行为）。"""
    env = os.environ.get("HOTSPOT_PI_MODEL", "").strip()
    if env:
        return env
    try:
        from backend.services.ai_hub import llm_service
        return (llm_service.config.providers["pi"].models.score or "").strip()
    except Exception:
        return ""


model = _resolve_model()
argv = [_BIN, "-p", "--mode", "text", "--no-tools", "--thinking", _THINKING]
if model:
    argv += ["--model", model]
argv.append(safe_prompt)
```

- [x] **Step 4: 用探针脚本实测候选模型，选「stopReason=stop 且正文非空」里最快的**

```bash
.venv/bin/python scripts/probe_llm_channels.py --pi-models \
  qwen-token-plan/qwen3.8-flash \
  nvidia/z-ai/glm-5.3-flash \
  nvidia/qwen/qwen4-35b-a3b
# 每个候选输出：rc / stopReason / 耗时 / 输出字符数 / 首 40 字
```

判定标准：**`stopReason == "stop"` 且输出字符数 > 0**，再取耗时最低者。

本轮已实测（2026-12-18）：

| 候选 | stopReason | 正文 | 耗时 |
|---|---|---|---|
| `qwen-token-plan/qwen3.8-flash` | stop | `OK` | **2.07s** |
| `nvidia/z-ai/glm-5.3-flash` | stop | `OK` | 6.36s |
| `nvidia/qwen/qwen4-35b-a3b` | stop | `OK` | 9.52s |
| `modelscope/deepseek-ai/DeepSeek-V4.1-Flash` | error | 空 | — |
| `discovery-api-intern-ai-org/qwen3.8-27b` | error | 空 | — |

**不要用「rc=0」或「agent_settled」判断成功**——上面两个 error 候选的进程退出码也是 0。

- [x] **Step 5: 把选中模型写入 `config/llm.yaml`**

```yaml
  pi:
    type: pi
    models:
      score: "qwen-token-plan/qwen3.8-flash"   # 以 Step 4 复测结果为准
      tag: ""
      ner: ""
      summary: ""
      chunk_summary: ""
    timeout_seconds: 90
```

注意 `_resolve_model()` 的读取优先级：`HOTSPOT_PI_MODEL` 环境变量 > `pi.models.score` > 空串（保持旧行为）。
`llm_pi_service` 的 argv 里 **不带** `--thinking off` 时也会走 pi 默认思考档；本仓现值为 `HOTSPOT_PI_THINKING=off`，保持不动。

**另一条路径不要漏**：`backend/services/ai_hub/pi_transport.py::run_pi_print` 已经把 `model` 透传为 `--model`（网关 chat 通道走这里）。
本轮实测该函数传 `qwen-token-plan/qwen3.8-flash` 时 **2.4s 返回 `OK`**。所以本任务实际修的是 `llm_pi_service.call`（旁路/score 通道）这一条没传模型的路径。

- [x] **Step 6: 端到端验证（不写活库）**

```bash
.venv/bin/python scripts/probe_llm_channels.py --bypass
# 期望：provider=pi ok=true，输出非空，耗时记录在案
.venv/bin/python -m pytest backend/tests/test_llm_pi_accounting.py \
  backend/tests/test_fr11_bypass_guard.py -q
# 期望：全 passed
```

**验收**: 探针 `ok=true` 且正文非空；两条测试文件全绿；`llm_usage_log` 最新一条 provider=pi 且 `ok=1`。
**回滚**: `git checkout -- backend/services/llm_pi_service.py config/llm.yaml`（回到「不下传 --model」的旧行为）。

**注意**: 不要改 `~/.pi/agent/settings.json` 的默认模型——那是用户自己的 pi 配置，改了会影响用户交互式使用。

---

## Task P0-5: 通道健康可见 + 降级状态确认（owner 签字项）

**Files:**
- Create: `scripts/probe_llm_channels.py`（P0-4 已建，本任务补 `--all` 模式）
- Reference: `scripts/register_llm_degraded.py`（**只允许 owner 执行**）

- [x] **Step 1: 补 `--all`：逐通道输出 ok / 状态码 / 耗时 / 错误类别**
- [x] **Step 2: 跑一次全通道快照并存档**

```bash
.venv/bin/python scripts/probe_llm_channels.py --all | tee /tmp/llm-channels-$(date +%F).txt
```

- [ ] **Step 3: 若仍无任何通道 7 日成功率 ≥80%，把结果交给 owner，由其决定是否执行**

```bash
# owner 亲自执行，AI 不得代签：
.venv/bin/python scripts/register_llm_degraded.py --status
# 如需注册：
# .venv/bin/python scripts/register_llm_degraded.py --reason "<实测数字>" --basis "<裁决依据>"
```

本次实测 `--status` 输出：`available=false`、`usable_providers=[]`、`registered=null`。

**验收**: 探针输出被存档；`--status` 的结论有明确归属（已注册 / 明确不注册）。
**回滚**: 本任务只新增脚本，无生产行为变更。

---

## Task P0-6: 重启与补跑（**owner 执行，涉及活库与调度器**）

- [ ] **Step 1: 重启后端**

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN        # 先确认无残留
HOTSPOT_DISABLE_SCHEDULER=1 python run.py   # 先不带调度器起，验证 health
curl -sS http://127.0.0.1:8000/api/health | head -c 400
```

- [ ] **Step 2: 确认迁移 161 自愈与 MCP registry 收敛**

```bash
# 只读 URI（绝对路径）：服务停且无 -shm 时 `sqlite3 -readonly backend/hotspot.db` 会报 unable to open database file
sqlite3 "file:$PWD/backend/hotspot.db?mode=ro" "SELECT name FROM sqlite_master WHERE name LIKE 'collection%';"
sqlite3 "file:$PWD/backend/hotspot.db?mode=ro" "SELECT COUNT(*) FROM mcp_tool_registry;"
# 期望：collection 表存在；registry 收敛到 21（重启时 seed 自动跑）
```

- [ ] **Step 3: 正常模式重启并观察一轮**

```bash
python run.py
# 等一个 tick 后：
sqlite3 "file:$PWD/backend/hotspot.db?mode=ro" \
  "SELECT job_type, status, started_at FROM job_runs ORDER BY started_at DESC LIMIT 12;"
# 期望：不再出现成批 missed；collect_all 出现新的 ok
```

- [ ] **Step 4: 确认 LLM 真实出文 + 注意力回流**

```bash
sqlite3 "file:$PWD/backend/hotspot.db?mode=ro" \
  "SELECT substr(occurred_at,1,13), provider, SUM(ok), COUNT(*) FROM llm_usage_log
   WHERE occurred_at >= strftime('%Y-%m-%dT%H:%M:%S', 'now', '-1 day') GROUP BY 1,2;"
# 期望：至少一个 provider 的 ok>0（occurred_at 为 UTC ISO 带 T；
# 勿用 date('now','-1 day')，无 T 前缀混比会把窗口放大成全量 357 条 — 复核 A28）
sqlite3 "file:$PWD/backend/hotspot.db?mode=ro" "SELECT COUNT(*) FROM attention_events;"
# 期望：> 0（A32 闭环）
```

**验收**: `/api/health` 200 且 components 全 ok；`mcp_tool_registry` = 21；新 tick 的 job_runs 无成批 missed；`llm_usage_log` 近 1 日存在 `ok>0`；`attention_events` > 0。
**回滚**: 停进程后 `git checkout` 不涉及；若调度异常，用 `HOTSPOT_DISABLE_SCHEDULER=1` 临时只读运行。

---

# P1 — 生产依赖高危清零

## Task P1-1: react-router 6 → 7.18.7 升级

**Files:**
- Modify: `frontend/package.json`（`react-router-dom: ^7.18.7`）
- Modify: `frontend/package-lock.json`（npm 生成）
- Modify: `frontend/src/main.tsx`（可选：future flags 已在 v7 转正，无需再传）

**已核实事实（本轮实测）:**
- `react-router-dom@7.18.7` 的 `dependencies` 只有 `react-router@7.18.7`，`peerDependencies` 为 `react: >=18`、`react-dom: >=18` → 与当前 React 18.3.1 兼容。
- `react-router-dom@7` 的 `dist/index.d.ts` 只有两行：`export { HydratedRouter, RouterProvider, RouterProviderProps } from 'react-router/dom'` + `export * from 'react-router'` → **所有现有具名导入（BrowserRouter/MemoryRouter/Routes/Route/Link/NavLink/Navigate/Outlet/useNavigate/useLocation/useParams/useSearchParams）仍可用**，96 处 import 不需要改。
- 本仓**未使用** data router（`createBrowserRouter` / `useLoaderData` 零命中），loader/action 破坏性变更不适用。
- 修复版本：4 条 advisory 的 fixed 分别为 7.18.0 / 7.18.0 / 7.18.3 / 7.18.3 → **7.18.7 已全部覆盖**。

- [x] **Step 1: 记录基线**

```bash
cd frontend && npx tsc --noEmit && npx vitest run 2>&1 | tail -5 && npx vite build --logLevel error
# 期望：0 错 / 931 passed / rc=0
```

- [x] **Step 2: 升级并安装**

```bash
cd frontend && npm install react-router-dom@^7.18.7 --registry=https://registry.npmjs.org
npm ls react-router-dom react-router
# 期望：两者均 7.18.7
```

- [x] **Step 3: 类型与测试回归**

```bash
cd frontend && npx tsc --noEmit
# 若有报错：逐条看是否为 v7 类型收紧（如 Navigate 的 to 只接受 string），修代码不改类型配置
cd frontend && npx vitest run 2>&1 | tail -8
# 期望：≥931 passed；若个别用例因 v7 行为差异失败，逐条判断是「测试假设过期」还是「真回归」
```

- [x] **Step 4: 构建与手工冒烟**

```bash
cd frontend && npx vite build --logLevel error
# 手工：/ 、/work 、/knowledge 、/settings 四个一级入口，以及 /action 直达
```

- [x] **Step 5: 漏洞复核**

```bash
cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org
# 期望：0 vulnerabilities
```

**验收**: `tsc` 0 错；`vitest` ≥931 passed；`vite build` rc=0；`npm audit --omit=dev` 0 条。
**回滚**: `git checkout -- frontend/package.json frontend/package-lock.json && cd frontend && npm ci`。

---

## Task P1-2: npm audit 由告警升为阻断（与 P1-1 同批）

**Files:**
- Modify: `.github/workflows/ci.yml:204-223`

- [x] **Step 1: 先确认 P1-1 已把生产漏洞清零**
- [x] **Step 2: 把 `set +e` 报告模式改为失败即退出**

```yaml
      - name: Dependency audit (npm)
        run: |
          npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org
```

- [x] **Step 3: 本地等价验证**

```bash
cd frontend && npm audit --omit=dev --audit-level=high --registry=https://registry.npmjs.org; echo "rc=$?"
# 期望：rc=0
```

**验收**: 本地命令 rc=0；workflow YAML 可被 `python3 scripts/check_ci_workflows.py` 解析通过。
**回滚**: 恢复 `set +e` 报告模式。

**注意**: 必须与 P1-1 同一 commit 落地，避免「门禁先红、修复后到」的空窗（立项文档 §5 的约束）。

---

## Task P1-3: 可选爬虫路径依赖冲突修复

**Files:**
- Modify: `backend/requirements-optional.txt`
- Reference: `docs/audit/FIRST_PRINCIPLES_DEP_DECISIONS_2026-12-16.md`

**实测冲突（`pip check`）:**

| 冲突 | 当前 | 上游声明 | 修法 |
|---|---|---|---|
| `crawl4ai` 要求 `lxml~=5.3`，装的是 6.1.1 | 6.1.1 | PyPI 上 crawl4ai 0.9.6 声明 `lxml<7,>=5.3` | 6.1.1 已满足 `<7`，**该条是本地装的是 0.9.0 的旧元数据**，升级 crawl4ai 即可消 |
| `pyopenssl 26.3.0` 要求 `cryptography<50`，装的是 50.0.0 | 26.3.0 | pyOpenSSL 26.5.1 声明 `cryptography<52,>=49` | 加 `pyOpenSSL>=26.5.1` 下限 |
| `crawl4ai` 要求 `nltk`，未安装 | 缺失 | crawl4ai 依赖里 nltk 只在 extra 中 | 若只用主抓取路径可不装；若要跑 crawl4ai 全功能，加 `nltk>=3.9.1` |

- [x] **Step 1: 确认 crawl4ai 0.9.6 的真实元数据（已实查）**

```bash
curl -sS https://pypi.org/pypi/crawl4ai/0.9.6/json | \
  python3 -c "import sys,json;print([r for r in json.load(sys.stdin)['info']['requires_dist'] if 'lxml' in r])"
# 期望：['lxml<7,>=5.3']
```

- [x] **Step 2: 在 optional 文件加下限**

```text
crawl4ai>=0.9.6
pyOpenSSL>=26.5.1
```

- [x] **Step 3: 在不影响主环境的前提下验证**

```bash
# 只做依赖解析预演，不动当前 venv：
.venv/bin/python -m pip install --dry-run -r backend/requirements-optional.txt 2>&1 | tail -5
# 期望：无 "conflicting dependencies" 报错
```

- [x] **Step 4: 确认主路径仍然 0 漏洞**

```bash
.venv/bin/python -m pip_audit -r backend/requirements.lock
# 期望：No known vulnerabilities found
```

**验收**: `pip install --dry-run` 无冲突；`pip_audit -r lock` 仍 0 漏洞；`requirements.lock` 不变。
**回滚**: `git checkout -- backend/requirements-optional.txt`。

---

# P2 — 稳定性与卫生

## Task P2-1: 修 OpsRunsPanel 测试竞态

**Files:**
- Modify: `frontend/src/components/settings/OpsRunsPanel.test.tsx:38-45`

**问题**: 测试先 `waitFor` 静态标题「任务失败面板」（数据到达前就渲染），紧接着同步断言 summary 计数；并行负载下数据未到时计数为 0，断言失败。实测：全量并行跑 1 次失败；单文件 5/5 通过；连跑 8 次全绿。

- [x] **Step 1: 复现（可选，模拟负载）**

```bash
cd frontend && npx vitest run & npx vitest run src/components/settings/OpsRunsPanel.test.tsx
wait
```

- [x] **Step 2: 把断言改为等待数据态**

```tsx
await waitFor(() => expect(screen.getByText('失败 1')).toBeInTheDocument());
expect(screen.getByText('错过 1')).toBeInTheDocument();
expect(screen.getByText('成功 128')).toBeInTheDocument();
expect(screen.getByText('僵尸 2')).toBeInTheDocument();
```

- [x] **Step 3: 连跑验证**

```bash
cd frontend && for i in $(seq 1 10); do npx vitest run src/components/settings/OpsRunsPanel.test.tsx --silent || echo "FAIL $i"; done
# 期望：10 次全绿
```

**验收**: 单文件 5 passed × 10 轮全绿；前端全量仍 931 passed。
**回滚**: `git checkout -- frontend/src/components/settings/OpsRunsPanel.test.tsx`。

---

## Task P2-2: DEV_LOG_INDEX 体量处置（**先测量，再二选一**）

**Files:**
- Modify: `DEV_LOG_INDEX.md`（若选 A）
- Modify: `~/.ai-usage/scripts/split_devlog.py`（若选 B，**仓外脚本**，改前须 owner 确认）

**现状实测（决定这个任务怎么做）**:

- `DEV_LOG_INDEX.md` = 93,768 字节 / 439 行条目，**平均 211 字节每行**。
- 脚本 `build_index()` 已做截断（标题 50 字、关联文件 60、结论 70）。**再跑一次 split 不会变小**——同样的输入、同样的截断。
- 439 行要压到 40KB，需平均 ≤91 字节/行；现有 5 列结构做不到。

⇒ 「再跑一遍 split 就达标」是伪解法。必须先决定降低哪个维度。

### 决策卡：索引体量怎么降

**选项 A：降低列集（建议）**
- 收益：只留「编号 / 时间 / 标题（截 30 字）」，按 439 行估算约 35–40KB，可达标。
- 代价：索引不再能一眼看到「关联文件」和「一句话结论」，查旧记录要多点开归档一次。
- 风险：低；改的是仓外脚本的 `build_index()`，先 `--dry-run` 对比体积再落。
- 依据：本轮实测 439 行 × 211 字节 = 92,666 字节；砍两列 + 标题减半后单行约 80–90 字节。

**选项 B：修订协议目标（40KB → 100KB）**
- 收益：保留信息密度，零功能损失；93.7KB 远低于 `DEV_LOG.md` 自身的 120KB 上限。
- 代价：改用户级母本 `~/.ai-usage/PROTOCOL.md` 并跑 `install.py` 全端生效（影响 6 个工具）。
- 风险：中；母本变更属跨端行为变更，需 owner 明确同意。
- 依据：索引是「只读查找层」，体积敏感度低于主文件。

**建议：A**。索引用途是「定位」而非「阅读全文」；编号 + 时间 + 标题足以定位到归档文件。

- [x] **Step 1: 备份并 dry-run 对比**

```bash
cp DEV_LOG_INDEX.md /tmp/DEV_LOG_INDEX.bak-$(date +%Y%m%d-%H%M)
python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 14 --dry-run
# 记录输出 index 字节数；若与当前相同，证实列宽未变
```

- [x] **Step 2（选 A）: 改 `build_index()` 列集**

```python
    rows = ["| 编号 | 时间 | 标题 |", "| --- | --- | --- |"]
    ...
        rows.append("| [{num}] | {d} | {t} |".format(
            num=num,
            d=one_line(d.group("d")) if d else "-",
            t=one_line(title, 30),
        ))
```

- [x] **Step 3: 重生成并校验**

```bash
python3 ~/.ai-usage/scripts/split_devlog.py --project . --log DEV_LOG.md --keep 14
wc -c DEV_LOG.md DEV_LOG_INDEX.md
grep -c "^## \[DEV-" DEV_LOG.md          # 期望 14
grep -cE "^\| \[DEV-" DEV_LOG_INDEX.md   # 期望 439（条目数不变）
python3 scripts/generate_meta.py --check # 期望 OK
```

**验收**: 索引字节数下降且条目数仍 439；`DEV_LOG.md` 仍 14 条；`generate_meta --check` rc=0。
**回滚**: 用 Step 1 备份覆盖 `DEV_LOG_INDEX.md`；若已改仓外脚本，`git` 不覆盖它，需手动还原备份。

**注意**: 工作区有未提交的 DEV-0573/0574。执行前先确认两条已定稿，否则拆分会把它们切进归档。若选 B，必须 owner 亲自确认后再跑 `install.py`。

---

## Task P2-3: 修正陈旧文档引用

**Files:**
- Modify: `docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md:5`（活引用）
- 其余 15 处（`DEV_LOG.md`、`DEV_LOG_INDEX.md`、归档、`CLAUDE.md` 历史说明）**不改**——它们是历史记录，改了反而失真。

- [x] **Step 1: 逐条判定「活引用 vs 历史记录」**

```bash
rg -n "docs/AGENTS\.md|docs/CLAUDE\.md" --glob '!node_modules' --glob '!.git'
# 已知 16 处；仅 docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md 是指向性引用
```

- [x] **Step 2: 改活引用并复核**

```bash
rg -n "docs/AGENTS\.md" docs/audit/*.md
# 期望：0 命中（活文档中）
```

**验收**: `docs/audit/` 下不再有指向旧路径的活引用；历史文件保持原样。
**回滚**: `git checkout -- docs/audit/FIRST_PRINCIPLES_DEEP_READ_2026-12-15.md`。

---

## Task P2-4: 清理 .mimosa 历史基线（非仓库改动）

**现状**: `.mimosa/hook-state` 占 378MB，13 个 baseline 目录，其中 3 份含 `.env` 明文副本；`.*/ ` 规则已让它不进 git，但仍是磁盘上的密钥副本。

- [x] **Step 1: 先确认不会误删当前会话状态**

```bash
ls -la .mimosa/hook-state | head -20
du -sh .mimosa/hook-state
```

- [x] **Step 2: 只删 7 天前的 baseline（保留当前会话）**

```bash
find .mimosa/hook-state -maxdepth 1 -name "*.baseline" -mtime +7 -print | head -20
# 确认列表后，再逐条删除；不要用通配一次删光
```

- [x] **Step 3: 复核**

```bash
du -sh .mimosa/hook-state
gitleaks dir .mimosa --no-banner --redact 2>&1 | tail -3
```

**验收**: 目录体积显著下降；当前会话仍可正常工作；`git status` 无新增未跟踪文件。
**回滚**: 无（删除的是历史缓存，不影响仓库）。

---

# 执行顺序与依赖

```
P0-1 (门禁回绿) ──┬─→ P0-3 (版本守卫) ──→ P0-4 (pi 接线) ──→ P0-5 (探针/降级) ──→ P0-6 (重启补跑, owner)
P0-2 (owner 裁决) ┘

P1-1 (react-router 升级) ──→ P1-2 (audit 升阻断)
P1-3 (可选依赖) 可与 P1-1 并行

P2-1 / P2-2 / P2-3 / P2-4 可在 P0 完成后任意并行
```

**批次收尾（每个 Task 完成后）**:

```bash
.venv/bin/ruff check backend/ scripts/
python3 scripts/generate_meta.py --check
python3 scripts/generate_agent_docs.py --check
.venv/bin/python -m pytest backend/tests/ -q -p no:cacheprovider     # 全量，约 10 分钟
cd frontend && npx tsc --noEmit && npx vitest run && npx vite build --logLevel error
```

**独立复核**: 每批收尾派一个无上下文只读 reviewer，产出 `reviews/B-<批次>.md`，结论只用「成立 / 不成立 / 无法判定」。

---

# 验收总表

| Task | 可数断言 | 当前值 | 目标值 |
|---|---|---|---|
| P0-1 | `test_api_layer_line_limit` + 新增回归 | 1 failed / 30 passed | 全 passed，全量 ≥5241 passed |
| P0-2 | owner 裁决 + `generate_agent_docs --check` | 无裁决 | 裁决落 DEV-0577（原稿误记 0575），check rc=0 |
| P0-3 | 头部缺版本时守卫报错 | 静默返回 [] | 返回 1 条错误 |
| P0-4 | pi 探针 `ok=true` 且正文非空 | `pi timeout` 1182 次 | ok=1，耗时 <30s |
| P0-5 | 全通道快照存档 | 无 | 文件存在，结论有归属 |
| P0-6 | 新 tick 无成批 missed；llm ok>0 | 12+ missed；ok=0 | 0 成批 missed；ok>0 |
| P1-1 | `npm audit --omit=dev` high+ 条数 | 2 | 0 |
| P1-2 | CI audit 步骤 rc | 告警放行 | 失败即阻断 |
| P1-3 | `pip check` 冲突数 | 3 | 0（或明确豁免并写理由） |
| P2-1 | OpsRunsPanel 连跑 10 轮 | 负载下偶发 1 败 | 10/10 绿 |
| P2-2 | `DEV_LOG_INDEX.md` 体积 | 93,768 B | <40KB 或明确裁决放宽 |
| P2-3 | `docs/audit/` 旧路径活引用 | 1 | 0 |
| P2-4 | `.mimosa/hook-state` 体积 | 378MB | 显著下降 |

---

# 执行结果（2026-12-18 收尾实测，逐项对应上表）

| Task | 收尾实测 | 状态 |
|---|---|---|
| P0-1 | 3 个 5xx 已修；`security.py` 拆分 `security_entity_service.py` 后 192 行，豁免 198→192；`test_api_fullssweep_regressions.py` 3 passed；`test_route_smoke.py` 7 passed；`test_feature_gates.py` 49 passed；`test_api_layer_guard.py` 4 passed（复核 A6 回改后） | 完成 |
| P0-2 | owner 选 C（`docs/audit/RULES_ABLATION_2026-12-17.md` §7.1）；共享块 9 条；`generate_agent_docs.py --check` rc=0；登记 DEV-0577（原稿写的 0575 已被 P0-1 占用） | 完成 |
| P0-3 | `check_agents_version` 缺头返回错误；`test_version_header_guard.py` 钉住；AGENTS.md 头部恢复 2026-12-18；`generate_meta.py --check` OK | 完成 |
| P0-4 | `_resolve_model()` + `--model` 接线；`config/llm.yaml` pi.models.score = `qwen-token-plan/qwen3.8-flash`；探针实测 OK 1.27s/1.24s（stopReason=stop，正文非空） | 完成 |
| P0-5 | `probe_llm_channels.py --all` 快照存档 `docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-18.md`（2/3 可用）；`register_llm_degraded.py --status` → `available=false / usable_providers=[] / registered=null`，**注册与否待 owner 签字** | 部分（Step 3 待 owner） |
| P0-6 | 8000 端口无监听；活库 migration 161 已应用、mcp_registry=21（曾自愈）；`llm_usage_log` 24h（UTC ISO 口径，2026-12-19 00:05 查询）0 ok / 91、`attention_events` 0 行 | **待 owner 执行** |
| P1-1 | 已由 `de2edb9c` 提交；`npm audit --omit=dev --audit-level=high` → 0 vulnerabilities | 完成 |
| P1-2 | `de2edb9c` 阻断已落地；`ci.yml` 追加 full-tree report-only 与 optional 路径审计（同批提交） | 完成 |
| P1-3 | `requirements-optional.txt` 加 `crawl4ai>=0.9.6` + `pyOpenSSL>=26.5.1`；dry-run 无冲突；`pip-audit -r requirements.lock` 0 漏洞；`pip check` 3 条旧元数据冲突按计划「不动 venv」豁免 | 完成（带豁免） |
| P2-1 | OpsRunsPanel 连跑 10 轮 → 10/10 绿（每轮 5 passed） | 完成 |
| P2-2 | `DEV_LOG_INDEX.md` 94,373 → 35,664 B（446 条，三列：编号/时间/标题；DEV-0581 后） | 完成 |
| P2-3 | 活引用改指根 `AGENTS.md` | 完成 |
| P2-4 | `.mimosa/hook-state` 378M → 5.1M（删 13 个 7 天前 baseline，保留当前会话） | 完成 |

**独立复核**：一轮 `reviews/B-P0P1P2-2026-12-18.md`（无上下文只读 reviewer，不成立 8 项）→ 回改 DEV-0581 → 二轮 `reviews/B-P0P1P2-2026-12-19-r2.md`（A6/A28/A29/A34/A35 转成立；A12/A14/A32 仍属 owner 待办；文档漂移已修）。

---

# 本轮未纳入（需另行决策）

| 项 | 原因 |
|---|---|
| Vite 8 / Vitest 5 / jsdom 31 升级 | dev-only 漏洞，但属大版本链式升级，风险与工作量都高于 react-router；建议 P1-1 落地稳定后单独立项 |
| `mcp` 1.x → 2.x | `fastapi-mcp 0.4` 依赖 `mcp>=1.12`，2.x 改了 Server 构造签名；升级需同步改 `fastapi-mcp`，属另一条链 |
| `fastapi 0.141 → 0.168` | 跨 27 个小版本，需单独跑兼容性回归，不塞进本批 |
| 私有 pi 认证（`~/.pi/agent/auth.json` 为空） | 属 owner 个人配置；本计划改用 magpie 托管模型绕开，不改用户 pi 认证 |
| 12-27 试用到期硬线相关（license 激活走查） | 属发布批次，不在本次修复范围 |
