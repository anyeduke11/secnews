"""ai_hub 真逐 token 流式测试 (v0.8.10 P1 C5)。

覆盖契约:
  S1. ``_parse_stream_line`` — openai SSE / [DONE] / 非内容行 / 坏 JSON / ollama NDJSON
  S2. ``_iter_http_chat_stream`` — 真流式: payload ``stream: true``, 逐块 yield
  S3. 非流式 provider (anthropic / pi) 回退「整段 → 单 chunk」, 语义同 chat
  S4. ``chat_stream`` — 首块前失败可换下一家; 已 yield 后失败直接上抛 (不静默降级)

不真出网: monkeypatch ``httpx.AsyncClient``。业务意图: 流式路径不得退化回
「取全文再切块」, 否则首 token 时延回到整轮生成, 引擎侧工具编排失去增量反馈。
"""
from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest

from backend.config.llm_schema import ProviderConfig, ProviderModels
from backend.repository.db import get_connection
from backend.services.ai_hub import gateway as gw
from backend.services.ai_hub import gateway_stream
from backend.services.ai_hub.gateway import LLMService, _parse_stream_line


def _provider(kind: str, **kw) -> ProviderConfig:
    return ProviderConfig(type=kind, models=ProviderModels(), **kw)


class _FakeResp:
    def __init__(self, lines: list[str]) -> None:
        self._lines = lines

    def raise_for_status(self) -> None:
        return None

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> bool:
        return False


class _FakeAsyncClient:
    lines: list[str] = []
    payload: dict = {}
    url: str = ""

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> bool:
        return False

    def stream(self, method: str, url: str, json=None, headers=None):
        _FakeAsyncClient.url = url
        _FakeAsyncClient.payload = json or {}
        return _FakeResp(_FakeAsyncClient.lines)


# ------------------------------------------------------------------ S1 纯函数
class TestParseStreamLine:
    def test_openai_sse_content(self):
        line = 'data: {"choices":[{"delta":{"content":"合规"}}]}'
        assert _parse_stream_line("openai_compatible", line) == "合规"

    @pytest.mark.parametrize("line", [
        "data: [DONE]",
        "",
        ": keep-alive",
        'data: {"choices":[{"delta":{"role":"assistant"}}]}',
        'data: {"choices":[],"usage":{"total_tokens":3}}',
        "data: {bad json",
    ])
    def test_non_content_lines_ignored(self, line):
        assert _parse_stream_line("openai_compatible", line) == ""

    def test_ollama_ndjson(self):
        assert _parse_stream_line("ollama", '{"message":{"content":"监管"},"done":false}') == "监管"
        assert _parse_stream_line("ollama", '{"done":true}') == ""
        assert _parse_stream_line("ollama", "not-json") == ""


# ------------------------------------------------------------ S2 真 HTTP 流
class TestHttpStream:
    @pytest.mark.asyncio
    async def test_true_sse_stream(self, monkeypatch):
        _FakeAsyncClient.lines = [
            'data: {"choices":[{"delta":{"role":"assistant"}}]}',
            "",
            'data: {"choices":[{"delta":{"content":"合规"}}]}',
            'data: {"choices":[{"delta":{"content":"监管"}}]}',
            "data: [DONE]",
        ]
        monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeAsyncClient)
        monkeypatch.setattr(gateway_stream, "check_credential_egress", lambda url: "api.example.com")
        cfg = _provider("openai_compatible", base_url="https://api.example.com/v1")
        parts = [
            d async for d in LLMService()._iter_http_chat_stream(
                cfg, "m1", [{"role": "user", "content": "hi"}], max_tokens=32,
            )
        ]
        assert [p.get("content") for p in parts] == ["合规", "监管"]
        assert all(p.get("tool_calls") is None for p in parts)
        assert _FakeAsyncClient.payload["stream"] is True
        assert _FakeAsyncClient.payload["model"] == "m1"
        assert _FakeAsyncClient.payload["max_tokens"] == 32
        assert _FakeAsyncClient.url.endswith("/chat/completions")
        assert "tools" not in _FakeAsyncClient.payload  # 未声明 → 不出现

    @pytest.mark.asyncio
    async def test_ollama_ndjson_stream(self, monkeypatch):
        _FakeAsyncClient.lines = [
            '{"message":{"content":"防"},"done":false}',
            '{"message":{"content":"护"},"done":false}',
            '{"done":true}',
        ]
        monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeAsyncClient)
        cfg = _provider("ollama", base_url="http://127.0.0.1:11434")
        parts = [d async for d in LLMService()._iter_http_chat_stream(cfg, "qwen", [])]
        assert [p.get("content") for p in parts] == ["防", "护"]
        assert _FakeAsyncClient.payload["stream"] is True
        assert _FakeAsyncClient.url.endswith("/api/chat")


