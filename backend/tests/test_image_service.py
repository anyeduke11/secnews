"""S3 验证 — ImageGenerationService 复用 Batch ⑥ 凭据链 (v0.7.4-image).

测试重点:
- 凭据空 → ImageGenerationError 含 key_source
- 200 → 完整 dict (ok/images/provider/model/latency_ms)
- 401 → 异常 + record_llm_call ok=False 落
- 超时 → 异常
- 理解路径返回 text
- b64 超限 → 异常
- watermark 入参正确进 payload
"""
from __future__ import annotations

import asyncio
from unittest.mock import MagicMock, patch

import httpx
import pytest

from backend.services.ai_hub.image_service import (
    ImageGenerationError,
    ImageGenerationService,
)


def _mock_ai_resolve_key(return_value: str = "test-key", key_source: str = "env"):
    """mock AIService._resolve_api_key + _key_source (Batch ⑥ 单点)."""
    ai = MagicMock()
    ai._resolve_api_key.return_value = return_value
    ai._key_source.return_value = key_source
    ai._base_url.return_value = "https://token.sensenova.cn/v1"
    ai._config_source.return_value = "default"
    return ai


def test_generate_empty_prompt_raises():
    svc = ImageGenerationService()
    with patch.object(svc, "_ai", _mock_ai_resolve_key()):
        with pytest.raises(ImageGenerationError, match="prompt 不能为空"):
            asyncio.run(svc.generate(""))


def test_generate_no_key_raises_with_key_source(monkeypatch):
    """凭据空 + key_source='none' → 异常信息含 key_source 提示。"""
    monkeypatch.delenv("SENSENOVA_API_KEY", raising=False)
    svc = ImageGenerationService()
    with patch.object(svc, "_ai", _mock_ai_resolve_key(return_value="", key_source="none")):
        with pytest.raises(ImageGenerationError, match=r"key_source=none"):
            asyncio.run(svc.generate("a cat"))


def test_generate_200_returns_images(monkeypatch):
    """200 → dict 含 ok=True / images / provider / model / latency_ms."""
    svc = ImageGenerationService()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "data": [{"url": "https://img.example/x.png"}, {"b64_json": "abc"}],
    }

    async def fake_post(*_args, **_kw):
        return mock_resp

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        result = asyncio.run(svc.generate("a cat"))

    assert result["ok"] is True
    assert len(result["images"]) == 2
    assert result["images"][0]["url"] == "https://img.example/x.png"
    assert result["provider"] == "sensenova"
    assert result["model"] == "sensenova-u1.6-lite"
    assert result["latency_ms"] > 0
    assert isinstance(result["latency_ms"], int)



def test_image_provider_follows_route_provider(monkeypatch):
    """2026-12-19: 图片路径使用 route.provider，不再硬编码 sensenova。"""
    monkeypatch.setenv("HOTSPOT_SCENARIO_IMAGE_MODEL", "agnes-3.0-flash")
    svc = ImageGenerationService()
    ai = _mock_ai_resolve_key()
    seen = {}

    def _base_url(p):
        seen["provider"] = p
        return "https://api.agnes-ai.cn/v1"

    ai._base_url.side_effect = _base_url
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"data": [{"url": "https://img.example/x.png"}]}

    async def fake_post(*_args, **_kw):
        return mock_resp

    with patch.object(svc, "_ai", ai), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        result = asyncio.run(svc.generate("a cat"))

    assert result["provider"] == "agnes"
    assert seen["provider"] == "agnes"
    assert ai._resolve_api_key.call_args.args[0] == "agnes"


def test_generate_401_raises(monkeypatch):
    """401 → ImageGenerationError, record_llm_call ok=False 落。"""
    svc = ImageGenerationService()

    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.text = "invalid api key"

    async def fake_post(*_args, **_kw):
        return mock_resp

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post), \
         patch("backend.services.ai_hub.image_service.ImageGenerationService._record") as mock_record:
        with pytest.raises(ImageGenerationError, match=r"sensenova 401"):
            asyncio.run(svc.generate("a cat"))
        # 验证 audit 落了一次 ok=False
        assert mock_record.called
        kwargs = mock_record.call_args.kwargs
        assert kwargs["ok"] is False
        assert "401" in kwargs["error"]


def test_generate_timeout_raises(monkeypatch):
    """TimeoutException → ImageGenerationError 含 '上游超时'."""
    svc = ImageGenerationService()

    async def fake_post(*_args, **_kw):
        raise httpx.TimeoutException("read timed out")

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        with pytest.raises(ImageGenerationError, match=r"上游超时"):
            asyncio.run(svc.generate("a cat"))


