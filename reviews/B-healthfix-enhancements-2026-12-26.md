# 独立只读复核：healthfix-enhancements 开发需求说明书

- 复核对象：`docs/superpowers/specs/2026-12-26-healthfix-enhancements-requirements.md`
- 复核时间：2026-12-26
- 复核方式：只读检查目标文档、当前工作树、源码、既有复核记录，并实跑只读命令与定向测试；除新建本报告外，未修改任何既有文件，未执行 `git add` / `git commit`。
- 基线：`HEAD f3b09b6c` 加当前并行脏工作树。复核期间工作树仍在变化，因此快照型计数以复核时实际输出为准。

## 总判（R2）

**成立**

- **剩余阻断项：0**
- R1 曾列 4 个阻断项；R2 复验确认 B1–B4 均已闭合，8 项非阻断建议均已采纳或核实。
- 以下“逐项核验 / 阻断项 / 非阻断备注”保留为 R1 原始记录，用于追溯；最终结论以本节及文末“R2 复核”为准。

## 逐项核验

| 核验项 | 结论 | 实测依据 |
|---|---|---|
| 4 个巨型文件行数、上限、距 800 行差值与合计 4023 行 | 成立 | `hotspot_repo.py=1555/cap 1578`、`fetchers.py=817/cap 818`、`db.py=834/cap 837`、`knowledge_repo.py=817/cap 817`，合计 4023；`splitlines()` 与 `wc -l` 一致。 |
| 4 个守卫测试文件共 65 passed（1 + 13 + 48 + 3） | 成立 | 定向实跑 `65 passed in 3.51s`；逐文件收集分别为 `1 / 13 / 48 / 3`。 |
| `DEV_LOG.md` 为 14 条完整记录，当前最大编号 `DEV-0600` | 成立 | `rg -c '^## \[DEV-' DEV_LOG.md` 输出 `14`；首条为 `DEV-0600`，体积 65,291 字节。 |
| `5430 passed / 5 skipped` 明确标为历史实测而非本轮重跑 | 成立 | 文档第 42 行明确写“历史实测：DEV-0600 记录的 2026-12-25 终态，本轮未重跑”，未冒充本轮结果。 |
| 文档所写“112 项未提交变更 / 5435 collected”可按当前树复现 | 无法判定 | 复核开始即已变为 113 项（含目标文档）与 `5436 tests collected`；至 08:38 因并行改动变为 116 项（不含目标文档 115）与 `5444 tests collected`。这证明文档的隔离基线诉求成立，但该快照数字已不可独立复现。 |
| ER-02 现有凭据函数为 4 文件 / 8 函数，新增后为 5 文件 / 9 函数 | 成立 | 现有集合为 `gateway_calls.py` 3 + `image_service.py` 2 + `service.py` 2 + `pool.py` 1；`gateway_stream.py::_iter_http_chat_stream` 确实未被当前扫描器识别，加入后为 5 文件 / 9 函数。 |
| 当前 AI Hub 有 14 处 `httpx` 构造/模块调用 | 成立 | 独立 AST 计数与当前正则计数均为 14，分布于 5 个文件。 |
| ER-05：maintenance 22 个搬迁导出、gateway 8 个旧 helper、19 个缺失旧名仓内引用为 0 | 成立 | 实测 `maintenance` 22/22 与 `gateway` 11 个声明符号均可导入；旧/新顶层名 AST 差集恰为 8 + 11 = 19；针对 `from ... import` 与字符串 patch 的精确扫描命中 0。 |
| ER-07：仓内 `_call_pi_print(..., provider_name=...)` 调用为 0 | 成立 | 当前 4 处 `_call_pi_print` 定义/调用均不传 `provider_name`。 |
| 非目标遵守 NAV4、AI Hub 红线、单机 SQLite、不新增产品能力 | 成立 | 文档明确不改导航、AI Hub 路由顺序、供应商选择、数据库结构或产品行为；ER-02/03 若需改生产代码要求 owner 另批批准。 |
| DEV_LOG、独立只读复核、PRD 变更纪律 | 成立 | 文档要求每批 DEV 编号、`reviews/B-*.md`、阻断清零；本次不改产品能力，不更新产品 PRD 的理由可成立；若改 CI/门禁口径再写审计的承诺与规则一致。 |
| ER-04 core 变更验证门槛符合根 `AGENTS.md` | 不成立 | 见阻断项 B3。 |
| 优先级前后一致 | 不成立 | 见阻断项 B4。 |
| ER-01 / ER-02 / ER-03 状态模型与可数验收互相一致、可完整执行 | 不成立 | 见阻断项 B1、B2。 |
| 文档整体是否足以直接作为开发需求说明书 | 不成立 | 上述 4 个阻断项修复后方可批准。 |

