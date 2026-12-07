"""v0.8.10 P1 四域定标 — 归域规则与存储链路测试。

覆盖意图: 归域必须"确定性优先、LLM 只兜底、失败不丢数据", 且四域筛选
不改变既有 category 轴语义。
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.domain.enums import IntelDomain
from backend.domain.models import HotspotItem
from backend.services.intel_domain_service import (
    classify_intel_domain,
    parse_llm_label,
)


class TestClassifyRules:
    def test_source_exact_wins_over_keyword(self):
        # 源属性优先: CNNVD 的源即使标题无"漏洞"也归漏洞域
        domain, tier = classify_intel_domain("CNNVD 国家漏洞库", "某产品发布安全公告")
        assert (domain, tier) == (IntelDomain.VULNERABILITY.value, "source")

    def test_source_family_rule(self):
        domain, tier = classify_intel_domain("XX 威胁情报中心", "某组织活动分析")
        assert (domain, tier) == (IntelDomain.THREAT_INTEL.value, "source")

    @pytest.mark.parametrize(
        "source,expected",
        [
            # 安全厂商名不含 "安全/Security/厂商" 关键词, 必须靠精确表兜住
            ("知道创宇", IntelDomain.SECURITY_TECH),
            ("长亭科技", IntelDomain.SECURITY_TECH),
            ("微步在线", IntelDomain.THREAT_INTEL),
            # arXiv 领域桶名 (source["name"] = 领域键)
            ("态势感知", IntelDomain.SECURITY_TECH),
            ("应急响应", IntelDomain.SECURITY_TECH),
            # 通用聚合器/通用 AI 桶 → other (不误判为安全技术)
            ("OpenAlex", IntelDomain.OTHER),
            ("AI", IntelDomain.OTHER),
        ],
    )
    def test_source_table_covers_vendor_and_bucket_names(self, source, expected):
        domain, tier = classify_intel_domain(source, "")
        if expected is IntelDomain.OTHER:
            assert (domain, tier) == ("other", "none")
        else:
            assert (domain, tier) == (expected.value, "source")

    @pytest.mark.parametrize(
        "title,expected",
        [
            ("CVE-2026-1234 远程代码执行漏洞预警", IntelDomain.VULNERABILITY),
            ("数据安全法配套标准发布", IntelDomain.COMPLIANCE_REGULATORY),
            ("APT 组织发起鱼叉钓鱼攻击", IntelDomain.THREAT_INTEL),
            ("零信任架构落地实践", IntelDomain.SECURITY_TECH),
        ],
    )
    def test_keyword_tier(self, title, expected):
        domain, tier = classify_intel_domain("某科技媒体", title)
        assert (domain, tier) == (expected.value, "keyword")

    def test_no_match_falls_back_to_other(self):
        domain, tier = classify_intel_domain("36氪", "某公司完成 B 轮融资")
        assert (domain, tier) == (IntelDomain.OTHER.value, "none")

    @pytest.mark.parametrize(
        "title",
        [
            # A-5 (P0-3) 回归: 旧词表 re.I 无边界, 以下子串曾全部误标 threat_intel
            "某浏览器发布 http/3 性能优化白皮书",
            "某公司 adapt 模型并公开 capture 接口",
            "本站支持 HTTPS 访问",
        ],
    )
    def test_acronym_substrings_do_not_fake_threat_intel(self, title):
        domain, tier = classify_intel_domain("某科技媒体", title)
        assert (domain, tier) == ("other", "none"), \
            f"非威胁内容被误标: {title} → {domain}"

    @pytest.mark.parametrize(
        "title,expected",
        [
            # 中英紧贴时整词边界仍须命中 (CJK 属 \w, 不能用 \b 实现)
            ("APT组织利用钓鱼邮件投递恶意载荷", IntelDomain.THREAT_INTEL),
            ("某团伙 IOC 清单公开", IntelDomain.THREAT_INTEL),
            ("SOC团队建设实践", IntelDomain.SECURITY_TECH),
            ("resource 与 source 字段优化", IntelDomain.OTHER),
        ],
    )
    def test_acronym_word_boundary_keeps_true_hits(self, title, expected):
        domain, tier = classify_intel_domain("某科技媒体", title)
        if expected is IntelDomain.OTHER:
            assert (domain, tier) == ("other", "none")
        else:
            assert (domain, tier) == (expected.value, "keyword")

    def test_empty_input_is_safe(self):
        assert classify_intel_domain(None, None, None) == ("other", "none")


class TestLlmLabelParsing:
    def test_valid_json_label(self):
        assert parse_llm_label('{"domain": "threat_intel"}') == "threat_intel"

    @pytest.mark.parametrize(
        "raw",
        ["", "不知道", '{"domain": "made_up"}', '{"other": 1}', "```json\n{\"domain\":\"vulnerability\"}\n```"],
    )
    def test_lenient_parse_only_accepts_known_labels(self, raw):
        parsed = parse_llm_label(raw)
        assert parsed in {None, "vulnerability"}


class TestStorageAndFilter:
    def _item(self, id_="h1", domain="other", title="t"):
        now = datetime.now(timezone.utc)
        return HotspotItem(
            id=id_,
            title=title,
            summary=None,
            source="测试源",
            url="https://example.com/a",
            category="ai",
            intel_domain=domain,
            published_at=now,
            fetched_at=now,
        )

    def test_upsert_many_persists_and_query_filters_domain(self, temp_db):
        from backend.repository.hotspot_repo import HotspotRepository

        HotspotRepository().upsert_many([
            self._item("h1", IntelDomain.VULNERABILITY.value, "漏洞A"),
            self._item("h2", IntelDomain.SECURITY_TECH.value, "技术B"),
        ])
        vul = HotspotRepository().query(category=None, limit=10, intel_domain="vulnerability")
        items, _ = vul
        assert [i.id for i in items] == ["h1"]
        assert items[0].intel_domain == "vulnerability"

    def test_counts_cover_all_enum_values(self, temp_db):
        from backend.repository.hotspot_repo import HotspotRepository

        HotspotRepository().upsert_many([self._item("h1", "vulnerability")])
        counts = HotspotRepository().count_by_intel_domain()
        assert set(counts) == {d.value for d in IntelDomain}
        assert counts["vulnerability"] == 1
        assert counts["other"] == 0

    def test_republish_other_does_not_overwrite_known_domain(self, temp_db):
        from backend.repository.hotspot_repo import HotspotRepository

        HotspotRepository().upsert_many([self._item("h1", "vulnerability")])
        HotspotRepository().upsert_many([self._item("h1", "other")])  # 重采未命中 → 不降级
        items, _ = HotspotRepository().query(category=None, limit=10, intel_domain="vulnerability")
        assert [i.id for i in items] == ["h1"]

    def test_pending_and_update_path(self, temp_db):
        from backend.repository.hotspot_repo import HotspotRepository

        HotspotRepository().upsert_many([self._item("h1", "other"), self._item("h2", "vulnerability")])
        pending = HotspotRepository().list_pending_intel_domain(10)
        assert [r["id"] for r in pending] == ["h1"]
        assert HotspotRepository().update_intel_domain("h1", "threat_intel") is True
        assert HotspotRepository().update_intel_domain("missing", "threat_intel") is False
        items, _ = HotspotRepository().query(category=None, limit=10, intel_domain="threat_intel")
        assert [i.id for i in items] == ["h1"]


class _FakeLlm:
    """ai_hub 单出口替身: 可控成功 / 抛错 / 非法输出。"""

    def __init__(self, raw=None, exc: Exception | None = None):
        self._raw = raw
        self._exc = exc
        self.calls = 0

    async def generate(self, *args, **kwargs):
        self.calls += 1
        if self._exc is not None:
            raise self._exc
        return self._raw


def _mk_item(id_, domain, source="CNNVD 国家漏洞库", title="t"):
    now = datetime.now(timezone.utc)
    return HotspotItem(
        id=id_, title=title, summary=None, source=source,
        url=f"https://example.com/{id_}", category="ai",
        intel_domain=domain, published_at=now, fetched_at=now,
    )


class TestLlmFallbackAndBackfill:
    """意图: ③ LLM 兜底必须 fail-open (故障不定域也不丢数据), 回填只碰 other 行。"""

    @pytest.mark.asyncio
    async def test_classify_with_llm_fail_open_on_hub_error(self, monkeypatch):
        from backend.services import intel_domain_service as svc

        fake = _FakeLlm(exc=RuntimeError("provider down"))
        monkeypatch.setattr("backend.services.ai_hub.gateway.llm_service", fake)
        assert await svc.classify_with_llm("某标题", "某摘要") is None
        assert fake.calls == 1

    @pytest.mark.asyncio
    async def test_classify_with_llm_parses_valid_label(self, monkeypatch):
        from backend.services import intel_domain_service as svc

        fake = _FakeLlm(raw='{"domain": "threat_intel"}')
        monkeypatch.setattr("backend.services.ai_hub.gateway.llm_service", fake)
        assert await svc.classify_with_llm("某标题") == "threat_intel"

    @pytest.mark.asyncio
    async def test_classify_with_llm_garbage_is_none(self, monkeypatch):
        from backend.services import intel_domain_service as svc

        monkeypatch.setattr("backend.services.ai_hub.gateway.llm_service", _FakeLlm(raw="not json"))
        assert await svc.classify_with_llm("某标题") is None

    @pytest.mark.asyncio
    async def test_backfill_dry_run_does_not_write(self, temp_db):
        from backend.repository.hotspot_repo import HotspotRepository
        from backend.services.intel_domain_service import backfill_other_domains

        HotspotRepository().upsert_many([_mk_item("h1", "other")])
        stats = await backfill_other_domains(limit=10, allow_llm=False, dry_run=True)
        assert stats["examined"] == 1 and stats["source"] == 1
        assert HotspotRepository().list_pending_intel_domain(10)[0]["id"] == "h1"

    @pytest.mark.asyncio
    async def test_backfill_apply_updates_only_other_rows(self, temp_db):
        from backend.repository.hotspot_repo import HotspotRepository
        from backend.services.intel_domain_service import backfill_other_domains

        repo = HotspotRepository()
        repo.upsert_many([_mk_item("h1", "other"), _mk_item("h2", "vulnerability")])
        stats = await backfill_other_domains(limit=10, allow_llm=False)
        assert stats["examined"] == 1 and stats["source"] == 1
        assert repo.list_pending_intel_domain(10) == []
        items, _ = repo.query(category=None, limit=10, intel_domain="vulnerability")
        assert {i.id for i in items} == {"h1", "h2"}