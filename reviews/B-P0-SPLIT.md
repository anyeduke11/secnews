# F5 独立复核报告 — B-P0-SPLIT（commit `4b7a07b7`）

> 复核员：无上下文、只读。仅依据仓库文件原文 + 自行复算；不采纳 commit message / DEV_LOG 结论作为「成立」依据。
> 唯一写入：本文件。临时探针 `backend/_probe_x.py` 已按 A2 要求创建并删除（见 §2-A2）。

## §0 复核环境

- 复核对象 commit：`4b7a07b7fe860de21b710e9e09b49316e568449b`（= HEAD；父 `f1377245`）
- Python：`/Users/duke/Documents/hotspot/.venv/bin/python3` → **Python 3.14.6**
- 环境变量 `HOTSPOT_TEST_UNGUARDED`：**未设**（离线守卫生效）
- 实跑耗时：全量 pytest `backend/tests/` = **741.50s**；守卫子集若干秒/十余秒
- 工作树复核前/后 `git status --short` 一致（仅 3 个既有未跟踪文件，无探针残留）

## §1 逐条判定表

| 编号 | 声称 | 复算方式 | 实际输出要点 | 结论 |
|------|------|----------|--------------|------|
| A1 | 新建 `test_large_file_guard.py`，阈值 800，三条断言 | 读文件 | `MAX_LINES = 800`；3 个用例：`test_no_unregistered_large_file` / `test_registered_large_file_does_not_grow` / `test_baseline_entries_still_exist_and_large`，语义与三条声称一一对应 | **成立** |
| A2 | 注入 801 行文件应使守卫变红 | 造 `backend/_probe_x.py` 801 行 → 跑守卫 → 删除 → 复跑 | 注入后 `1 failed`（`test_no_unregistered_large_file`: `{'backend/_probe_x.py': 801}`）；删除后 `3 passed`；`git status` 无 `_probe` 残留 | **成立** |
| A3 | 登记 5 个存量巨型文件（1599/1578/1043/837/817） | `wc -l` 五文件 + 读基线 | 实测 1599/1578/1043/837/817，与 `LARGE_FILE_BASELINE` 登记值逐项相等（另登记 gateway 1375） | **成立** |
| B1 | `prompts.py`(1019) → `prompts/` 包 8 文件，原文件删除 | `git show ^:…prompts.py` splitlines + `ls` | 原 `1019` 行；新包 8 个 `.py`（`__init__`,`_scoring`,`advisors`,`cve_brief`,`daily_intel`,`deep_read`,`inspection`,`knowledge_publish`），最大 251；`prompts.py` 已不存在 | **成立** |
| B2 | `__init__` 显式 re-export **47** 名（含私有），既有 import 仍可用 | AST 抽 `from …prompts import` 全仓引用 + `hasattr` 校验 + 对比新旧 `__all__` | 功能面全成立：全仓 21 个被 import 名 **全部**可解析（含私有 `_FRAMEWORKS`/`_GENERAL_PROFILE`/`_build_deep_read_prompt`/`_make_cache_key`）；新旧 `__all__` 均 31 且完全相等；消费方模块 import 冒烟 OK。**但「47 名」数字失实**：原/新实际定义并 re-export 的名字 = **39**（`__all__` 31） | **不成立**（数字 47≠39；功能面成立） |
| B3 | 零行为变更，提示词文本逐字节相同 | 自写 AST：`git show ^:…prompts.py` 的字符串常量多重集 vs 8 文件并集 | **非 docstring 常量完全一致**（692 次 / 343 distinct，两侧 `old-new`、`new-old` 皆为空）；含 docstring 的全量差异 = 1 条旧模块 docstring + 8 条新模块 docstring，别无他项 | **成立** |
| C1 | `maintenance_service.py`(877) → 55 行薄门面 + `maintenance/` 包（db_health/retention/telemetry/dedup） | `wc -l` + `git show ^` splitlines | 现门面 **55** 行；原文件 splitlines = **877**（wc -l 876 因无尾换行，门禁口径用 splitlines，877 正确）；子包 5 文件，最大 295（retention） | **成立** |
| C2 | 保留门面因 `count_services()` 按 `services/*.py` 顶层计数=149 | 读 `generate_meta.py:176` + 实跑 `--check` | `count_services()` = `len(glob("*.py"))-1`；实跑 `generate_meta.py --check` → `services=149` 且 **exit 0**（jobs56/collectors19/routers81/core_routers71/migrations150/mcp_tools21 全 OK） | **成立** |
| C3 | `test_repo_write_guard.py` 的 `_EXEMPT_TABLES`/`_DYNAMIC_SQL_FILES` 按新宿主更新 | 读 diff + 读源码定位 SQL + 跑 pytest | 宿主改为真实新位置：`retention.py` 确有 `DELETE FROM export_cache` / `INSERT INTO quality_check_logs_archive` 与 `{sh}/{table}/{qcl}` 动态 DELETE；`dedup.py` 有 `{ki}`；`db_health.py` 有 FTS5 `INSERT INTO {qschema}.{qtable}`；门面纯赋值无 SQL。豁免**表集合未扩张**（仅宿主路径重指）。`pytest test_repo_write_guard.py + test_large_file_guard.py` = 7 passed | **成立**（真实宿主搬迁，非放宽） |
| C4 | `TELEMETRY_RETENTION_PATH` 深度 parents[2]→[3] 仍指仓库根 | 实算 `.resolve().parents[3]` + 运行时取值 | `parents[3]` = `/Users/duke/Documents/hotspot` = 仓库根；运行时 `TELEMETRY_RETENTION_PATH` = `/Users/duke/Documents/hotspot/scripts/retention.json`，文件存在 | **成立** |
| D1 | gateway.py 未拆；1375 行中 **1187** 行为单个 `LLMService`，含 `_try_order`/`resolve_provider_for_task` | `git diff ^..commit -- gateway.py` + AST 类跨度 | `git diff` **0 行**（未改）；`LLMService` AST 跨度 188–1371 = **1184 行**（35 方法），`_try_order`/`resolve_provider_for_task` 均在。1187 = 计到第 1374 行（含 2 空行 + 1 注释）之差 3 行 | **成立**（核心成立；数字 1187 应为 1184） |
| E1 | 全量 pytest 4953 passed / 5 skipped / 0 failed | 实跑 `.venv/bin/python3 -m pytest backend/tests/ -q` | **4953 passed, 5 skipped in 741.50s, exit 0**，0 failed | **成立** |