## 阻断项

### B1：ER-01 的状态模型仍允许旧连接在关闭前被使用，且控制流口径互相冲突

- **结论：不成立**
- **位置**：目标文档第 108、119–121、130–133 行；现状见 `backend/repository/db.py:84-88`、`backend/tests/test_temp_db_fixture_hygiene.py:78-95`。
- **问题**：
  1. 文档只要求“切库 → close → 首次 `init_db()` 或 `yield`”，但 `get_connection()` 在 `_tls.conn` 非空时会直接返回旧连接。若 fixture 在切库后先调用 `get_connection()`、再 `close_db()`、最后 `yield`，按当前守卫和文档验收都会通过，但旧连接已经先被使用，正是本轮要防的串库根因。
  2. 功能需求第 2 点要求识别写在 `with` / `try` / `if` 中的切换与关闭动作，第 4 点又要求“只把顶层可执行语句计为关闭”“未执行分支中的调用不算”，二者没有定义清楚哪些控制流结构算支配、哪些应诊断失败。
- **复现命令**：

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python - <<'PY'
import importlib.util
spec = importlib.util.spec_from_file_location(
    "g", "backend/tests/test_temp_db_fixture_hygiene.py"
)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
src = '''
import pytest
from backend.config import config
from backend.repository import db
@pytest.fixture
def temp_db(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "db_path", tmp_path / "x.db")
    conn = db.get_connection()
    db.close_db()
    yield conn
'''
print("violations=", m._violations_for_source(src))
PY
```

- **实际输出**：

```text
violations= []
```

- **补充源码证据**：

```text
db.py:84  conn: sqlite3.Connection | None = getattr(_tls, "conn", None)
db.py:85  if conn is not None:
db.py:86      return conn
```

- **修复要求**：把状态不变量改为“切库后、任何首次连接访问（至少覆盖 `get_connection()`、`init_db()`、`yield`）之前必须关闭旧连接”；明确 `with` / `try` / `if` / 循环的接受与拒绝规则，并为“先 `get_connection()` 后 `close_db()` 再 `yield`”增加必失败反例。

### B2：ER-02 / ER-03 的强制识别面与可数验收不对齐，多 HTTP 客户端的代理语义未定义

- **结论：不成立**
- **位置**：目标文档第 157–175、194–210 行。
- **问题**：
  1. ER-02 功能需求明确列出 `headers |=`、`dict(...)`、`**mapping`、同文件简单 helper 返回 headers，以及本地同名假函数/同源码行顺序等风险；可数验收只列 10 个反例，没有覆盖这些形状。实现可以满足“至少 23 passed”却仍漏掉文档自己声明必须识别的形状。
  2. ER-03 要求 AST 解析 `httpx`、`requests`、`aiohttp`、`urllib`，但自测验收只点名 `httpx` 与 `requests.get`，没有 `aiohttp` / `urllib` 的正反例。
  3. 不同库的代理参数语义不同：`httpx` 可用 `proxy=`，`requests` 用 `proxies=`，`aiohttp` 的 `proxy=` 在请求调用而非 `ClientSession` 构造上，`urllib` 无逐调用 `proxy=` 参数。文档统一写成“变量形式的 proxy”，没有给出各库合法/非法形状，验收不可唯一判定。
  4. 文档把 `service.py` 的 `urllib` ollama 探测称为“非 httpx 出站唯一已知本地例外”，但同一扫描范围内还存在 `pi_transport.py::run_pi_print` 的 `subprocess.run`。若“非 httpx 出站”指所有非 httpx 外联，则唯一性不成立；若只指 HTTP 客户端库，需明确 `pi` 子进程不在该清单内。
- **复现命令**：

```bash
sed -n '157,174p;194,210p' \
  docs/superpowers/specs/2026-12-26-healthfix-enhancements-requirements.md