def test_understand_returns_text(monkeypatch):
    """understand 200 → dict.text 含 LLM 输出。"""
    svc = ImageGenerationService()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [{"message": {"role": "assistant", "content": "图中是一只猫"}}],
    }

    async def fake_post(*_args, **_kw):
        return mock_resp

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        result = asyncio.run(svc.understand("aGVsbG8=", "描述这张图"))

    assert result["ok"] is True
    assert result["text"] == "图中是一只猫"
    assert result["provider"] == "sensenova"
    assert result["model"] == "sensenova-u1.6-lite"
    assert result["latency_ms"] > 0


def test_understand_oversize_b64_raises():
    """image_b64 > 8MB → ImageGenerationError 限上限。"""
    svc = ImageGenerationService()
    big_b64 = "x" * (8 * 1024 * 1024 + 1)  # 1 byte over
    with patch.object(svc, "_ai", _mock_ai_resolve_key()):
        with pytest.raises(ImageGenerationError, match=r"超 8MB 上限"):
            asyncio.run(svc.understand(big_b64, "描述"))


def test_watermark_true_passed_to_payload(monkeypatch):
    """watermark=True → payload.watermark=True (sensenova 计费开关)."""
    svc = ImageGenerationService()
    captured_payload: list[dict] = []

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"data": []}

    async def fake_post(self_or_url, url=None, **kw):
        # 兼容不同 httpx 签名: 既可能 self.post(url, json=...) 也可能 client.post(url, ...)
        if isinstance(self_or_url, str) and url is None:
            # client.post(url, json=payload) 的 url 参数
            captured_payload.append(kw.get("json", {}))
        else:
            captured_payload.append(kw.get("json", {}))
        return mock_resp

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        asyncio.run(svc.generate("a cat", watermark=True))

    assert len(captured_payload) == 1
    assert captured_payload[0]["watermark"] is True
    assert captured_payload[0]["model"] == "sensenova-u1.6-lite"
    assert captured_payload[0]["prompt"] == "a cat"


# ── 2026-12-19 DEV-0583: URL 拼接 / extras / 429 冷却 ────────────────────────
def test_join_url_avoids_double_v1():
    from backend.services.ai_hub.image_service import _join_url

    assert _join_url(
        "https://token.sensenova.cn/v1", "/v1/images/generations"
    ) == "https://token.sensenova.cn/v1/images/generations"
    assert _join_url(
        "https://token.sensenova.cn/v1/", "/v1/images/generations"
    ) == "https://token.sensenova.cn/v1/images/generations"
    assert _join_url(
        "https://api.example.com", "/v1/images/generations"
    ) == "https://api.example.com/v1/images/generations"
    assert _join_url(
        "https://token.sensenova.cn/v1", "/chat/completions"
    ) == "https://token.sensenova.cn/v1/chat/completions"
    assert _join_url("https://host/v1", "/v1") == "https://host/v1"
    assert _join_url("https://host/v1", "/v1/v1/images") == "https://host/v1/images"
    assert _join_url("https://host/v1/v1", "/v1/images") == "https://host/v1/v1/images"
    assert _join_url(
        "https://host/v1?tenant=1", "/chat/completions"
    ) == "https://host/v1/chat/completions?tenant=1"
    assert _join_url(
        "https://host/v1", "https://other.example/chat"
    ) == "https://other.example/chat"
    with pytest.raises(ValueError):
        _join_url("", "/chat/completions")
    with pytest.raises(ValueError):
        _join_url("/relative", "/chat/completions")


def test_generate_uses_joined_url_without_double_v1(monkeypatch):
    svc = ImageGenerationService()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {}
    mock_resp.json.return_value = {"data": [{"url": "https://img.example/x.png"}]}
    captured: dict = {}

    async def fake_post(*args, **kwargs):
        if len(args) >= 2 and isinstance(args[1], str):
            captured["url"] = args[1]
        elif args and isinstance(args[0], str):
            captured["url"] = args[0]
        return mock_resp

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        result = asyncio.run(svc.generate("a cat"))

    assert result["ok"] is True
    assert captured["url"] == "https://token.sensenova.cn/v1/images/generations"
    assert "/v1/v1/" not in captured["url"]


def test_understand_merges_extra_request_body(monkeypatch):
    svc = ImageGenerationService()
    ai = _mock_ai_resolve_key()
    ai._request_extras.return_value = {"thinking": {"type": "disabled"}}
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {}
    mock_resp.json.return_value = {
        "choices": [{"message": {"role": "assistant", "content": "描述"}}],
    }
    captured: dict = {}

    async def fake_post(*args, **kwargs):
        if len(args) >= 2 and isinstance(args[1], str):
            captured["url"] = args[1]
        elif args and isinstance(args[0], str):
            captured["url"] = args[0]
        captured["payload"] = kwargs.get("json", {})
        return mock_resp

    with patch.object(svc, "_ai", ai), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        result = asyncio.run(svc.understand("aGVsbG8=", "描述这张图"))

    assert result["ok"] is True
    assert captured["url"] == "https://token.sensenova.cn/v1/chat/completions"
    assert captured["payload"]["thinking"] == {"type": "disabled"}
    assert ai._request_extras.call_args.args[0] == "sensenova"


