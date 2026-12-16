# 全仓库接口全量实测与第一性原理分析 (2026-12-16)

> 状态: 实测报告 · 零代码改动
> 范围: `http://127.0.0.1:8000` 全量 openapi 398 operation + 前端调用面交叉核对
> 方法: 只读实测(不触发写/采集/LLM)；危险端点在扫描前按名单排除

---

## 0. 结论先行

**双口径（二次审计修订，经 reviewer 复算 + 本人对 reviewer 的反检确认）：**

**口径 A —— 请求层**（sweep 证据文件严格状态分布，`/tmp/api_test/results*.json` 逐行计数）：

| 指标 | 数值 |
|---|---|
| openapi 声明 paths / operations | 348 / 398 |
| 本轮实测请求次数（非 operation 数） | **224**（模板归并后 = 206 个不同 GET operation） |
| 2xx | 181 |
| 422 | 21（19 缺必填 query + 2 类型不匹配） |
| 500（sweep 内直接记录） | **2**（D1、D2） |
| 404（真实数据缺失，属正常语义） | 16 |
| status-0（探测失败） | 4 = 1 真超时（`/api/interest/domains/recommendations` >60s）+ 3 客户端 URL 编码错误 |
| 合计 | 181+21+2+16+4 = **224** ✓ |

**口径 B —— 缺陷层**（含 sweep 后手工补测归位）：

| 指标 | 数值 |
|---|---|
| 服务端 5xx 缺陷 | **3**（D1、D2 sweep 内确证；D3 `knowledge/search` 非空 q→500 为事后手工探针确证，不计入 224 分桶） |
| 编码误报 3 条复测归位 | 2 条 →200（`tags/suggest`、`terminology/suggest`）；1 条 →500（即 D3） |

> 修订沿革：初版把 3 条编码误报单列且 5xx 记 3（求和 225≠224，双重计数）；
> 一修曾写"2xx 183"（把手工复测并入 224 桶，与证据文件不符）；
> 二修（本版，采纳 reviewer 意见②③）改为上述双口径，桶内数字与证据文件严格一致。

**3 个确定的 5xx 缺陷** + **1 个吞异常反模式** + **1 个测试门禁盲区**。
后端测试套件 **5243 passed**，但这 3 个 5xx 全部漏过 —— 这是本文档最核心的发现。

---

## 1. 实测矩阵

### 1.1 缺陷清单

| # | 端点 | 现象 | 根因 | 严重度 |
|---|---|---|---|---|
| D1 | `GET /api/cache/stats` | 稳定 500（连测 3/3） | `backend/api/cache.py:36` 调用 `list_cache.size()`，但 `TTLCache` 无此方法 | P1 |
| D2 | `GET /api/security/entities/{id}` | 实体会返回 500 而非 404 | `backend/api/security.py:68-73` 先 raise `NotFoundException`，再被同函数 `except Exception` 捕获包装成 `InternalException` | P1 |
| D3 | `GET /api/knowledge/search?q=` | **任何非空查询**必 500（中/英/无匹配词均复现；纯空格短路 200） | `backend/services/federation_service.py:342` `title.lower()` 收到 `int 123`；脏数据 `llm-wiki-2.0/items/957e6ab21e3e.md` `title: 123` 被自研 frontmatter 解析器 `_coerce_scalar` 强转成 int | P1 |
| D4 | 同上模式 | 潜在，未全部触发 | `raise InternalException(f"` ：`backend/api/` 层 9 处（**全部集中在 security.py 单文件**）；backend 全域 **56 处 / 11 文件**（repository 45 + services 2）。实测确证的"吞 NotFoundException"站点 = **1**（get_entity） | P2 |
| D5 | 测试门禁 | 5243 passed 却漏掉 D1/D2/D3 | `test_feature_gates.py:139` 只断言 `!= 404`（硬编码 3 路径）；`test_cache.py` 从未调用 `.size()`；全 `backend/tests/` 无任何用例打 `/api/cache/stats` | P0(流程) |

### 1.2 逐条根因与证据

#### D1 `GET /api/cache/stats` → 500

**证据**（连测 3 次全 500，42ms）
```
500 GET /api/cache/stats   {"code":"INTERNAL",...}
```
本地直调复现：
```
AttributeError: 'TTLCache' object has no attribute 'size'
```
`backend/cache.py` 的 `TTLCache` 暴露的公开接口是
`clear/evictions/get/hits/invalidate/invalidations/keys/maxsize/misses/name/pop/stats/ttl`，
**没有 `size`**；而它的 `stats()` 返回的 dict 里本来就含 `"size"` 键。
路由却写成了 `size()` 调用 + `**stats()` 展开，属于"重复取一个不存在的属性"。

