"""P1-2 (F-05): outbound.prepare 对 tool_calls[].function.arguments 的脱敏/拒发。"""
from __future__ import annotations

import json

import pytest

from backend.agent_engine import outbound


def _msg(args: str) -> list[dict]:
    return [{
        "role": "assistant", "content": "",
        "tool_calls": [{"id": "1", "type": "function",
                        "function": {"name": "fetch", "arguments": args}}],
    }]


def test_tool_call_non_credential_redacted_and_rehydrates():
    args = json.dumps({"email": "alice@example.com", "nested": {"ip": "10.0.0.5"}})
    p = outbound.prepare(_msg(args), None)
    for call in p.messages[0]["tool_calls"]:
        raw = call["function"]["arguments"]
        assert "alice@example.com" not in raw and "10.0.0.5" not in raw
        # 脱敏后仍是合法 JSON，rehydrate 后与原文一致
        assert isinstance(json.loads(raw), dict)
        assert outbound.rehydrate(raw, p.mapping) == args
    assert p.tlp == "AMBER"
    assert "email" in p.kinds and "private_ip" in p.kinds


def test_tool_call_credential_auto_red_blocks():
    args = json.dumps({"token": "Bearer sk-1234567890abcdef1234567890"})
    with pytest.raises(outbound.OutboundBlocked) as exc:
        outbound.prepare(_msg(args), None)
    assert "auto_red_credentials" in str(exc.value.source) or exc.value.source == "auto_red_credentials"


def test_tool_call_non_string_arguments_fail_closed():
    """非常规/空 arguments 不可安全脱敏 → fail-closed 拒发（B-v0110-P1-r2 边界）。"""
    calls = [{"id": "1", "type": "function", "function": {"name": "x", "arguments": None}}]
    msgs = [{"role": "assistant", "content": "ok", "tool_calls": calls}]
    with pytest.raises(outbound.OutboundBlocked) as exc:
        outbound.prepare(msgs, None)
    assert exc.value.source == "unsupported_tool_arguments"


def test_tool_call_dict_arguments_credential_red_blocked():
    """B-v0110-P1: 对象形式 arguments 也必须被脱敏/凭据 RED 拦截。"""
    args = {"token": "Bearer sk-1234567890abcdef1234567890", "contact": "alice@example.com"}
    calls = [{"id": "1", "type": "function",
              "function": {"name": "fetch", "arguments": args}}]
    msgs = [{"role": "assistant", "content": "", "tool_calls": calls}]
    with pytest.raises(outbound.OutboundBlocked) as exc:
        outbound.prepare(msgs, None)
    assert exc.value.source == "auto_red_credentials"


def test_tool_call_dict_arguments_non_credential_redacted():
    args = {"contact": "alice@example.com", "nested": [{"ip": "10.0.0.5"}]}
    calls = [{"id": "1", "type": "function",
              "function": {"name": "fetch", "arguments": args}}]
    msgs = [{"role": "assistant", "content": "", "tool_calls": calls}]
    p = outbound.prepare(msgs, None)
    arg = p.messages[0]["tool_calls"][0]["function"]["arguments"]
    assert "alice@example.com" not in json.dumps(arg)
    assert "10.0.0.5" not in json.dumps(arg)
    assert "contact" in arg and "nested" in arg
    assert "email" in p.kinds and "private_ip" in p.kinds
    assert outbound.rehydrate(json.dumps(arg), p.mapping)
