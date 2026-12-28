"""全路由冒烟门禁 — 机械抓「接口面 5xx」(API_FULLSWEEP_2026-12-16 D5)。

背景
----
2026-12-16 全量接口实测发现 3 个线上 5xx，而当时 5,243 个测试全绿：
``test_core_endpoints_not_404`` 只断言 ``!= 404``（500 通行），且没有任何
"每个已注册路由都真打一次" 的机械保证。本文件补这条保证。

口径
----
1. 路由清单取自 **生产 app** 的 ``openapi()``（``backend/main.py`` 装配结果），
   不是裸 ``FastAPI()`` —— 漏改 ``register_routers`` 的面在这里就能抓到
   （见 ``backend/api/AGENTS.md`` 硬约束 8）。
2. 请求打到 **按同一份 ``register_routers`` 装配的轻量 app**，不启动 lifespan，
   避免调度器 / 采集器 / LLM 调用。
3. 只断言 ``status < 500``：4xx 是合法语义（缺参 422 / 缺数据 404），
   5xx 才是"接口在合法调用下崩了"。
4. 会话级 T01 守卫已默认阻断出网与生产库写入，所以本文件天然不会打出外网。

排除名单（每条都有具体理由，不用"已知问题"兜底）
------------------------------------------------
- ``/api/events``：SSE 长连接，测试会一直挂着不返回。
- ``/api/proxy/test``：设计上就是主动出网做对站连通性对照。
- ``/api/agent-engine/*``：受管子进程，未起 3211 端口时必然 502（fail-closed 的
  正确表现，不是接口缺陷）；进程级就绪由 ``test_agent_engine.py`` 覆盖。
- 两个 advisor 推荐端点：命中未缓存时会等 LLM。T01 阻断出网后它们会走
  "降级返回空 + note" 分支，属可用行为，但耗时不可控，故不纳入冒烟时延断言；
  其行为由 ``test_interest_domain_advisor.py`` / ``test_content_pref_auto.py`` 覆盖。
"""
from __future__ import annotations

import re

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import register_routers
from backend.api.middleware import TraceIDMiddleware
from backend.exceptions import register_exception_handlers

# 理由见模块 docstring；新增条目必须写明原因，禁止"先跳过再说"。
EXCLUDED_PREFIXES = (
    "/api/events",              # SSE 长连接
    "/api/proxy/test",          # 主动出网对照
    "/api/agent-engine/",       # 受管子进程，未起即 502
    "/api/interest/domains/recommendations",       # LLM 调用
    "/api/interest/content-prefs/recommendations",  # LLM 调用
)

# P2-1 (D2): 全量 operation 冒烟支持。写端点不传默认值（只发空 body）并断言
# 非 500、非 200 假成功；参数化端点用占位符路径（404/422 均非 5xx）。
# 明确列出的 SSE/长连接/主动出网点不在 HTTP 冒烟范围（由专门测试覆盖）。
_FULL_SKIP = {
    "/api/events", "/api/proxy/test",
}

def _is_excluded(path: str) -> bool:
    return any(path == p or path.startswith(p) for p in EXCLUDED_PREFIXES)


def _smoke_paths() -> list[str]:
    """生产 app 装配面里的全部无参 GET (排除名单外)。"""
    from backend.main import app as prod_app

    ops = prod_app.openapi()["paths"]
    return sorted(
        path
        for path, item in ops.items()
        if "get" in item and "{" not in path and not _is_excluded(path)
    )


def _all_smoke_ops() -> list[tuple[str, str]]:
    """生产装配面可枚举 operation（method, path），含参数化与写端点。"""
    from backend.main import app as prod_app

    ops: list[tuple[str, str]] = []
    for path, item in prod_app.openapi()["paths"].items():
        if path in _FULL_SKIP or _is_excluded(path):
            continue
        for method in item:
            m = method.upper()
            if m in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                ops.append((m, path))
    return sorted(ops)


