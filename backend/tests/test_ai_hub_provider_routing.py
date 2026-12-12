"""A-1 provider 路由与凭据熔断回归 (FULLSITE_AUDIT 2026-12-05, P0-1)。

意图 (Rule 9): 守住「key 只能发给它所属的 provider 域名」这一凭据边界。
修复前 ``_call_sensenova_eval/_detect`` 硬编码 sensenova base_url+model,
而 ``evaluate/gate_detect`` 把所有非 ollama provider 都送进去 —— 当
``default_provider=agnes`` 时, 用户的 AGNES key 被发往 token.sensenova.cn,
构成跨供应商凭据泄漏。以下用例在业务语义被改坏时必然失败。
"""
import httpx
import pytest

from backend.services.ai_hub import evaluate_article
from backend.services.ai_hub import service as svc_mod

EVAL_JSON = (
    '{"score":8,"verdict":"ok","summary":"s","key_points":["a","b"]}'
)


@pytest.fixture()
def patched(monkeypatch):
    """隔离 DB 副作用 + 放开 available (只看路由, 不看 env key 是否存在)。

    A-7 密闭: 方法必须 patch 在类上而非实例上 —— monkeypatch 对实例属性
    的 undo 只是把原值 (bound method) 写回成实例属性, 该属性会永久遮蔽
    后续测试的类级 patch (test_ai_quality_gate::test_llm_context_on_triggers
    在全量跑时因此拿到真实 available()=False → flags 为空)。
    """
    svc_cls = type(svc_mod.ai_service)
    monkeypatch.setattr(svc_cls, "available", lambda self, p=None: True)
    monkeypatch.setattr(svc_cls, "_cache_get", lambda self, key: None)
    monkeypatch.setattr(svc_cls, "_cache_set", lambda self, key, v: None)
    records: list[tuple] = []
    monkeypatch.setattr(
        svc_cls, "_record",
        lambda self, provider, model, task, *, ok, **_: records.append(
            (provider, model, task, ok)
        ),
    )
    # 每个用例独立熔断态, 避免跨用例污染
    monkeypatch.setattr(svc_mod.ai_service, "_auth_fail", {})
    monkeypatch.setattr(svc_mod.ai_service, "_auth_open_until", {})
    return records


def _resp(content: str):
    class _R:
        def json(self):
            return {"choices": [{"message": {"content": content}}]}

        def raise_for_status(self):
            return None

    return _R()


def test_evaluate_routes_agnes_to_agnes_endpoint(monkeypatch, patched):
    """provider=agnes 必须打 agnes 域名 + agnes 模型 (不泄漏到 sensenova)。"""
    seen = {}

    class _Client:
        # DEV-0532: ai_hub 现在按 proxy_config 决定出站代理, 真实构造会传 proxy=
        def __init__(self, timeout=None, proxy=None):
            seen["proxy_arg"] = proxy
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json=None, headers=None, timeout=None):
            seen["url"] = url
            seen["model"] = json["model"]
            seen["auth"] = headers["Authorization"]
            return _resp(EVAL_JSON)

    monkeypatch.setattr(svc_mod.httpx, "Client", _Client)

    result = asyncio_run(evaluate_article(
        "正文", title="t", provider="agnes", api_key="sk-agnes",
    ))
    assert result["ok"] is True
    assert seen["url"].startswith("https://apihub.agnes-ai.com")
    assert "token.sensenova.cn" not in seen["url"]
    # 模型名以 llm.yaml 为唯一真源 (2026-12-08 已按实测切到 agnes-3.0-pro,
    # 见 docs/audit/MULTI_MODEL_STAGING_GATE_2026-12-08.md); 断言「走的是配置里的
    # agnes score 档模型」而不是写死某个版本号。
    from backend.services.ai_hub.gateway import llm_service
    assert seen["model"] == llm_service.config.providers["agnes"].models.score
    assert seen["auth"] == "Bearer sk-agnes"


def test_gate_detect_routes_qwen_to_dashscope(monkeypatch, patched):
    """gate_detect 同样按 provider 取 base_url/model, 验证非 sensenova 分支。"""
    seen = {}

    class _Client:
        def __init__(self, timeout=None, proxy=None):
            seen["proxy_arg"] = proxy
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json=None, headers=None, timeout=None):
            seen["url"] = url
            seen["model"] = json["model"]
            return _resp("0.91")

    monkeypatch.setattr(svc_mod.httpx, "Client", _Client)

    score = svc_mod.ai_service.gate_detect(
        "标题", "摘要", provider="qwen", api_key="sk-q",
    )
    assert score == pytest.approx(0.91)
    assert "dashscope.aliyuncs.com" in seen["url"]
    assert seen["model"] == "qwen-turbo"


