"""v0.10.0 FR-6: pi 旁路调用必须写 llm_usage_log（provider=pi），失败也记账。

回归背景: pi 是当前唯一可用的真实通道（7 日 2,586 成功 / 288 失败），
但 llm_pi_service 此前不落 llm_usage_log —— 成本/健康/降级不可见。
"""
from __future__ import annotations

import pytest

import backend.services.llm_pi_service as pi


class _Proc:
    def __init__(self, rc: int = 0, out: str = "hello", err: str = ""):
        self.returncode = rc
        self.stdout = out
        self.stderr = err


@pytest.fixture(autouse=True)
def _isolate_audit(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """FR-11: pi.call 落等效 GW-4 审计 (T01 守卫禁写生产 data/), 逐测试隔离。"""
    from backend.agent_engine import outbound

    monkeypatch.setenv(outbound.AUDIT_ENV, str(tmp_path / "pi-audit.jsonl"))


def test_call_records_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pi, "available", lambda: True)
    monkeypatch.setattr(pi.subprocess, "run", lambda *a, **k: _Proc())
    seen: dict = {}
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: seen.update(kw))

    assert pi.call("hi") == "hello"
    assert seen["ok"] is True
    assert seen["response"] == "hello"
    assert seen["latency_ms"] >= 0


def test_call_records_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pi, "available", lambda: True)
    monkeypatch.setattr(pi.subprocess, "run", lambda *a, **k: _Proc(rc=2, out="", err="boom"))
    seen: dict = {}
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: seen.update(kw))

    with pytest.raises(pi.PiUnavailable):
        pi.call("hi")
    assert seen["ok"] is False
    assert "boom" in seen["error"]


def test_record_usage_writes_pi_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}
    from backend.services.ai_hub import usage

    monkeypatch.setattr(usage, "record_llm_call", lambda **kw: captured.update(kw))
    pi._record_usage(ok=True, latency_ms=1.0, prompt="x", response="y")

    assert captured["provider"] == "pi"
    assert captured["task"] == "pi_bypass"
    assert captured["scene"] == "pi_bypass"
    assert captured["cost_usd"] == 0.0, "本地 pi 无计费, 不得按云端默认费率估算"


def test_call_records_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    monkeypatch.setattr(pi, "available", lambda: True)

    def _timeout(*_a, **_k):
        raise subprocess.TimeoutExpired(cmd="pi", timeout=1)

    monkeypatch.setattr(pi.subprocess, "run", _timeout)
    seen: dict = {}
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: seen.update(kw))

    with pytest.raises(pi.PiUnavailable):
        pi.call("hi")
    assert seen["ok"] is False
    assert "timeout" in seen["error"]


def test_call_records_oserror(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pi, "available", lambda: True)

    def _oserror(*_a, **_k):
        raise OSError("spawn failed")

    monkeypatch.setattr(pi.subprocess, "run", _oserror)
    seen: dict = {}
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: seen.update(kw))

    with pytest.raises(pi.PiUnavailable):
        pi.call("hi")
    assert seen["ok"] is False
    assert "spawn failed" in seen["error"]


def test_call_records_empty_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pi, "available", lambda: True)
    monkeypatch.setattr(pi.subprocess, "run", lambda *a, **k: _Proc(out="  "))
    seen: dict = {}
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: seen.update(kw))

    with pytest.raises(pi.PiUnavailable):
        pi.call("hi")
    assert seen["ok"] is False
    assert seen["error"] == "empty stdout"


def test_record_usage_feeds_provider_health(monkeypatch: pytest.MonkeyPatch) -> None:
    """pi 旁路必须进入 ProviderHealth（否则健康面板永远看不到 pi）。"""
    from backend.services.ai_hub import provider_health as ph
    from backend.services.ai_hub import usage

    monkeypatch.setattr(usage, "record_llm_call", lambda **_kw: None)
    seen: list[tuple[str, bool]] = []
    monkeypatch.setattr(
        ph, "get_provider_health",
        lambda: type("_H", (), {"record": lambda self, p, ok: seen.append((p, ok))})(),
    )

    pi._record_usage(ok=True, latency_ms=1.0, prompt="x", response="y")
    assert seen == [("pi", True)]


# ---------------------------------------------------------------------------
# v0.11.0 P0-4: 旁路通道必须下传 --model, 否则永远落在 pi 默认 (不可达) 上游
# ---------------------------------------------------------------------------


def test_call_passes_model_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pi, "available", lambda: True)
    captured: dict = {}

    def _run(argv, **_kw):
        captured["argv"] = argv
        return _Proc()

    monkeypatch.setattr(pi.subprocess, "run", _run)
    monkeypatch.setattr(pi, "_record_usage", lambda **_kw: None)
    monkeypatch.setattr(pi, "_resolve_model", lambda: "qwen-token-plan/qwen3.8-flash")

    pi.call("hi")
    argv = captured["argv"]
    assert "--model" in argv
    assert argv[argv.index("--model") + 1] == "qwen-token-plan/qwen3.8-flash"
    assert argv[-1] == "hi", "prompt 必须是最后一个位置参数"


def test_call_omits_model_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """未配置模型时保持旧行为 (不下传 --model, 用 pi 默认上游)。"""
    monkeypatch.setattr(pi, "available", lambda: True)
    captured: dict = {}

    def _run(argv, **_kw):
        captured["argv"] = argv
        return _Proc()

    monkeypatch.setattr(pi.subprocess, "run", _run)
    monkeypatch.setattr(pi, "_record_usage", lambda **_kw: None)
    monkeypatch.setattr(pi, "_resolve_model", lambda: "")

    pi.call("hi")
    assert "--model" not in captured["argv"]


def test_resolve_model_env_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOTSPOT_PI_MODEL", "env/model")
    assert pi._resolve_model() == "env/model"


def test_resolve_model_falls_back_to_yaml(monkeypatch: pytest.MonkeyPatch) -> None:
    """无 env 时读 config/llm.yaml 的 pi.models.score。"""
    monkeypatch.delenv("HOTSPOT_PI_MODEL", raising=False)
    from backend.config.llm_schema import load_llm_config

    cfg = load_llm_config()
    assert cfg is not None, "仓库应存在 config/llm.yaml"
    expected = cfg.providers["pi"].models.score
    assert pi._resolve_model() == expected


def test_resolve_model_returns_empty_on_broken_config(monkeypatch: pytest.MonkeyPatch) -> None:
    """配置读取失败不得抛异常 (pi 是降级通道, 失败退化为旧行为)。"""
    monkeypatch.delenv("HOTSPOT_PI_MODEL", raising=False)
    import backend.config.llm_schema as schema

    def _boom(*_a, **_kw):
        raise RuntimeError("yaml broken")

    monkeypatch.setattr(schema, "load_llm_config", _boom)
    assert pi._resolve_model() == ""
