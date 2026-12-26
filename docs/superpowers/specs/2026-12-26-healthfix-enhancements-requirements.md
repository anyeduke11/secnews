# 开发需求说明书：仓库健康治理剩余增强项

- 日期：2026-12-26
- 状态：待 owner 评审与排期，尚未批准实施
- 批次代号：`healthfix-enhancements`
- 适用基线：`HEAD f3b09b6c` 加 2026-12-26 当前工作树快照；工作树持续受并行会话改动，正式实施前必须按 ER-06 固定基线
- 关联记录：
  - `DEV_LOG.md` 的 DEV-0600
  - `reviews/B-split-2026-12-25.md`
  - `reviews/B-healthfix-2026-12-25.md`

## 0. 文档定位与结论

本文把上一轮健康检查报告中的“需补充考虑和增强”转成可排期、可验收的开发需求。它属于工程治理需求，不新增产品能力、路由、API、数据库字段或页面入口，因此不修改权威产品 PRD；如果实施时改变 CI 或门禁口径，则按仓库规则另写 `docs/audit/PRD_ALIGNMENT_AUDIT_YYYY-MM-DD.md`。

**结论先行：**

1. 现有仓库记录未见线上 P0 故障，上一轮修复后的后端全量历史基线为 **5430 passed、5 skipped**；本轮复核的 4 个守卫测试文件共 **65 passed**。剩余问题主要是防线自身的盲区和后续维护成本，不是已经发生的用户功能回归。
2. 最优先的不是继续拆文件，而是先把 3 个静态守卫升级为“能拒绝真实坏写法”的守卫，并给已拆分模块建立明确的兼容契约。
3. 仍有 4 个巨型文件处于守卫例外名单，合计 4023 行；应逐个按职责拆分，每个文件单独成批，并在同一批删除对应基线条目。
4. 当前工作树包含并行会话的大量未提交变更，不能把“当前工作树通过”直接当作可提交版本的回归证据。正式开工前必须先确定干净基线。

## 1. 当前基线

### 1.1 巨型文件与余量

守卫规则是 `backend/` 下非测试 Python 文件不超过 800 行；例外文件只能缩小，不能增长（`backend/tests/test_large_file_guard.py`）。

| 文件 | 当前行数 | 例外上限 | 距 800 行仍需减少 | 当前结论 |
|---|---:|---:|---:|---|
| `backend/repository/hotspot_repo.py` | 1555 | 1578 | 755 | 规模最大，最后拆 |
| `backend/collectors/fetchers.py` | 817 | 818 | 17 | 职责边界清楚，第二拆 |
| `backend/repository/db.py` | 834 | 837 | 34 | 先拆迁移执行器，第三拆 |
| `backend/repository/knowledge_repo.py` | 817 | 817 | 17 | 最易拆分，第一拆 |

以上行数由 2026-12-26 `wc -l` 实测；上限来自当前 `LARGE_FILE_BASELINE`。

### 1.2 测试与工作树状态

| 项目 | 结果 | 验证级别 |
|---|---|---|
| 后端全量 | 5430 passed、5 skipped、498.95 秒 | 历史实测：DEV-0600 记录的 2026-12-25 终态，本轮未重跑 |
| 当前测试全集 | 起稿 5435，复核期间随并行改动漂移到 5444 | 快照实测：证明脏工作树不稳定；总数相同也不能证明测试集合相同 |
| 4 个守卫测试文件 | 65 passed（13 + 1 + 48 + 3） | 本轮实测：凭据出站、temp_db、代理回退、巨型文件 |
| 当前工作树 | 起稿 112 项，复核期间增至 116 项 | 快照实测：含并行会话改动，不能整体回退 |
| `DEV_LOG.md` | 14 条完整记录 | 本轮实测 |

以上快照数字只说明撰写时状态，不作为稳定基线；正式批次必须记录 commit SHA、补丁摘要和 `pytest --collect-only -q` 的 nodeid 清单。

上一轮已完成并复核的工作包括：10 个 `temp_db` fixture 补关闭旧连接、`gateway.py` 从 1370 行拆到 644 行、`maintenance.py` 从 1598 行拆到 623 行，以及相应守卫补强。本文只处理仍未完成或边界仍不牢固的部分。