def test_understand_extras_cannot_override_core_fields(monkeypatch):
    svc = ImageGenerationService()
    ai = _mock_ai_resolve_key()
    ai._request_extras.return_value = {
        "model": "evil-model",
        "messages": [],
        "max_tokens": 1,
        "temperature": 9.0,
        "thinking": {"type": "disabled"},
    }
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {}
    mock_resp.json.return_value = {
        "choices": [{"message": {"role": "assistant", "content": "ok"}}],
    }
    captured: dict = {}

    async def fake_post(*args, **kwargs):
        captured["payload"] = kwargs.get("json", {})
        return mock_resp

    with patch.object(svc, "_ai", ai), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        result = asyncio.run(svc.understand("aGVsbG8=", "描述"))

    assert result["ok"] is True
    payload = captured["payload"]
    assert payload["model"] == "sensenova-u1.6-lite"
    assert payload["max_tokens"] == 600
    assert payload["temperature"] == 0.2
    assert payload["messages"][0]["content"][0]["type"] == "image_url"
    assert payload["thinking"] == {"type": "disabled"}
    assert payload["stream"] is False


def test_generate_429_then_500_keeps_cooldown(monkeypatch):
    from backend.config.llm_schema import ProviderConfig, ProviderModels, ProviderRetry
    from backend.services.ai_hub.rate_limit import get_rate_limit_tracker

    svc = ImageGenerationService()
    ai = _mock_ai_resolve_key()
    ai._provider_cfg.return_value = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=1, backoff_seconds=0.0, max_backoff_seconds=1.0,
            cooldown_seconds=30.0, max_cooldown_seconds=300.0,
        ),
    )
    first = MagicMock()
    first.status_code = 429
    first.headers = {}
    first.text = "rate limited"
    second = MagicMock()
    second.status_code = 500
    second.headers = {}
    second.text = "server error"
    responses = [first, second]

    async def fake_post(*args, **kwargs):
        return responses.pop(0)

    with patch.object(svc, "_ai", ai), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        with pytest.raises(ImageGenerationError, match=r"sensenova 500: server error"):
            asyncio.run(svc.generate("a cat"))

    snap = get_rate_limit_tracker().snapshot("sensenova")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] > 0


def test_generate_429_cooldown_fast_fail_without_http(monkeypatch):
    from backend.services.ai_hub.rate_limit import (
        RetryPolicy,
        get_rate_limit_tracker,
    )

    get_rate_limit_tracker().record_429(
        "sensenova", policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )
    svc = ImageGenerationService()
    post_calls: list[int] = []

    async def fake_post(*args, **kwargs):
        post_calls.append(1)
        return MagicMock()

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post), \
         patch("backend.services.ai_hub.image_service.ImageGenerationService._record") as rec:
        with pytest.raises(ImageGenerationError, match=r"sensenova 429 冷却中"):
            asyncio.run(svc.generate("a cat"))

    assert post_calls == []
    assert not rec.called
    assert get_rate_limit_tracker().snapshot("sensenova")["skipped_calls"] == 1


def test_generate_429_retry_then_success_with_configured_policy(monkeypatch):
    from backend.config.llm_schema import ProviderConfig, ProviderModels, ProviderRetry
    from backend.services.ai_hub import rate_limit as rl
    from backend.services.ai_hub.rate_limit import get_rate_limit_tracker
    from backend.utils.concurrency import concurrency_snapshot

    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        snap = concurrency_snapshot()
        assert "llm:sensenova" in snap
        assert snap["llm:sensenova"]["in_flight"] == 0

    monkeypatch.setattr(rl, "_async_sleep", fake_sleep)
    svc = ImageGenerationService()
    ai = _mock_ai_resolve_key()
    ai._provider_cfg.return_value = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0,
            cooldown_seconds=30.0, max_cooldown_seconds=300.0,
        ),
    )
    first = MagicMock()
    first.status_code = 429
    first.headers = {}
    first.text = "too many"
    second = MagicMock()
    second.status_code = 200
    second.headers = {}
    second.json.return_value = {"data": [{"url": "https://img.example/ok.png"}]}
    post_calls: list[int] = []
    responses = [first, second]

    async def fake_post(*args, **kwargs):
        post_calls.append(1)
        return responses.pop(0)

    with patch.object(svc, "_ai", ai), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        result = asyncio.run(svc.generate("a cat"))

    assert result["ok"] is True
    assert len(post_calls) == 2
    assert sleeps == [1.0]
    snap = get_rate_limit_tracker().snapshot("sensenova")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] == 0.0


