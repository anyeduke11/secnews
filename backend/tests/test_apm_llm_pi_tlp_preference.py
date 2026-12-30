"""item 37: pi 回退路径补读画像 TLP 偏好 —— 与 ai_hub 出站同一判定源。

背景: FR-11 等效出站边界实施后, ``agent_engine.outbound.prepare`` 支持
``tlp_preference`` (活跃画像 TLP 偏好), ai_hub 侧 (P1-1 F-04) 已接;
``llm_pi_service`` 回退路径此前漏传 → 活跃画像 RED 无法拒发 pi 旁路。
本文件钉三件事:
1. 画像偏好 RED → call() 抛 PiUnavailable (拒发) 且零 spawn (benign 文本触发);
2. 画像偏好 GREEN/None → 按修复前行为放行 (不误拦);
3. BLOCKED 路径审计落 tlp_source=profile (非 default), 分级来源可查。
"""
from __future__ import annotations

import json
import re

import pytest

import backend.services.llm_pi_service as pi
from backend.agent_engine import outbound


class _Proc:
    returncode = 0
    stdout = "模型回复"
    stderr = ""


@pytest.fixture(autouse=True)
def _audit(tmp_path, monkeypatch):
    target = tmp_path / "pi-audit.jsonl"
    monkeypatch.setenv(outbound.AUDIT_ENV, str(target))
    # 宿主活库画像可能为 RED/AMBER；测试显式钉偏好，逐条可控
    monkeypatch.setattr(pi, "profile_tlp_preference", lambda *a, **k: None)
    return target


def _last_audit(target):
    return json.loads(target.read_text(encoding="utf-8").splitlines()[-1])


def test_profile_red_blocks_before_spawn(monkeypatch, _audit):
    """画像偏好 RED + benign 文本 → PiUnavailable (tlp_blocked/拒发) + 零 subprocess。"""
    monkeypatch.setattr(pi, "available", lambda: True)
    monkeypatch.setattr(pi, "profile_tlp_preference", lambda *a, **k: "RED")
    spawns: list = []

    def _run(*a, **k):
        spawns.append(a)
        return _Proc()

    monkeypatch.setattr(pi.subprocess, "run", _run)
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: None)

    with pytest.raises(pi.PiUnavailable, match=re.escape("tlp_blocked") + "|" + re.escape("拒发")):
        pi.call("普通文本 prompt")
    assert spawns == [], "fail-closed: 被拒内容不得 spawn"


def test_profile_green_passes(monkeypatch, _audit):
    """画像偏好 GREEN → 不因偏好被拦，正常进入 spawn 前检查并放行。"""
    monkeypatch.setattr(pi, "available", lambda: True)
    monkeypatch.setattr(pi, "profile_tlp_preference", lambda *a, **k: "GREEN")
    spawns: list = []
    monkeypatch.setattr(pi.subprocess, "run", lambda *a, **k: spawns.append(a) or _Proc())
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: None)

    assert pi.call("普通文本 prompt") == "模型回复"
    assert len(spawns) == 1
    ln = _last_audit(_audit)
    assert ln["tlp"] == "GREEN" and ln["tlp_source"] == "declared_green_verified"
    assert ln["ok"] is True


def test_profile_none_keeps_old_behavior(monkeypatch, _audit):
    """无画像偏好 (None) → 与修复前一致 (default AMBER, 不误拦)。"""
    monkeypatch.setattr(pi, "available", lambda: True)
    spawns: list = []
    monkeypatch.setattr(pi.subprocess, "run", lambda *a, **k: spawns.append(a) or _Proc())
    monkeypatch.setattr(pi, "_record_usage", lambda **kw: None)

    assert pi.call("普通文本 prompt") == "模型回复"
    assert len(spawns) == 1
    ln = _last_audit(_audit)
    assert ln["tlp"] == "AMBER" and ln["tlp_source"] == "default"


def test_blocked_audit_records_profile_source(monkeypatch, _audit):
    """BLOCKED 路径审计落 tlp_source=profile (非 default), 分级来源可查。"""
    monkeypatch.setattr(pi, "available", lambda: True)
    monkeypatch.setattr(pi, "profile_tlp_preference", lambda *a, **k: "RED")
    monkeypatch.setattr(pi.subprocess, "run", lambda *a, **k: pytest.fail("不得 spawn"))

    with pytest.raises(pi.PiUnavailable):
        pi.call("普通文本 prompt")

    ln = _last_audit(_audit)
    assert ln["event"] == "agent_engine.pi_bypass"
    assert ln["tlp"] == "RED"
    assert ln["tlp_source"] == "profile", "画像 RED 拒发的分级来源应为 profile, 而非 default"
    assert ln["ok"] is False and ln["error"] == "blocked"