rg -n 'requests|aiohttp|urllib|subprocess' backend/services/ai_hub -g '*.py'
```

- **实际输出摘要**：

```text
ER-02 功能需求 3：headers 下标赋值、update、|=、序列对、dict(...)、**mapping、auth= 非空值、模块常量 headers，以及同文件内简单 helper 返回的 headers。
ER-02 可数验收：至少覆盖 10 个必失败反例：裸 client.stream Bearer、headers 下标、headers.update、auth=、client.send(Request(...))、序列对、模块常量、后置 guard、lambda/短路 guard、guard/请求 URL 不一致。
ER-03 功能需求 1：使用 AST 解析 httpx、requests、aiohttp、urllib ...
ER-03 自测验收：import 别名、动态 getattr、模块级 httpx.post/stream、requests.get、长参数合法 proxy、注释伪 proxy、变量 proxy 和错误 URL proxy。
backend/services/ai_hub/service.py:254:            with urllib.request.urlopen(
backend/services/ai_hub/pi_transport.py:72:        proc = subprocess.run(
```

- **修复要求**：为 ER-02 的每个强制形状给出至少一个必失败反例；为 ER-03 的 `httpx` / `requests` / `aiohttp` / `urllib` 分别定义合法代理形态、非法形态和正反例；明确 `pi` 子进程是否属于“非 httpx 出站清单”。

### B3：ER-04 的最低验证命令漏掉根 `AGENTS.md` 强制的 core 门禁

- **结论：不成立**
- **位置**：目标文档第 226、243、348–366 行；规则见根 `AGENTS.md:52`。
- **问题**：ER-04 的 4 个目标文件全部命中 `core`，但文档的“每批最低验证命令”只有全量 pytest、ruff、架构/文档检查，没有 `pip-audit`、启动冒烟、全开/全闭 feature_gates 矩阵；也没有 CI 现有的覆盖率门槛、`scripts/check_warm_refs.py`（尤其与 ER-04C 的 `db.py` 拆分直接相关）和 core-only 启动/门禁测试。按该最低命令执行仍会违反根规则。
- **复现命令**：

```bash
printf '%s\n' \
  backend/repository/knowledge_repo.py \
  backend/collectors/fetchers.py \
  backend/repository/db.py \
  backend/repository/hotspot_repo.py \
  | .venv/bin/python scripts/generate_meta.py --classify --batch --strict-config --json
sed -n '52p' AGENTS.md
sed -n '348,366p' docs/superpowers/specs/2026-12-26-healthfix-enhancements-requirements.md
```

- **实际输出**：

```text
{"has_core": true, "fell_back": false, "items": [{"path": "backend/repository/knowledge_repo.py", "kind": "core"}, {"path": "backend/collectors/fetchers.py", "kind": "core"}, {"path": "backend/repository/db.py", "kind": "core"}, {"path": "backend/repository/hotspot_repo.py", "kind": "core"}]}

AGENTS.md:52:
- **门槛差异**: Core 内变更必跑 `generate_meta.py --check` + `pytest backend/tests/` + `ruff check backend/` + `pip-audit` + 启动冒烟 + 全开/全闭 feature_gates 矩阵; non-core 可缩到 `pytest -k <scope>` / touched files ruff

6.2 最低命令包含：四守卫 + 全量 pytest + ruff + generate_meta + generate_agent_docs + check_prose_numbers + check_docstrings + git diff --check；不含 pip-audit、启动冒烟、feature_gates 矩阵、check_warm_refs。
```

- **修复要求**：将根 `AGENTS.md` 强制 core 门和当前 CI 对应步骤补入 §6.2 / ER-04 验收；ER-04C 批次显式运行 `scripts/check_warm_refs.py`；如保留覆盖率门槛，也应写明 `--cov-fail-under=88`。

### B4：ER-04 优先级在风险排序与需求标题之间自相矛盾

- **结论：不成立**
- **位置**：目标文档第 76–78 行与第 217 行。
- **问题**：风险排序把“最后按顺序消化剩余巨型文件”列为 **P2**，ER-04 标题却标为 **P1**。文档结论和建议实施顺序都要求它排在守卫与兼容契约之后，因此当前标注会误导 owner 排期。
- **复现命令**：

```bash
sed -n '64,78p;217,219p' \
  docs/superpowers/specs/2026-12-26-healthfix-enhancements-requirements.md
```

- **实际输出**：

```text
**P2：最后按顺序消化剩余巨型文件**

### ER-04：按四个独立批次消除剩余巨型文件（P1）
```

- **修复要求**：统一为一个优先级。按文档当前依赖与建议顺序，若维持“先守卫、再兼容、最后拆分”，ER-04 应为 P2；若 owner 决定提升为 P1，则同步修改风险排序与实施顺序。

## 非阻断备注

1. **快照数字会随并行工作树漂移**：复核开始为 113 项（含目标文档）/ `5436 collected`，至 08:38 为 116 项（不含目标文档 115）/ `5444 collected`。目标文档明确写了“当时 112 项”，且 ER-06 正要求隔离基线，因此不按文档造假处理；但建议开工时记录 commit SHA、补丁哈希和 collected nodeid 清单，而非只记数量。
2. **“5430 + 5 = 5435 collected”只能证明总数相同，不能证明是同一测试集合**：并行改动可能增删/参数化测试而总数不变。隔离基线应保存 `pytest --collect-only -q` 的 nodeid 清单，或直接在该快照重跑全量。
3. **“其中两个恰好只剩 0 行”与实测不符**：仅 `knowledge_repo.py` 为 0（817/817）；其余为 `fetchers.py` 1、`db.py` 3、`hotspot_repo.py` 23。该错误不影响拆分顺序，但建议更正。
4. **`knowledge_repo.py` 引用数应写 50 而不是“约 48”**：`rg -l 'backend\.repository\.knowledge_repo' backend scripts frontend` 实测 50 个文件（含测试与脚本）；“约”字降低影响，但精确数字更利于复核。
5. **ER-06 的“diff 不含清单外路径”需与证据文件口径对齐**：每批还要求写 `DEV_LOG.md` / `DEV_LOG_INDEX.md` / 归档和 `reviews/B-*.md`。建议明确把这些证据路径列入允许变更清单，或声明它们不计入实现 diff。
6. **`scripts/check_prose_numbers.py` 当前为未跟踪文件**：文档把它列入每批最低命令。若 owner 选择“先提交已复核 DEV-0600 及必要前序批次”，必须同时纳入新增该脚本与 CI 改动的批次，否则干净基线会缺脚本；否则应把该命令标为条件门。
7. **“当前没有已发现的线上 P0 故障”无法由仓库证明**：仓库记录能支持的是“现有记录未见线上 P0”；建议改成这一限定语，避免把代码/测试态推断写成线上事实。
8. **已核实成立且可保留的关键契约**：`gateway` 的 8 个旧 helper + `httpx` + `LLMService` + `llm_service` 均可导入；`maintenance` 22 个搬迁导出全部可导入；19 个缺失旧名在仓内 import/patch 引用为 0；`KnowledgeRepo.get_item` 与 `HotspotRepository.get_by_id` 的字符串 patch 均真实存在；当前 14 处 `httpx` 调用与 65 个守卫测试均可复现。

## R2 复核（2026-12-26）

### R2 总判

**成立**

- **剩余阻断项：0**
- 复核对象为修订后的同一文档；仅依据仓库原文、当前工作树与只读命令复验，未修改既有文件或 git 状态。
- 本轮实跑 4 个守卫测试：`65 passed in 2.75s`；当前工作树（不含目标文档）116 项、`5444 tests collected`，与修订文档记录一致。

### B1–B4 闭合复验

| 编号 | 复验结论 | 修订证据 |
|---|---|---|
| B1 | 成立 | 文档第 110、122、142 行已把不变量改为“切库后、首次 `get_connection()` / `init_db()` / `yield` 前关闭旧连接”，并明确拒绝“先 `get_connection()`、再 `close_db()`、最后 `yield`”；第 123–129 行给出顺序、`with`、条件分支、`try/finally`、循环和包装 helper 的判定口径，消除了原控制流矛盾。 |
| B2 | 成立 | ER-02 第 168、181–184 行把全部强制识别面扩为 17 类独立必失败反例，并要求至少 30 passed；ER-03 第 199–229 行收敛为仅承诺 `httpx` 代理模式，其他 HTTP 客户端默认报未登记，逐项定义合法/非法形状、精确到函数的 ollama 例外及 `pi` 子进程排除，并补充 `requests` / `aiohttp` / `urllib` 自测。 |
| B3 | 成立 | ER-04 第 257 行明确 4 个目标均为 core 并须过 §6.2；第 364–401 行已纳入 `compileall`、core-only 启动、完整启动冒烟、覆盖率 88、`pip-audit`、`check_warm_refs.py` 与条件式 `check_prose_numbers.py`。实测 `.venv/bin/pip-audit` 存在，`pytest_cov 7.1.0` 可用；`test_feature_gates.py:1-6,19-28,124-205,251-269` 覆盖全关、全开与逐扩展开关。 |
| B4 | 成立 | 风险排序第 78 行与 ER-04 标题第 231 行现均为 **P2**，且建议实施顺序仍把 ER-04 放在守卫与兼容契约之后，优先级一致。 |

### 上轮非阻断建议采纳情况

| R1 建议 | 结论 | 修订证据 |
|---|---|---|
| 固定 commit / 补丁摘要 / nodeid 清单，避免只记数量 | 成立 | 第 6、48、317 行已要求正式批次记录 commit SHA 或补丁摘要、nodeid 清单。 |
| 不只以 `5430 + 5 = 5435` 总数证明测试集合一致 | 成立 | 第 43、48 行明确“总数相同也不能证明测试集合相同”，并要求 nodeid 清单。 |
| 更正“两个 0 余量” | 成立 | 第 60 行改为“其中 `knowledge_repo.py` 已无余量”；实测仅该文件 817/817，余量 0。 |
| `knowledge_repo.py` 引用数由“约 48”改为 50 | 成立 | 第 246 行已改为 50；`rg -l 'backend\.repository\.knowledge_repo' backend scripts frontend` 实测 50 个文件。 |
| ER-06 对齐证据文件路径口径 | 成立 | 第 320、326 行明确 `DEV_LOG.md` / `DEV_LOG_INDEX.md` / 归档 / `reviews/B-*.md` 列入允许清单，不视为实现路径外意外改动。 |
| 处理未跟踪的 `scripts/check_prose_numbers.py` | 成立 | 第 394–395、401 行改为存在时运行，并说明若基线含 CI 调用则须纳入脚本本身。 |
| 限定“线上 P0”措辞 | 成立 | 第 18 行改为“现有仓库记录未见线上 P0 故障”。 |
| 保留已核实的关键兼容契约 | 成立 | 22/22 maintenance 导出、8 个 gateway helper、19 个缺失旧名 0 引用、14 处 `httpx` 调用与 65 passed 均再次实测一致。 |

### R2 只读实测输出摘要

```text
65 passed in 2.75s

2026-12-26 08:41:10 +0800
117   # git status --porcelain 总数（含目标文档）
116   # 不含目标文档
5444 tests collected

.venv/bin/pip-audit 存在；pytest_cov 7.1.0 可用
check_warm_refs.py：OK: warm.X 裸 SQL 引用 = 0 (accessor 白名单除外)
check_prose_numbers.py：OK: README/PROJECT prose 数字与代码一致
httpx AST 计数：14
service.py 内已登记 urllib.request.urlopen：1 处（AIService._ollama_up）
```

### R2 非阻断备注

1. **ER-03 的“当前 14 处”建议写明计数单位**：当前仓库有 13 个 `httpx` 客户端构造点加 1 个模块级 `httpx.get`，同时有 13 个对应的已绑定客户端请求调用。实现应按“一个构造+请求出站点计 1 处”统计，避免把构造与 `.post/.stream` 分别重复计数成 27 处；文档第 205–207 行已表达绑定关系，故不阻断。
2. **“第三方 HTTP SDK 默认未登记”缺少具体识别清单**：当前 `ai_hub` 无第三方 HTTP SDK 出站，且验收已覆盖 `requests` / `aiohttp` / `urllib`，故不阻断；后续若扩展扫描，应明确已知 SDK 的 import/调用模式，避免对任意第三方包作无法实现的语义推断。
3. **本轮未重跑约 8–9 分钟全量套件**：这是需求说明书复核，不把历史 `5430 passed / 5 skipped` 当成本轮结果；仅复跑 65 个守卫测试并核对门禁命令与工具可用性。