# ------------------------------------------------------- S3 非流式 provider
class TestFallbackSingleChunk:
    @pytest.mark.asyncio
    async def test_anthropic_returns_whole_text_one_chunk(self, monkeypatch):
        async def fake_chat(self, cfg, model, messages, **kw):
            return "整段回答"

        monkeypatch.setattr(LLMService, "_call_provider_chat", fake_chat)
        cfg = _provider("anthropic", base_url="https://api.example.com")
        parts = [
            d async for d in LLMService()._iter_provider_chat_stream(
                cfg, "m", [{"role": "user", "content": "hi"}],
            )
        ]
        assert parts == [{"content": "整段回答", "tool_calls": None}]

    @pytest.mark.asyncio
    async def test_empty_whole_text_yields_nothing(self, monkeypatch):
        async def fake_chat(self, cfg, model, messages, **kw):
            return ""

        monkeypatch.setattr(LLMService, "_call_provider_chat", fake_chat)
        parts = [
            d async for d in LLMService()._iter_provider_chat_stream(
                _provider("pi"), "m", [],
            )
        ]
        assert parts == []


# ------------------------------------------------- C6 tools / tool_calls 透传
class TestToolPassthrough:
    def test_parse_tool_call_delta(self):
        line = ('data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1",'
                '"type":"function","function":{"name":"search","arguments":"{\\"q\\""}}]}}]}')
        d = gw._parse_stream_delta("openai_compatible", line)
        assert d["content"] is None
        assert d["tool_calls"][0]["function"]["name"] == "search"

    def test_ollama_tool_calls(self):
        line = '{"message":{"content":"","tool_calls":[{"function":{"name":"f","arguments":"{}"}}]},"done":false}'
        d = gw._parse_stream_delta("ollama", line)
        assert d["tool_calls"][0]["function"]["name"] == "f"

    @pytest.mark.asyncio
    async def test_stream_payload_carries_tools(self, monkeypatch):
        _FakeAsyncClient.lines = ["data: [DONE]"]
        monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeAsyncClient)
        monkeypatch.setattr(gateway_stream, "check_credential_egress", lambda url: "api.example.com")
        cfg = _provider("openai_compatible", base_url="https://api.example.com/v1")
        tools = [{"type": "function", "function": {"name": "search", "parameters": {}}}]
        _ = [d async for d in LLMService()._iter_http_chat_stream(
            cfg, "m", [], tools=tools, tool_choice="auto")]
        assert _FakeAsyncClient.payload["tools"] == tools
        assert _FakeAsyncClient.payload["tool_choice"] == "auto"

    @pytest.mark.asyncio
    async def test_events_keep_order_content_then_tool_call(self, monkeypatch):
        _FakeAsyncClient.lines = [
            'data: {"choices":[{"delta":{"role":"assistant"}}]}',
            'data: {"choices":[{"delta":{"content":"我先查"}}]}',
            'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1",'
            '"type":"function","function":{"name":"search","arguments":""}}]}}]}',
            'data: {"choices":[{"delta":{"tool_calls":[{"index":0,'
            '"function":{"arguments":"{\\"q\\":\\"x\\"}"}}]}}]}',
            "data: [DONE]",
        ]
        monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeAsyncClient)
        monkeypatch.setattr(gateway_stream, "check_credential_egress", lambda url: "api.example.com")
        svc = _service_with(monkeypatch, {"a": "openai_compatible"})
        monkeypatch.setattr(svc._config.providers["a"], "base_url",
                            "https://api.example.com/v1")
        tools = [{"type": "function", "function": {"name": "search", "parameters": {}}}]
        evs = [e async for e in svc.chat_stream_events([], model="m", tools=tools)]
        assert [e["type"] for e in evs] == ["content", "tool_call", "tool_call"]
        assert evs[0]["text"] == "我先查"
        assert evs[1]["tool_call"]["function"]["name"] == "search"
        assert evs[2]["tool_call"]["function"]["arguments"] == '{"q":"x"}'

    @pytest.mark.asyncio
    async def test_non_stream_chat_rejects_tools_loudly(self, temp_db):
        with pytest.raises(ValueError, match="chat_stream_events"):
            await LLMService().chat([], tools=[{"type": "function"}])