## §2 复算证据（真实命令 / 输出片段）

### A2（负例可失败 + 已删证）
```
$ python3 -c "open('backend/_probe_x.py','w').write(''.join(f'X{i}=1\n' for i in range(801)))"
$ wc -l backend/_probe_x.py   → 801
$ pytest backend/tests/test_large_file_guard.py -q
FAILED …::test_no_unregistered_large_file - AssertionError: 以下文件超过 800 行且未登记: {'backend/_probe_x.py': 801}; …
1 failed, 2 passed
# 删除后：
$ ls backend/_probe_x.py  → No such file or directory
$ git status --short | grep _probe  → (无输出)
$ pytest backend/tests/test_large_file_guard.py -q  → 3 passed
```

### A3
```
$ wc -l backend/scheduler/jobs/maintenance.py backend/repository/hotspot_repo.py \
        backend/collectors/fetchers.py backend/repository/db.py backend/repository/knowledge_repo.py
1599 / 1578 / 1043 / 837 / 817    （与基线登记逐项相等）
```

### B2（功能成立，数字失实）
```
全仓 `from backend.services.ai_hub.prompts import …` 去重后 = 21 个名字；
hasattr(package, name) → MISSING=[]（全部可解析，含 4 个私有名）
原 prompts.py __all__ = 31；新包 __all__ = 31；old-only=[] extra=[]
原/新「顶层定义的名称」= 39 == 39，集合完全相同（old-only=[] new-only=[]）
→ 「47 名」实为 39（或 __all__ 口径 31），47 无复算依据
```

### B3（非 docstring 常量逐字节一致）
```
old non-doc occurrences=692 distinct=343 ; new non-doc=692 distinct=343
only-in-OLD = (空) ; only-in-NEW = (空)   → 提示词文本完全一致
全量(含 docstring)差异 = 旧 1 条模块 docstring + 新 8 条模块 docstring，无其他差异
```

### C2
```
$ generate_meta.py --check
OK: ARCHITECTURE.md matches code ({"jobs":56,"collectors":19,"routers":81,"services":149,
    "core_routers":71,"migrations":150,"mcp_tools":21})   EXIT=0
```

### C4
```
Path("backend/services/maintenance/telemetry.py").resolve().parents[3]
  = /Users/duke/Documents/hotspot   (== 仓库根)
运行时 TELEMETRY_RETENTION_PATH == /Users/duke/Documents/hotspot/scripts/retention.json (存在)
```

### D1
```
$ git diff 4b7a07b7^..4b7a07b7 -- backend/services/ai_hub/gateway.py | wc -l  → 0
AST: class LLMService lines 188-1371 = 1184 lines, 35 methods; _try_order=True; resolve_provider_for_task=True
```

### E1
```
$ .venv/bin/python3 -m pytest backend/tests/ -q -p no:cacheprovider
4953 passed, 5 skipped in 741.50s (0:12:21)   exit 0
```

## §3 需回改项清单（数字失实，本仓重点）

1. `DEV_LOG.md:17` — 现状「`__init__` 显式 re-export **47** 个名（含私有名）」；**应改为 39**（或注明「`__all__` 31；含私有共 39 个顶层名」）。
2. `docs/CHANGELOG.md:12` — 现状「`__init__.py` 显式 re-export **47** 个名字（含私有名）」；**应改为 39**。
3. `DEV_LOG.md:24` — 现状「1375 行中 **1187 行**是单个类 `LLMService`」；**应改为 1184**（AST 188–1371）。
4. `docs/CHANGELOG.md:19` — 现状「**1187 行**为单个 `LLMService` 类」；**应改为 1184**。

> 上述均为**文档数字**回改，不影响代码行为与测试结果。其余声称（877 行、27 名、5 个存量文件、prompts 1019→8 文件、零行为变更、services=149、pytest 4953/5/0）经本复核均与实算一致。

## §4 总体结论（F5 程序门禁）

**F5 门禁：成立（有 2 类文档数字需回改后即可收口）。**

- 代码层：B1/B3/C1/C2/C3/C4/D1 全部经独立复算成立——拆分是纯物理搬迁、零提示词文本变更、计数门（services=149）保住、守卫拦截（A1/A2/A3）可失败且现已复绿；gateway.py 确认零改动，红线方法原位。
- 测试：实跑 4953 passed / 5 skipped / 0 failed（741.50s），与声称一致。
- 唯一未通过项：**B2 的「47 名」数字失实**（实 39），并附带 D1「1187」应为 1184。二者均属登记数字偏差，非功能缺陷；按 Rule 12 fail-loud 与「数字失实须回改」先例，应回改 DEV_LOG 与 CHANGELOG 后归档。