## 2. 系统性分析

### 2.1 问题分类

| 风险族 | 现象 | 根因 | 影响 |
|---|---|---|---|
| 静态守卫能力不足 | `temp_db`、凭据出站、代理回退守卫都能被合法或常见的其他写法绕过 | 规则只匹配少量语法形状，没有完整建模控制流、别名和调用关系 | 未来新增错误代码时门禁仍为绿，属于“假安全” |
| 拆分后的隐式兼容契约 | 模块可 import 不等于 monkeypatch 仍生效 | `re-export` 复制的是名字绑定，不会把旧模块上的补丁转发给定义模块 | 仓外脚本或未来测试可能看似兼容、实际未拦截 |
| 巨型文件继续增长 | 4 个文件只剩 0～23 行余量，其中 `knowledge_repo.py` 已无余量 | 旧守卫允许“登记后暂不拆”，只压住增长，没有降低复杂度 | 后续正常需求会先撞门禁，再临时压缩文档或塞代码 |
| 批次不可复现 | 当前脏改动混有多个并行批次，且测试数在复核期间持续变化 | 验证对象是“整棵脏树”，不是某一批改动 | 测试通过或失败难以归因，提交时容易误带无关改动 |
| 私有接口的仓外依赖不可见 | `LLMService._call_pi_print` 已删除 `provider_name` 参数 | 仓内调用可扫描，仓外脚本无法由本仓库证明不存在 | 若有外部自动化调用，会在升级时收到 `TypeError` |

### 2.2 风险排序

**P1：先修守卫与验证基线**

- `temp_db` 守卫对常见合法写法保守误报，同时漏掉多种错误写法。
- 凭据出站守卫看不到 `client.stream(...)` 所在函数，也未覆盖多种凭据头构造方式。
- 代理回退守卫仍依赖正则和固定字符窗口，不能可靠识别更多 HTTP 客户端和长参数。
- 工作树混杂会污染所有后续修复的验证证据。

**P2：再处理兼容和外部通知**

- 已拆分模块的旧 import 名、`httpx` 绑定和 monkeypatch 位置需要明确契约。
- `_call_pi_print` 的外部调用方只能通过发布说明和知会处理。

**P2：最后按顺序消化剩余巨型文件**

- 拆分本身不紧急到必须先做，但在守卫和兼容契约稳定后应逐个完成，否则每次业务修改都要先处理行数门禁。

## 3. 总体目标与非目标

### 3.1 目标

1. 对明确列出的错误写法，守卫必须实际失败；测试必须包含内存中的正反例，而不只扫描当前仓库恰好通过。
2. 对已拆分模块，明确区分“可导入兼容”和“补丁行为兼容”，不制造看似兼容的假象。
3. 将 4 个例外文件全部降到 800 行以内，并删除对应基线登记。
4. 每个实施批次都有独立基线、明确文件清单、可复现命令和独立只读复核。

### 3.2 非目标

- 不修改 NAV4 四菜单、AI Hub 路由顺序、供应商选择、数据库结构或任何产品行为。
- 不实现通用的全程序污点分析、任意动态反射分析或跨进程调用分析。
- 不恢复 `asyncio`、`json`、`subprocess`、`sys` 等实现细节级 re-export。
- 不把 `pi` 子进程、本地回环 ollama 探测强制接入代理。
- 不在本需求内升级第三方依赖，也不处理与上述风险无关的代码风格。
- 不通过压缩 docstring 或合并语句制造“行数达标”的假拆分。

## 4. 需求清单

### ER-01：把 `temp_db` fixture 守卫升级为状态检查（P1）

**问题**

`backend/tests/test_temp_db_fixture_hygiene.py` 当前只有 1 个用例。它能识别最简单的标准写法，但会误报无 `as` 的多段 import，也会漏掉 fixture 装饰器别名、两参数字符串 patch、`patch.object`、直接赋值以及写在 `with`、`try`、`if` 中的切换/关闭动作。