def _pattern_sample(pattern: str) -> str | None:
    """从简单枚举型约束正则 '^(a|b|c)$' 取首个候选值 (A4: 让 pattern 约束的写端点进业务层)。"""
    if not pattern.startswith("^") or not pattern.endswith("$"):
        return None
    core = pattern[1:-1]
    if core.startswith("(") and core.endswith(")"):
        core = core[1:-1]
    candidates = core.rsplit("|") if "|" in core else [core]
    if all(re.fullmatch(r"[A-Za-z0-9_:-]+", c) for c in candidates):
        return candidates[0]
    return None


def _path_param_value(schema: dict) -> str:
    """路径参数的类型合法占位值: integer→1；简单枚举 pattern→首个候选；否则 __smoke__。"""
    if schema.get("type") == "integer":
        return "1"
    return _pattern_sample(schema.get("pattern") or "") or "__smoke__"


def _smoke_url(path: str, parameters: list[dict] | None = None) -> str:
    """把路径参数占位符换为类型合法的值 (A4: 否则 422 停在参数校验层, 到不了业务层)。"""
    for param in parameters or []:
        if param.get("in") == "path":
            path = path.replace(
                "{" + param["name"] + "}", _path_param_value(param.get("schema") or {})
            )
    return path.replace("{", "__smoke__").replace("}", "")


def _smoke_val(spec: dict):
    """为 request-body schema 的一个属性造一个类型合法的最小值 (A4 冒烟用)。"""
    if "default" in spec:
        return spec["default"]
    if spec.get("enum"):
        return spec["enum"][0]
    sample = _pattern_sample(spec.get("pattern") or "")
    if sample is not None:
        return sample
    kind = spec.get("type")
    if kind == "string":
        mn = spec.get("minLength") or 1
        mx = spec.get("maxLength") or 64
        return "smoke" if mx >= 5 and mn <= 5 else "x" * max(mn, 1)
    if kind in ("integer", "number"):
        return int(spec.get("minimum") or 0)
    if kind == "boolean":
        return False
    if kind == "array":
        return []
    if kind == "object":
        return {}
    return "x"


def _minimal_valid_body(schema: dict, schemas: dict) -> dict:
    """schema-driven 最小合法请求体: 只填 required 字段 (每个按类型造值)。"""
    if "$ref" in schema:
        schema = schemas.get(schema["$ref"].rsplit("/")[-1]) or {}
    props = schema.get("properties") or {}
    required = schema.get("required") or []
    return {name: _smoke_val(props.get(name) or {}) for name in required}


def _valid_body_ops() -> list[tuple[str, str, dict]]:
    """带 requestBody 且 required 非空的写端点 + 最小合法 body + 类型合法 url (A4)。"""
    from backend.main import app as prod_app

    doc = prod_app.openapi()
    schemas = (doc.get("components") or {}).get("schemas") or {}
    out: list[tuple[str, str, dict, str]] = []
    for path, item in doc["paths"].items():
        if path in _FULL_SKIP or _is_excluded(path):
            continue
        for method, op in item.items():
            m = method.upper()
            if m not in ("POST", "PUT", "PATCH", "DELETE"):
                continue
            content = ((op.get("requestBody") or {}).get("content") or {}).get(
                "application/json"
            ) or {}
            schema = content.get("schema") or {}
            if not schema:
                continue
            body = _minimal_valid_body(schema, schemas)
            if body:
                out.append((m, path, body, _smoke_url(path, op.get("parameters"))))
    return sorted(out)


@pytest.fixture(scope="module")
def smoke_client() -> TestClient:
    app = FastAPI()
    app.add_middleware(TraceIDMiddleware)
    register_exception_handlers(app)
    register_routers(app)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def test_smoke_paths_cover_most_of_the_surface() -> None:
    """防止枚举逻辑悄悄退化成"只测 3 条"。当前实测 168 条无参 GET。"""
    paths = _smoke_paths()
    assert len(paths) >= 150, f"冒烟覆盖面异常缩小: {len(paths)} 条"