def test_generate_429_final_keeps_error_text_and_sets_cooldown(monkeypatch):
    from backend.config.llm_schema import ProviderConfig, ProviderModels, ProviderRetry
    from backend.services.ai_hub.rate_limit import get_rate_limit_tracker

    svc = ImageGenerationService()
    ai = _mock_ai_resolve_key()
    ai._provider_cfg.return_value = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=0, backoff_seconds=1.0, max_backoff_seconds=2.0,
            cooldown_seconds=60.0, max_cooldown_seconds=300.0,
        ),
    )
    resp = MagicMock()
    resp.status_code = 429
    resp.headers = {}
    resp.text = "rate limited"
    post_calls: list[int] = []

    async def fake_post(*args, **kwargs):
        post_calls.append(1)
        return resp

    with patch.object(svc, "_ai", ai), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        with pytest.raises(ImageGenerationError, match=r"sensenova 429: rate limited"):
            asyncio.run(svc.generate("a cat"))

    assert len(post_calls) == 1
    snap = get_rate_limit_tracker().snapshot("sensenova")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] > 0


def test_understand_429_cooldown_fast_fail_without_http():
    from backend.services.ai_hub.rate_limit import (
        RetryPolicy,
        get_rate_limit_tracker,
    )

    tracker = get_rate_limit_tracker()
    tracker.record_429(
        "sensenova", policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )
    svc = ImageGenerationService()
    post_calls: list[int] = []

    async def fake_post(*_args, **_kw):
        post_calls.append(1)
        raise AssertionError("冷却期不应出站")

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post), \
         patch.object(svc, "_record") as rec:
        with pytest.raises(ImageGenerationError, match=r"sensenova 429 冷却中"):
            asyncio.run(svc.understand("aGVsbG8=", "描述这张图"))

    assert post_calls == []
    assert not rec.called
    assert tracker.snapshot("sensenova")["skipped_calls"] == 1


def test_understand_429_retry_then_success_with_configured_policy(monkeypatch):
    from backend.config.llm_schema import ProviderConfig, ProviderModels, ProviderRetry
    from backend.services.ai_hub import rate_limit as rl
    from backend.services.ai_hub.rate_limit import get_rate_limit_tracker
    from backend.utils.concurrency import concurrency_snapshot

    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        snap = concurrency_snapshot()
        assert "llm:sensenova" in snap
        assert snap["llm:sensenova"]["in_flight"] == 0

    monkeypatch.setattr(rl, "_async_sleep", fake_sleep)
    svc = ImageGenerationService()
    ai = _mock_ai_resolve_key()
    ai._provider_cfg.return_value = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0,
            cooldown_seconds=30.0, max_cooldown_seconds=300.0,
        ),
    )
    first = MagicMock()
    first.status_code = 429
    first.headers = {}
    first.text = "too many"
    second = MagicMock()
    second.status_code = 200
    second.headers = {}
    second.json.return_value = {
        "choices": [{"message": {"role": "assistant", "content": "看不懂"}}],
    }
    post_calls: list[int] = []
    responses = [first, second]

    async def fake_post(*_args, **_kw):
        post_calls.append(1)
        return responses.pop(0)

    with patch.object(svc, "_ai", ai), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        result = asyncio.run(svc.understand("aGVsbG8=", "描述这张图"))

    assert result["ok"] is True
    assert result["text"] == "看不懂"
    assert len(post_calls) == 2
    assert sleeps == [1.0]
    snap = get_rate_limit_tracker().snapshot("sensenova")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] == 0.0


def test_cooldown_check_precedes_breaker_probe(monkeypatch):
    from backend.services.ai_hub.provider_health import get_provider_health
    from backend.services.ai_hub.rate_limit import (
        RetryPolicy,
        get_rate_limit_tracker,
    )

    health = get_provider_health()
    breaker = health.get_breaker("sensenova")
    now = [1000.0]
    monkeypatch.setattr(breaker, "_clock", lambda: now[0])
    breaker.trip()
    now[0] += 31.0  # 恢复期已过；若先 allow() 会把状态推进 half_open 占探针
    get_rate_limit_tracker().record_429(
        "sensenova", policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )
    svc = ImageGenerationService()

    async def fake_post(*_args, **_kw):
        raise AssertionError("冷却期不应出站")

    with patch.object(svc, "_ai", _mock_ai_resolve_key()), \
         patch.object(httpx.AsyncClient, "post", new=fake_post):
        with pytest.raises(ImageGenerationError, match=r"sensenova 429 冷却中"):
            asyncio.run(svc.generate("a cat"))

    assert breaker.state == "open"  # 未被冷却快速失败占用探针