def test_unsupported_provider_evaluate_fails_without_http(monkeypatch, patched):
    """未支持 provider (anthropic 协议不兼容) → ok:false, 且绝不出站。"""

    class _BoomClient:
        def __init__(self, *a, **k):
            raise AssertionError("unsupported provider 不应发起 HTTP 请求")

    monkeypatch.setattr(svc_mod.httpx, "Client", _BoomClient)

    result = asyncio_run(evaluate_article(
        "正文", title="t", provider="anthropic", api_key="sk-a",
    ))
    assert result["ok"] is False
    assert result["error"] == "provider_unsupported"
    assert patched[-1][0] == "anthropic" and patched[-1][3] is False


def test_unsupported_provider_gate_detect_returns_none_without_http(monkeypatch, patched):
    class _BoomClient:
        def __init__(self, *a, **k):
            raise AssertionError("unsupported provider 不应发起 HTTP 请求")

    monkeypatch.setattr(svc_mod.httpx, "Client", _BoomClient)

    assert svc_mod.ai_service.gate_detect(
        "标题", "摘要", provider="anthropic", api_key="sk-a",
    ) is None


def test_auth_circuit_opens_after_three_consecutive_401(monkeypatch, patched):
    """401 连续 3 次 → 熔断; 第 4 次不再出站并返回 auth_circuit_open。"""
    calls = {"n": 0}

    def _fake_eval(*a, **k):
        calls["n"] += 1
        req = httpx.Request("POST", "https://apihub.agnes-ai.com/v1/chat/completions")
        resp = httpx.Response(401, request=req)
        raise httpx.HTTPStatusError("401", request=req, response=resp)

    monkeypatch.setattr(type(svc_mod.ai_service), "_call_sensenova_eval", _fake_eval)

    for _ in range(3):
        r = asyncio_run(evaluate_article(
            "正文", title="t", provider="agnes", api_key="sk-bad",
        ))
        assert r["ok"] is False

    r4 = asyncio_run(evaluate_article(
        "正文", title="t", provider="agnes", api_key="sk-bad",
    ))
    assert r4["ok"] is False
    assert r4["error"] == "auth_circuit_open"
    assert calls["n"] == 3, "熔断后不应再调用 provider"


def test_auth_success_resets_failure_counter(monkeypatch, patched):
    """成功一次即清零连续失败计数, 不误触发熔断。"""
    state = {"fail": True}

    def _maybe_eval(*a, **k):
        if state["fail"]:
            req = httpx.Request("POST", "https://apihub.agnes-ai.com/v1/chat/completions")
            resp = httpx.Response(401, request=req)
            raise httpx.HTTPStatusError("401", request=req, response=resp)
        return {"quality_score": 7.0, "verdict": "ok", "summary": "s", "key_points": []}

    monkeypatch.setattr(type(svc_mod.ai_service), "_call_sensenova_eval", _maybe_eval)

    for _ in range(2):
        asyncio_run(evaluate_article(
            "正文", title="t", provider="agnes", api_key="k",
        ))
    state["fail"] = False
    ok = asyncio_run(evaluate_article(
        "正文", title="t2", provider="agnes", api_key="k",
    ))
    assert ok["ok"] is True
    assert svc_mod.ai_service._auth_fail.get("agnes") is None

    # 成功后重新计数: 再来 2 次失败不应触发熔断 (第 3 次才触发)
    state["fail"] = True
    for _ in range(2):
        asyncio_run(evaluate_article(
            "正文", title="t3", provider="agnes", api_key="k",
        ))
    assert svc_mod.ai_service._auth_blocked("agnes") is False


def test_available_false_when_circuit_open(monkeypatch):
    """熔断态下 available() 返回 False, 上层据此快速失败。"""
    monkeypatch.setattr(type(svc_mod.ai_service), "_resolve_api_key", lambda self, p=None: "k")
    monkeypatch.setattr(svc_mod.ai_service, "_auth_open_until", {"agnes": float("inf")})
    assert svc_mod.ai_service.available("agnes") is False


def asyncio_run(coro):
    """轻量执行协程 (避免依赖 pytest-asyncio 模式差异)。"""
    import asyncio

    return asyncio.run(coro)