**目标**

守卫必须证明 fixture 执行了“切换 `config.db_path` → 关闭旧连接 → 首次连接访问或 `yield`”的顺序，而不是只看到函数里任意位置出现一次 `close_db()`。这里的连接访问至少包括 `get_connection()` 与 `init_db()`；`get_connection()` 在关闭前调用会直接拿到旧连接，因此不能只检查 `init_db()`。

**功能需求**

1. 正确归一化普通 import、from import、别名和多段 import；`from pytest import fixture as fx` 也能识别。
2. 识别以下切库方式：
   - 三参数 `monkeypatch.setattr(config, "db_path", ...)`
   - 两参数字符串 patch，例如 `monkeypatch.setattr("backend.config.config.db_path", ...)`
   - `patch.object(...)` 与 `patch(...)`
   - 直接赋值 `config.db_path = ...`
3. 只把精确指向 `backend.config.config.db_path` 的调用计为切库，不使用宽松的后缀匹配。
4. 只把真正调用 `backend.repository.db.close_db()` 的可达语句计为关闭；嵌套函数定义和 lambda 中的调用不因“已定义”而算已执行。
5. 关闭必须发生在切库之后，并在首次 `get_connection()`、`init_db()` 或 `yield` 之前；报错信息包含文件、fixture 名和行号。
6. 控制流按以下口径判定：
   - 顺序执行按源码顺序推进状态；
   - `with` 的 body 在上下文进入可达时视为执行；
   - 条件可静态求值时只走命中分支，否则要求所有可达分支都满足不变量；
   - `try/finally` 的 `finally` 在所有离开路径上生效，`try` 中可能先访问连接再在 `finally` 关闭必须失败；
   - 循环若可能在关闭前访问连接则失败，不要求推断迭代次数。
7. 对无法静态确定的包装 helper 不做任意调用图推断，应给出明确诊断，而不是静默放行。

**范围**

- 必改：`backend/tests/test_temp_db_fixture_hygiene.py`
- 只读：现有 fixture 文件与 `backend/repository/db.py`

**可数验收**

- 本测试文件至少 **14 passed**，包含正例和覆盖上述 7 类边界的反例。
- 当前仓库扫描为 **0 违规**。
- 当前仓库中 2 个使用两参数字符串 patch 的 fixture 被扫描器实际识别，且结果通过。
- 删除“切库后、首次连接访问/yield 前的 `close_db()`”时，守卫必须失败。
- “切库后先 `get_connection()`，再 `close_db()`，最后 `yield`”必须被拒绝，不能因最终执行了 close 而放行。

**风险与约束**

- 控制流分析会提高维护成本，应封装成小型状态机并保留清楚错误信息。
- 不要求分析任意函数调用图，避免把测试守卫扩成不可维护的数据流分析器。

### ER-02：补齐凭据出站 AST 守卫的识别面和顺序校验（P1）

**问题**

`backend/tests/test_credential_egress_guard.py` 当前 13 passed，但：

- 已知函数清单只覆盖 4 个文件、8 个函数，不含 `gateway_stream.py::_iter_http_chat_stream`。
- `_REQUEST_METHODS` 不含 `stream`、`send`。
- 只识别少量 headers 赋值；`headers.update(...)`、`auth=(...)`、`Request` 对象、序列对、`dict(...)` 和 `**mapping` 等写法都可能漏报。
- 同一行请求后再调用 guard、lambda/短路表达式中的 guard、本地同名假函数或 guard URL 与请求 URL 不一致时，现有判断可能放行。

**目标**

所有明确进入凭据出站规则的代码形状都必须被 AST 守卫识别；guard 必须在请求前支配该请求，且对应同一目标。

**功能需求**