# ------------------------------------- S5 provider 能力过滤 (P1 修复)
class TestProviderCapabilityFilter:
    """带 tools 的回合不得静默落回非流式 provider。

    业务意图: pi / anthropic 回退路径不传 tools, 若允许路由会把"没有工具调用"
    当成成功回给引擎 —— 工具编排链路静默失效。宁可显式报错。
    """

    @pytest.mark.asyncio
    async def test_tools_without_stream_provider_raises_loudly(
        self, monkeypatch, temp_db
    ):
        svc = _service_with(monkeypatch, {"a": "anthropic", "b": "pi"})
        calls: list[str] = []

        async def fake_chat(self, cfg, model, messages, **kw):
            calls.append(cfg.type)
            return "不该走到这里"

        monkeypatch.setattr(LLMService, "_call_provider_chat", fake_chat)
        tools = [{"type": "function", "function": {"name": "search", "parameters": {}}}]
        with pytest.raises(RuntimeError, match="流式工具"):
            async for _ in svc.chat_stream_events([], model="m", tools=tools):
                pass
        assert calls == []  # 未静默降级调用非流式 provider

    @pytest.mark.asyncio
    async def test_tools_filters_out_non_stream_providers(
        self, monkeypatch, temp_db
    ):
        svc = _service_with(monkeypatch, {"a": "anthropic", "b": "openai_compatible"})
        tried: list[str | None] = []

        async def fake_iter(self, cfg, model, messages, **kw):
            tried.append(kw.get("provider_name"))
            yield {"content": "好", "tool_calls": None}

        monkeypatch.setattr(LLMService, "_iter_provider_chat_stream", fake_iter)
        tools = [{"type": "function", "function": {"name": "search", "parameters": {}}}]
        evs = [e async for e in svc.chat_stream_events([], model="m", tools=tools)]
        assert [e["text"] for e in evs] == ["好"]
        assert tried == ["b"]  # anthropic 被过滤, 不参与尝试

    @pytest.mark.asyncio
    async def test_no_tools_prefers_native_stream_first(
        self, monkeypatch, temp_db
    ):
        svc = _service_with(monkeypatch, {"a": "anthropic", "b": "openai_compatible"})
        tried: list[str | None] = []

        async def fake_iter(self, cfg, model, messages, **kw):
            tried.append(kw.get("provider_name"))
            yield {"content": "逐token", "tool_calls": None}

        monkeypatch.setattr(LLMService, "_iter_provider_chat_stream", fake_iter)
        parts = [d async for d in svc.chat_stream([], model="m")]
        assert parts == ["逐token"]
        assert tried == ["b"]  # 真流式 provider 优先于 anthropic 回退

    @pytest.mark.asyncio
    async def test_iter_provider_rejects_tools_on_fallback(self):
        cfg = _provider("pi")
        tools = [{"type": "function", "function": {"name": "f", "parameters": {}}}]
        with pytest.raises(RuntimeError, match="拒绝静默丢弃"):
            async for _ in LLMService()._iter_provider_chat_stream(
                cfg, "m", [], tools=tools,
            ):
                pass


