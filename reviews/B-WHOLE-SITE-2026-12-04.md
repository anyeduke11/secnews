# 断言复核：A1–A5（2026-12-04）

## 复核基线

- 仓库：`/Users/duke/Documents/hotspot`
- HEAD：`1733976`（`git rev-parse --short HEAD`，退出码 0）
- 工作树：复核开始前已存在多项未提交改动；本复核未修改业务代码、未执行 git mutation。
- 证据来源：仓库源码、只读 SQLite 查询、HTTP GET、真实浏览器 DOM/同页导航观察。
- 未读取任何既有审计结论；未执行 POST/PUT/DELETE、VACUUM/REINDEX 或数据库写入。
- 浏览器自动化工具在忽略目录 `.playwright-mcp/` 自动生成会话快照/日志；受版本控制文件未因浏览器观察改变。本文件是唯一人工写入的仓库文件。

## A1–A5 结论表

| ID | 断言 | 结论 | 关键证据 |
|---|---|---|---|
| A1 | `wiki_read` 仍读旧 `knowledge/` 根；真实 `llm-wiki-2.0/items/*.md` 经 `/api/wiki/read` 返回 404 | **成立** | 源码根目录硬编码为 `knowledge`；真实文件存在且旧根无同名文件；GET 返回 HTTP 404 / `文件不存在` |
| A2 | 日报 SQL 固定 `LIMIT 200` 且以返回行数作 `total`；当日真实非 fallback 热点 316 条，API 日报显示 200 | **成立** | 只读 COUNT=316；API HTTP 200，`total=200`、`stats.events=200`、`stats.selected=200` |
| A3 | `/api/reviews/due?enrich=1&limit=50` 当前到期卡全部源条目缺失；前端显示“源条目已删除” | **成立** | API HTTP 200，`count=2`，两条 `title/excerpt` 均为 `null`；浏览器卡片显示“源条目已删除” |
| A4 | `SettingsPage.activeSection` 只在 `useState` 初始化读 query；同页导航到 `/settings?cat=ai` 后仍为总览 | **成立** | 源码无后续 query 同步；浏览器 URL 已变且同文档 marker 保留，但 `aria-current=page` 仍为“总览” |
| A5 | 最多连续 6 次 GET `/api/maintenance/index-health` 可复现主库 FTS5 间歇性 integrity 异常 | **成立** | 6 次均 HTTP 200；5 次主库 `1 issues`，错误含 `hotspots_fts` / `fts5: corruption`，第 3 次为 `ok` |

## 逐条证据

### A1 — 成立

源码锚点：

- `backend/api/wiki_tools.py:26-30`：`KNOWLEDGE_DIR` 硬编码为仓库下 `knowledge/`。
- `backend/api/wiki_tools.py:83-88`：`wiki_read` 使用 `os.path.join(KNOWLEDGE_DIR, normalized)`，文件不存在即 404。
- `backend/wiki_fs/paths.py:1-5`、`backend/wiki_fs/paths.py:37-43`：声明 `llm-wiki-2.0/` 为唯一存档根，`ITEMS_DIR = wiki_root() / "items"`。
- `backend/config/__init__.py:145-151`：配置默认 `llm_wiki_v2=True`，路径为 `BASE_DIR.parent / "llm-wiki-2.0"`。

实际命令：

```bash
for f in llm-wiki-2.0/items/b970a61d68d6.md knowledge/items/b970a61d68d6.md; do
  if test -f "$f"; then
    printf '%s exists size=' "$f"; wc -c < "$f"
  else
    printf '%s MISSING\n' "$f"
  fi
done
curl -sS -i 'http://127.0.0.1:8000/api/wiki/read?path=items%2Fb970a61d68d6.md'
printf 'curl_exit=%s\n' "$?"
```

关键输出：

```text
llm-wiki-2.0/items/b970a61d68d6.md exists size=     490
knowledge/items/b970a61d68d6.md MISSING
HTTP/1.1 404 Not Found
...
{"code":"E_NOT_FOUND","error_code":"E_NOT_FOUND","retryable":false,"message":"文件不存在",...}
curl_exit=0
```

判定：真实文件位于配置真源，但 `wiki_read` 从旧根读取并返回 404，断言成立。

### A2 — 成立

源码锚点：

- `backend/services/daily_report_overview_service.py:61-75`：当日热点查询固定 `LIMIT 200`。
- `backend/services/daily_report_overview_service.py:285-287`：`items = _fetch_today_data(...)` 后 `total = len(items)`。
- `backend/services/daily_report_overview_service.py:323-335`：响应 `total`、`stats.events`、`stats.selected` 均来自该行数。
- `backend/api/reports.py:45-48`：`GET /api/reports/daily/overview` 直接调用上述服务。
- `frontend/src/components/report/DailyReport.tsx:56-72`、`frontend/src/components/report/DailyReport.tsx:110-123`：页面直接渲染 API 的 `total` / `stats.events` / `stats.selected`。

