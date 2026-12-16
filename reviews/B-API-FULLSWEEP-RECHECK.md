# B-API-FULLSWEEP-RECHECK — 对 docs/audit/API_FULLSWEEP_2026-12-16.md 的独立复核

> 复核人：api-recheck（无上下文只读 reviewer）· 2026-12-16 10:45–10:55 +08:00
> 方法：只读 curl GET（-m 10）+ 仓库源码直读 + .venv/bin/python3 内存复算；未跑全量测试；未修改任何被审计文件。
> 结论口径：成立 / 不成立 / 无法判定。

# 复核结论

| # | 断言 | 报告口径 | 我的复算结果 | 判定 |
|---|------|---------|-------------|------|
| 1 | openapi 口径 | paths/operations = 348/398；get210/post145/put14/delete15/patch14 | 实测 GET /openapi.json：paths=348，operations=398，方法分布 get 210 / post 145 / put 14 / delete 15 / patch 14（210+145+14+15+14=398） | **成立** |
| 2 | D1 | /api/cache/stats 稳定 500；cache.py:36 调 `list_cache.size()`；TTLCache 无 size 方法且 stats() 含 "size" 键 | 连测 3/3 HTTP 500（19–47ms，body `{"code":"INTERNAL",...}`）；`backend/api/cache.py:36` = `"size": list_cache.size(),`（:40 另有 detail_cache.size()）；`backend/cache.py` TTLCache 公开方法仅 clear/get/invalidate/keys/pop/stats，`hasattr(list_cache,'size')=False`，直调报 `AttributeError: 'TTLCache' object has no attribute 'size'`；`stats()`（:178-188）返回 dict 含 `"size"` 键（:181） | **成立** |
| 3 | D2 | NOPE-9999→500、CVE-2024-0001→200；get_entity 内 NotFoundException 被 except Exception 吞重包 InternalException | 实测 NOPE-9999→500，message `get entity failed: entity NOPE-9999 not found`（与报告逐字一致）；CVE-2024-0001→200。源码 `backend/api/security.py`：get_entity :63，`try:` :65，`raise NotFoundException(...)` :69，`except Exception as e:` :71，`raise InternalException(f"get entity failed: {e}")` :73 —— 结构所述 | **成立** |
| 4 | D3 | q=安全 与 q=security 均 500；脏数据 957e6ab21e3e.md `title: 123` 无引号；federation_service.py:342 `title.lower()` 无 str() 兜底；5147 文件中仅 1 个非字符串 title | 两查询均实测 500。脏文件 frontmatter 第 3 行 `title: 123`（无引号）✓；`backend/services/federation_service.py:342` = `title_low = title.lower()`，上一行 `title = fm.get("title", "") or ""` 无类型兜底 ✓；用仓库自身 `parse_frontmatter`（knowledge_sync.py，含 `_coerce_scalar` 数字强转）扫 `llm-wiki-2.0/items/*.md`：**恰好 1 个非字符串 title，即 957e6ab21e3e.md（int 123）** ✓。但当前文件总数 = **5156**（非 5147，报告扫描后新增 9 个文件） | **成立**（总数 5147→5156 为时间漂移，"仅 1 个"核心断言复算成立） |
| 5 | D5 测试门禁 | test_core_endpoints_not_404 只断言 !=404、硬编码 3 路径；test_cache.py 无 .size() 调用；collect=5243 | `backend/tests/test_feature_gates.py:139` 定义该测试，:143 硬编码恰 3 个路径（/api/health、/api/settings/features、/api/hotspots），:145 断言仅 `resp.status_code != 404` ✓；`grep -n '\.size()' backend/tests/test_cache.py` 无匹配 ✓；另 `grep -rn "cache/stats" backend/tests/` 亦无匹配（路由级零覆盖，支持 D5 结论）；collect-only 实跑输出 `5243 tests collected in 1.58s` ✓ | **成立** |
| 6 | 数字抽查 | `raise InternalException(f"` 在 backend/api/*.py 共 9；attention_events_api.py 为正确 re-raise | `grep -c` 合计恰 9 ✓（注意：**9 处全部位于 backend/api/security.py 单文件**，其余 api 文件为 0）；`backend/api/attention_events_api.py:64` `except NotFoundException: raise` 在 `except Exception` :66 之前 —— 正确写法 ✓。但报告 D4 称此 9 为"**全仓**扫描"：扩展到 backend/ 全域实为 **56 处 / 11 个文件**（repository/ services/ 另有 47 处） | **成立**（任务所问两个复算点均对；"全仓 9 处"的范围表述见问题清单①） |
| 7 | 修复可行性 | F1 删 size() 只留 `**stats()` 可行；F4 `str(title).lower()` 可兜底 | 内存验证：`{**list_cache.stats()}` 正常展开且自带 `size` 键（keys: evictions/hits/invalidations/maxsize/misses/size/ttl）→ F1 删两行后响应不丢 size 字段 ✓；`str(123).lower()=='123'` → True ✓ | **成立** |
| 8 | §4 未覆盖声明与 §1 数字自洽 | 224=165+59；224=181+21+3+16+3（编码误报"已排除"）；另列超时 1 | ① 165+59=224 与 /tmp/api_test/targets*.json 行数吻合 ✓；写操作 188=398−210 ✓；proxy/test 确未在证据中出现 ✓。② 但证据文件严格状态分布为 **200:181 / 422:21 / 500:2 / 404:16 / status-0:4**（4 = 1 超时 + 3 客户端 URL 编码错误），合计恰 224。报告表 181+21+**3**+16+3+1 = **225 ≠ 224**：(a) 5xx 在 224 次请求内实为 **2**（cache/stats 与 security/entities 各 1），第 3 个 5xx（knowledge/search 非空 q）不在 224 次里——sweep 中该端点无 q 探针得 422、带中文 q 探针是客户端 UnicodeEncodeError（status 0），500 是事后手工探针确认，不应计入"本轮实测 224"的分桶；(b) 编码误报 3 标注"已排除"却在算术上被计入 224；(c) 超时 1 在 224 之内却无处安放。③ 224 是**请求例次数**不是 operation 数：按 openapi 模板归并，本轮实际覆盖 **206 个不同 GET operation**；且 `/`、`/api/digests/latest`、`/api/events` 3 个 GET operation 未覆盖也未在 §4 声明 | **不成立**（数字间不能自洽，见①②③；缺陷本身 D1/D2/D3 经独立实测均真实存在，只是统计口径矛盾） |

# 复算命令与证据

## 项 1 — openapi
```
TOKEN=$(cat /Users/duke/Documents/hotspot/backend/data/api_token)
curl -s -m 10 -H "X-Hotspot-Token: $TOKEN" http://127.0.0.1:8000/openapi.json -o /tmp/recheck_openapi.json
.venv/bin/python3 -c "…统计 paths/operations/方法分布…"
```
实际输出：
```
paths: 348
operations: 398
method dist: {'get': 210, 'post': 145, 'put': 14, 'delete': 15, 'patch': 14}
```

## 项 2 — D1
```
for i in 1 2 3; do curl -s -m 10 -w "HTTP %{http_code}\n" -H "X-Hotspot-Token: $TOKEN" http://127.0.0.1:8000/api/cache/stats; done
```
实际输出：`try1 HTTP 500 (0.047s) / try2 HTTP 500 (0.023s) / try3 HTTP 500 (0.020s)`，body `{"code":"INTERNAL","error_code":"INTERNAL","retryable":true,...}`。
```
backend/api/cache.py:34-41 →  "list_cache": {"size": list_cache.size(), **list_cache.stats()},  # :36
                               "detail_cache": {"size": detail_cache.size(), ...}                 # :40
.venv/bin/python3:
  hasattr size: False
  public members (非 dunder): ['clear', 'get', 'invalidate', 'keys', 'pop', 'stats']
  direct call raises: AttributeError("'TTLCache' object has no attribute 'size'")
  stats keys: ['evictions','hits','invalidations','maxsize','misses','size','ttl']   # backend/cache.py:178-188，"size" 在 :181
```

## 项 3 — D2
```
curl … /api/security/entities/NOPE-9999    → HTTP 500  message "get entity failed: entity NOPE-9999 not found"
curl … /api/security/entities/CVE-2024-0001 → HTTP 200  {"ok":true,"item":{"id":"CVE-2024-0001",...}}
```
`backend/api/security.py` 实际行号：try :65 / raise NotFoundException :69（import :68）/ except Exception :71 / raise InternalException :73 —— 自抛业务异常被同函数宽 catch 吞掉重包，与报告一致。

## 项 4 — D3
```
curl "…/api/knowledge/search?q=%E5%AE%89%E5%85%A8" → HTTP 500
curl "…/api/knowledge/search?q=security"           → HTTP 500
head llm-wiki-2.0/items/957e6ab21e3e.md → 第3行 "title: 123"（无引号）
grep -n "title_low = title.lower()" backend/services/federation_service.py → 342
backend/api/knowledge_items.py:116 → return do_search(query=q, limit=limit)   # 与报告 traceback 一致
```
统计脚本（用仓库真源 `backend.services.knowledge_sync.parse_frontmatter`，即 search 路径实际使用的解析器）：
```
total: 5156 | parse->None: 0 | non-string title: 1
  ('llm-wiki-2.0/items/957e6ab21e3e.md', '123', 'int')
```
补充机制说明：该解析器不是 pyyaml，而是手写行解析 + `_coerce_scalar`（knowledge_sync.py:90-99）做 int()/float() 强转——`title: 123` 同样被强转成 int，报告"YAML 把裸数字解析成 int"的结论在真实代码路径下成立（论据的库名表述不精确，见问题清单③）。

## 项 5 — D5
```
backend/tests/test_feature_gates.py:139  def test_core_endpoints_not_404
:143  for path in ["/api/health", "/api/settings/features", "/api/hotspots"]:   # 恰 3 个
:145  assert resp.status_code != 404                                            # 500 放行
grep -n '\.size()' backend/tests/test_cache.py → 无匹配（exit 1）
grep -rn 'cache/stats' backend/tests/ → 无匹配
.venv/bin/python3 -m pytest backend/tests/ --collect-only -q -p no:cacheprovider | tail -2
  → 5243 tests collected in 1.58s
```

## 项 6 — 数字抽查
```
grep -c 'raise InternalException(f"' backend/api/*.py | grep -v ':0$' → backend/api/security.py:9（合计 9）
grep -rn 'except NotFoundException' backend/api/ → 仅 attention_events_api.py:64，且 :64-65 为
    except NotFoundException:
        raise
    （位于 except Exception :66 之前——正确 re-raise）
grep -rn 'raise InternalException(f"' backend/ --include='*.py' | wc -l → 56（分布于 11 文件，api/ 之外 47 处）
```

## 项 7 — 修复可行性（内存验证）
```
{**list_cache.stats()} 正常展开，keys 含 'size' → F1 删 size() 行不丢字段 ✓
str(123).lower() == '123' → True ✓
```

## 项 8 — 口径自洽
```
/tmp/api_test/targets.json 165 行 + targets2.json 59 行 = 224 ✓（证据文件尚存）
results*.json 严格状态分布: {200:181, 422:21, 500:2, 404:16, 0:4}  合计 224
  其中 500 仅 2 条: /api/cache/stats、/api/security/entities/nvd-cve-2024-3400（后者 message 与 D2 同型）
  status-0 四条: /api/interest/domains/recommendations(TimeoutError) + 3 条客户端 URL 错误
    （/api/knowledge/search?q=安全 与 /api/tags/suggest?q=安全 UnicodeEncodeError；
      /api/security/terminology/suggest?title=Agent hint injection InvalidURL）
  /api/knowledge/search 无 q 探针 → 422（计入 21），故 D3 的 500 不在 224 分桶内
模板归并后：224 请求覆盖 206 个不同 GET operation；未覆盖 GET op = {/, /api/digests/latest, /api/events, /api/proxy/test}
写操作 188 = 145+14+15+14 = 398−210 ✓
```

# 发现的报告问题

1. **D4 范围表述失实（最重要）**："全仓扫描 `raise InternalException(f"...")` 共 9 处" —— 9 只是 `backend/api/*.py` 口径，且全部集中在 security.py 单文件；扩展到 `backend/` 全域实为 **56 处 / 11 文件**（repository 9 个文件 + services 1 个）。按"全仓"口径该缺陷面被低估了 5 倍，F9 的改造范围也相应被低估。
2. **§0 数字不能自洽（= 项 8 判定不成立的依据）**：分类行求和 181+21+3+16+3+1=225≠224。证据文件实际为 5xx=**2**（第三个 5xx 是事后手工探针）、"已排除"的编码误报 3 仍被计入 224、超时 1 在 224 内却在分类表中无处安放。建议改为双口径陈述："224 次请求（206 个 distinct GET operation）中 2 个服务端 500；另经手工探针确证 /api/knowledge/search 非空 q 500，缺陷总数 3"。
3. **"224 个 operation" 措辞不准**：224 是请求例次数（同一 operation 的多参数组合重复计入），distinct GET operation = 206。
4. **§4 诚实声明有遗漏**：除已声明的 proxy/test 外，`/`（根路径）、`/api/digests/latest`、`/api/events`（SSE）3 个 GET operation 本轮未覆盖，未列入未覆盖表。
5. **D4 "另有 3 处同模式"计数混乱**：security.py:68 是 import 行、:69 是同一个 raise 站点（应为 1 处）；attention_events_api.py:64 是正确写法不应计入"吞异常"数。实际"吞 NotFoundException"确证站点 = 1（get_entity）。
6. **小漂移**：wiki items 文件数现为 5156（报告 5147，报告后新增 9 个，非错误但复跑者会看到不同数）；D3 根因表述"YAML 解析成 int"的机制实为仓库自写 `_coerce_scalar` 强转（结论仍对）。
7. **报告行号引用基本准确**：cache.py:36、security.py:68-73、federation_service.py:342、test_feature_gates.py:139 均逐行命中；两个 500 响应 message 逐字吻合。

## 复核环境与文件指纹
- 后端 0.8.12（响应 version 字段），工作区 /Users/duke/Documents/hotspot
- 复核期间未修改任何被审计文件；唯一新增文件 = 本复核文件（reviews/ 目录已存在）
- 证据文件 /tmp/api_test/（5 个，Dec 16 00:08–00:13 生成）尚存并已交叉核对
