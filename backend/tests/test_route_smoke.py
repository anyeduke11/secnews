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
- 三个 advisor 推荐端点：命中未缓存时会等 LLM。T01 阻断出网后它们会走
  "降级返回空 + note" 分支，属可用行为，但耗时不可控，故不纳入冒烟时延断言；
  其行为由 ``test_interest_domain_advisor.py`` / ``test_content_pref_auto.py`` 覆盖。
"""
from __future__ import annotations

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
    """三条历史 5xx 的定点回归钉 (API_FULLSWEEP D1/D2/D3)。"""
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