实际命令：

```bash
sqlite3 -readonly -header -column backend/hotspot.db \
  "SELECT COUNT(*) AS today_non_fallback FROM hotspots
   WHERE ingested_at >= '2026-12-03T16:00:00+00:00'
     AND ingested_at <  '2026-12-04T15:59:59+00:00'
     AND is_fallback = 0;"
printf 'sqlite_exit=%s\n' "$?"

curl -sS -w '\nHTTP_STATUS=%{http_code}\n' \
  'http://127.0.0.1:8000/api/reports/daily/overview' |
  .venv/bin/python -c 'import sys,json; raw=sys.stdin.read(); body,status=raw.rsplit("\nHTTP_STATUS=",1); d=json.loads(body); print(json.dumps({"http_status":status,"date":d.get("date"),"total":d.get("total"),"stats":d.get("stats"),"other_news_len":len(d.get("other_news",[])),"highlights_len":len(d.get("highlights",[]))},ensure_ascii=False,indent=2))'
printf 'pipeline_exit=%s\n' "$?"
```

关键输出：

```text
today_non_fallback
------------------
               316
sqlite_exit=0
{
  "http_status": "200\n",
  "date": "2026年12月4日 · 周五",
  "total": 200,
  "stats": {
    "events": 200,
    "selected": 200,
    "sources": 12,
    "reading_time": 100
  },
  "other_news_len": 50,
  "highlights_len": 5
}
pipeline_exit=0
```

判定：真实计数 316 > 200，API 仍显示 200，且前端页面使用同一字段，断言成立。

### A3 — 成立

源码锚点：

- `backend/api/reviews.py:39-46`、`backend/api/reviews.py:102-108`：`enrich=1` 调用 `enrich_rows`。
- `backend/services/review_enrich.py:23-41`：hotspot  enrich 从 `hotspots` 取标题/摘要。
- `backend/services/review_enrich.py:73-97`：源行未命中时 `title/url/category/excerpt` 全部置 `None`。
- `frontend/src/components/knowledge/ReviewMode.tsx:169-177`：`orphan = !enrichTitle && !hasDetail`，标题回退为“源条目已删除”。
- `frontend/src/components/knowledge/review/ReviewFlipCard.tsx:99-113`：孤儿卡显示“源条目已删除 · 评分后离开队列”。

实际命令：

```bash
curl -sS -w '\nHTTP_STATUS=%{http_code}\n' \
  'http://127.0.0.1:8000/api/reviews/due?enrich=1&limit=50' |
  .venv/bin/python -c 'import sys,json; raw=sys.stdin.read(); body,status=raw.rsplit("\nHTTP_STATUS=",1); d=json.loads(body); items=d.get("items",[]); print(json.dumps({"http_status":status,"count":d.get("count"),"items_len":len(items),"all_title_empty":all(not (x.get("title") or "").strip() for x in items),"all_excerpt_empty":all(not (x.get("excerpt") or "").strip() for x in items),"entity_types":sorted({x.get("entity_type") for x in items}),"sample":items[:3]},ensure_ascii=False,indent=2))'
printf 'pipeline_exit=%s\n' "$?"
```

关键输出：

```text
{
  "http_status": "200\n",
  "count": 2,
  "items_len": 2,
  "all_title_empty": true,
  "all_excerpt_empty": true,
  "entity_types": ["hotspot"],
  "sample": [
    {
      "entity_id": "ai_小互AI_1b8d52a1396d",
      "title": null,
      "url": null,
      "category": null,
      "excerpt": null
    },
    {
      "entity_id": "reddit_IT之家_b05ae429e1e2",
      "title": null,
      "url": null,
      "category": null,
      "excerpt": null
    }
  ]
}
pipeline_exit=0
```

真实浏览器观察：

```text
Playwright navigate: http://127.0.0.1:8898/knowledge/review
Page title: 热点地图 - SecNews
Console: 0 errors, 2 warnings
Find text "源条目已删除": 4 matches
首个卡片：
  源条目已删除 · 评分后离开队列
  heading "源条目已删除" [level=4]
  ai_小互AI_1b8d52a1396d
  源条目已删除，无法查看内容 — 请直接自评，该项将离开队列
```

判定：当前到期卡共 2 条，全部 enrich 字段为空；浏览器实际渲染孤儿标记，断言成立。

### A4 — 成立

源码锚点：

