"""LLM provider 评估基线 (凭据/端点轮换后解除历史失败拖累) 守卫测试。

背景: 路由门禁按 llm_usage_log 近 7 日失败率排除 provider；换 key / base_url /
模型后旧配置的失败若仍在窗口内, 新配置永远无法参与路由。基线记录在 settings,
聚合只统计 since 之后的调用, 历史行保留; 记录含 reason/basis/指纹并写 audit_log。
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from backend.repository.db import get_connection
from backend.repository.settings_repo import SettingsRepository
from backend.services import llm_usage_stats as lus
from backend.services.ai_hub import provider_health as ph


@pytest.fixture(autouse=True)
def _clean(temp_db):
    ph.reset_provider_health()
    lus.clear_stats_cache()
    yield
    ph.reset_provider_health()
    lus.clear_stats_cache()


def _row(provider: str, ok: bool, hours_ago: float, error: str | None = None) -> None:
    at = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()
    get_connection().execute(
        "INSERT INTO llm_usage_log (provider, model, task, tokens, cost_usd, "
        "latency_ms, ok, error, occurred_at) VALUES (?, 'm', 't', 1, 0, 100, ?, ?, ?)",
        (provider, 1 if ok else 0, error, at),
    )
    get_connection().commit()


def _set_baseline(provider: str, hours_ago: float = 1.0) -> str:
    since = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()
    SettingsRepository().set(lus.BASELINE_KEY, {
        provider: {"since": since, "reason": "test rotation", "basis": "test"},
    })
    lus.clear_stats_cache()
    return since


def test_baseline_excludes_pre_baseline_failures_and_unblocks_route():
    """基线前的 5 连败不再拖累路由; 基线后调用照常统计且保留排除计数。"""
    from backend.services.ai_hub.route_gate import route_gate

    for _ in range(5):
        _row("agnes", False, 2.0, "old 404")
    _row("agnes", True, 0.1)
    since = _set_baseline("agnes", hours_ago=1.0)

    agg = lus.provider_stats_7d()["agnes"]
    assert agg["total"] == 1 and agg["failures"] == 0
    assert agg["success_rate"] == 1.0
    assert agg["baseline_at"] == since
    assert agg["baseline_reason"] == "test rotation"
    assert agg["excluded_pre_baseline_total"] == 5
    assert agg["excluded_pre_baseline_failures"] == 5

    gate = route_gate("agnes", consume_probe=False)
    assert gate["allowed"] is True
    assert gate["seven_day_degraded"] is False


def test_baseline_applies_to_24h_window_too():
    for _ in range(4):
        _row("sensenova", False, 2.0, "old 429")
    _row("sensenova", True, 0.05)
    _set_baseline("sensenova", hours_ago=1.0)

    agg = lus.provider_stats_24h()["sensenova"]
    assert agg["total"] == 1 and agg["failures"] == 0
    assert agg["excluded_pre_baseline_total"] == 4


def test_baseline_without_post_rows_keeps_provider_visible_and_allowed():
    """基线后无调用: 仍保留 total=0 条目 (面板可见、无样本放行)。"""
    from backend.services.ai_hub.route_gate import route_gate
    from backend.services.observability_llm_health import llm_health_snapshot

    for _ in range(4):
        _row("agnes", False, 2.0, "old")
    _set_baseline("agnes")

    agg = lus.provider_stats_7d()["agnes"]
    assert agg["total"] == 0 and agg["success_rate"] is None
    assert agg["excluded_pre_baseline_total"] == 4
    assert route_gate("agnes", consume_probe=False)["allowed"] is True

    snap = llm_health_snapshot()
    assert snap["providers"]["agnes"]["stats_7d"]["total"] == 0
    assert snap["providers"]["agnes"]["routing"]["allowed"] is True


def test_baseline_is_per_provider():
    """只影响指定 provider; 其他 provider 的历史失败仍按原口径排除路由。"""
    from backend.services.ai_hub.route_gate import route_gate

    for _ in range(4):
        _row("agnes", False, 2.0)
        _row("sensenova", False, 2.0)
    _set_baseline("agnes")

    assert route_gate("agnes", consume_probe=False)["allowed"] is True
    assert route_gate("sensenova", consume_probe=False)["allowed"] is False


def test_set_provider_baseline_writes_audit_and_no_plaintext(monkeypatch):
    secret = "unit-test-" + "dummy-value"
    monkeypatch.setenv("AGNES_API_KEY", secret)
    _row("agnes", False, 2.0, "old")  # 历史行不应被基线删除

    rec = lus.set_provider_baseline(
        "agnes", reason="new key + endpoint", basis="owner snapshot 2026-12-19",
    )
    assert rec["provider"] == "agnes"
    assert rec["base_url"] == "https://api.agnes-ai.cn/v1"
    assert len(rec["key_fingerprint"]) == 16
    assert len(rec["config_fingerprint"]) == 16
    assert secret not in json.dumps(rec, ensure_ascii=False)
    assert secret not in json.dumps(
        SettingsRepository().get(lus.BASELINE_KEY), ensure_ascii=False,
    )

    saved = lus.get_provider_baselines()["agnes"]
    assert saved["since"] == rec["since"]
    assert saved["reason"] == "new key + endpoint"

    row = get_connection().execute(
        "SELECT action, target, detail FROM audit_log WHERE action = ?",
        ("llm_provider.baseline.set",),
    ).fetchone()
    assert row is not None and row["target"] == "agnes"
    detail = json.loads(row["detail"])
    assert detail["since"] == rec["since"]
    assert detail["basis"] == "owner snapshot 2026-12-19"
    assert secret not in json.dumps(detail, ensure_ascii=False)
    # 历史行不删除，仅聚合时排除（基线后可审计追溯）
    assert get_connection().execute(
        "SELECT COUNT(*) FROM llm_usage_log"
    ).fetchone()[0] == 1


def test_set_provider_baseline_validates_inputs():
    with pytest.raises(ValueError):
        lus.set_provider_baseline("nope", reason="r", basis="b")
    with pytest.raises(ValueError):
        lus.set_provider_baseline("agnes", reason="", basis="b")
    with pytest.raises(ValueError):
        lus.set_provider_baseline("agnes", reason="r", basis=" ")


def test_set_provider_baseline_resets_in_process_health():
    """同进程写入基线后目标 provider 的 5m 窗口/breaker 同步复位，路由立即放行。"""
    from backend.services.ai_hub.route_gate import route_gate

    health = ph.get_provider_health()
    for _ in range(5):
        health.record("agnes", False)
    assert route_gate("agnes", consume_probe=False)["allowed"] is False

    lus.set_provider_baseline("agnes", reason="r", basis="b")
    gate = route_gate("agnes", consume_probe=False)
    assert gate["allowed"] is True


def test_set_provider_baseline_resets_only_target_provider():
    """写某 provider 的基线只复位它自己，不得清掉其他 provider 的 5m/breaker 状态。"""
    from backend.services.ai_hub.route_gate import route_gate

    health = ph.get_provider_health()
    for _ in range(5):
        health.record("sensenova", False)
    assert route_gate("sensenova", consume_probe=False)["allowed"] is False

    lus.set_provider_baseline("agnes", reason="r", basis="b")
    gate_s = route_gate("sensenova", consume_probe=False)
    assert gate_s["allowed"] is False
    assert "breaker" in gate_s["reasons"] or "5m" in gate_s["reasons"]
    assert ph.get_provider_health() is health


def test_baseline_settings_read_failure_does_not_recount_old_failures(monkeypatch):
    """settings 暂时不可读时返回空统计，不给旧失败当基线后数据重新计。"""
    for _ in range(4):
        _row("agnes", False, 2.0, "old")
    _set_baseline("agnes", hours_ago=1.0)

    class _BrokenSettings:
        def __init__(self, *a, **k):
            pass

        def get(self, *a, **k):
            raise RuntimeError("settings db unavailable")

    monkeypatch.setattr(
        "backend.repository.settings_repo.SettingsRepository", _BrokenSettings
    )
    lus.clear_stats_cache()
    assert lus.provider_stats_7d() == {}
    assert lus.stats_unavailable() is True
    from backend.services.ai_hub.route_gate import route_gate

    gate = route_gate("agnes", consume_probe=False)
    assert gate["allowed"] is True
    assert gate["degraded_unknown"] is True