1. 已知函数清单扩展到 **5 文件、9 函数**，纳入 `gateway_stream.py::_iter_http_chat_stream`。
2. 识别 HTTP 客户端的 `request`、`stream`、`send` 及常用方法，识别 `Request(...)` 等请求对象。
3. 将下列形状纳入凭据来源判定：headers 下标赋值、`update`、`|=`、序列对、`dict(...)`、`**mapping`、`auth=` 非空值、模块常量 headers，以及同文件内单层 return 的简单 helper 返回的 headers。helper 分析不递归、不跟踪任意跨文件调用图。
4. guard 必须是请求前执行的独立语句，并支配请求所在路径；校验 guard 函数确实来自出站模块，比较源码坐标而不是只比较行号。
5. 当 guard 使用 URL 变量时，必须能确认它和请求使用同一来源；无法确认时给出保守失败。
6. 对 `gateway_stream.py` 的 ollama 无凭据分支，优先用路径敏感分析避免误报；不得仅为让守卫变绿而改变生产行为。若必须改生产结构，应另拆小批并做行为回归。

**范围**

- 必改：`backend/tests/test_credential_egress_guard.py`
- 默认只读：`backend/services/ai_hub/**/*.py`
- 如需修改 `gateway_stream.py`，必须先由 owner 批准扩展范围

**可数验收**

- 本测试文件从 13 增至至少 **30 passed**。
- 仓库扫描为 **0 违规**；扫描结果实际包含 5 文件、9 函数。
- 下列每个强制形状至少有一个独立必失败反例，共 **17 类**：裸 `client.stream` Bearer、headers 下标、`headers.update`、`headers |=`、`auth=(...)`、`client.send(Request(...))`、headers 序列对、`dict(...)`、`**mapping`、模块常量、同文件 helper 返回、同一行后置 guard、lambda guard、短路 guard、本地同名假 guard、guard/请求 URL 不一致、模块级顶层 HTTP 调用。
- 现有 ollama 无凭据分支保持 0 误报。

**风险与约束**

- 不扩展到请求 body、query 或非 AI 出站域。
- 不承诺识别动态 `getattr` 拼接出的任意函数名；遇到无法解析的写法时宁可要求显式 guard。

### ER-03：把 AI 代理回退守卫从正则窗口升级为 AST 扫描（P1）

**问题**

`backend/tests/test_proxy_builtin_fallback.py` 当前 48 passed，能识别当前 14 处 `httpx` 调用，但只匹配 `httpx.AsyncClient|Client|get` 加固定 320 字符窗口。它会漏掉 `stream/send/post`、import 别名和动态 `getattr`，也会被长参数或注释中的伪 `proxy=` 欺骗。

**目标**

扫描器应按表达式判断 AI Hub 的 HTTP 客户端出站是否经过代理，不依赖文本距离；当前只承诺 `httpx` 代理模式，其他 HTTP 客户端默认拒绝，除非显式登记本地例外。

**功能需求**

1. 使用 AST 解析 `httpx` 的 import 别名、`Client`/`AsyncClient` 构造、模块级 `get/post/request/stream`，以及已绑定客户端的 `.request/.stream/.send`。静态字面量 `getattr(httpx, "AsyncClient")` 可识别；非字面量动态属性按无法判定失败。
2. 当前仓库支持的合法代理形状为：
   - `httpx.Client` / `httpx.AsyncClient` 构造时传入 `proxy=_proxy_for(url)`，后续请求使用同一 URL；
   - `httpx.get(...)` 等模块级调用显式传入与目标 URL 匹配的 `proxy=`；
   - proxy 先绑定到局部变量时，变量赋值必须能静态追溯到 `_proxy_for(url)`；
   - 超过 320 字符的多行调用按 AST 参数判断，不受字符窗口限制。
3. `proxy=_proxy_for(other_url)`、只存在注释或字符串中的 `proxy=`、缺少 proxy、代理与请求 URL 来源不一致，都必须失败。
4. 对 `requests`、`aiohttp`、`urllib.request`、`http.client` 和第三方 HTTP SDK 默认报“未登记客户端”。当前唯一已登记的 HTTP 例外是 `service.py` 中无凭据的本机 ollama `urllib.request.urlopen`；登记必须精确到文件和函数，不能给整个 `urllib` 放行。
5. `pi_transport.py` 的 `subprocess.run` 不是进程内 HTTP 客户端，明确不属于本守卫的“非 httpx HTTP 出站”清单，也不强制接入代理。
6. 扫描范围保持 `backend/services/ai_hub/**/*.py`。

