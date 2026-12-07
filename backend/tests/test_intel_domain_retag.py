"""v0.9.0 R0.5 (DEV-0519): 存量 re-tag 三件套测试。

覆盖意图: 旧规则假阳性 (TTP⊂http) 造成的 threat_intel 错标必须能被翻正,
re-tag 判定必须确定性 (不触发 LLM)、默认 dry-run 不落库、占比度量与
分类器同源词表。
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from backend.domain.enums import IntelDomain
from backend.domain.models import HotspotItem
from backend.services.intel_domain_service import (
    has_domain_keyword,
    retag_existing_domains,
    retag_row,
)


def _item(id_, domain, title, source="某科技媒体", summary=None):
    now = datetime.now(timezone.utc)
    return HotspotItem(
        id=id_, title=title, summary=summary, source=source,
        url=f"https://example.com/{id_}", category="ai",
        intel_domain=domain, published_at=now, fetched_at=now,
    )


class TestHasDomainKeyword:
    def test_ti_measure_same_source_as_rules(self):
        assert has_domain_keyword("threat_intel", "APT 组织发起钓鱼攻击", None)
        # 旧假阳性词形 (http 含 ttp) 不再命中 — 与 A-5 词边界修复同源
        assert not has_domain_keyword(IntelDomain.THREAT_INTEL, "http 协议详解", None)

    def test_empty_text_is_false(self):
        assert not has_domain_keyword("threat_intel", "", "")


class TestRetagRow:
    def test_fake_threat_intel_demoted_to_other(self):
        row = {"intel_domain": "threat_intel", "source": "某科技媒体",
               "title": "某浏览器发布 http/3 性能优化白皮书", "summary": None}
        assert retag_row(row) == "other"

    def test_true_threat_intel_unchanged(self):
        row = {"intel_domain": "threat_intel", "source": "某科技媒体",
               "title": "勒索软件团伙攻击医疗系统", "summary": None}
        assert retag_row(row) is None

    def test_missing_other_promoted_by_keyword(self):
        row = {"intel_domain": "other", "source": "某科技媒体",
               "title": "APT-C-35 组织利用钓鱼邮件投递载荷", "summary": None}
        assert retag_row(row) == "threat_intel"

    def test_source_tier_keeps_domain_without_keyword(self):
        # 威胁情报专源: 标题无词但源默认成立 → 不改
        row = {"intel_domain": "threat_intel", "source": "微步在线",
               "title": "季度运营报告发布", "summary": None}
        assert retag_row(row) is None


class TestRetagExistingDomains:
    def test_dry_run_does_not_touch_db(self, temp_db):
        from backend.repository.hotspot_repo import HotspotRepository

        repo = HotspotRepository()
        repo.upsert_many([
            _item("r1", "threat_intel", "某浏览器发布 http/3 性能优化白皮书"),
        ])
        stats = asyncio.run(retag_existing_domains(dry_run=True))
        assert stats["changed"] == 1
        assert stats["transitions"]["threat_intel->other"] == 1
        items, _ = repo.query(category=None, limit=10, intel_domain="threat_intel")
        assert [i.id for i in items] == ["r1"], "dry-run 不得落库"

    def test_apply_fixes_fake_labels_and_filters_domains(self, temp_db):
        from backend.repository.hotspot_repo import HotspotRepository

        repo = HotspotRepository()
        repo.upsert_many([
            _item("r1", "threat_intel", "某浏览器发布 http/3 性能优化白皮书"),
            _item("r2", "other", "勒索软件团伙攻击医疗系统"),
            _item("r3", "security_tech", "AI 合规提示功能上线"),
        ])
        stats = asyncio.run(
            retag_existing_domains(domains=("threat_intel",), dry_run=False),
        )
        assert stats["examined"] == 1, "domains 过滤应只扫 threat_intel 行"
        assert stats["changed"] == 1
        items, _ = repo.query(category=None, limit=10, intel_domain="other")
        assert "r1" in [i.id for i in items]
        # r2/r3 未被波及 (不在 domains 范围)
        items, _ = repo.query(category=None, limit=10, intel_domain="threat_intel")
        assert [i.id for i in items] == []