# --------------------------------------------- S4 chat_stream 失败/回退语义
def _service_with(monkeypatch, kinds: dict[str, str]) -> LLMService:
    providers = {name: _provider(kind) for name, kind in kinds.items()}
    cfg = SimpleNamespace(
        enabled=True, default_provider=next(iter(kinds)),
        fallback_order=list(kinds), providers=providers,
    )
    monkeypatch.setattr(LLMService, "_config", property(lambda self: cfg))
    monkeypatch.setattr(LLMService, "_try_order", lambda self, task: list(kinds))
    return LLMService()


class TestChatStreamSemantics:
    @pytest.mark.asyncio
    async def test_falls_back_before_first_chunk(self, monkeypatch, temp_db):
        svc = _service_with(monkeypatch, {"a": "anthropic", "b": "anthropic"})
        calls: list[str] = []

        async def fake_chat(self, cfg, model, messages, **kw):
            calls.append(cfg.type + ":" + model)
            if len(calls) == 1:
                raise httpx.ConnectError("boom")
            return "兜底成功"

        monkeypatch.setattr(LLMService, "_call_provider_chat", fake_chat)
        parts = [d async for d in svc.chat_stream([], model="m", task="chat")]
        assert parts == ["兜底成功"]
        assert len(calls) == 2

    @pytest.mark.asyncio
    async def test_raises_after_first_chunk_no_silent_failover(self, monkeypatch, temp_db):
        svc = _service_with(monkeypatch, {"a": "anthropic", "b": "anthropic"})
        attempts: list[str] = []

        async def fake_iter(self, cfg, model, messages, **kw):
            attempts.append("try")
            yield {"content": "半", "tool_calls": None}
            raise httpx.ReadTimeout("mid-stream")

        monkeypatch.setattr(LLMService, "_iter_provider_chat_stream", fake_iter)
        got: list[str] = []
        with pytest.raises(httpx.ReadTimeout):
            async for delta in svc.chat_stream([], model="m"):
                got.append(delta)
        assert got == ["半"]
        assert len(attempts) == 1  # 已开流 → 不得换下一家

    @pytest.mark.asyncio
    async def test_all_fail_raises_original_exception(self, monkeypatch, temp_db):
        svc = _service_with(monkeypatch, {"a": "anthropic"})

        async def fake_chat(self, cfg, model, messages, **kw):
            raise httpx.ConnectTimeout("timeout")

        monkeypatch.setattr(LLMService, "_call_provider_chat", fake_chat)
        with pytest.raises(httpx.ConnectTimeout):
            async for _ in svc.chat_stream([], model="m"):
                pass

    @pytest.mark.asyncio
    async def test_disabled_raises(self, monkeypatch):
        svc = LLMService()
        monkeypatch.setattr(LLMService, "enabled", property(lambda self: False))
        with pytest.raises(RuntimeError):
            async for _ in svc.chat_stream([]):
                pass


class TestStreamUsageLedger:
    """v0.9.0 B-2: 流式帧里的真实 usage 必须进账本 (tokens_estimated=0)。

    业务意图: 审计 P1-3 发现账本 100% 按 len//4 估算, 无法据此判断
    provider 计费/成本 —— 流式路径拿到 usage 后不得再回退估算。
    """

    @pytest.mark.asyncio
    async def test_stream_usage_written_to_ledger(self, monkeypatch, temp_db):
        svc = _service_with(monkeypatch, {"a": "openai_compatible"})

        async def fake_iter(self, cfg, model, messages, **kw):
            kw["usage_out"].update({"prompt_tokens": 11, "completion_tokens": 5})
            yield {"content": "hi", "tool_calls": None}

        monkeypatch.setattr(LLMService, "_iter_provider_chat_stream", fake_iter)
        _ = [e async for e in svc.chat_stream_events([], model="m")]
        row = get_connection().execute(
            "SELECT tokens, tokens_estimated, prompt_tokens, completion_tokens "
            "FROM llm_usage_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert int(row["tokens"]) == 16
        assert int(row["tokens_estimated"]) == 0
        assert int(row["prompt_tokens"]) == 11
        assert int(row["completion_tokens"]) == 5
