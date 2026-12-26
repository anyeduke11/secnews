"""429 限流退避/冷却与并发观测守卫 (v0.11.0 D18 跟进, 2026-12-19 DEV-0583)。

覆盖:
- ``Retry-After`` 解析 (数字秒 / HTTP-date / 非法值);
- ``RetryPolicy`` 退避与 ``RateLimitTracker`` 冷却/跳过/复位/快照;
- 异步/同步 429 重试助手 (可重试成功、达上限上抛/返回、Retry-After 超限不内联);
- 三云 yaml retry 配置与 schema 校验;
- ``route_gate`` reason ``"429"`` 与 consume_probe 语义 (只读面板不计 skipped);
- ``AIService`` / ``gateway`` / 流式路径的 429 接线;
- 健康快照 rate_limit/concurrency 字段与基线复位钩子; 并发观测计数。
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from typing import Any
from unittest.mock import MagicMock

import httpx
import pytest
import yaml

from backend.config.llm_schema import (
    LLMConfig,
    ProviderConfig,
    ProviderModels,
    ProviderRetry,
)
from backend.services.ai_hub import gateway as gw
from backend.services.ai_hub import gateway_calls, gateway_stream
from backend.services.ai_hub import rate_limit as rl
from backend.services.ai_hub import service as svc_mod
from backend.services.ai_hub.provider_health import get_provider_health
from backend.services.ai_hub.rate_limit import (
    RateLimitTracker,
    RetryPolicy,
    _maybe_record_429,
    get_rate_limit_tracker,
    parse_retry_after,
    policy_for,
    request_sync_with_429_retry,
    request_with_429_retry,
    retry_delay,
    wait_for_retry_async,
    wait_for_retry_sync,
)
from backend.services.ai_hub.route_gate import route_gate

EVAL_JSON = '{"score":8,"verdict":"ok","summary":"s","key_points":["a","b"]}'


class _Resp:
    def __init__(self, status_code: int, payload: Any = None, headers: dict | None = None) -> None:
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.headers = headers or {}
        self.text = f"status-{status_code}"

    def json(self) -> Any:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


# ── 纯函数与策略 ─────────────────────────────────────────────────────────────
def test_parse_retry_after_numeric_and_http_date() -> None:
    assert parse_retry_after("3") == 3.0
    assert parse_retry_after(2.5) == 2.5
    assert parse_retry_after("0") == 0.0
    # 负值非法（不得夹成 0 导致立即重试），应忽略 header 回退到退避
    assert parse_retry_after("-1") is None
    assert parse_retry_after(-1) is None
    now = datetime(2026, 12, 19, 12, 0, 0, tzinfo=timezone.utc)
    http_date = format_datetime(now + timedelta(seconds=5), usegmt=True)
    assert parse_retry_after(http_date, now=now) == pytest.approx(5.0)
    past_date = format_datetime(now - timedelta(seconds=5), usegmt=True)
    assert parse_retry_after(past_date, now=now) is None
    for bad in (None, "", "abc", MagicMock(), "inf", float("nan")):
        assert parse_retry_after(bad) is None


def test_retry_delay_respects_policy() -> None:
    pol = RetryPolicy(max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0)
    assert retry_delay(0, pol) == 1.0
    assert retry_delay(1, pol) is None
    assert retry_delay(0, pol, retry_after=2.0) == 2.0
    assert retry_delay(0, pol, retry_after=5.0) is None

    exp = RetryPolicy(max_retries=3, backoff_seconds=1.0, max_backoff_seconds=4.0)
    assert [retry_delay(i, exp) for i in range(4)] == [1.0, 2.0, 4.0, None]

    none_pol = RetryPolicy(max_retries=0, cooldown_seconds=0.0)
    assert retry_delay(0, none_pol) is None
    assert retry_delay(0, pol, retry_after=-1.0) is None
    assert retry_delay(-5, pol) == 1.0
    big = RetryPolicy(max_retries=10, backoff_seconds=1.0, max_backoff_seconds=4.0)
    assert retry_delay(100, big) is None
    assert retry_delay(30, big) is None


def test_policy_for_missing_or_mock_retry_is_noop() -> None:
    assert policy_for(None).max_retries == 0
    assert policy_for(None).cooldown_seconds == 0.0
    mock_policy = policy_for(MagicMock())
    assert mock_policy.max_retries == 0 and mock_policy.cooldown_seconds == 0.0

    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=2,
            backoff_seconds=0.5,
            max_backoff_seconds=2.0,
            cooldown_seconds=15.0,
            max_cooldown_seconds=120.0,
        ),
    )
    pol = policy_for(cfg)
    assert pol == RetryPolicy(2, 0.5, 2.0, 15.0, 120.0)
    assert policy_for({"retry": {"max_retries": 1, "cooldown_seconds": 7}}).cooldown_seconds == 7.0


def test_provider_retry_schema_validation() -> None:
    with pytest.raises(ValueError):
        ProviderRetry(max_retries=-1)
    with pytest.raises(ValueError):
        ProviderRetry(max_retries=11)
    with pytest.raises(ValueError):
        ProviderRetry(backoff_seconds=2.0, max_backoff_seconds=1.0)
    with pytest.raises(ValueError):
        ProviderRetry(cooldown_seconds=10.0, max_cooldown_seconds=5.0)
    with pytest.raises(ValueError):
        ProviderRetry(max_backoff_seconds=0)
    with pytest.raises(ValueError):
        ProviderRetry(max_backoff_seconds=20.0, max_cooldown_seconds=10.0)
    with pytest.raises(ValueError):
        RetryPolicy(max_retries=-1)
    with pytest.raises(ValueError):
        RetryPolicy(max_retries=11)
    with pytest.raises(ValueError):
        RetryPolicy(backoff_seconds=-1.0)
    with pytest.raises(ValueError):
        RetryPolicy(max_backoff_seconds=20.0, max_cooldown_seconds=10.0)


def test_tracker_cooldown_skip_success_and_snapshot() -> None:
    now = [100.0]
    tracker = RateLimitTracker(clock=lambda: now[0])
    pol = RetryPolicy(max_retries=1, cooldown_seconds=30.0, max_cooldown_seconds=300.0)

    assert tracker.is_cooling_down("agnes") is False
    assert tracker.record_429("agnes", retry_after=5.0, policy=pol) == pytest.approx(30.0)
    assert tracker.is_cooling_down("agnes") is True

    now[0] += 10.0
    assert tracker.cooldown_remaining("agnes") == pytest.approx(20.0)

    # 第二次 429 的 Retry-After 更大 → 冷却取较长者
    assert tracker.record_429("agnes", retry_after=120.0, policy=pol) == pytest.approx(120.0)
    now[0] += 10.0
    # 超长 Retry-After 被 max_cooldown_seconds 截断
    assert tracker.record_429("agnes", retry_after=9999.0, policy=pol) == pytest.approx(300.0)
    tracker.mark_skipped("agnes")
    tracker.mark_skipped("agnes")

    snap = tracker.snapshot("agnes")
    assert snap["hits_429"] == 3
    assert snap["skipped_calls"] == 2
    assert snap["cooldown_remaining_s"] == pytest.approx(300.0, abs=0.1)
    assert snap["last_retry_after_s"] == 9999.0

    tracker.record_success("agnes")
    assert tracker.is_cooling_down("agnes") is False
    assert tracker.snapshot("agnes")["hits_429"] == 3

    tracker.reset("agnes")
    assert tracker.snapshot("agnes") == {
        "hits_429": 0,
        "skipped_calls": 0,
        "cooldown_remaining_s": 0.0,
        "last_retry_after_s": None,
    }
    assert tracker.snapshot_all() == {}


def test_tracker_without_retry_policy_counts_but_does_not_cool() -> None:
    tracker = RateLimitTracker(clock=lambda: 50.0)
    pol = policy_for(None)
    tracker.record_429("openai", retry_after=4.0, policy=pol)
    snap = tracker.snapshot("openai")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] == 0.0
    assert snap["last_retry_after_s"] == 4.0
    assert tracker.is_cooling_down("openai") is False

    # 缺省 policy 同样不得意外产生 30s 默认冷却（契约: 无配置=不冷却）
    tracker2 = RateLimitTracker(clock=lambda: 50.0)
    tracker2.record_429("openai", retry_after=4.0)
    snap2 = tracker2.snapshot("openai")
    assert snap2["hits_429"] == 1
    assert snap2["cooldown_remaining_s"] == 0.0
    assert tracker2.is_cooling_down("openai") is False


def test_repo_yaml_retry_config_for_three_cloud_providers() -> None:
    from pathlib import Path

    repo_yaml = Path(__file__).resolve().parents[2] / "config" / "llm.yaml"
    cfg = LLMConfig.model_validate(yaml.safe_load(repo_yaml.read_text(encoding="utf-8")))
    sn = cfg.providers["sensenova"].retry
    ag = cfg.providers["agnes"].retry
    qi = cfg.providers["qiniu"].retry
    assert sn is not None and sn.max_retries == 1 and sn.cooldown_seconds == 30.0
    assert ag is not None and ag.max_retries == 1 and ag.cooldown_seconds == 20.0
    assert qi is not None and qi.max_retries == 0 and qi.cooldown_seconds == 60.0
    for pol in (sn, ag, qi):
        assert pol.max_backoff_seconds <= 4.0
        assert pol.max_cooldown_seconds >= pol.cooldown_seconds


# ── 重试助手 ─────────────────────────────────────────────────────────────────
def test_request_with_429_retry_async_succeeds_after_retry_after() -> None:
    tracker = RateLimitTracker(clock=lambda: 100.0)
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0,
            cooldown_seconds=30.0, max_cooldown_seconds=300.0,
        ),
    )
    responses = [_Resp(429, headers={"Retry-After": "2"}), _Resp(200, {"ok": True})]
    calls: list[int] = []
    sleeps: list[float] = []

    async def make_request():
        calls.append(1)
        return responses.pop(0)

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    out = asyncio.run(request_with_429_retry(
        make_request, provider="agnes", cfg=cfg, tracker=tracker, sleep=fake_sleep,
    ))
    assert out.status_code == 200
    assert len(calls) == 2
    assert sleeps == [2.0]
    snap = tracker.snapshot("agnes")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] == 0.0  # 后续成功清了冷却


def test_request_with_429_retry_no_retry_returns_or_raises() -> None:
    tracker = RateLimitTracker(clock=lambda: 100.0)
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(max_retries=0, cooldown_seconds=60.0),
    )

    async def make_once():
        return _Resp(429, headers={"Retry-After": "10"})

    # raise_on_error=False: 原样返回 429 响应交给调用方处理
    out = asyncio.run(request_with_429_retry(
        make_once, provider="qiniu", cfg=cfg, raise_on_error=False, tracker=tracker,
    ))
    assert out.status_code == 429
    assert tracker.is_cooling_down("qiniu") is True
    assert tracker.snapshot("qiniu")["cooldown_remaining_s"] == pytest.approx(60.0, abs=0.1)

    with pytest.raises(RuntimeError, match="HTTP 429"):
        asyncio.run(request_with_429_retry(
            make_once, provider="qiniu", cfg=cfg, tracker=RateLimitTracker(clock=lambda: 100.0),
        ))


def test_request_with_429_retry_retry_after_exceeds_max_backoff() -> None:
    tracker = RateLimitTracker(clock=lambda: 100.0)
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0, cooldown_seconds=30.0),
    )
    calls: list[int] = []

    async def make_request():
        calls.append(1)
        return _Resp(429, headers={"Retry-After": "120"})

    out = asyncio.run(request_with_429_retry(
        make_request, provider="sensenova", cfg=cfg, raise_on_error=False, tracker=tracker,
    ))
    assert out.status_code == 429
    assert len(calls) == 1  # 不内联等待超长 Retry-After
    assert tracker.is_cooling_down("sensenova") is True


def test_request_sync_with_429_retry_succeeds() -> None:
    tracker = RateLimitTracker(clock=lambda: 100.0)
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0,
            cooldown_seconds=30.0, max_cooldown_seconds=300.0,
        ),
    )
    responses = [_Resp(429), _Resp(200, {"ok": True})]
    calls: list[int] = []
    sleeps: list[float] = []

    def make_request():
        calls.append(1)
        return responses.pop(0)

    out = request_sync_with_429_retry(
        make_request, provider="agnes", cfg=cfg, tracker=tracker, sleep=sleeps.append,
    )
    assert out.status_code == 200
    assert len(calls) == 2 and sleeps == [1.0]
    assert tracker.snapshot("agnes")["hits_429"] == 1
    assert tracker.is_cooling_down("agnes") is False


def test_non_429_errors_do_not_clear_established_cooldown() -> None:
    tracker = RateLimitTracker(clock=lambda: 100.0)
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=1, backoff_seconds=0.0, max_backoff_seconds=1.0,
            cooldown_seconds=30.0, max_cooldown_seconds=300.0,
        ),
    )
    responses = [_Resp(429), _Resp(500)]
    calls: list[int] = []

    async def make_request():
        calls.append(1)
        return responses.pop(0)

    out = asyncio.run(request_with_429_retry(
        make_request, provider="agnes", cfg=cfg, raise_on_error=False,
        tracker=tracker, sleep=lambda _d: asyncio.sleep(0),
    ))
    assert out.status_code == 500
    assert len(calls) == 2
    assert tracker.is_cooling_down("agnes") is True
    assert tracker.snapshot("agnes")["hits_429"] == 1

    # 401 等错误（raise_on_error=True）同样不得清掉冷却
    tracker2 = RateLimitTracker(clock=lambda: 100.0)
    responses2 = [_Resp(429), _Resp(401)]

    async def make_request2():
        return responses2.pop(0)

    with pytest.raises(RuntimeError, match="HTTP 401"):
        asyncio.run(request_with_429_retry(
            make_request2, provider="agnes", cfg=cfg, raise_on_error=True,
            tracker=tracker2, sleep=lambda _d: asyncio.sleep(0),
        ))
    assert tracker2.is_cooling_down("agnes") is True


def test_stale_success_token_does_not_clear_newer_cooldown() -> None:
    tracker = RateLimitTracker(clock=lambda: 100.0)
    pol = RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    stale_token = tracker.begin_request("agnes")
    tracker.record_429("agnes", policy=pol)

    tracker.record_success("agnes", token=stale_token)
    assert tracker.is_cooling_down("agnes") is True

    fresh_token = tracker.begin_request("agnes")
    tracker.record_success("agnes", token=fresh_token)
    assert tracker.is_cooling_down("agnes") is False


def test_wait_for_retry_async_honors_cancel_event_and_deadline() -> None:
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0,
                            cooldown_seconds=30.0, max_cooldown_seconds=300.0),
    )

    async def main():
        tracker = RateLimitTracker(clock=lambda: 100.0)
        sleeps: list[float] = []

        async def fake_sleep(delay: float) -> None:
            sleeps.append(delay)

        ev = asyncio.Event()
        ok = await wait_for_retry_async(
            "agnes", _Resp(429), 0, cfg, tracker=tracker,
            sleep=fake_sleep, cancel_event=ev,
        )
        assert ok is True and sleeps == [1.0]
        ev.set()
        stopped = await wait_for_retry_async(
            "agnes", _Resp(429), 0, cfg, tracker=tracker,
            sleep=fake_sleep, cancel_event=ev,
        )
        assert stopped is False
        expired = await wait_for_retry_async(
            "agnes", _Resp(429), 0, cfg, tracker=tracker,
            sleep=fake_sleep, deadline=0.0,
        )
        assert expired is False

    asyncio.run(main())


def test_wait_for_retry_sync_honors_deadline_and_token() -> None:
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0,
                            cooldown_seconds=30.0, max_cooldown_seconds=300.0),
    )
    tracker = RateLimitTracker(clock=lambda: 100.0)
    sleeps: list[float] = []
    assert wait_for_retry_sync(
        "agnes", _Resp(429), 0, cfg, tracker=tracker, sleep=sleeps.append,
        deadline=0.0,
    ) is False
    assert sleeps == []
    token = tracker.begin_request("agnes")
    assert wait_for_retry_sync(
        "agnes", _Resp(200), 0, cfg, tracker=tracker, sleep=sleeps.append,
        token=token,
    ) is False
    assert tracker.is_cooling_down("agnes") is False


def test_wait_for_retry_async_cancelled_during_sleep_returns_false() -> None:
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(max_retries=2, backoff_seconds=10.0, max_backoff_seconds=30.0,
                            cooldown_seconds=30.0, max_cooldown_seconds=300.0),
    )

    async def main() -> bool:
        ev = asyncio.Event()

        async def slow_sleep(_delay: float) -> None:
            await asyncio.sleep(10)

        asyncio.get_running_loop().call_soon(ev.set)
        return await asyncio.wait_for(
            wait_for_retry_async(
                "agnes", _Resp(429), 0, cfg, cancel_event=ev, sleep=slow_sleep,
            ),
            timeout=1.0,
        )

    assert asyncio.run(main()) is False


def test_wait_for_retry_async_clamps_delay_to_remaining_deadline() -> None:
    import time as _time

    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0,
                            cooldown_seconds=30.0, max_cooldown_seconds=300.0),
    )
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    deadline = _time.monotonic() + 0.05
    ok = asyncio.run(
        wait_for_retry_async(
            "agnes", _Resp(429), 0, cfg, sleep=fake_sleep, deadline=deadline,
        )
    )
    assert ok is True
    assert len(sleeps) == 1 and 0 < sleeps[0] <= 0.05


def test_maybe_record_429_never_masks_original_error() -> None:
    class _RaisingTracker(RateLimitTracker):
        def record_429(self, *args, **kwargs):  # type: ignore[override]
            raise RuntimeError("tracker boom")

    req = httpx.Request("POST", "https://api.agnes-ai.cn/v1/chat/completions")
    resp = httpx.Response(429, request=req)
    exc = httpx.HTTPStatusError("429", request=req, response=resp)
    assert _maybe_record_429("agnes", exc, _openai_cfg_placeholder(), tracker=_RaisingTracker()) is False


def _openai_cfg_placeholder() -> ProviderConfig:
    return ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(max_retries=0, cooldown_seconds=30.0),
    )


def test_maybe_record_429_from_http_status_error() -> None:
    tracker = RateLimitTracker(clock=lambda: 100.0)
    cfg = ProviderConfig(
        type="openai_compatible",
        models=ProviderModels(),
        retry=ProviderRetry(max_retries=1, cooldown_seconds=30.0),
    )
    req = httpx.Request("POST", "https://api.agnes-ai.cn/v1/chat/completions")
    resp = httpx.Response(429, headers={"Retry-After": "7"}, request=req)
    exc = httpx.HTTPStatusError("429", request=req, response=resp)
    assert _maybe_record_429("agnes", exc, cfg, tracker=tracker) is True
    snap = tracker.snapshot("agnes")
    assert snap["hits_429"] == 1
    assert snap["last_retry_after_s"] == 7.0
    assert snap["cooldown_remaining_s"] == pytest.approx(30.0, abs=0.1)

    resp_500 = httpx.Response(500, request=req)
    exc_500 = httpx.HTTPStatusError("500", request=req, response=resp_500)
    assert _maybe_record_429("agnes", exc_500, cfg, tracker=tracker) is False
    assert _maybe_record_429(None, exc, cfg, tracker=tracker) is False


# ── 路由门禁与会话/直调接线 ─────────────────────────────────────────────────
def test_route_gate_reports_429_and_counts_skipped_only_when_consuming(temp_db) -> None:
    tracker = get_rate_limit_tracker()
    pol = RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    tracker.record_429("agnes", retry_after=5.0, policy=pol)

    view = route_gate("agnes", consume_probe=False)
    assert view["allowed"] is False
    assert "429" in view["reasons"]
    assert tracker.snapshot("agnes")["skipped_calls"] == 0  # 只读面板不计跳过

    real = route_gate("agnes", consume_probe=True)
    assert real["allowed"] is False
    assert "429" in real["reasons"]
    assert tracker.snapshot("agnes")["skipped_calls"] == 1

    tracker.record_success("agnes")
    assert route_gate("agnes", consume_probe=False)["allowed"] is True


def test_route_gate_429_does_not_consume_half_open_breaker_probe(
    monkeypatch, temp_db
) -> None:
    health = get_provider_health()
    breaker = health.get_breaker("agnes")
    now = [1000.0]
    monkeypatch.setattr(breaker, "_clock", lambda: now[0])
    breaker.trip()
    now[0] += 31.0  # 恢复期已过，would_allow=True；真实 allow() 会消费探针
    get_rate_limit_tracker().record_429(
        "agnes", policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )

    view = route_gate("agnes", consume_probe=True)
    assert "429" in view["reasons"]
    assert breaker.state == "open"  # 因 429 被排除，未推进 half_open 占探针


def test_route_gate_skipped_counts_only_when_429_is_decisive(monkeypatch, temp_db) -> None:
    from backend.services import llm_usage_stats as lus

    tracker = get_rate_limit_tracker()
    tracker.record_429(
        "agnes", policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )
    monkeypatch.setattr(lus, "is_recently_unusable", lambda *_a, **_k: False)
    monkeypatch.setattr(lus, "is_degraded", lambda *_a, **_k: True)

    view = route_gate("agnes", consume_probe=True)
    assert "429" in view["reasons"] and "7d" in view["reasons"]
    assert tracker.snapshot("agnes")["skipped_calls"] == 0


def test_route_gate_exception_path_still_enforces_429(monkeypatch, temp_db) -> None:
    from backend.services import llm_usage_stats as lus

    tracker = get_rate_limit_tracker()
    tracker.record_429(
        "agnes", policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )

    def _boom(*_a, **_k):
        raise RuntimeError("stats db unavailable")

    monkeypatch.setattr(lus, "provider_stats_24h", _boom)
    view = route_gate("agnes", consume_probe=True)
    assert view["allowed"] is False
    assert "429" in view["reasons"]
    assert tracker.snapshot("agnes")["skipped_calls"] == 1


def test_aiservice_evaluate_and_gate_detect_fast_fail_on_cooldown(monkeypatch, temp_db) -> None:
    import sqlite3

    from backend.config import config

    get_rate_limit_tracker().record_429(
        "agnes", policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )
    svc = svc_mod.AIService()
    cls = type(svc)
    monkeypatch.setattr(cls, "_cache_get", lambda self, key: None)
    monkeypatch.setattr(cls, "_cache_set", lambda self, key, v: None)
    monkeypatch.setattr(cls, "_call_sensenova_eval", lambda self, *a, **k: pytest.fail("不应出站"))
    monkeypatch.setattr(cls, "_call_sensenova_detect", lambda self, *a, **k: pytest.fail("不应出站"))

    out = svc.evaluate("正文", title="t", provider="agnes", api_key="k")
    assert out == {"ok": False, "provider": "agnes", "error": "rate_limit_cooldown"}

    assert svc.gate_detect("t", "s", provider="agnes", api_key="k") is None
    # 走真实 temp_db 统计：冷却拒绝不得落 llm_usage_log 失败行（避免恶化 7d/24h）
    conn = sqlite3.connect(str(config.db_path))
    try:
        rows = conn.execute("SELECT COUNT(*) FROM llm_usage_log").fetchone()[0]
    finally:
        conn.close()
    assert rows == 0
    assert get_rate_limit_tracker().snapshot("agnes")["skipped_calls"] == 2


def test_aiservice_sync_evaluate_retries_429_then_succeeds(monkeypatch) -> None:
    responses = [_Resp(429, headers={"Retry-After": "1"}), _Resp(200, {
        "choices": [{"message": {"content": EVAL_JSON}}],
    })]
    calls: list[str] = []
    sleeps: list[float] = []

    class _Client:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, json=None, headers=None, timeout=None):
            calls.append(url)
            return responses.pop(0)

    monkeypatch.setattr(svc_mod.httpx, "Client", _Client)
    monkeypatch.setattr(rl, "_sleep", lambda s: sleeps.append(s))
    svc = svc_mod.AIService()
    cls = type(svc)
    monkeypatch.setattr(cls, "_cache_get", lambda self, key: None)
    monkeypatch.setattr(cls, "_cache_set", lambda self, key, v: None)
    monkeypatch.setattr(cls, "_record", lambda self, *a, **kw: None)

    out = svc.evaluate("正文", title="t", provider="agnes", api_key="k")
    assert out["ok"] is True and out["provider"] == "agnes"
    assert len(calls) == 2
    assert calls[0].startswith("https://api.agnes-ai.cn/")
    assert sleeps == [1.0]
    snap = get_rate_limit_tracker().snapshot("agnes")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] == 0.0


# ── gateway / 流式接线 ──────────────────────────────────────────────────────
def _openai_cfg() -> ProviderConfig:
    return ProviderConfig(
        type="openai_compatible",
        base_url="https://api.agnes-ai.cn/v1",
        api_key_env="TEST_LLM_KEY",
        models=ProviderModels(),
        retry=ProviderRetry(
            max_retries=1, backoff_seconds=1.0, max_backoff_seconds=4.0,
            cooldown_seconds=30.0, max_cooldown_seconds=300.0,
        ),
    )


def test_gateway_call_openai_retries_429_then_succeeds(monkeypatch) -> None:
    from backend.utils.concurrency import concurrency_snapshot

    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        snap = concurrency_snapshot()
        assert "llm:agnes" in snap
        assert snap["llm:agnes"]["in_flight"] == 0

    monkeypatch.setattr(rl, "_async_sleep", fake_sleep)
    responses = [
        _Resp(429),
        _Resp(200, {"choices": [{"message": {"content": "done"}}]}),
    ]
    calls: list[str] = []

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            calls.append(url)
            return responses.pop(0)

    monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(gateway_calls, "check_credential_egress", lambda url: url)
    monkeypatch.setattr(gw.LLMService, "_get_api_key", staticmethod(lambda env, provider=None: "test-key"))

    svc = gw.LLMService()
    out = asyncio.run(svc._call_openai(_openai_cfg(), "m1", "hi", provider_name="agnes"))
    assert out == "done"
    assert len(calls) == 2
    assert sleeps == [1.0]
    snap = get_rate_limit_tracker().snapshot("agnes")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] == 0.0


def test_gateway_call_provider_chat_retries_429_then_succeeds(monkeypatch) -> None:
    from backend.utils.concurrency import concurrency_snapshot

    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        snap = concurrency_snapshot()
        assert "llm:agnes" in snap
        assert snap["llm:agnes"]["in_flight"] == 0

    monkeypatch.setattr(rl, "_async_sleep", fake_sleep)
    responses = [
        _Resp(429),
        _Resp(200, {"choices": [{"message": {"content": "chat-ok"}}]}),
    ]
    calls: list[str] = []

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            calls.append(url)
            return responses.pop(0)

    monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(gateway_calls, "check_credential_egress", lambda url: url)
    monkeypatch.setattr(gw.LLMService, "_get_api_key", staticmethod(lambda env, provider=None: "test-key"))

    svc = gw.LLMService()
    out = asyncio.run(svc._call_provider_chat(
        _openai_cfg(), "m1", [{"role": "user", "content": "hi"}], provider_name="agnes",
    ))
    assert out == "chat-ok"
    assert len(calls) == 2
    assert sleeps == [1.0]
    assert get_rate_limit_tracker().snapshot("agnes")["hits_429"] == 1


def test_gateway_no_retry_config_counts_429_without_cooldown(monkeypatch) -> None:
    cfg = ProviderConfig(
        type="openai_compatible",
        base_url="https://api.agnes-ai.cn/v1",
        api_key_env="TEST_LLM_KEY",
        models=ProviderModels(),
    )
    calls: list[str] = []

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            calls.append(url)
            return _Resp(429, headers={"Retry-After": "5"})

    monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(gateway_calls, "check_credential_egress", lambda url: url)
    monkeypatch.setattr(gw.LLMService, "_get_api_key", staticmethod(lambda env, provider=None: "test-key"))

    svc = gw.LLMService()
    with pytest.raises(RuntimeError, match="HTTP 429"):
        asyncio.run(svc._call_openai(cfg, "m1", "hi", provider_name="agnes"))
    assert len(calls) == 1
    snap = get_rate_limit_tracker().snapshot("agnes")
    assert snap["hits_429"] == 1
    assert snap["cooldown_remaining_s"] == 0.0


def test_gateway_provider_key_resolves_config_name_without_provider_name(monkeypatch) -> None:
    from backend.config.llm_schema import CacheConfig, CostAlert, LLMConfig, RateLimits

    cfg = _openai_cfg()
    cfg.retry = ProviderRetry(max_retries=0, cooldown_seconds=30.0)
    lcfg = LLMConfig(
        enabled=True, default_provider="agnes", fallback_order=["agnes"],
        providers={"agnes": cfg},
        cache=CacheConfig(enabled=False, ttl_seconds=1),
        cost_alert=CostAlert(), rate_limits=RateLimits(),
    )
    monkeypatch.setattr(gw, "load_llm_config", lambda _path=None: lcfg)
    monkeypatch.setattr(gateway_calls, "check_credential_egress", lambda url: url)
    monkeypatch.setattr(gw.LLMService, "_get_api_key", staticmethod(lambda env, provider=None: "k"))

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            return _Resp(429, headers={"Retry-After": "3"})

    monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeClient)
    svc = gw.LLMService()
    with pytest.raises(RuntimeError, match="HTTP 429"):
        asyncio.run(svc._call_openai(cfg, "m1", "hi"))
    assert get_rate_limit_tracker().snapshot("agnes")["hits_429"] == 1
    assert get_rate_limit_tracker().snapshot("openai_compatible")["hits_429"] == 0


def test_gateway_stream_success_clears_prior_cooldown(monkeypatch) -> None:
    tracker = get_rate_limit_tracker()
    tracker.record_429(
        "agnes", policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )
    assert tracker.is_cooling_down("agnes") is True

    class _StreamResp:
        def raise_for_status(self):
            return None

        async def aiter_lines(self):
            if False:  # pragma: no cover
                yield ""

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def stream(self, method, url, json=None, headers=None):
            return _StreamResp()

    monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(gateway_stream, "check_credential_egress", lambda url: url)
    monkeypatch.setattr(gw.LLMService, "_get_api_key", staticmethod(lambda env, provider=None: "k"))
    monkeypatch.setattr(gw.LLMService, "_provider_allowed", lambda self, p: True)

    async def run():
        svc = gw.LLMService()
        return [c async for c in svc._iter_http_chat_stream(
            _openai_cfg(), "m1", [{"role": "user", "content": "hi"}], provider_name="agnes",
        )]

    assert asyncio.run(run()) == []
    assert tracker.is_cooling_down("agnes") is False


def test_gateway_chat_cancel_event_during_retry_returns_cancelled(monkeypatch) -> None:
    from backend.config.llm_schema import CacheConfig, CostAlert, LLMConfig, RateLimits

    cfg = _openai_cfg()
    lcfg = LLMConfig(
        enabled=True, default_provider="agnes", fallback_order=["agnes"],
        providers={"agnes": cfg},
        cache=CacheConfig(enabled=False, ttl_seconds=1),
        cost_alert=CostAlert(), rate_limits=RateLimits(),
    )
    monkeypatch.setattr(gw, "load_llm_config", lambda _path=None: lcfg)
    monkeypatch.setattr(gateway_calls, "check_credential_egress", lambda url: url)
    monkeypatch.setattr(gw.LLMService, "_get_api_key", staticmethod(lambda env, provider=None: "k"))
    monkeypatch.setattr(gw.LLMService, "_provider_allowed", lambda self, p: True)

    class _Cancel:
        def __init__(self) -> None:
            self.set = False

        def is_set(self) -> bool:
            return self.set

    cancel = _Cancel()

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json=None, headers=None):
            cancel.set = True
            return _Resp(429, headers={"Retry-After": "0"})

    monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeClient)
    svc = gw.LLMService()
    out = asyncio.run(svc.chat(
        [{"role": "user", "content": "hi"}], cancel_event=cancel, task="chat",
    ))
    import json as _json
    assert _json.loads(out)["status_code"] == "cancelled"


def test_gateway_stream_429_records_cooldown(monkeypatch) -> None:
    req = httpx.Request("POST", "https://api.agnes-ai.cn/v1/chat/completions")
    http_resp = httpx.Response(429, headers={"Retry-After": "5"}, request=req)

    class _StreamResp:
        def __init__(self) -> None:
            self.response = http_resp

        def raise_for_status(self) -> None:
            self.response.raise_for_status()

        async def aiter_lines(self):
            if False:  # pragma: no cover - 429 在进入迭代前上抛
                yield ""

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    class _FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def stream(self, method, url, json=None, headers=None):
            return _StreamResp()

    monkeypatch.setattr(gw.httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(gateway_stream, "check_credential_egress", lambda url: url)
    monkeypatch.setattr(gw.LLMService, "_get_api_key", staticmethod(lambda env, provider=None: "test-key"))

    async def run():
        svc = gw.LLMService()
        chunks = []
        async for chunk in svc._iter_http_chat_stream(
            _openai_cfg(), "m1", [{"role": "user", "content": "hi"}], provider_name="agnes",
        ):
            chunks.append(chunk)
        return chunks

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(run())
    snap = get_rate_limit_tracker().snapshot("agnes")
    assert snap["hits_429"] == 1
    assert snap["last_retry_after_s"] == 5.0
    assert snap["cooldown_remaining_s"] == pytest.approx(30.0, abs=0.1)


# ── 观测面与基线复位 ────────────────────────────────────────────────────────
def test_health_snapshot_includes_rate_limit_and_concurrency(temp_db) -> None:
    from backend.services import observability_llm_health as obs
    from backend.utils.concurrency import get_semaphore

    async def _mk_sem() -> None:
        get_semaphore("llm:agnes", size=1)

    asyncio.run(_mk_sem())
    get_provider_health().record("agnes", True)
    get_rate_limit_tracker().record_429(
        "agnes", retry_after=4.0, policy=RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    )
    obs._clear_stats_cache()
    snap = obs.llm_health_snapshot()
    agnes = snap["providers"]["agnes"]
    assert agnes["rate_limit"]["hits_429"] == 1
    assert agnes["rate_limit"]["last_retry_after_s"] == 4.0
    assert agnes["rate_limit"]["cooldown_remaining_s"] > 0
    assert agnes["concurrency"] == {"size": 1, "in_flight": 0, "waiting": 0}
    assert agnes["routing"]["allowed"] is False
    assert "429" in agnes["routing"]["reasons"]


def test_baseline_reset_hook_clears_rate_limit_state_for_target_only(temp_db) -> None:
    from backend.services import llm_usage_stats as lus

    tracker = get_rate_limit_tracker()
    pol = RetryPolicy(max_retries=1, cooldown_seconds=30.0)
    tracker.record_429("agnes", policy=pol)
    tracker.record_429("sensenova", policy=pol)

    lus.set_provider_baseline("agnes", reason="test rotation", basis="test")
    assert tracker.is_cooling_down("agnes") is False
    assert tracker.snapshot("agnes")["hits_429"] == 0
    assert tracker.is_cooling_down("sensenova") is True