**修复**: 删除 `list_cache.size()` / `detail_cache.size()` 两行，只保留 `**xxx.stats()`。

#### D2 `GET /api/security/entities/{id}` → 缺失实体返回 500

**证据**
```
GET /api/security/entities/CVE-2024-0001   -> 200  (真实实体)
GET /api/security/entities/NOPE-9999       -> 500  {"message":"get entity failed: entity NOPE-9999 not found"}
```
源码 `backend/api/security.py`（get_entity :63；try :65 → raise NotFound :69 → except Exception :71 → raise Internal :73，行号经 reviewer 逐行核对）：
```python
try:
    row = _repo.get_entity(entity_id)
    if not row:
        raise NotFoundException(f"entity {entity_id} not found")   # ← 意图 404
    return {"ok": True, "item": row}
except Exception as e:                                            # ← 把上面自己抛的 404 也吞了
    raise InternalException(f"get entity failed: {e}")            # ← 变成 500
```
`except Exception` 在 Python 里捕获的是 `BaseException` 之外的**一切**，包括自己刚抛出的
业务异常。这是"既想 404 又想兜底"的经典自反陷阱。

**修复**: `raise NotFoundException(...)` 改为在 `try` **之外**（先取 row 再判断），
或在 `except InternalException/NotFoundException: raise` 之前显式 re-raise。

#### D3 `GET /api/knowledge/search?q=安全` → 500

**证据**（0.87s，稳定；**中文和英文都挂**）
```
500 GET /api/knowledge/search?q=安全      (0.87s)
500 GET /api/knowledge/search?q=security  (稳定)
500 GET /api/knowledge/search?q=zzzznotaword (二次审计补测: 无匹配词也 500——
    遍历在 score 判定前就撞上脏 title, 与查询内容无关)
200 GET /api/knowledge/search?q=___(纯空格)  (空查询短路返回, 不进遍历)
```
> 关键修正：这不是"中文查询问题"，而是"**只要查询词非空**就会遍历全部 wiki 文件（当前 5156 个），
> 必然撞上那 1 条脏 title"。英文查询同样 500 —— 严重度比初判更高。
traceback 定位：
```
backend/api/knowledge_items.py:116  return do_search(query=q, limit=limit)
backend/services/federation_service.py:342  title_low = title.lower()
AttributeError: 'int' object has no attribute 'lower'
```
直接原因是数据：`llm-wiki-2.0/items/957e6ab21e3e.md` 的 frontmatter 写的是
```yaml
title: 123
```
机制精确化（二次修订）：frontmatter 不是 pyyaml 解析，而是 `backend/services/knowledge_sync.py`
自研解析器；其 `_coerce_scalar`（:90，:147/:156 两处调用）对"看起来是数字"的标量做
`int(value)` 强转——`123` 因此在**入库/读取层**就变成 int，且无 schema 校验拦截。
扫描全部 wiki items（报告初版 5147 个，复核时为 **5156** 个，差 9 个为两次扫描间的正常 ingest
时间漂移；"仅 1 例非字符串 title"的核心断言经 reviewer 用仓库真源复算成立），说明这是一条
脏数据，但概率不为零 —— 任何一次 ingest 写入数字标题都会再次触发。

**修复（数据侧 + 代码侧都要）**
1. 数据侧：`llm-wiki-2.0/items/957e6ab21e3e.md` 的 `title` 改成带引号的字符串 `"123"`；
2. 代码侧：`federation_service.search` 用 `str(title)` 兜底，且 frontmatter schema 增加
   `title: str` 类型校验，让脏数据在写入时就被拒（现行 `_SCHEMA.md` 未拦）。

#### D4 吞异常反模式（潜在，数字经二次审计修正）

- `raise InternalException(f"...")` 直接包：**`backend/api/` 层 9 处，全部在 `security.py` 单文件**
  （初版误写"全仓扫描 9 处"）；扩展到 **backend/ 全域为 56 处 / 11 文件**
  （repository/ 45 处 + services/ 2 处）—— F9 的改造面被初版低估约 6 倍。
- **实测确证**吞掉 `NotFoundException` 的站点只有 **1 处**：`security.py` get_entity（见 D2）。
- `backend/api/attention_events_api.py:64` 经复核为**正确**写法（`except NotFoundException: raise`
  在 `except Exception` 之前），初版把它计入"同模式 3 处"属误报，已剔除。
