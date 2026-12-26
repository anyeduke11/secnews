# DEV-0598 独立只读复核（B-healthfix-2026-12-25）

**总判：成立**

复核方式：仅检查当前工作树原文与 diff，并运行只读检查、定向 pytest、ruff 与门禁脚本；除新建本报告外，未修改任何已有文件或 git 状态。工作树同时包含多个未提交批次，结论以当前仓库快照为准。

## C1–C6 断言表

| 编号 | 断言 | 结论 | 复现命令 | 实际输出摘要 |
|---|---|---|---|---|
| C1 | `backend/agent_engine/supervisor.py` 的 `_env()` 默认不向子进程注入 `HOTSPOT_API_TOKEN`（仅 `os.environ` 的 `AGENT_ENGINE_INJECT_BACKEND_TOKEN == "1"` 时才注入 `resolve_api_token()`）；`backend/tests/test_b4_auth_default.py` 的测试已与该契约一致（默认缺省 + opt-in 注入两段断言都成立），该测试实跑通过。 | 成立 | `rg -n -e "def _env" -e "AGENT_ENGINE_INJECT_BACKEND_TOKEN" -e "HOTSPOT_API_TOKEN" backend/agent_engine/supervisor.py backend/tests/test_b4_auth_default.py`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider backend/tests/test_b4_auth_default.py::TestEngineCredentialChain -q --tb=short`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider backend/tests/test_b4_auth_default.py::TestEngineCredentialChain::test_supervisor_env_injects_resolved_token_only_when_opted_in -q --tb=short` | `supervisor.py:51-55` 只复制白名单与 `AGENT_ENGINE_*`，不含 `HOTSPOT_API_TOKEN`；`supervisor.py:83-84` 仅在 opt-in 为 `"1"` 时写入 `resolve_api_token()`。测试在 `test_b4_auth_default.py:318-334` 明确断言默认缺省、opt-in 后为 `sup-tok`。凭证链类 `2 passed in 0.78s`；精确 opt-in 用例 `1 passed in 0.61s`。 |
| C2 | `backend/services/ai_hub/gateway.py` 的 `_call_pi_print` 只是委托 `backend/services/ai_hub/outbound.py::call_pi_print`；pi 出站仍做 prepare（脱敏/RED 拒发）→ 编译 prompt → `run_pi_print` → 审计 → rehydrate；失败仍先 `record_result(ok=False)` 再 raise；prepare 的 `PiOutboundBlocked` 仍在 spawn 前上抛；chat 分支仍序列化 messages；`--no-tools` 默认仍在 `pi_transport.run_pi_print`。相关测试（`test_ai_hub_pi_fallback_outbound.py` / `test_pi_transport.py` / `test_outbound_contract.py`）实跑通过。 | 成立 | `rg -n -e "def _call_pi_print" -e "def call_pi_print" -e "run_pi_print" -e "serialize_messages" -e "PiOutboundBlocked" -e "record_result" -e "rehydrate" -e "no_tools" backend/services/ai_hub/gateway.py backend/services/ai_hub/outbound.py backend/services/ai_hub/pi_transport.py`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider backend/tests/test_ai_hub_pi_fallback_outbound.py backend/tests/test_pi_transport.py backend/tests/test_outbound_contract.py -q --tb=short`<br>失败审计探针：见附录 R2。 | `gateway.py:1149-1164` 仅动态导入并转发 `outbound.call_pi_print`，chat 分支 `1142-1146` 传 `messages=`，由 `outbound.py:131-133` 默认调用 `serialize_messages_to_prompt`。`outbound.py:125-143` 顺序为 prepare → 编译 → `asyncio.to_thread(run_pi_print, ...)` → 审计 → rehydrate；除 prepare 内已自行审计并上抛的阻断外，try 内异常先 `record_result(ok=False)` 再 raise。`PiOutboundBlocked` 在进入 try 前触发；测试的 credential 拒绝用例断言 spawn 计数为 0。`pi_transport.py:54-67` 默认 `no_tools=True` 并加 `--no-tools`。三文件 `32 passed in 0.51s`；失败探针输出 `RuntimeError:probe-boom`、`audit_records=1`、`last_ok=False`、`last_error=RuntimeError`。 |
| C3 | `backend/services/ai_hub/gateway.py` 行数 ≤ 1375（守卫基数）；`backend/scheduler/jobs/maintenance.py` 行数 ≤ 1599；`backend/tests/test_large_file_guard.py` 全绿（3 个用例）。 | 成立 | `wc -l backend/services/ai_hub/gateway.py backend/scheduler/jobs/maintenance.py`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider backend/tests/test_large_file_guard.py -q --tb=short` | 行数为 `1370` 与 `1596`（`splitlines()` 复算同为 1370 / 1596），分别低于 1375 / 1599 上限；守卫测试 `3 passed in 0.52s`。 |
| C4 | `backend/tests/test_security_graph.py` 的本地 `temp_db` fixture 在切换 `config.db_path` 之后、`db.init_db()` 之前调用了 `db.close_db()`；可复现其根因（线程本地缓存连接不关会串到旧库）。全文件 `test_security_graph.py` 实跑通过。 | 成立 | `sed -n '16,25p' backend/tests/test_security_graph.py`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider backend/tests/test_security_graph.py -q --tb=short`<br>根因探针：见附录 R1。 | fixture 第 19 行切 `config.db_path`，第 21 行 `db.close_db()`，第 22 行 `db.init_db()`；`db.py:46,84-86` 证实连接缓存在 `threading.local`。完整文件 `10 passed in 0.86s`。R1 输出：不关闭时 `True old.db OLD_DB_ROW False`（复用旧连接、仍读旧库、新库未创建）；关闭后 `False new.db True`。 |
| C5 | 质量门：对这 5 个文件跑 `.venv/bin/python -m ruff check` 通过；`scripts/generate_meta.py --check` 通过；`scripts/generate_agent_docs.py --check` 通过。 | 成立 | `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m ruff check --no-cache backend/tests/test_b4_auth_default.py backend/services/ai_hub/gateway.py backend/services/ai_hub/outbound.py backend/tests/test_security_graph.py backend/scheduler/jobs/maintenance.py`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/generate_meta.py --check`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/generate_agent_docs.py --check` | ruff：`All checks passed!`。generate_meta：`OK: ARCHITECTURE.md matches code`，计数 `jobs 58 / collectors 19 / routers 85 / services 158 / core_routers 79 / migrations 169 / mcp_tools 21`，并报告文档与版本一致性通过。generate_agent_docs：`OK: AGENTS.md 与 CLAUDE.md 共享规则块一致`。另复跑 `check_prose_numbers.py --check`：`OK: README/PROJECT prose 数字与代码一致`。 |
| C6 | `DEV_LOG.md` 顶部存在 `[DEV-0598]` 条目且描述与上面实际改动相符；`DEV_LOG.md` 现为 14 条、`DEV_LOG_INDEX.md` 含 `DEV-0598` 行；`docs/devlog/archive-DEV-0584_DEV-0584.md` 存在。全量后端 pytest 报告为 5415 passed / 5 skipped（可抽验或重跑，非必须全量）。 | 成立 | `rg -n '^## \[DEV-[0-9]{4}\]' DEV_LOG.md`<br>`rg -n 'DEV-0598' DEV_LOG_INDEX.md`<br>`stat -f '%N %z bytes' docs/devlog/archive-DEV-0584_DEV-0584.md`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider backend/tests/test_large_file_guard.py backend/tests/test_knowledge_intake_job_metrics.py backend/tests/test_intel_extraction_job_metrics.py backend/tests/test_b4_auth_default.py backend/tests/test_agent_engine_env_allowlist.py backend/tests/test_ai_hub_pi_fallback_outbound.py backend/tests/test_pi_transport.py backend/tests/test_outbound_contract.py -q --tb=short`<br>`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider backend/tests/ --collect-only -q` | `DEV_LOG.md:7` 为首条 `[DEV-0598]`，标题与正文所述 4 项改动（测试对齐、gateway 瘦身/委托、temp_db 关连接、maintenance 行数回压）与当前源码一致；条目标题计数 `14`。`DEV_LOG_INDEX.md:10` 含 `[DEV-0598]`。归档文件存在（`2286 bytes`）且含 `[DEV-0584]`。DEV_LOG 所列 8 文件抽验精确得到 `71 passed in 13.60s`；全集收集 `5420 tests collected`，与 `5415 + 5` 及 DEV_LOG 的 `434 + 4986` 总量一致。未独立全量复跑 491s 套件（任务允许抽验）。 |

