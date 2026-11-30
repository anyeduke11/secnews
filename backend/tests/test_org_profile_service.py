"""v0.8.10 P4 组织画像 service 测试.

断言意图 (Rule 9):
  - 画像词表决定建议匹配面 → 规范化(去空/去重/裁剪)必须真实生效;
  - 归档画像不参与匹配 → status 过滤是业务语义而非展示;
  - 非法输入一律 400 / 不存在一律 404, 不静默吞掉。
"""
from __future__ import annotations

import pytest

from backend.exceptions import InvalidParamException, NotFoundException
from backend.repository.org_profile_repo import OrgProfileRepository
from backend.services import org_profile_service


@pytest.fixture()
def repo(temp_db):
    return OrgProfileRepository()


def test_create_normalizes_lists(repo) -> None:
    profile = org_profile_service.create_profile(
        name="  某银行  ",
        industry="金融",
        tech_stack=["nginx", " nginx ", "", "kafka"],
        compliance_obligations=["等保2.0"],
        repo=repo,
    )
    assert profile["name"] == "某银行"
    assert profile["tech_stack"] == ["nginx", "kafka"]
    assert profile["status"] == "active"
    assert len(profile["id"]) == 26


def test_create_requires_name(repo) -> None:
    with pytest.raises(InvalidParamException):
        org_profile_service.create_profile(name="   ", repo=repo)


def test_update_and_archive_filter(repo) -> None:
    profile = org_profile_service.create_profile(name="甲公司", repo=repo)
    updated = org_profile_service.update_profile(
        profile["id"], {"status": "archived", "industry": "能源"}, repo=repo
    )
    assert updated["status"] == "archived"
    assert updated["industry"] == "能源"
    assert org_profile_service.list_profiles(status="active", repo=repo)["items"] == []
    assert len(org_profile_service.list_profiles(status="archived", repo=repo)["items"]) == 1


def test_update_rejects_empty_name(repo) -> None:
    profile = org_profile_service.create_profile(name="乙公司", repo=repo)
    with pytest.raises(InvalidParamException):
        org_profile_service.update_profile(profile["id"], {"name": ""}, repo=repo)


def test_unknown_status_rejected(repo) -> None:
    with pytest.raises(InvalidParamException):
        org_profile_service.list_profiles(status="bogus", repo=repo)


def test_delete_and_not_found(repo) -> None:
    profile = org_profile_service.create_profile(name="丙公司", repo=repo)
    assert org_profile_service.delete_profile(profile["id"], repo=repo)["deleted"] is True
    with pytest.raises(NotFoundException):
        org_profile_service.get_profile(profile["id"], repo=repo)
    with pytest.raises(NotFoundException):
        org_profile_service.delete_profile(profile["id"], repo=repo)