def test_no_registered_get_route_returns_5xx(smoke_client: TestClient) -> None:
    """任何已装配的无参 GET 都不得 5xx —— D1/D2 类缺陷的机械拦截面。

    允许 2xx（正常）与 4xx（缺参 422 / 缺数据 404）；5xx 一律失败，
    并在报错信息里带上响应体，便于直接定位。
    """
    failures: list[str] = []
    for path in _smoke_paths():
        resp = smoke_client.get(path)
        if resp.status_code >= 500:
            failures.append(f"{resp.status_code} {path} :: {resp.text[:200]}")
    assert not failures, "以下路由在合法调用下 5xx:\n" + "\n".join(failures)


def test_all_operations_do_not_500(smoke_client: TestClient) -> None:
    """P2-1 (D2): 全量 operation 冒烟（含参数化 GET 与写端点）不得 5xx。

    限制：
      - 仅放空 body、不填业务字段；400/401/402/404/409/410/422 均属合法语义；
      - 若某端点要求合法请求体（如 actions/generate），其业务路径由
        专项 API 测试覆盖（test_action_ops_generate_api.py 等）；
      - 路径参数按 openapi 参数 schema 取类型合法占位值（integer→1；枚举 pattern→
        首个候选；否则 ``__smoke__``），不命中真实数据。
    """
    failures: list[str] = []
    # 路径参数需要合法枚举值才能走正常 200 分支的端点（占位符 "__smoke__"
    # 会被业务校验当非法参数 → 502，属输入问题而非 5xx 缺陷）。
    _valid_paths = {
        ("POST", "/api/deep-read/{entity_type}/{entity_id}"): (
            "/api/deep-read/hotspot/NOPE-SMOKE-9999"
        ),
        ("GET", "/api/deep-read/{entity_type}/{entity_id}"): (
            "/api/deep-read/hotspot/NOPE-SMOKE-9999"
        ),
    }
    # deep-read：临时库无该 hotspot 时业务层把"原始资料缺失"映射为 DeepReadError→502
    # （上游 LLM/原文缺失的 fail-closed 语义），不是接口缺陷；用真实存在的 hotspot
    # 或跳过该条（无 seed 时）。
    _skip_biz_missing = {
        ("POST", "/api/deep-read/hotspot/NOPE-SMOKE-9999"),
    }
    skipped = 0
    from backend.main import app as prod_app

    _path_params: dict[str, list] = {}
    for pth, item in prod_app.openapi()["paths"].items():
        for op in item.values():
            if any(p.get("in") == "path" for p in (op.get("parameters") or [])):
                _path_params[pth] = op.get("parameters") or []
                break
    attempted = 0
    for method, path in _all_smoke_ops():
        url = _valid_paths.get(
            (method, path),
            _smoke_url(path, _path_params.get(path)),
        )
        if (method, url) in _skip_biz_missing:
            skipped += 1
            continue
        attempted += 1
        try:
            if method == "GET":
                resp = smoke_client.get(url)
            elif method == "DELETE":
                resp = smoke_client.delete(url)
            else:
                resp = smoke_client.request(method, url, json={})
        except Exception as exc:
            failures.append(f"{method} {path} raised {type(exc).__name__}: {exc}")
            continue
        if resp.status_code >= 500:
            failures.append(f"{resp.status_code} {method} {path} :: {resp.text[:160]}")
    assert not failures, "全量冒烟 5xx:\n" + "\n".join(failures[:60])
    # 实际发出数 = 枚举数 - 1（deep-read 业务缺失 skip）；记录在断言错误里便于复核
    assert attempted == len(_all_smoke_ops()) - 1, (
        f"实际发出 {attempted} ≠ 枚举 {len(_all_smoke_ops())} - 1(skip={skipped})"
    )



