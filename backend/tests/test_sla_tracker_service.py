"""v0.8.10 P5 SLA 跟踪 service 测试.

断言意图 (Rule 9):
  - 三类时限 (vuln_fix / obligation_deadline / advice_due) 的 due 必须由
    对象 created_at/updated_at + 档位常量推导, 而非「now + 固定值」; 这样
    重跑 sync 不会漂移 due (幂等锚点 = tracked_ref + sla_type);
  - sync 对已消失的目标必须 close, 目标重新出现必须 reopen — 否则 SLA 会
    长期滞留为幽灵项;
  - evaluate 的两种越界行为不同: 临期只提醒一次 (mark_reminded, 发一次 SSE),
    逾期才告警且按 ref 去重, 不得每次轮询重复轰炸。
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from backend.repository.db import get_connection
from backend.repository.workflow_sla_repo import WorkflowSlaRepository
from backend.services import intel_service, org_profile_service
from backend.services.sla_tracker_service import (
    SlaTrackerService,
    _sla_id,
)


@pytest.fixture(autouse=True)
def _isolated_db(temp_db):
    """每个用例独立临时 SQLite (全量 schema), 隔离真实库数据。"""
    return temp_db


def _confirmed_vuln(hotspot_id: str, *, severity: str) -> dict:
    item = intel_service.create_manual(
        intel_domain="vulnerability",
        anchor_hotspot_id=hotspot_id,
        payload={"title": "CVE-2026-0001", "severity": severity},
    )
    return intel_service.confirm(item["id"])


def _dt(raw: str) -> datetime:
    dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _almost_equal(a: datetime, b: datetime) -> bool:
    return abs((a - b).total_seconds()) <= 1.0


def _advice_created_at(advice_id: str) -> str:
    return get_connection().execute(
        "SELECT created_at FROM advice_drafts WHERE id = ?", (advice_id,)
    ).fetchone()["created_at"]


def test_sync_creates_all_three_sla_types_with_derived_due() -> None:
    intel = _confirmed_vuln("h-sla-1", severity="high")
    profile = org_profile_service.create_profile(
        name="某金融单位",
        industry="金融",
        compliance_obligations=["PCI DSS", "等保2.0"],
    )
    conn = get_connection()
    conn.execute(
        "INSERT INTO advice_drafts (id, profile_ref, intel_ref, advice_type) "
        "VALUES (?, ?, ?, ?)",
        ("adv-det", profile["id"], intel["id"], "detection"),
    )
    conn.commit()

    svc = SlaTrackerService()
    result = svc.sync()
    assert result["created"] == 4  # 1 vuln + 2 obligation + 1 advice
    assert result["desired"] == 4

    repo = WorkflowSlaRepository()
    vuln = repo.find_by_key(tracked_ref=intel["id"], sla_type="vuln_fix")
    assert vuln is not None
    # high → 72h, 基准是情报 created_at, 不是 now
    assert _almost_equal(
        _dt(vuln["due_at"]), _dt(intel["created_at"]) + timedelta(hours=72)
    )
    assert "high" in vuln["title"]

    pci = repo.find_by_key(
        tracked_ref=f"{profile['id']}/PCI DSS", sla_type="obligation_deadline"
    )
    mlps = repo.find_by_key(
        tracked_ref=f"{profile['id']}/等保2.0", sla_type="obligation_deadline"
    )
    assert pci is not None and mlps is not None
    # PCI → 90 天, 等保 → 180 天, 基准是画像 updated_at
    assert _almost_equal(
        _dt(pci["due_at"]), _dt(profile["updated_at"]) + timedelta(days=90)
    )
    assert _almost_equal(
        _dt(mlps["due_at"]), _dt(profile["updated_at"]) + timedelta(days=180)
    )

    advice = repo.find_by_key(tracked_ref="adv-det", sla_type="advice_due")
    assert advice is not None
    # detection → 72h, 基准是建议 created_at
    assert _almost_equal(
        _dt(advice["due_at"]), _dt(_advice_created_at("adv-det")) + timedelta(hours=72)
    )

    # 幂等: 再同步一遍不得新增/改动
    again = svc.sync()
    assert again == {"desired": 4, "created": 0, "updated": 0, "reopened": 0, "closed": 0}


def test_sla_id_is_stable_per_key() -> None:
    assert _sla_id("intel-1", "vuln_fix") == _sla_id("intel-1", "vuln_fix")
    assert _sla_id("intel-1", "vuln_fix") != _sla_id("intel-2", "vuln_fix")


def test_sync_closes_orphan_then_reopens() -> None:
    intel = _confirmed_vuln("h-sla-2", severity="critical")
    svc = SlaTrackerService()
    svc.sync()
    repo = WorkflowSlaRepository()
    row = repo.find_by_key(tracked_ref=intel["id"], sla_type="vuln_fix")
    assert row is not None and row["status"] == "active"

    # 情报被驳回 → 目标消失, SLA 必须关闭
    from backend.repository.intel_repo import IntelRepository

    IntelRepository().update_status(intel["id"], "rejected")
    closed = svc.sync()
    assert closed["closed"] == 1
    assert repo.get(row["id"])["status"] == "closed"

    # 恢复确认 → 目标重新出现, SLA 必须 reopen (状态回 active)
    IntelRepository().update_status(intel["id"], "confirmed")
    reopened = svc.sync()
    assert reopened["reopened"] == 1
    assert repo.get(row["id"])["status"] == "active"


def test_evaluate_overdue_marks_and_alerts_once(monkeypatch) -> None:
    calls: list[dict] = []
    now = datetime.now(timezone.utc)

    def _fake_alert(**kwargs):
        # 落一条真实 observability_alerts 行 (cooldown 未过 + acked=0 + detail 含
        # dedupe_key), 使第二次 evaluate 的 _should_alert 真正命中「已告警」→ 去重
        # 路径可失败 (Rule 9: 只 append 不落库会让去重断言永远为真)。
        calls.append(kwargs)
        detail = dict(kwargs.get("detail") or {})
        if kwargs.get("dedupe_key"):
            detail["_dedupe_key"] = kwargs["dedupe_key"]
        get_connection().execute(
            "INSERT INTO observability_alerts (level, metric, value, threshold, "
            "window_minutes, detail, fired_at, cooldown_until, acked) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
            (
                kwargs["level"],
                kwargs["metric"],
                kwargs.get("value", 0),
                kwargs.get("threshold", 0),
                kwargs.get("window_minutes", 60),
                json.dumps(detail, ensure_ascii=False),
                now.isoformat(),
                (now + timedelta(hours=24)).isoformat(),
            ),
        )
        return 1

    monkeypatch.setattr(
        "backend.services.observability_alert_service.fire_alert_sync", _fake_alert
    )

    repo = WorkflowSlaRepository()
    repo.insert(
        {
            "id": _sla_id("manual-overdue", "vuln_fix"),
            "tracked_ref": "manual-overdue",
            "ref_type": "intel",
            "sla_type": "vuln_fix",
            "title": "手工逾期项",
            "due_at": (now - timedelta(hours=2)).isoformat(),
        }
    )

    stats = SlaTrackerService().evaluate(now=now)
    assert stats["overdue"] == 1
    assert stats["alerts"] == 1
    assert len(calls) == 1
    assert calls[0]["metric"] == "workflow.sla_overdue"
    # 告警级必须落在观测枚举 {warn, critical} 内, 否则横幅无配色 / warn_count 不计
    assert calls[0]["level"] == "warn"
    assert calls[0]["dedupe_key"] == "workflow-sla:manual-overdue"

    # 状态持久化为 overdue 后, 再评估不再重复计 overdue
    stats2 = SlaTrackerService().evaluate(now=now)
    assert stats2["overdue"] == 0
    # 同 ref 24h 内已告警 → 第二次不得重复触发 (去重真正生效, 非假阳性)
    assert stats2["alerts"] == 0
    assert len(calls) == 1


def test_evaluate_reminds_once_before_due(monkeypatch) -> None:
    events: list[tuple[str, dict]] = []

    async def _fake_publish(event, payload):
        events.append((event, payload))

    monkeypatch.setattr("backend.core.events.publish_event", _fake_publish)

    now = datetime.now(timezone.utc)
    repo = WorkflowSlaRepository()
    sla_id = _sla_id("manual-remind", "advice_due")
    repo.insert(
        {
            "id": sla_id,
            "tracked_ref": "manual-remind",
            "ref_type": "advice",
            "sla_type": "advice_due",
            "title": "手工临期项",
            "due_at": (now + timedelta(hours=1)).isoformat(),
            "remind_policy": {"lead_hours": 24},
        }
    )

    stats = SlaTrackerService().evaluate(now=now)
    assert stats["reminded"] == 1
    assert stats["sse"] == 1
    assert stats["overdue"] == 0
    row = repo.get(sla_id)
    assert row["status"] == "reminded"
    assert row["last_reminded_at"] is not None
    assert events and events[0][0] == "workflow.sla_reminder"

    # 已提醒过 → 第二次评估不再提醒
    stats2 = SlaTrackerService().evaluate(now=now)
    assert stats2["reminded"] == 0
    assert stats2["sse"] == 0


@pytest.mark.asyncio
async def test_workflow_sla_tick_job_runs_with_gate_off(monkeypatch) -> None:
    """DEV-0439 意图锚: SLA tick 是确定性 DB 计算, 不得因 agent_engine gate 关闭而静默。

    若有人把 gate 挂回 (job 体内自查或 EXTENSION_JOBS 归属), gate 关时 sync/evaluate
    不会被调用 → 本测试失败 → 临期/逾期提醒默认配置下全静默的缺陷回归即被拦截。
    """
    from backend.scheduler.jobs.workflow_sla import workflow_sla_tick_job

    calls: list[str] = []

    class _Stub:
        def sync(self):
            calls.append("sync")
            return {"created": 0, "updated": 0}

        def evaluate(self):
            calls.append("evaluate")
            return {"overdue": 0, "reminded": 0, "sse": 0}

    import backend.services.sla_tracker_service as sla_mod

    monkeypatch.setattr(sla_mod, "get_sla_tracker_service", lambda: _Stub())
    # agent_engine 关闭: job 仍必须执行 sync+evaluate
    monkeypatch.setattr("backend.extensions._load_gates", lambda: {"agent_engine": False, "mcp": False})
    await workflow_sla_tick_job()
    assert calls == ["sync", "evaluate"]