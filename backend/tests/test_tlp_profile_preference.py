"""P1-5 (FR-10): profile.tlp_preference → outbound 默认 TLP 分级。"""
from __future__ import annotations

import pytest

from backend.agent_engine import outbound
from backend.agent_engine.tlp_profile import profile_tlp_preference


def _rules():
    return outbound.load_rules()


@pytest.mark.parametrize("pref,explicit,expected", [
    (None, None, ("AMBER", "default")),
    ("RED", None, ("RED", "profile")),
    (None, "AMBER", ("AMBER", "explicit")),
    ("RED", "GREEN", ("RED", "profile")),
    ("GREEN", "AMBER", ("AMBER", "explicit+profile")),
    ("GREEN", None, ("GREEN", "declared_green_verified")),
    ("WHITE", "CLEAR", ("CLEAR", "explicit+profile")),
])
def test_resolve_level_profile_preference(pref, explicit, expected):
    assert outbound.resolve_level(explicit, (), _rules(), tlp_preference=pref) == expected


def test_profile_preference_cannot_downgrade_credential_red():
    assert outbound.resolve_level("GREEN", ("bearer_token",), _rules(), tlp_preference="GREEN") == (
        "RED", "auto_red_credentials"
    )


def test_prepare_profile_red_blocks_before_tokenization():
    with pytest.raises(outbound.OutboundBlocked) as exc:
        outbound.prepare([{"role": "user", "content": "public"}], None, tlp_preference="RED")
    assert exc.value.source == "profile"


def test_profile_reader_returns_stored_preference(temp_db):
    from backend.repository.org_profile_repo import OrgProfileRepository

    repo = OrgProfileRepository()
    # 预置包有 AMBER；临时插入 RED 画像验证读取点
    repo.insert({
        "id": "PROFILEREDTEST000000000001", "name": "red", "tlp_preference": "RED",
        "status": "active",
    })
    assert profile_tlp_preference("PROFILEREDTEST000000000001") == "RED"
    assert profile_tlp_preference() in ("RED", "AMBER", None)