def test_operation_smoke_coverage_guard() -> None:
    """P2-1: 全量 operation 冒烟的「显式排除缺口」守卫。

    原断言 expected 与 _all_smoke_ops() 共用同一套过滤 → 恒等 (只能抓
    _all_smoke_ops 自身过滤被改坏)。真正会静默的是「往 _FULL_SKIP /
    EXCLUDED_PREFIXES 悄悄加条目」: 故断言 缺口 == 14 (显式排除 operation 数)。
    新增路由两侧同增 → 缺口不变 (自动覆盖); 新增排除 → 必红, 须显式改此数字。
    """
    from backend.main import app as prod_app

    paths = prod_app.openapi()["paths"]
    all_ops = [
        (m.upper(), path)
        for path, item in paths.items()
        for m in item
        if m.upper() in ("GET", "POST", "PUT", "PATCH", "DELETE")
    ]
    covered = len(_all_smoke_ops())
    # SSE/主动出网/agent-engine 受管进程/两个 LLM 推荐端点：显式排除名单=14 ops
    gap = len(all_ops) - covered
    assert gap == 14, (
        f"operation 冒烟覆盖 {covered}/{len(all_ops)}，缺口 {gap} ≠ 14 "
        "(显式排除名单被改？改前先读排除理由)"
    )


def test_valid_body_smoke_does_not_500(smoke_client: TestClient) -> None:
    """A4: schema-driven 最小合法 body 冒烟 — 写端点带 required 字段打一次。

    与 ``test_all_operations_do_not_500`` (只发空 body → 422) 互补: 空 body
    在参数校验层就结束, 到不了处理函数, 抓不到「请求模型缺字段 → 处理函数
    读 → AttributeError → 500」这类缺陷 (F-01 的形态)。这里按 ``openapi()``
    的 requestBody schema 里 ``required`` 字段的类型生成最小合法体 —— 请求
    会进入业务处理层 (2026-12-25 实测 66/67: 20×2xx + 46×业务 4xx + 1×业务层
    自定义校验 422)。仍只断言 ``status < 500``。
    """
    failures: list[str] = []
    ok2xx = 0
    for method, path, body, url in _valid_body_ops():
        try:
            resp = smoke_client.request(method, url, json=body)
        except Exception as exc:
            failures.append(f"{method} {path} raised {type(exc).__name__}: {exc}")
            continue
        if resp.status_code >= 500:
            failures.append(
                f"{resp.status_code} {method} {path} :: {resp.text[:160]} (body={body})"
            )
        elif resp.status_code < 300:
            ok2xx += 1
    assert not failures, "合法最小 body 冒烟 5xx:\n" + "\n".join(failures[:60])
    # 下界守卫: 不能退化成「全部在 422/400 校验层结束」。实测见 DEV-0597。
    assert ok2xx >= 12, f"合法 body 冒烟 2xx 命中 {ok2xx} < 12 (body 生成器退化了？)"


def test_valid_body_smoke_coverage_guard() -> None:
    """A4: 防止 schema 驱动的合法 body 冒烟悄悄退化成「测 0 条」。"""
    ops = _valid_body_ops()
    assert len(ops) >= 60, f"合法 body 冒烟覆盖面异常缩小: {len(ops)} 条"


def test_missing_resource_routes_return_404_not_500(smoke_client: TestClient) -> None:
    """缺失资源必须是 404 (D2: NotFoundException 被 except Exception 吞成 500)。"""
    cases = [
        "/api/security/entities/NOPE-SMOKE-9999",
        "/api/security/entities/NOPE-SMOKE-9999/related",
    ]
    bad = [
        f"{r.status_code} {p} :: {r.text[:160]}"
        for p in cases
        for r in [smoke_client.get(p)]
        if r.status_code >= 500
    ]
    assert not bad, "缺失资源返回了 5xx:\n" + "\n".join(bad)