**范围**

- 必改：`backend/tests/test_proxy_builtin_fallback.py`
- 默认只读：`backend/services/ai_hub/**/*.py`

**可数验收**

- 本测试文件从 48 增至至少 **58 passed**。
- 当前仓库扫描为 **0 违规**，且能准确识别当前 **14** 处 `httpx` 调用。
- 非 `httpx` HTTP 客户端只允许 **1** 个已登记的本地 ollama 探测；`pi` 子进程不计入该数字。
- 自测必须覆盖：import 别名、`from httpx import Client`、静态/动态 `getattr`、模块级 `httpx.post/stream`、`client.stream/send`、长参数合法 proxy、变量 proxy、注释伪 proxy、错误 URL proxy、`requests.get` 未登记失败、`aiohttp.ClientSession` 未登记失败、`urllib.request.urlopen` 仅登记函数通过、未登记 `urllib` 失败。

**风险与约束**

- 不依赖真实网络请求。
- 当前不新增 `requests`/`aiohttp` 适配器；未来确需使用这些客户端时，先立小项定义代理语义并补正反例，再开放登记。

### ER-04：按四个独立批次消除剩余巨型文件（P2）

**共同要求**

1. 每个目标文件单独成批；每批只处理一个文件族，避免一次大拆分无法复核。
2. 拆分必须按职责，不得靠压缩 docstring、合并语句或删除注释达标。
3. 旧模块继续作为稳定门面，保留既有类名、单例、公开函数、常量和必要私有测试入口。
4. 每个新文件也必须不超过 800 行，并有模块级 docstring。
5. 每批完成后，在同一批删除 `LARGE_FILE_BASELINE` 对应条目；不得先拆完四个再统一删。
6. 每批运行该文件影响面测试、守卫测试、全量后端测试、根 `AGENTS.md` 要求的 core 门禁和仓库静态门禁，再由无上下文只读 reviewer 复核。

**建议顺序与边界**

| 批次 | 目标文件 | 建议职责边界 | 必须保留的兼容契约 |
|---|---|---|---|
| ER-04A | `knowledge_repo.py` | 按 knowledge items、concepts、tasks、content、learning 拆 mixin；原文件保留 `KnowledgeRepo` 门面和 `knowledge_repo` 单例 | 当前 50 个文件使用的原 import 路径；`KnowledgeRepo.get_item` 字符串 patch 仍可解析 |
| ER-04B | `fetchers.py` | 代理重试 helper、RSS、backend session 分别成模块；原文件保留 `FetchersMixin`、`fetch_source` 和 JSON 路径 | 保持 MRO、`ArxivPaperCollector` 的 `super()` 调用，以及 `backend.collectors.base` 的运行时属性查找；不得把延迟导入改成顶层导入 |
| ER-04C | `db.py` | 第一轮只拆迁移编号、SQL 切分、容错重放和 `apply_migrations`；连接管理、warm schema 与自愈暂留原文件 | `_tls` 同一对象；`db.get_connection` 的模块级 patch 语义；调用时读取当前 `MIGRATIONS_DIR`；保留 `check_warm_refs.py` 白名单要求的符号位置 |
| ER-04D | `hotspot_repo.py` | 查询、写操作、兴趣信号/审计、旧数据清理分别拆出；原文件保留 `HotspotRepository` 门面和顶层兼容函数 | `get_by_id` 等字符串 patch、`_keyword_condition`、`_MAX_LIMIT`、未列入 `__all__` 但被直接导入的 interest/audit 函数 |

**可数验收**

- 4 个目标文件最终均 **≤800 行**，所有新增模块也 **≤800 行**。
- `LARGE_FILE_BASELINE` 中这 4 条登记全部删除，最终为空。
- `test_large_file_guard.py` 为 **3 passed**。
- 每批全量后端测试通过数不得低于该批开工前在隔离基线重测得到的数字；最终全量结果必须来自干净、可复现的批次快照。
- 4 个目标文件均由 `generate_meta.py --classify --strict-config` 判为 `core`，每批必须通过 §6.2 的 core 门禁，包括覆盖率下限、`pip-audit`、启动冒烟、全开/全闭 feature-gates 矩阵和 `check_warm_refs.py`。
- `ruff check backend/`、`scripts/check_docstrings.py`、`scripts/generate_meta.py --check`、`scripts/generate_agent_docs.py --check` 和 `git diff --check` 全部通过。
- 每批都有 `reviews/B-*.md` 独立复核，阻断项为 0 才能收口。

