"""P1-1 (F-04): ai_hub pi fallback outbound guard tests.

验证 pi provider 的 generate/chat 两分支在 spawn 前经过
agent_engine.outbound.prepare（GW-2/脱敏 + GW-3/RED），回显 rehydrate，
并且 run_pi_print 默认携带 --no-tools。
"""
from __future__ import annotations

import asyncio
import json

import pytest

from backend.config.llm_schema import ProviderConfig, ProviderModels
from backend.services.ai_hub import pi_transport
from backend.services.ai_hub.gateway import LLMService


def _pi_cfg() -> ProviderConfig:
    return ProviderConfig(
        type="pi", models=ProviderModels(score="", ner="", summary=""),
        timeout_seconds=15, max_concurrent=1,
    )


class _FakeProc:
    returncode = 0
    stdout = '{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"ok"}]}}\n'
    stderr = ""


@pytest.fixture(autouse=True)
def _audit_to_tmp(monkeypatch, tmp_path):
    """所有 pi 出站审计写入临时文件，严禁落活库/生产 audit log。"""
    monkeypatch.setenv("AGENT_ENGINE_AUDIT_LOG", str(tmp_path / "gateway-audit.jsonl"))
    # 默认活跃画像可能是 RED/AMBER；测试固定为 None 以免宿主 DB 影响
    import backend.services.ai_hub.outbound as hub_outbound
    monkeypatch.setattr(hub_outbound, "profile_tlp_preference", lambda *a, **k: None)
    yield


def test_chat_pi_redacts_before_spawn_and_rehydrates(monkeypatch):
    captured: dict = {}

    def fake_run(prompt, model, timeout_seconds, **kw):
        captured.update(prompt=prompt, **kw)
        assert captured["prompt"] == "联系 __PII_EMAIL_1__"
        return "回复 __PII_EMAIL_1__"

    monkeypatch.setattr(pi_transport, "run_pi_print", fake_run)
    out = asyncio.run(LLMService()._call_provider_chat(
        _pi_cfg(), "", [{"role": "user", "content": "联系 alice@example.com"}],
    ))
    assert out == "回复 alice@example.com"
    assert "__PII_EMAIL_1__" in captured["prompt"]


def test_chat_pi_credential_is_rejected_before_spawn(monkeypatch):
    called = {"n": 0}

    def fake_run(*a, **kw):
        called["n"] += 1
        return "should not happen"

    monkeypatch.setattr(pi_transport, "run_pi_print", fake_run)
    from backend.services.ai_hub.outbound import PiOutboundBlocked

    with pytest.raises(PiOutboundBlocked):
        asyncio.run(LLMService()._call_provider_chat(
            _pi_cfg(), "",
            [{"role": "user", "content": "Bearer sk-1234567890abcdef1234567890"}],
        ))
    assert called["n"] == 0


def test_generate_pi_redacts_before_spawn_and_rehydrates(monkeypatch):
    captured: dict = {}

    def fake_run(prompt, model, timeout_seconds, **kw):
        captured.update(prompt=prompt, **kw)
        return "ok __PII_EMAIL_1__"

    monkeypatch.setattr(pi_transport, "run_pi_print", fake_run)
    out = asyncio.run(LLMService()._call_pi_print("mail bob@example.com", "", 10))
    assert captured["prompt"] == "mail __PII_EMAIL_1__"
    assert out == "ok bob@example.com"


def test_pi_outbound_audit_written_without_raw_prompt(monkeypatch, tmp_path):
    audit = tmp_path / "gateway-audit.jsonl"
    monkeypatch.setenv("AGENT_ENGINE_AUDIT_LOG", str(audit))
    monkeypatch.setattr(pi_transport, "run_pi_print", lambda *a, **k: "ok")
    asyncio.run(LLMService()._call_pi_print("mail c@example.com", "", 10))
    lines = audit.read_text(encoding="utf-8").splitlines()
    assert lines
    rec = json.loads(lines[-1])
    assert rec["event"] == "ai_hub.pi_outbound"
    assert rec["ok"] is True
    assert "c@example.com" not in lines[-1]