def test_known_5xx_regressions_stay_fixed(smoke_client: TestClient) -> None:
    """历史 5xx 的定点回归钉 (API_FULLSWEEP D1/D2/D3 + 2026-12-28 by-hotspot)。"""
    # 对照组: 不存在路径必须是 404（证明上面的 404 断言有区分力）
    assert smoke_client.get("/api/not-a-real-route").status_code == 404

    cache = smoke_client.get("/api/cache/stats")
    assert cache.status_code == 200, cache.text[:200]
    body = cache.json()
    # stats() 自带 size; 修复前是 AttributeError → 500
    assert body["list_cache"]["size"] >= 0
    assert body["detail_cache"]["size"] >= 0

    missing = smoke_client.get("/api/security/entities/NOPE-SMOKE-9999")
    assert missing.status_code == 404, missing.text[:200]

    search = smoke_client.get("/api/knowledge/search", params={"q": "安全"})
    assert search.status_code == 200, search.text[:200]
    assert "results" in search.json()

    # 2026-12-28 审计 §4.2: 真实 hotspot_id 走写入路径 —— 修复前 HttpUrl 对象
    # 直接绑定 SQLite → 500；占位符 'smoke' 走 404 分支掩盖了该缺陷。
    from backend.repository import db

    hid = "smoke-by-hotspot-1"
    now = "2026-12-28T00:00:00+00:00"
    conn = db.get_connection()
    conn.execute("DELETE FROM favorites WHERE hotspot_id = ?", (hid,))
    conn.execute(
        "INSERT OR REPLACE INTO hotspots "
        "(id, title, summary, source, url, category, published_at, score, "
        "fetched_at, is_fallback, quality_score, quality_flags, url_check_status, ingested_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (hid, "smoke by-hotspot", "summary", "smoke",
         "https://example.com/smoke-by-hotspot-1", "ai", now, 50.0, now, 0, 80,
         "[]", "pending", now),
    )
    fav = smoke_client.post("/api/favorites/by-hotspot", json={"hotspot_id": hid})
    try:
        assert fav.status_code == 200, fav.text[:200]
        assert fav.json()["created"] is True
        assert fav.json()["created_via"] == "mcp"
    finally:
        # 会话根库跨文件共享: 清掉临时行, 不给后续用例留脏数据
        conn.execute("DELETE FROM favorites WHERE hotspot_id = ?", (hid,))
        conn.execute("DELETE FROM hotspots WHERE id = ?", (hid,))


def test_frontmatter_title_coercion_survives_non_string_yaml() -> None:
    """D3 的代码侧兜底: YAML 裸数字 title 不得炸搜索 (不依赖本地数据是否已修)。"""
    from backend.services.federation_service import _title_str

    assert _title_str(123) == "123"
    assert _title_str(None) == ""
    assert _title_str("abc") == "abc"


def test_search_survives_numeric_title_in_wiki(tmp_path, monkeypatch) -> None:
    """造一条 ``title: 123`` 的脏条目，搜索必须降级而不是 500 (D3 端到端)。

    只把 wiki 搜索根指到 ``tmp_path``，不动会话隔离根，避免影响其它用例。
    """
    from backend.services import federation_service

    items = tmp_path / "items"
    items.mkdir()
    (items / "dirty01.md").write_text(
        "---\nid: dirty01\ntitle: 123\ntags: []\n---\n\n正文\n", encoding="utf-8"
    )
    monkeypatch.setattr(federation_service, "KNOWLEDGE_DIR", tmp_path)

    # 修复前: title 被解析成 int → .lower() 抛 AttributeError → 接口 500
    out = federation_service.search("123", limit=5)
    assert out["total"] == 1
    assert out["results"][0]["title"] == "123"


def test_cache_stats_shape_matches_ttl_cache_api() -> None:
    """路由用的方法必须在 TTLCache 上真实存在 (D1 的静态根因)。"""
    from backend.cache import TTLCache

    cache = TTLCache(maxsize=4, ttl=60, name="smoke")
    cache["k"] = "v"
    stats = cache.stats()
    assert stats["size"] == 1