**依赖**

- ER-05 先固定兼容与 patch 契约。
- ER-06 先提供干净基线和批次隔离方式。

**风险**

- `hotspot_repo.py` 引用最多、私有测试契约最多，必须放最后。
- 拆分后若子模块使用 `from backend.repository.db import get_connection`，会绕过对 `db.get_connection` 的 monkeypatch；实施前必须做导入审计。
- 行数达标不是唯一验收；行为和 patch 缝回归同样必须通过。

### ER-05：显式化拆分后的兼容与 monkeypatch 契约（P2）

**问题**

`gateway.py` 与 `maintenance.py` 拆分后，旧模块自有 helper、`httpx` 和 22 个维护导出已保留，但仍缺少 19 个原先由 import 顺带暴露的名字；同时，对旧模块名字做 monkeypatch 不会转发到定义模块。

**目标**

让“支持什么兼容”成为可执行契约，避免未来依赖偶发 import 名或误以为旧位置 patch 有效。

**功能需求**

1. 用测试固定 `maintenance.py` 的 22 个搬迁导出、`gateway.py` 的旧 helper、`httpx`、`LLMService` 与 `llm_service` 可导入。
2. 明确旧模块上的 monkeypatch 只作用于旧模块绑定；内部执行位置的 patch 必须指向定义模块。
3. 对缺失的 19 个导入名建立决策：默认不恢复；若 owner 选择恢复，只提供只读 import 兼容，不承诺 patch 转发。
4. 为 `maintenance._fire_alert` 等已有别名补充注释或测试，说明它不是内部调用点的透明代理。
5. 新增后续拆分时，按同一模式提交兼容符号清单和定向测试。

**可数验收**

- `maintenance` 搬迁导出 **22/22** 可导入。
- `gateway` 的 8 个旧 helper、`httpx`、`LLMService`、`llm_service` 均可导入。
- 对 19 个缺失旧名的仓内 import/patch 引用数为 **0**。
- 新增兼容测试覆盖“旧模块可导入”和“内部 patch 必须指向定义模块”两类断言。

**不做项**

- 不恢复标准库或实现细节名的 re-export。
- 不建立跨模块补丁转发代理。

### ER-06：建立可复现的批次基线与工作树隔离规则（P1，开工前置）

**问题**

当前工作树混有大量未提交变更，数量在撰写与复核期间继续变化，且 DEV-0600 的拆分成果也尚未提交。直接在当前树上继续拆分会把其他并行批次的改动带入验证和提交。

**目标**

任何一批实施都只验证自己声明的路径，并能从明确快照复现。

**流程需求**

1. 正式开工前，由 owner 选择以下一种基线：
   - 先把已复核的 DEV-0600 及必要前序批次提交到明确 commit；
   - 或从同一快照创建独立工作树，并把待实施路径以明确补丁带入。
2. 每批开工记录：基线 commit 或补丁摘要、允许修改的路径、开工前测试结果、`pytest --collect-only -q` 的 nodeid 清单、对应 DEV 编号。
3. 禁止 `git add -A`、禁止回退或覆盖并行会话改动；提交只允许显式 pathspec。
4. 复核报告必须写明验证对象是干净 commit 还是脏工作树；脏工作树结果不得冒充提交态回归。
5. 证据文件 `DEV_LOG.md`、`DEV_LOG_INDEX.md`、必要的 `docs/devlog/archive-*.md` 和 `reviews/B-*.md` 明确列入该批允许变更清单，不计为实现路径之外的意外改动。
6. 若实施中需要改到清单外文件，立即停止并回报，不在同一批顺手修改。

**可数验收**