- `frontend/src/components/settings/SettingsPage.tsx:10`：仅导入 `useState`，未导入 `useEffect`。
- `frontend/src/components/settings/SettingsPage.tsx:46-49`：`locationSearch` 只在 `useState` 初始化时读取一次。
- `frontend/src/components/settings/SettingsPage.tsx:134-145`：导航 active 完全由 `activeSection` 决定；点击导航只调用 `setActiveSection`，不回写 query。

真实浏览器同页导航观察（页面已通过应用内链接进入 `/settings`，无整页重载）：

```js
window.__a4Marker = 'same-document';
history.pushState({}, '', '/settings?cat=ai');
window.dispatchEvent(new PopStateEvent('popstate', { state: {} }));
// 300ms 后读取 URL、aria-current、marker 与内容区
```

关键输出：

```json
{
  "before": {
    "url": "http://127.0.0.1:8898/settings",
    "active": "总览\n体检 · 版本 · 快速跳转",
    "marker": "same-document"
  },
  "after": {
    "url": "http://127.0.0.1:8898/settings?cat=ai",
    "active": "总览\n体检 · 版本 · 快速跳转",
    "marker": "same-document",
    "nav": "总览 · 9 个区段",
    "contentStart": "为什么需要这张仪表盘 ..."
  }
}
```

判定：URL 已变为 `?cat=ai`，且 marker 证明未发生文档重载，但 active 区段与总览内容均未变化，断言成立。

### A5 — 成立

源码锚点：

- `backend/api/maintenance_db_api.py:37-48`：`GET /api/maintenance/index-health` 默认 `mode=full`，调用 `index_health`。
- `backend/services/maintenance_service.py:163-175`：执行 `PRAGMA "<schema>".integrity_check(100)`；非单条 `ok` 即记录 issues 与错误文本。

实际命令（连续 6 次 GET）：

```bash
for i in 1 2 3 4 5 6; do
  curl -sS -w '\n%{http_code}' \
    'http://127.0.0.1:8000/api/maintenance/index-health' |
  I="$i" .venv/bin/python -c 'import sys,json,os; raw=sys.stdin.read(); body,status=raw.rsplit("\n",1); d=json.loads(body); s=next((s for s in d.get("schemas",[]) if s.get("schema")=="main"),{}); print("attempt=%s http=%s main_check=%s main_errors=%s totals=%s" % (os.environ["I"],status,s.get("check"),json.dumps(s.get("check_errors",[]),ensure_ascii=False),json.dumps(d.get("totals",{}),ensure_ascii=False)))'
  printf 'attempt_%s_pipeline_exit=%s\n' "$i" "$?"
done
```

关键输出：

```text
attempt=1 http=200 main_check=1 issues main_errors=["fts5: corruption found reading blob 962072674419 from table \"hotspots_fts\""] totals={"user_indexes":261,"auto_indexes":72,"schemas_ok":1,"schemas_total":2}
attempt_2 http=200 main_check=1 issues main_errors=["fts5: corruption found reading blob 962072674419 from table \"hotspots_fts\""] totals={"user_indexes":261,"auto_indexes":72,"schemas_ok":1,"schemas_total":2}
attempt=3 http=200 main_check=ok main_errors=[] totals={"user_indexes":261,"auto_indexes":72,"schemas_ok":2,"schemas_total":2}
attempt=4 http=200 main_check=1 issues main_errors=["fts5: corruption found reading blob 962072674419 from table \"hotspots_fts\""] totals={"user_indexes":261,"auto_indexes":72,"schemas_ok":1,"schemas_total":2}
attempt=5 http=200 main_check=1 issues main_errors=["fts5: corruption found reading blob 962072674419 from table \"hotspots_fts\""] totals={"user_indexes":261,"auto_indexes":72,"schemas_ok":1,"schemas_total":2}
attempt=6 http=200 main_check=1 issues main_errors=["fts5: corruption found reading blob 962072674419 from table \"hotspots_fts\""] totals={"user_indexes":261,"auto_indexes":72,"schemas_ok":1,"schemas_total":2}
attempt_1_pipeline_exit=0
...
attempt_6_pipeline_exit=0
```

判定：6 次内复现 5 次主库非 ok，错误明确包含 `hotspots_fts` 与 `fts5: corruption`，且中间存在一次 `ok`，符合“间歇性”断言。

## 无法判定项

无。A1–A5 均获得源码与运行时/浏览器证据支持。

## 复核范围外

- 未评价上述问题的影响优先级、根因修复方案或改造成本。
- 未运行完整测试套件，未审查其他页面或其他审计断言。
- 未读取 `docs/audit/WHOLE_SITE_UX_CODE_AUDIT_2026-12-04.md` 或任何既有审计结论。
- 未执行任何写接口、数据库写操作、VACUUM/REINDEX、git mutation。
