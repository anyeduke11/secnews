"""v0.8.12 B1 FR-P0-03 阻断可审计 (advice_suppressions) 测试。

断言意图 (Rule 9):
  - 「AI 判定无相关画像 → 不生成建议」必须留下可查记录 (无记录 = K5 恒为 0%,
    用户无法知道 AI 替他挡了什么) —— 判定来源要分清 ai / literal_fallback,
    否则无法用阻断样本校准 prompt;
  - 无 active 画像 (B2) 与判定无相关 (B3) 是两种不同阻断, decision 不得混用;
  - 回转 = 置 reverted=1 **不删行** —— 删行即销毁审计链 (OQ-03 新建专表理由);
  - CHECK 枚举是契约, 越界值必须被 DB 拒绝;
  - 审计写入是旁路: 落库失败绝不可阻断建议生成主链 (fail-soft);
  - 负向锚点: 真的产出了建议的条目不得写阻断记录 (否则「已挡」区被污染);
  - v0.8.12 B2: service 回转置位不删行 / 按日查询含 reverted 过滤 /
    非法日期 400 (不静默回退今天, 防前端拿错数据)。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from backend.exceptions import InvalidParamException, NotFoundException
from backend.repository import db
from backend.repository.advice_repo import AdviceRepository
from backend.repository.advice_suppress_repo import (
    AdviceSuppressRepository,
    row_to_dict,
)
from backend.services import advice_service, intel_service, org_profile_service


def _now_iso(offset_days: int = 0) -> str:
    ts = datetime.now(timezone.utc) + timedelta(days=offset_days)
    return ts.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")


def _today(offset_days: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=offset_days)).strftime("%Y-%m-%d")


def _make_intel() -> dict:
    item = intel_service.create_manual(
        intel_domain="vulnerability",
        anchor_hotspot_id="h-sup",
        payload={"summary": "nginx 1.25 存在高危远程代码执行缺陷", "severity": "high"},
    )
    intel_service.confirm(item["id"])
    return intel_service.list_items(status="confirmed")["items"][0]


def _make_profile(*, tech: list[str]) -> dict:
    return org_profile_service.create_profile(
        name="某制造厂", industry="制造业", tech_stack=tech,
        compliance_obligations=["等保2.0"],
    )


class _FakeAI:
    """与 test_advice_service 同形: 三类建议一次返回。"""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, prompt: str) -> str:
        self.calls += 1
        return (
            '{"protection": {"items": ["升级 nginx"], "rationale": "受影响版本"},'
            ' "detection": {"items": ["监控异常响应"], "rationale": "攻击面"},'
            ' "emergency": {"items": ["隔离网关节点"], "rationale": "止损"}}'
        )


# ---------------------------------------------------------------------------
# repo: 写入 / 按日与按条目查询 / 回转锚点
# ---------------------------------------------------------------------------
class TestSuppressRepo:
    def test_record_and_query_roundtrip(self, temp_db):
        repo = AdviceSuppressRepository()
        sid = repo.record(
            intel_ref="INT1", decision="no_relevant_profile", judged_by="ai",
            candidate_profiles=["P1", "P2"], reason_summary="2 个画像均判无关",
        )
        rows = repo.list_by_intel("INT1")
        assert len(rows) == 1
        d = row_to_dict(rows[0])
        assert d["id"] == sid
        assert d["decision"] == "no_relevant_profile"
        assert d["judged_by"] == "ai"
        assert d["candidate_profiles"] == ["P1", "P2"]  # JSON 文本 → list
        assert d["reverted"] is False
        assert repo.list_by_date(_today())[0]["id"] == sid

    def test_list_by_date_scopes_to_single_day(self, temp_db):
        repo = AdviceSuppressRepository()
        repo.record(intel_ref="INT-T", decision="no_profile",
                    judged_by="literal_fallback", created_at=_now_iso())
        repo.record(intel_ref="INT-Y", decision="no_profile",
                    judged_by="literal_fallback", created_at=_now_iso(-1))
        todays = repo.list_by_date(_today())
        assert [r["intel_ref"] for r in todays] == ["INT-T"]
        assert [r["intel_ref"] for r in repo.list_by_date(_today(-1))] == ["INT-Y"]

    def test_mark_reverted_keeps_row(self, temp_db):
        """回转是状态位, 行必须留存 —— 审计链不得被销毁。"""
        repo = AdviceSuppressRepository()
        sid = repo.record(intel_ref="INT-R", decision="no_relevant_profile",
                          judged_by="ai", candidate_profiles=["P1"])
        assert repo.mark_reverted(sid) == 1
        row = repo.get(sid)
        assert row is not None and row["reverted"] == 1
        assert row_to_dict(row)["reverted"] is True
        assert len(repo.list_by_intel("INT-R")) == 1
        assert repo.list_by_intel("INT-R")[0]["id"] == sid
        # 已回转条目仍可按日查看 (仅带 include_reverted=False 才隐藏)
        assert len(repo.list_by_date(_today(), include_reverted=False)) == 0

    def test_check_constraints_reject_out_of_enum(self, temp_db):
        repo = AdviceSuppressRepository()
        with pytest.raises(sqlite3.IntegrityError):
            repo.record(intel_ref="X", decision="bogus", judged_by="ai")
        with pytest.raises(sqlite3.IntegrityError):
            repo.record(intel_ref="X", decision="no_profile", judged_by="human")


# ---------------------------------------------------------------------------
# service: 三个写点接线
# ---------------------------------------------------------------------------
class TestServiceWritePoints:
    def test_ai_judged_no_relevant_profile_records_ai(self, temp_db):
        _make_profile(tech=["PLC"])  # 与情报 payload 无字面交集 → 走 AI 语义判定
        intel = _make_intel()
        created = advice_service.generate_for_intel(
            intel["id"],
            ai_caller=_FakeAI(),
            relevance_caller=lambda p, i: False,  # AI 明确判定无相关
        )
        assert created == []
        rows = AdviceSuppressRepository().list_by_intel(intel["id"])
        assert len(rows) == 1
        d = row_to_dict(rows[0])
        assert d["judged_by"] == "ai"
        assert d["decision"] == "no_relevant_profile"
        assert len(d["candidate_profiles"]) == 1

    def test_literal_threshold_miss_records_literal_fallback(self, temp_db):
        """relevance_caller=None (生产 pi 不可用) → 字面兜底口径, 不得冒充 AI。"""
        _make_profile(tech=["PLC"])
        intel = _make_intel()
        created = advice_service.generate_for_intel(
            intel["id"], ai_caller=_FakeAI(), relevance_caller=None
        )
        assert created == []
        d = row_to_dict(AdviceSuppressRepository().list_by_intel(intel["id"])[0])
        assert d["judged_by"] == "literal_fallback"
        assert d["decision"] == "no_relevant_profile"

    def test_no_active_profile_records_no_profile(self, temp_db):
        """B2 分支: 无 active 画像 → decision=no_profile (与"判无关"区分)。"""
        intel = _make_intel()
        assert advice_service.generate_for_intel(
            intel["id"], ai_caller=_FakeAI()
        ) == []
        rows = AdviceSuppressRepository().list_by_intel(intel["id"])
        assert len(rows) == 1
        d = row_to_dict(rows[0])
        assert d["decision"] == "no_profile"
        assert d["judged_by"] == "literal_fallback"
        assert d["candidate_profiles"] == []

    def test_relevance_exception_records_literal_fallback(self, temp_db):
        """F5-B1 问题1 回归防线: relevance_caller 抛异常 (AI 未答) 时,
        阻断记录必须是 literal_fallback + 判定异常成因 —— 若误标 ai,
        K5 抽检样本与 prompt 校准集都会被污染 (AI 没说的话被当成 AI 说的)。"""
        _make_profile(tech=["PLC"])
        intel = _make_intel()

        def _boom(p, i):
            raise RuntimeError("pi empty stdout")

        created = advice_service.generate_for_intel(
            intel["id"], ai_caller=_FakeAI(), relevance_caller=_boom
        )
        assert created == []
        d = row_to_dict(AdviceSuppressRepository().list_by_intel(intel["id"])[0])
        assert d["judged_by"] == "literal_fallback"
        assert d["decision"] == "no_relevant_profile"
        assert "判定异常" in d["reason_summary"]

    def test_generated_advice_writes_no_suppression(self, temp_db):
        """负向锚点: 有建议产出的条目不得进「已挡」区。"""
        _make_profile(tech=["nginx 1.25"])
        intel = _make_intel()
        created = advice_service.generate_for_intel(
            intel["id"], ai_caller=_FakeAI(), relevance_caller=lambda p, i: True
        )
        assert len(created) == 3
        assert AdviceSuppressRepository().list_by_intel(intel["id"]) == []
        assert AdviceRepository().count_by_status_type()  # 建议确已落库

    def test_ai_failure_path_writes_no_suppression(self, temp_db):
        """ai_fail ≠ 阻断: 生成失败的条目不是"AI 判无关", 不得计入已挡区。"""
        _make_profile(tech=["PLC"])
        intel = _make_intel()

        def _caller(prompt: str) -> str:
            return "not json at all"

        assert advice_service.generate_for_intel(
            intel["id"], ai_caller=_caller, relevance_caller=lambda p, i: True
        ) is None
        assert AdviceSuppressRepository().list_by_intel(intel["id"]) == []


# ---------------------------------------------------------------------------
# fail-soft: 审计旁路不得炸主链
# ---------------------------------------------------------------------------
class _BoomRepo:
    def record(self, **kwargs):
        raise RuntimeError("db busy")


def test_suppression_write_failure_does_not_break_generation(
    temp_db, monkeypatch: pytest.MonkeyPatch
) -> None:
    _make_profile(tech=["nginx 1.25"])
    intel = _make_intel()
    monkeypatch.setattr(advice_service, "AdviceSuppressRepository", _BoomRepo)
    ai = _FakeAI()
    created = advice_service.generate_for_intel(
        intel["id"], ai_caller=ai, relevance_caller=lambda p, i: True
    )
    assert created is not None and len(created) == 3
    assert ai.calls == 1

    # 无画像路径同样不受影响 (阻断记录本来要写, 但写失败必须被吞掉)
    db.get_connection().execute("DELETE FROM org_profiles")
    item2 = intel_service.create_manual(
        intel_domain="threat_intel", anchor_hotspot_id="h-sup2",
        payload={"summary": "某 APT 组织攻击活动"},
    )
    intel_service.confirm(item2["id"])
    assert advice_service.generate_for_intel(
        item2["id"], ai_caller=_FakeAI()
    ) == []


# ---------------------------------------------------------------------------
# v0.8.12 B2 — service: 回转置位 / 按日查询 (DEV-0456)
# ---------------------------------------------------------------------------
class TestDecisionActions:
    def test_revert_suppression_sets_flag_keeps_row(self, temp_db) -> None:
        """回转是状态位, 行必须留存 —— 审计链不得被销毁 (OQ-03)。"""
        repo = AdviceSuppressRepository()
        sid = repo.record(
            intel_ref="INT-D", decision="no_relevant_profile", judged_by="ai",
            candidate_profiles=["P1"],
        )
        result = advice_service.revert_suppression(sid)
        assert result["reverted"] is True
        assert result["suppression"]["id"] == sid
        assert result["suppression"]["reverted"] is True
        assert repo.get(sid) is not None  # 行留存
        with pytest.raises(NotFoundException):
            advice_service.revert_suppression(sid + 9999)

    def test_list_suppressions_by_date_and_reverted_filter(self, temp_db) -> None:
        """按日查看 + reverted 过滤 + 非法日期 400 (不静默回退今天)。"""
        repo = AdviceSuppressRepository()
        today_id = repo.record(
            intel_ref="INT-L1", decision="no_profile", judged_by="literal_fallback",
        )
        repo.record(
            intel_ref="INT-L2", decision="no_profile", judged_by="literal_fallback",
            created_at=_now_iso(-1),
        )
        result = advice_service.list_suppressions(_today())
        assert [d["intel_ref"] for d in result["items"]] == ["INT-L1"]
        assert result["date"] == _today()
        # 缺省日期 = 今天
        assert [d["intel_ref"] for d in advice_service.list_suppressions()["items"]] == ["INT-L1"]
        # 回转后默认仍可见, include_reverted=False 隐藏
        advice_service.revert_suppression(today_id)
        assert len(advice_service.list_suppressions(_today())["items"]) == 1
        assert advice_service.list_suppressions(_today(), include_reverted=False)["items"] == []
        with pytest.raises(InvalidParamException):
            advice_service.list_suppressions("2026-13-99")


# ---------------------------------------------------------------------------
# v0.9.0 V1-3 — 生成路径回读阻断记录 (DEV-0461)
# ---------------------------------------------------------------------------
class TestSuppressionReadback:
    def test_active_suppression_blocks_only_covered_live_records(self, temp_db) -> None:
        """判定口三条件: decision / reverted / 画像集覆盖。"""
        repo = AdviceSuppressRepository()
        _make_profile(tech=["nginx"])  # 建一个真实 active 画像作为「当前画像集」锚点
        from backend.repository.org_profile_repo import OrgProfileRepository

        active_ids = [str(r["id"]) for r in OrgProfileRepository().list_profiles(status="active")]
        assert active_ids

        # 1) reverted=1 → 不阻断
        sid = repo.record(
            intel_ref="INT-R1", decision="no_relevant_profile", judged_by="ai",
            candidate_profiles=active_ids,
        )
        assert advice_service.active_suppression("INT-R1") is not None
        repo.mark_reverted(sid)
        assert advice_service.active_suppression("INT-R1") is None

        # 2) no_profile 属环境态 → 不永久封禁
        repo.record(intel_ref="INT-R2", decision="no_profile", judged_by="literal_fallback")
        assert advice_service.active_suppression("INT-R2") is None

        # 3) 记录只覆盖部分当前画像 → 判定后新增了画像, 记录过期
        sid3 = repo.record(
            intel_ref="INT-R3", decision="no_relevant_profile", judged_by="ai",
            candidate_profiles=active_ids,
        )
        assert advice_service.active_suppression("INT-R3") is not None
        _make_profile(tech=["windows server"])  # 新增画像未被旧判定覆盖
        assert advice_service.active_suppression("INT-R3") is None
        # 回转旧记录后同样不再阻断 (两条路径都指向「可以再生成」)
        repo.mark_reverted(sid3)
        assert advice_service.active_suppression("INT-R3") is None

    def test_generate_for_intel_returns_empty_when_suppressed(self, temp_db) -> None:
        """命中活跃阻断 → 返回 [] 且**完全不触达 LLM** (配额真实省下)。"""
        intel = _make_intel()
        _make_profile(tech=["linux"])
        from backend.repository.org_profile_repo import OrgProfileRepository

        active_ids = [str(r["id"]) for r in OrgProfileRepository().list_profiles(status="active")]
        AdviceSuppressRepository().record(
            intel_ref=intel["id"], decision="no_relevant_profile", judged_by="ai",
            candidate_profiles=active_ids,
        )
        ai = _FakeAI()

        created = advice_service.generate_for_intel(
            intel["id"], ai_caller=ai, relevance_caller=lambda p, i: True
        )

        assert created == []
        assert ai.calls == 0

    def test_generate_for_intel_regenerates_after_new_profile(self, temp_db) -> None:
        """V1-3 关键回归: 旧阻断不得让「新画像」永久沉默。"""
        intel = _make_intel()
        p1 = _make_profile(tech=["nginx"])
        AdviceSuppressRepository().record(
            intel_ref=intel["id"], decision="no_relevant_profile", judged_by="ai",
            candidate_profiles=[p1["id"]],
        )
        ai = _FakeAI()
        assert advice_service.generate_for_intel(
            intel["id"], ai_caller=ai, relevance_caller=lambda p, i: True
        ) == []
        assert ai.calls == 0  # 旧判定覆盖当时全部画像 → 挡在 LLM 之前

        _make_profile(tech=["sap"])  # 判定后新增画像, 旧结论无发言权
        created = advice_service.generate_for_intel(
            intel["id"], ai_caller=ai, relevance_caller=lambda p, i: True
        )
        assert len(created) == 6  # 2 active 画像 × 3 类建议, 关键是从 0 恢复产出
        assert ai.calls == 2
