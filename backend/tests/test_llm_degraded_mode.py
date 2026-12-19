"""v0.11.0 FR-2 降级模式一等状态 (D17=a) 测试.

断言意图 (Rule 9):
  - 有任一可用通道 → active=False (未注册时不谎报降级);
  - 全通道不可用 → active=True (实时判定即降级, 无需人工注册);
  - 显式注册: 有可用通道但注册未撤销 → active=True; revoked 后回落实时判定;
  - 注册记录落 settings 键 llm_degraded_mode, 含豁免依据 basis (可审计);
  - llm_health_snapshot 顶层透传 degraded_mode (横幅单一数据源)。
"""
from __future__ import annotations

from backend.services import observability_llm_health
from backend.services.llm_degraded_mode import (
    DEGRADED_MODE_KEY,
    compute_live_state,
    get_degraded_status,
    register_degraded_mode,
)


class FakeSettings:
    def __init__(self) -> None:
        self.store: dict[str, object] = {}

    def get(self, key, default=None):
        return self.store.get(key, default)

    def set(self, key, value):
        self.store[key] = value


def _snap(*, allowed: dict[str, bool], ok: bool = True) -> dict:
    return {
        "ok": ok,
        "providers": {
            name: {"routing": {"allowed": a, "degraded_unknown": False}}
            for name, a in allowed.items()
        },
    }


def test_live_usable_channel_not_degraded() -> None:
    snap = _snap(allowed={"pi": True, "sensenova": False})
    st = get_degraded_status(snap, settings_repo=FakeSettings())
    assert st["active"] is False
    assert st["available"] is True
    assert st["usable_providers"] == ["pi"]


def test_all_channels_down_is_degraded_without_registration() -> None:
    snap = _snap(allowed={"pi": False, "sensenova": False, "agnes": False})
    st = compute_live_state(snap)
    assert st["available"] is False
    st2 = get_degraded_status(snap, settings_repo=FakeSettings())
    assert st2["active"] is True  # 实时判定即降级, 不需人工注册


def test_registration_flips_status_and_revocation_falls_back() -> None:
    s = FakeSettings()
    snap = _snap(allowed={"pi": True})
    reg = register_degraded_mode(
        reason="外部 provider 7 日成功率 36.8% < 80%",
        basis="PRD §10.2 D17=a + owner 豁免",
        snapshot=snap,
        settings_repo=s,
    )
    assert s.store[DEGRADED_MODE_KEY]["basis"].startswith("PRD")
    st = get_degraded_status(snap, settings_repo=s)
    assert st["active"] is True and st["registered"] is not None
    # 撤销后回落实时判定 (仍有可用通道 → False)
    s.store[DEGRADED_MODE_KEY] = {**reg, "revoked": True}
    assert get_degraded_status(snap, settings_repo=s)["active"] is False


def test_snapshot_error_counts_as_unavailable() -> None:
    st = get_degraded_status({"ok": False, "error": "db down", "providers": {}}, settings_repo=FakeSettings())
    assert st["active"] is True


def test_indeterminate_flagged_not_asserted_all_down() -> None:
    # R1-P7: 某 provider route_gate 抛异常 → routing=None → 不可判得, 不计可用也不计
    # 确证不可用。无可用时 active 仍 True (横幅须可见), 但 indeterminate=True 让展示层
    # 说「无法确认」而非断言「无可用通道」。
    snap = {
        "ok": True,
        "providers": {
            "pi": {"routing": None},          # 判定异常
            "sensenova": {"routing": None},   # 判定异常
        },
    }
    st = get_degraded_status(snap, settings_repo=FakeSettings())
    assert st["active"] is True and st["available"] is False
    assert st["indeterminate"] is True, "不可判得必须单列, 不得被当作确证全断"
    # 反之: 有一个确证可用 → indeterminate 不触发
    snap2 = {
        "ok": True,
        "providers": {
            "pi": {"routing": {"allowed": True, "degraded_unknown": False}},
            "agnes": {"routing": None},
        },
    }
    assert get_degraded_status(snap2, settings_repo=FakeSettings())["indeterminate"] is False


def test_health_snapshot_exposes_degraded_mode(temp_db, monkeypatch) -> None:
    # 全部 provider 门禁拒 → snapshot 顶层 degraded_mode.active=True
    monkeypatch.setattr(
        "backend.services.ai_hub.route_gate.route_gate",
        lambda p, consume_probe=True: {"allowed": False, "reasons": ["no channel"], "seven_day_degraded": True, "degraded_unknown": False, "breaker_verdict": "open"},
    )
    snap = observability_llm_health.llm_health_snapshot()
    assert snap["ok"] is True
    dm = snap["degraded_mode"]
    assert dm["active"] is True and dm["usable_providers"] == []