- 其余 55 处是否也吞业务异常未逐一验证，属"潜在"而非"确证"。

**修复**: 抽出 `raise_backend_error(e, prefix)` 帮助函数，或在 `except Exception` 前统一
re-raise `HotspotException` 子类。当前只有 D2 一处已证实，其余 8 处建议逐一排查。

#### D5 测试门禁为什么没拦住（根因，最重要）

- `backend/tests/test_feature_gates.py:139` `test_core_endpoints_not_404` 只断言
  `resp.status_code != 404`，**500 也算通过** ⇒ D1/D2 永远逃逸。
- `backend/tests/test_cache.py` 覆盖的是 `TTLCache.stats()` **返回值**，
  从未测试路由层的 `list_cache.size()` 调用 ⇒ D1 逃逸。
- `federation_service` 的搜索没有中文查询的用例 ⇒ D3 逃逸。
- 结果：**5243 个测试全绿，线上仍有 3 个 5xx**。

---

## 2. 第一性原理分析

### 2.1 第一性原理：接口"正确"的公理是什么

一个 HTTP 接口要同时满足三条独立公理，缺一不可：

| 公理 | 含义 | 违反后果 |
|---|---|---|
| **A1 可寻址** | 路由已注册，spec 中可见 | 404 |
| **A2 可执行** | 给定**合法、类型正确**的参数，不抛未捕获异常 | 500 |
| **A3 语义诚实** | 状态码如实反映结果（不存在→404；参数非法→422；成功→2xx） | 客户端误判 |

**现状**：测试门禁只校验 A1（"路由在不在"）和 A2 的**无参 happy path**，
**完全没有系统性校验 A3**，A2 也只覆盖了 author 自己写的少量参数组合。

### 2.2 为什么是这三个缺陷而不是别的

把 3 个 5xx 放回公理框架看，它们不是随机的，而是**三个必然失守点**：

- **D1 → A2 失守（接口面）**：路由里调用了类型上不存在的方法。
  这说明 `TTLCache` 的公开 API 与调用方**没有编译期约束**（Python 动态类型 +
  没有 mypy 门禁），且没有"每个路由必须有冒烟测试"的机械保证。
- **D2 → A3 失守（语义面）**：`except Exception` 把业务异常吞成 500。
  这是"宽 catch" 与"业务异常层级"的冲突 —— 语言层面允许，工程层面必须禁止。
- **D3 → A2 失守（数据面）**：接口把外部不可信数据（wiki frontmatter）
  当成了强类型值。A2 的隐含前提是"系统内部数据满足其契约"，但**该前提从未被 schema 强制**。

三条共同指向同一个第一性原理结论：
> **"接口健康"不能靠"测试通过"来证明，只能靠"对接口面 + 数据面 + 错误面分别有机械校验"来证明。**

### 2.3 为什么 5243 个测试没有拦住

用第一性原理拆"测试能不能抓住 500"：
一件测试要抓住 500，必须同时具备：
1. **触达该路由**（覆盖路由层）；
2. **输入触发被误用的那条代码路径**；
3. **断言严格到 5xx 也不放过**（不能只断言 `!= 404`）。

三者缺一，500 就漏。当前：
- D1 缺 (1)：路由 `/api/cache/stats` 没有任何行为测试；
- D2 缺 (2)：没人测"不存在的实体"；
- D3 缺 (2)：没人测**中文**查询；
- D1/D2 同时缺 (3)：`!= 404` 让 500 通行。

**这不是"测试写得少"，而是"测试的目标函数错了"**：测试目标是"作者预期的路径能跑通"，
而不是"接口在合法输入谱系内不崩、在异常输入下语义正确"。
后者需要一个**生成式的全路由冒烟**，而不是人力枚举。

---

## 3. 修复建议（按性价比排序）

### P0 — 立即（3 行内）

| # | 文件 | 改动 |
|---|---|---|
| F1 | `backend/api/cache.py:36-39` | 删除 `size()` 调用，只留 `**stats()` |
| F2 | `backend/api/security.py:63-73` | `NotFoundException` 移出 `try`，或 `except NotFoundException: raise` |
| F3 | `llm-wiki-2.0/items/957e6ab21e3e.md` | `title: 123` → `title: "123"` |
| F4 | `backend/services/federation_service.py:342` | `str(title).lower()` 兜底 |

### P1 — 本批（防回归）

