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
            seen["body"] = json
            return _resp(EVAL_JSON)

    monkeypatch.setattr(svc_mod.httpx, "Client", _Client)

    result = asyncio_run(evaluate_article(
        "正文", title="t", provider="agnes", api_key="sk-agnes",
    ))
    assert result["ok"] is True
    assert seen["url"].startswith("https://api.agnes-ai.cn")
    assert "token.sensenova.cn" not in seen["url"]
    # 模型名以 llm.yaml 为唯一真源 (2026-12-19 按 owner 要求切 agnes-3.0-flash,
    # 见 docs/audit/LLM_CHANNEL_SNAPSHOT_2026-12-19.md); 断言「走的是配置里的
    # agnes score 档模型」而不是写死某个版本号。
    from backend.services.ai_hub.gateway import llm_service
    assert seen["model"] == llm_service.config.providers["agnes"].models.score
    assert seen["auth"] == "Bearer sk-agnes"
    # 2026-12-19: AIService 直调路径必须合并 provider.extra_request_body
    # (此前只有 gateway 合并, sensenova/agnes 的关思考开关在 evaluate/gate 失效)。
    assert seen["body"]["chat_template_kwargs"] == {"enable_thinking": False}


def test_evaluate_routes_qiniu_to_qnaigc(monkeypatch, patched):
    """provider=qiniu 走 api.qnaigc.com + qiniu/conatus-free。"""
    seen = {}

    class _Client:
        def __init__(self, timeout=None, proxy=None):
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
    dummy_key = "dummy-qiniu-key"
    result = asyncio_run(evaluate_article(
        "正文", title="t", provider="qiniu", api_key=dummy_key,
    ))
    assert result["ok"] is True
    assert seen["url"].startswith("https://api.qnaigc.com")
    assert seen["model"] == "qiniu/conatus-free"
    assert seen["auth"] == f"Bearer {dummy_key}"


def test_aiservice_refuses_cross_provider_fallback_when_config_missing(monkeypatch):
    """配置缺失时不得默认回落到 sensenova 端点/模型/密钥（防跨域凭据泄漏）。"""
    from backend.services.ai_hub import gateway
    from backend.services.ai_hub.service import AIService

    # 注意: 必须 patch 底层 _config_value 而非 _config 属性 —— 后者 setter 会把
    # 全局 _config_overridden 置 True，monkeypatch 撤销时再经 setter 写回，永久
    # 关闭同进程后续测试的 yaml 热重载。
    monkeypatch.setattr(gateway.llm_service, "_config_value", None, raising=False)
    monkeypatch.setenv("SENSENOVA_API_KEY", "sensenova-only-key")
    with pytest.raises(ValueError):
        AIService._base_url("qiniu")
    with pytest.raises(ValueError):
        AIService._base_url("agnes")
    assert AIService._eval_model("qiniu") == ""
    assert svc_mod.ai_service._resolve_api_key("qiniu") == ""


def test_gateway_refuses_missing_base_url_for_openai_compatible(monkeypatch):
    """openai_compatible provider 缺 base_url 时拒绝发往 api.openai.com。"""
    import asyncio

    from backend.config.llm_schema import ProviderConfig
    from backend.services.ai_hub import gateway as G

    cfg = ProviderConfig(
        type="openai_compatible", api_key_env="AGNES_API_KEY",
        base_url=None, models={}, timeout_seconds=5,
    )
    monkeypatch.setenv("AGNES_API_KEY", "dummy-secret")
    with pytest.raises(ValueError):
        asyncio.run(G.llm_service._call_openai(
            cfg, "agnes-3.0-flash", "hi", provider_name="agnes",
        ))