## 阻断项

无。

## 非阻断备注

- C6 的全量 `5415 passed / 5 skipped` 未端到端重跑；已用全集收集数 `5420` 与 DEV_LOG 所列 8 文件 `71 passed` 做交叉抽验，均精确一致。
- `backend/tests/test_security_graph.py` 当前实有 10 个测试，整文件实跑为 `10 passed`；DEV_LOG 的“修后 11 passed”应包含了已删除的临时红绿探针，不能按当前文件原样复现为 11，但不影响 C4 结论。
- C2 的 prepare 阻断路径在 `prepare_messages()` 内先调用 `_audit(ok=False)`，随后直接抛 `PiOutboundBlocked`，不走外层 `record_result()`；进入 try 后的失败才走 `record_result(ok=False)`。二者都保证失败先留审计再上抛。
- `outbound.call_pi_print` 成功路径在 `rehydrate_text()` 之前先写 `ok=True` 审计；若 rehydrate 自身异常，会再写一条 `ok=False`。这是现有编排的边界性质，不影响本次断言。
- 工作树中 `maintenance.py` 和 `test_b4_auth_default.py` 同时含其他未提交批次的改动，无法仅靠 `git diff HEAD` 隔离 DEV-0598 的纯 docstring/测试 hunk；当前终态行数、测试与门禁均吻合。