| # | 改动 | 理由 |
|---|---|---|
| F5 | 新增 `backend/tests/test_route_smoke.py`：对 **全部已注册 GET 路由**用 `TestClient` 打一遍，断言 `status < 500`（允许 4xx） | 这是唯一能机械抓住 D1/D2 类缺陷的门禁 |
| F6 | 把 `test_core_endpoints_not_404` 改名并断言 `status not in (404, 500)` + 覆盖 `CORE_PATHS` 全集 | 修正错误的目标函数 |
| F7 | `federation_service` 增加中文查询用例 | 抓住 D3 类 |
| F8 | frontmatter schema 增加 `title: str` 校验，ingest 时拒绝非字符串 | 从数据面根除 D3 |

### P2 — 结构（可选）

| # | 改动 |
|---|---|
| F9 | 抽统一错误包装 helper，替换 `except Exception → InternalException`；改造面按二次审计为 **backend 全域 56 处 / 11 文件**（非初版 9 处），建议先做 api 层 9 处 + repository 高频 16 处（hotspot_repo.py） |
| F10 | `mypy` / `pyright` 只对 `backend/api/` + `backend/services/` 开启（D1 类可由静态检查直接拦下） |
| F11 | 清理前端死代码：`frontend/src/api/settings/ops.ts` 的 `/api/skill-registry*` 4 个函数（后端已 404，无组件调用） |

---

## 4. 附：本轮未覆盖的部分（诚实声明）

| 类别 | 数量 | 原因 |
|---|---|---|
| 写操作（POST/PUT/PATCH/DELETE 共 188） | 188 | 会改数据/触发采集/触发 LLM，本次只读约束下未测 |
| 带外部网络副作用的 GET | 1（`/api/proxy/test`） | 会出网，主动排除 |
| SSE 长连接 `/api/events` | 1 | 未计入 224；另以 `curl -m 3` 手工验证 200 + `text/event-stream` 有事件流（不计入分桶） |
| 根路径 `/`（GET，openapi 内声明） | 1 | 属前端静态资源入口，非 API 面，排除；reviewer 指出后补此声明 |
| 需真实业务 ID 的 GET | 16 个 404 | 已用库内真实 ID 测，404 属"该数据不存在"的正常语义 |

> 对 reviewer 意见④的反检：其称 `/api/digests/latest` 未覆盖——经复核**不成立**，
> 该路径在 results1.json 内有记录且 200。`/`、`/api/events` 两条属实，已补上表。
| 前端实际渲染面 | 未测 | 本次只做接口层；UI 层需另起浏览器实测 |

> 上述 188 个写操作如果要测，建议用"临时数据根 + 全 gate 开"的 isolated app fixture
> （仓库已有 `temp_db` / `build_app` 设施），而不是打生产库。

---

## 5. 实测证据文件

- `/tmp/api_test/targets.json` / `results1.json` — 165 个无参 GET 的原始响应
- `/tmp/api_test/targets2.json` / `results2.json` — 59 个带参 GET 的原始响应
- `/tmp/api_test/probe.py` — 实测脚本（并发 8，超时 25s，仅读）
- `backend/logs/app.log` — D3 的完整 traceback（loguru 格式化，含变量取值）

---

## 6. 二次审计与修订记录（2026-12-16 10:45–11:05）

独立只读 reviewer（无上下文）对本文档 8 项断言逐条复算，输出
`reviews/B-API-FULLSWEEP-RECHECK.md`。判定汇总：

| 断言 | reviewer 判定 |
|---|---|
| ① openapi 口径 348/398 与方法分布 | 成立 |
| ② D1（500 复现、cache.py:36、TTLCache 无 size） | 成立 |
| ③ D2（NOPE→500 / 真实→200、吞异常结构） | 成立 |
| ④ D3（双语义 500、脏文件、:342 无兜底、全量扫描仅 1 例） | 成立（文件数 5147→5156 为漂移） |
| ⑤ D5（!=404 断言、3 硬编码路径、tests 零触达 cache/stats、collect=5243） | 成立 |
| ⑥ 数字抽查（api 层 9 处、attention 为正确 re-raise） | 成立（但暴露 D4 范围表述失实） |
| ⑦ 修复可行性（F1/F4 内存验证） | 成立 |
| ⑧ §0 数字自洽 | **不成立**（225≠224 双重计数 + 224 系请求数非 operation 数） |

**三个核心缺陷 D1/D2/D3 经独立复测全部成立，根因与修复建议均成立；失守点集中在统计口径与 D4 范围表述。**

本文档已按 reviewer 意见①②③④(半)⑤⑥完成修订（§0 双口径、D4 计数、D3 机制与漂移、§4 补漏）；
其中意见④的 `/api/digests/latest` 部分经反检证伪，已在 §4 注明。