- 每批都有唯一基线标识和文件清单。
- 每批实现 diff 中不包含清单外路径；证据文件按声明路径单独列出。
- 最终全量测试在隔离基线上重跑，结果记录实际 passed/skipped/耗时。

### ER-07：披露 `_call_pi_print` 私有参数变更（P2）

**问题**

`LLMService._call_pi_print` 已删除从未在仓内传入的 `provider_name` 参数。仓库内调用为 0，但仓外自动化无法由本仓库证明不存在。

**目标**

外部调用方在升级前能发现变更；没有外部证据前，不为了猜测保留无用参数。

**功能需求**

1. 保持仓内 `provider_name=` 调用数为 0，并在拆分兼容说明中登记该私有方法签名变化。
2. 发布或交接时向可能的仓外维护者知会：私有方法已不接受 `provider_name`，调用方应删除该参数。
3. 若后续发现真实仓外调用方，再单独立项决定是否提供过渡包装，不在本轮预先增加兼容代码。

**可数验收**

- 仓内带 `provider_name` 的 `_call_pi_print` 调用数为 **0**。
- DEV_LOG 与发布/交接说明明确记录签名变化。

## 5. 建议实施顺序

1. **准备批**：ER-06，确定基线并记录当前 65 个守卫测试和全量基线。
2. **守卫加固批**：ER-01、ER-02、ER-03；只改测试守卫，不改业务代码，先让门禁真正会失败。
3. **兼容契约批**：ER-05、ER-07；固定当前拆分成果的兼容边界，为后续拆分建立模板。
4. **巨型文件批**：ER-04A → ER-04B → ER-04C → ER-04D，一批一个文件族，逐批复核并删除基线登记。
5. **收尾批**：在最终隔离快照重跑全量后端、静态门禁与独立复核，更新 DEV_LOG 和必要运行文档。

## 6. 测试与门禁策略

### 6.1 守卫测试必须具备“反例会红”

静态守卫不能只对当前仓库返回通过。每项新增规则都要把坏源码作为内存字符串传给扫描函数，并断言扫描结果非空且包含目标位置；同时放一个合法反例，防止规则变成全报错。

### 6.2 每批最低验证命令

以下命令对应根 `AGENTS.md` 的 core 门禁和当前 CI；4 个拆分目标均命中 core，因此不能缩减为定向测试。

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m compileall -q backend/

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider \
  backend/tests/test_temp_db_fixture_hygiene.py \
  backend/tests/test_credential_egress_guard.py \
  backend/tests/test_proxy_builtin_fallback.py \
  backend/tests/test_large_file_guard.py -q

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider \
  backend/tests/test_feature_gates.py -v

PYTHONDONTWRITEBYTECODE=1 HOTSPOT_FEATURE_GATES='{"extensions":{"mcp":false,"security_graph":false}}' \
  .venv/bin/python -c "from backend.main import app; print('core-only startup OK')"

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -c "from backend.main import app; print('startup smoke OK')"

PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider \
  backend/tests/ --tb=short -q --cov=backend --cov-report=term --cov-fail-under=88

