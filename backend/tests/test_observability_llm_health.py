"""v0.10.0 FR-6: ProviderHealth 面板 7 日成功率 / P95 / 最近错误。

数据源必须是持久化的 llm_usage_log —— 内存 deque 只有 1h 窗口, 无法支撑
7 日口径; 只出现在 DB 的 provider（如 pi 旁路）也必须出现在快照里。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.repository.db import get_connection
from backend.services import observability_llm_health as obs


@pytest.fixture(autouse=True)
def _clear_cache(temp_db):
    obs._clear_stats_cache()
    yield
    obs._clear_stats_cache()


def _row(provider: str, ok: bool, latency: float, *, error: str | None = None,
         days_ago: float = 0.0) -> None:
    at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    get_connection().execute(
        "INSERT INTO llm_usage_log (provider, model, task, tokens, cost_usd, "
        "latency_ms, ok, error, occurred_at) VALUES (?, 'm', 't', 1, 0, ?, ?, ?, ?)",
        (provider, latency, 1 if ok else 0, error, at),
    )


def test_stats_7d_aggregates_success_p95_and_last_error(temp_db) -> None:
    _row("pi", True, 100)
    _row("pi", True, 200)
    _row("pi", False, 300, error="exit 2: boom")
    _row("pi", False, 999, error="old failure", days_ago=8)  # 窗口外
    get_connection().commit()

    snap = obs.llm_health_snapshot()
    assert snap["ok"] is True
    pi = snap["providers"]["pi"]
    assert pi["provider"] == "pi"
    stats = pi["stats_7d"]
    assert stats["total"] == 3
    assert stats["failures"] == 1
    assert stats["success_rate"] == pytest.approx(round(2 / 3, 4))
    assert stats["p95_latency_ms"] == 300.0
    assert stats["last_error"] == "exit 2: boom"
    assert "llm_usage_log" in stats["source"]


def test_stats_24h_excludes_rows_older_than_24h_and_counts_streak(temp_db) -> None:
    _row("pi", True, 100, days_ago=2.0)      # 7d 内、24h 外
    _row("pi", True, 110, days_ago=0.0)
    _row("pi", False, 120, error="e1", days_ago=0.0)
    _row("pi", False, 130, error="e2", days_ago=0.0)
    get_connection().commit()

    snap = obs.llm_health_snapshot()
    pi = snap["providers"]["pi"]
    assert pi["stats_7d"]["total"] == 4
    s24 = pi["stats_24h"]
    assert s24["total"] == 3 and s24["failures"] == 2
    assert s24["consecutive_failures"] == 2
    assert s24["success_rate"] == pytest.approx(round(1 / 3, 4))
    assert "24h" in s24["source"]


def test_provider_only_in_24h_still_appears_in_snapshot(temp_db) -> None:
    _row("agnes", False, 500, error="403", days_ago=0.0)
    get_connection().commit()

    snap = obs.llm_health_snapshot()
    agnes = snap["providers"]["agnes"]
    assert agnes["stats_24h"]["total"] == 1
    assert agnes["stats_24h"]["failures"] == 1


def test_memory_provider_gets_stats_7d_none(temp_db) -> None:
    from backend.services.ai_hub import provider_health as ph

    ph.reset_provider_health()
    try:
        ph.get_provider_health().record("agnes", True)
        snap = obs.llm_health_snapshot()
        assert "agnes" in snap["providers"]
        assert snap["providers"]["agnes"]["stats_7d"] is None
        assert snap["providers"]["agnes"]["stats_24h"] is None
    finally:
        ph.reset_provider_health()


def test_db_failure_is_fail_soft(temp_db, monkeypatch) -> None:
    """聚合异常不得拖垮健康端点（返回空表, ok=True 由上层保证）。"""
    from backend.repository import db

    def _boom(*_a, **_k):
        raise RuntimeError("db down")

    monkeypatch.setattr(db, "get_connection", _boom)
    obs._clear_stats_cache()
    snap = obs.llm_health_snapshot()
    assert snap["ok"] is True
    assert all(p.get("stats_7d") is None for p in snap["providers"].values())
    assert all(p.get("stats_24h") is None for p in snap["providers"].values())

def test_breaker_verdict_marks_stale_probe_as_routeable(temp_db, monkeypatch) -> None:
    """`half_open` 且探针滞留超时 → `breaker_verdict='stale'`，与 routing 对齐。

    回归背景（R5/R7 活栈复现）: `would_allow()` 在「探针滞留超时（调用方失联）」
    时返回 True（下一次真实调用会重新授予探针并放行），但裸 `state` 仍是
    `half_open`。面板同时显示 `half_open` 和 `allowed=true`，读者会以为是两个
    口径打架。`breaker_verdict` 把这种情况如实标为 `stale`。
    """
    from backend.services.ai_hub import provider_health as ph
    from backend.utils.circuit_breaker import CircuitBreaker

    t = {"v": 1000.0}
    breaker = CircuitBreaker(recovery_timeout=30.0, clock=lambda: t["v"])
    breaker.trip()
    t["v"] += 31
    assert breaker.allow() is True          # 取探针 → half_open
    assert breaker.state == "half_open"
    t["v"] += 40                            # 探针滞留 40s > 30s
    assert breaker.would_allow() is True, "前置：探针超时后应允许重新授予"

    from backend.services.ai_hub.route_gate import _breaker_label, route_gate

    assert _breaker_label(*breaker.would_allow_with_state()) == "stale"

    # 面板标签与路由结论不得相反：stale ⇒ 门禁放行。
    monkeypatch.setattr(
        ph.ProviderHealth, "get_breaker", lambda self, name: breaker
    )
    assert route_gate("pstale", consume_probe=False)["allowed"] is True, (
        "stale 标签不得与 routing 放行结论相反"
    )


def test_breaker_verdict_keeps_plain_states(temp_db) -> None:
    """正常三态不得被改写：closed / open / 在途 half_open 原样返回。"""
    from backend.services.ai_hub.route_gate import _breaker_label
    from backend.utils.circuit_breaker import CircuitBreaker

    def _label(cb):
        # 原子读：state 与预判同锁同时点（测试也走生产同一条读取路径）
        return _breaker_label(*cb.would_allow_with_state())

    t = {"v": 0.0}
    cb = CircuitBreaker(recovery_timeout=30.0, clock=lambda: t["v"])
    assert _label(cb) == "closed"
    cb.trip()
    assert _label(cb) == "open"
    t["v"] = 31.0
    assert cb.allow() is True               # 探针刚授予，尚未超时
    assert _label(cb) == "half_open"


def test_snapshot_fields_consistent_within_one_response(temp_db, monkeypatch) -> None:
    """同一响应内 `breaker_verdict` 与 `routing` 必须出自同一次判定（R8 硬条件）。

    回归背景（两轮修复）:
    - R7 首版让 `breaker_verdict` 另取一次 `breaker.state`，与 `snapshot_all()`
      的时点不同，出现 `state=closed` 而 `verdict=half_open`；
    - R7 二版把基准钉在快照 state，修了 state↔verdict，但 verdict 与 routing
      仍各调一次 `would_allow()`，在 stale 边界上可相反（`verdict=stale` +
      `reasons=['breaker']`）——R8 实测反例。
    本版由门禁在**同一次** `would_allow()` 里产出两者，因此以下不变量恒成立：
    ``"breaker" in routing.reasons`` ⟺ ``breaker_verdict ∈ {open, half_open}``。

    **判别力边界（R8/R9 实测，如实登记）**：本测试的时钟在断言之间不推进，
    因此**无法构造时点差** —— 把展示侧改回「自己再调一次 would_allow_with_state()」
    它仍 passed（R9 实测 38 全绿）。它锁的是**语义不变量**（五态标签与排除原因
    方向一致），不是「谁算的」。后者由同文件的
    `test_snapshot_never_recomputes_label_from_breaker`（来源判别）与
    `test_provider_health_routing.py::test_route_gate_reads_breaker_once`
    （调用约定）分别锁住。三条互为补充，不要只看本条就以为时点差已被覆盖。
    """
    from backend.services.ai_hub import provider_health as ph
    from backend.utils.circuit_breaker import CircuitBreaker

    def _snap_of(cb):
        return {"pcons": {
            "provider": "pcons",
            "windows": {"1m": {"total": 0, "failures": 0, "failure_rate": 0.0}},
            "unhealthy": False,
            "breaker": cb.snapshot(),
            "thresholds": {"min_samples": 4},
        }}

    t = {"v": 1000.0}
    cb = CircuitBreaker(recovery_timeout=30.0, clock=lambda: t["v"])
    cb.trip()
    t["v"] += 31
    assert cb.allow() is True               # half_open, 探针在途

    monkeypatch.setattr(
        ph.ProviderHealth, "snapshot_all", lambda self: _snap_of(cb)
    )
    monkeypatch.setattr(ph.ProviderHealth, "get_breaker", lambda self, name: cb)

    def _assert_consistent(snap):
        excluded = "breaker" in (snap["routing"]["reasons"] or [])
        label = snap["breaker_verdict"]
        assert excluded == (label in ("open", "half_open")), (
            f"verdict={label} 与 routing={snap['routing']} 相反"
        )
        # 标签属于「放行语气」时，routing 不得因 breaker 排除
        if label in ("closed", "probing", "stale"):
            assert snap["routing"]["allowed"] or "breaker" not in snap["routing"]["reasons"]

    # A: 探针在途 → half_open，被排除
    a = obs.llm_health_snapshot()["providers"]["pcons"]
    assert a["breaker_verdict"] == "half_open"
    assert a["routing"]["allowed"] is False
    _assert_consistent(a)

    # B: 探针滞留超时 → stale，放行
    t["v"] += 40
    b = obs.llm_health_snapshot()["providers"]["pcons"]
    assert b["breaker_verdict"] == "stale"
    assert b["routing"]["allowed"] is True
    _assert_consistent(b)

    # C: open 已过恢复期 → probing（旧实现会给 open，与放行结论相反）
    t2 = {"v": 1000.0}
    cb2 = CircuitBreaker(recovery_timeout=30.0, clock=lambda: t2["v"])
    cb2.trip()
    t2["v"] += 31
    monkeypatch.setattr(
        ph.ProviderHealth, "snapshot_all", lambda self: _snap_of(cb2)
    )
    monkeypatch.setattr(ph.ProviderHealth, "get_breaker", lambda self, name: cb2)
    c = obs.llm_health_snapshot()["providers"]["pcons"]
    assert c["breaker_verdict"] == "probing", "open-过期必须标 probing 而非 open"
    assert c["routing"]["allowed"] is True
    _assert_consistent(c)


def test_snapshot_never_recomputes_label_from_breaker(temp_db, monkeypatch) -> None:
    """快照必须**原样透传**门禁的 verdict，不得再自己从 breaker 算一次（R9 阻塞 2）。

    回归背景: 上一条 `test_snapshot_fields_consistent_within_one_response` 的时钟在
    单次快照内不推进，因此把展示侧改回「自己再调一次 would_allow_with_state()」
    它仍全绿（R9 实测 38 passed）——那条守卫锁的是标签语义，不是「谁算的」。

    本测试改从**来源**上判别：构造一个 breaker 实际为 `closed`、而注入门禁却返回
    `breaker_verdict='stale'` 的场景。只有「原样透传门禁结果」才能得到 stale；
    任何自行重算的实现都会拿到 `closed` 而变红。
    """
    from backend.services.ai_hub import provider_health as ph
    from backend.utils.circuit_breaker import CircuitBreaker

    cb = CircuitBreaker(recovery_timeout=30.0, clock=lambda: 1000.0)
    assert cb.state == "closed", "前置：breaker 实际状态是 closed"

    monkeypatch.setattr(
        ph.ProviderHealth,
        "snapshot_all",
        lambda self: {"pown": {
            "provider": "pown",
            "windows": {"5m": {"total": 0, "failures": 0, "failure_rate": 0.0}},
            "unhealthy": False,
            "breaker": cb.snapshot(),
            "thresholds": {"min_samples": 4},
        }},
    )
    monkeypatch.setattr(ph.ProviderHealth, "get_breaker", lambda self, name: cb)

    # 门禁故意返回与 breaker 实际状态不同的标签：closed 的 breaker 被标 stale
    def _gate(name):
        return {"allowed": True, "reasons": [], "breaker_verdict": "stale",
                "seven_day_degraded": False}

    snap = obs.llm_health_snapshot(_gate)["providers"]["pown"]
    assert snap["breaker_verdict"] == "stale", (
        "快照自行重算了标签：门禁给 stale，重算会得 closed"
    )
    assert snap["routing"]["allowed"] is True