def test_evaluate_model_override_reaches_payload(monkeypatch, patched):
    """2026-12-19: evaluate_article(model=...) 覆盖模型必须真正进出站 payload 与记录。"""
    seen = {}

    class _Client:
        def __init__(self, timeout=None, proxy=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json=None, headers=None, timeout=None):
            seen["model"] = json["model"]
            return _resp(EVAL_JSON)

    monkeypatch.setattr(svc_mod.httpx, "Client", _Client)
    from backend.services.ai_hub.gateway import llm_service
    override = llm_service.config.providers["sensenova"].models.summary
    score = llm_service.config.providers["sensenova"].models.score
    assert override != score
    result = asyncio_run(evaluate_article(
        "正文覆盖模型", title="t", provider="sensenova",
        api_key="dummy-key", model=override,
    ))
    assert result["ok"] is True
    assert seen["model"] == override
    assert patched[-1][1] == override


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
        req = httpx.Request("POST", "https://api.agnes-ai.cn/v1/chat/completions")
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
            req = httpx.Request("POST", "https://api.agnes-ai.cn/v1/chat/completions")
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


def test_aiservice_resolves_qiniu_api_key_from_env(monkeypatch):
    """qiniu 的密钥环境变量映射到 QINIU_API_KEY (未声明时不得借用 SENSENOVA_API_KEY)。"""
    monkeypatch.setenv("QINIU_API_KEY", "dummy-qiniu-env")
    monkeypatch.setenv("SENSENOVA_API_KEY", "dummy-sensenova-env")
    assert svc_mod.ai_service._api_key_env_name("qiniu") == "QINIU_API_KEY"
    assert svc_mod.ai_service._resolve_api_key("qiniu") == "dummy-qiniu-env"
    assert svc_mod.ai_service._resolve_api_key("unknown-provider") == ""


def test_evaluate_cache_key_isolates_provider_and_model(monkeypatch, patched):
    """evaluate 缓存键必须含 provider 与显式 model，避免跨厂商/跨模型命中旧结果。"""
    keys: list[str] = []

    class _Client:
        def __init__(self, timeout=None, proxy=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json=None, headers=None, timeout=None):
            return _resp(EVAL_JSON)

    monkeypatch.setattr(svc_mod.httpx, "Client", _Client)
    monkeypatch.setattr(
        type(svc_mod.ai_service), "_cache_get",
        lambda self, key: (keys.append(key), None)[1],
    )
    asyncio_run(evaluate_article(
        "正文缓存", title="tc", provider="agnes", api_key="k1",
    ))
    asyncio_run(evaluate_article(
        "正文缓存", title="tc", provider="sensenova", api_key="k2",
    ))
    from backend.services.ai_hub.gateway import llm_service
    override = llm_service.config.providers["sensenova"].models.summary
    asyncio_run(evaluate_article(
        "正文缓存", title="tc", provider="sensenova", api_key="k2", model=override,
    ))
    assert len(keys) >= 3
    assert len(set(keys)) == len(keys), f"缓存键未区分 provider/model: {keys}"


def test_gateway_chat_and_stream_refuse_missing_base_url(monkeypatch):
    """_call_provider_chat / _iter_http_chat_stream 缺 base_url 时同样拒绝默认 openai 端点。"""
    import asyncio

    from backend.config.llm_schema import ProviderConfig
    from backend.services.ai_hub import gateway as G

    cfg = ProviderConfig(
        type="openai_compatible", api_key_env="AGNES_API_KEY",
        base_url=None, models={}, timeout_seconds=5,
    )
    monkeypatch.setenv("AGNES_API_KEY", "dummy-secret")
    messages = [{"role": "user", "content": "hi"}]
    with pytest.raises(ValueError):
        asyncio.run(G.llm_service._call_provider_chat(
            cfg, "agnes-3.0-flash", messages, provider_name="agnes",
        ))

    async def _consume():
        async for _ in G.llm_service._iter_http_chat_stream(
            cfg, "agnes-3.0-flash", messages, provider_name="agnes",
        ):
            pass

    with pytest.raises(ValueError):
        asyncio.run(_consume())


def asyncio_run(coro):
    """轻量执行协程 (避免依赖 pytest-asyncio 模式差异)。"""
    import asyncio

    return asyncio.run(coro)