.venv/bin/ruff check backend/ scripts/
.venv/bin/pip-audit -r backend/requirements.lock --skip-editable
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/generate_meta.py --check
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/generate_agent_docs.py --check
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_docstrings.py
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_warm_refs.py
test ! -f scripts/check_prose_numbers.py || \
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python scripts/check_prose_numbers.py --check
git diff --check
```

`test_feature_gates.py` 内部覆盖全关（core-only）、全开和逐扩展开关三种矩阵；上面的环境变量命令再覆盖真实进程的 core-only 启动。全量测试耗时约 8～9 分钟，应在隔离批次中运行，并记录实际输出；不得引用另一棵脏树的数字代替。

当前 `scripts/check_prose_numbers.py` 是并行批次中的未跟踪文件。若所选基线包含 CI 对该脚本的调用，必须把脚本本身一并纳入基线；否则该命令只作为条件检查，不能假定干净检出中存在。

### 6.3 独立复核

每批完成后派发无上下文只读 reviewer，只提供仓库原文、基线标识和 diff，不提供实现结论。复核报告写入 `reviews/B-<批次>-<日期>.md`，结论只使用“成立 / 不成立 / 无法判定”；存在阻断项时先修复再复核。

## 7. 待 owner 决策

### 决策卡 1：正式开工使用哪种基线

- **A. 先提交已复核批次，再从干净 commit 开工**  
  收益：基线最清楚，复核和回滚最容易。  
  代价：需要先完成一次提交整理。  
  风险：提交时仍需按 pathspec 排除无关改动。  
  依据：当前工作树持续变化，并混有多个并行会话的未提交变更。
- **B. 从当前快照创建独立工作树和补丁**  
  收益：不要求先提交。  
  代价：需要维护补丁快照与上游同步。  
  风险：补丁边界若记录不全，仍可能混入并行批次。
- **C. 继续在当前脏树修改**  
  收益：动作最快。  
  代价：无法可靠归因和提交。  
  风险：高，不建议。

**建议：A；若 owner 暂不提交，则选 B。**

### 决策卡 2：旧模块兼容做到哪一层

- **A. 保留现有公开门面与明确导出，不恢复 19 个顺带导入名，不做 patch 转发**  
  收益：边界清楚，避免“看似兼容、实际无效”。  
  代价：外部私有 patch 需要迁移。  
  风险：低，仓内当前无引用。
- **B. 额外恢复 19 个只读 import 名**  
  收益：提高 import 层面兼容。  
  代价：旧名继续被误认为可 patch。  
  风险：中，兼容假象扩大。
- **C. 为所有旧 patch 位置建立转发层**  
  收益：仓外旧脚本理论上可不改。  
  代价：重新耦合拆分模块，维护成本高。  
  风险：高，不推荐。

**建议：A。**

### 决策卡 3：静态守卫的分析深度

- **A. 限定在本文件、模块常量、简单 helper 和执行路径内**  
  收益：能覆盖已发现风险，规则可解释。  
  代价：任意动态调用仍需显式 guard 或登记。  
  风险：低。
- **B. 引入通用跨函数污点分析或外部分析框架**  
  收益：覆盖更多动态写法。  
  代价：规则复杂、误报难排查，新增依赖。  
  风险：中高，超出当前需要。

**建议：A。**

### 决策卡 4：巨型文件拆分节奏

- **A. 四个文件各成一批，顺序为 knowledge → fetchers → db → hotspot**  
  收益：每批可独立复核、回滚和删除基线。  
  代价：需要 4 轮全量验证。  
  风险：低。
- **B. 一次大拆分四个文件**  
  收益：总日历时间可能更短。  
  代价：diff 大、归因困难。  
  风险：高，不推荐。

**建议：A。**

## 8. 文档与记录义务

1. 实施批次开始时重新查询当前最大 DEV_LOG 编号并取最大 +1，不得复用；本文撰写时为 DEV-0600。
2. 每批记录问题、实现思路、核心变更、实际测试命令与数字、潜在风险。
3. `DEV_LOG.md` 超过 14 条时运行拆分脚本，保留最近 14 条并同步索引与归档。
4. 本需求不改产品 PRD；若实施改变门禁政策、CI 口径或运行方式，再写对应审计或 RUNBOOK 更新。
5. 拆分完成后同步任何仍引用旧行号或旧模块职责的工程文档，但不得顺手重写无关产品文档。

## 9. 完成定义

本需求整体完成必须同时满足：

- ER-01、ER-02、ER-03 的新反例全部能被守卫检出，当前仓库扫描 0 违规。
- ER-05 的兼容与 patch 契约有测试保护，19 个未恢复旧名在仓内引用为 0。
- 4 个巨型文件及所有新模块均 ≤800 行，`LARGE_FILE_BASELINE` 清空。
- 最终隔离快照上的后端全量测试、覆盖率下限、依赖审计、启动冒烟、feature-gates 矩阵、静态门禁和独立只读复核全部通过。
- 所有批次均有 DEV_LOG、明确基线和复核记录；没有把并行脏树结果当作最终提交态证据。