## 复现脚本

### R1：C4 线程本地缓存连接串旧库

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python - 2>/dev/null <<'PY'
import os, tempfile
from pathlib import Path
with tempfile.TemporaryDirectory(prefix='reviewer-c4-') as td:
    root = Path(td)
    os.environ['HOTSPOT_DB_PATH'] = str(root / 'bootstrap.db')
    os.environ['HOTSPOT_WARM_DB_PATH'] = str(root / 'warm.db')
    os.environ['HOTSPOT_COLD_DB_PATH'] = str(root / 'cold.db')
    from backend.config import config
    from backend.repository import db
    config.warm_db_path = config.cold_db_path = None
    old, new = root / 'old.db', root / 'new.db'
    config.db_path = old
    db.init_db()
    conn = db.get_connection()
    conn.execute('CREATE TABLE reviewer_probe (v TEXT)')
    conn.execute("INSERT INTO reviewer_probe VALUES ('OLD_DB_ROW')")
    config.db_path = new
    db.init_db()
    print('without_close:', db.get_connection() is conn,
          Path(conn.execute('PRAGMA database_list').fetchone()[2]).name,
          conn.execute('SELECT v FROM reviewer_probe').fetchone()[0], new.exists())
    db.close_db(); db.init_db()
    fresh = db.get_connection()
    print('with_close:', fresh is conn,
          Path(fresh.execute('PRAGMA database_list').fetchone()[2]).name, new.exists())
PY
```

实测输出：

```text
without_close: True old.db OLD_DB_ROW False
with_close: False new.db True
```

### R2：C2 失败先审计 `ok=False` 再上抛

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python - <<'PY'
import asyncio, json, os, tempfile
from pathlib import Path
with tempfile.TemporaryDirectory(prefix='reviewer-c2-') as td:
    audit = Path(td) / 'audit.jsonl'
    os.environ['AGENT_ENGINE_AUDIT_LOG'] = str(audit)
    from backend.services.ai_hub import outbound as hub_outbound
    from backend.services.ai_hub import pi_transport
    from backend.services.ai_hub.gateway import LLMService
    hub_outbound.profile_tlp_preference = lambda *a, **k: None
    def fail(*args, **kwargs):
        raise RuntimeError('probe-boom')
    pi_transport.run_pi_print = fail
    try:
        asyncio.run(LLMService()._call_pi_print('safe prompt', '', 1))
    except Exception as exc:
        print('raised =', f'{type(exc).__name__}:{exc}')
    rec = json.loads(audit.read_text(encoding='utf-8').splitlines()[-1])
    print('last_ok =', rec['ok'])
    print('last_error =', rec['error'])
PY
```

实测输出：

```text
raised = RuntimeError:probe-boom
last_ok = False
last_error = RuntimeError
```
