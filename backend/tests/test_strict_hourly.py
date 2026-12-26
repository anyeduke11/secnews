"""A8②: 严格 hourly 任务的跨重启 next_run_time 持久化与恢复。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from apscheduler.events import (
    EVENT_JOB_EXECUTED,
    EVENT_JOB_MAX_INSTANCES,
    EVENT_JOB_MISSED,
    JobSubmissionEvent,
)
from apscheduler.executors.base import run_coroutine_job
from apscheduler.triggers.interval import IntervalTrigger

from backend.repository.db import get_connection
from backend.scheduler.scheduler import HotspotScheduler, create_scheduler
from backend.scheduler.strict_hourly import (
    STRICT_HOURLY_MAX_RECOVERY_SLOTS,
    effective_next_run_time,
    read_next_run,
    write_next_run,
)


def test_first_start_sets_next_run_one_hour_ahead(temp_db) -> None:
    now = datetime(2026, 1, 1, 0, 30, tzinfo=timezone.utc)
    expected = now + timedelta(hours=1)

    assert effective_next_run_time("intel_extraction", now) == expected
    assert read_next_run("intel_extraction") == expected


def test_restart_preserves_future_anchor(temp_db) -> None:
    now = datetime(2026, 1, 1, 1, 0, tzinfo=timezone.utc)
    persisted = now + timedelta(minutes=20)
    write_next_run("knowledge_intake", persisted)

    assert effective_next_run_time("knowledge_intake", now) == persisted


def test_restart_recovers_recent_past_slot(temp_db) -> None:
    now = datetime(2026, 1, 1, 1, 0, tzinfo=timezone.utc)
    persisted = now - timedelta(minutes=30)
    write_next_run("intel_extraction", persisted)

    assert effective_next_run_time("intel_extraction", now) == persisted


def test_restart_caps_long_downtime_to_24_slots(temp_db) -> None:
    now = datetime(2026, 1, 10, 1, 20, tzinfo=timezone.utc)
    persisted = now - timedelta(days=5)
    write_next_run("intel_extraction", persisted)

    effective = effective_next_run_time("intel_extraction", now)
    trigger = IntervalTrigger(hours=1, start_date=effective)
    run_times = []
    cursor = effective
    while cursor <= now:
        run_times.append(cursor)
        cursor = trigger.get_next_fire_time(cursor, now)

    assert len(run_times) == STRICT_HOURLY_MAX_RECOVERY_SLOTS
    assert (effective - persisted) % timedelta(hours=1) == timedelta(0)


def test_clock_rollback_resets_impossible_future_anchor(temp_db) -> None:
    now = datetime(2026, 1, 1, 1, 0, tzinfo=timezone.utc)
    write_next_run("intel_extraction", now + timedelta(hours=5))

    assert effective_next_run_time("intel_extraction", now) == now + timedelta(hours=1)


@pytest.mark.asyncio
async def test_restart_registers_past_next_run_time_for_catchup(temp_db) -> None:
    now = datetime.now(timezone.utc)
    persisted = now - timedelta(minutes=30)
    write_next_run("intel_extraction", persisted)
    write_next_run("knowledge_intake", persisted)

    sched = HotspotScheduler()
    sched.scheduler = create_scheduler()
    sched._register_knowledge_jobs(now)
    sched.scheduler.start(paused=True)
    try:
        for job_id in ("intel_extraction", "knowledge_intake"):
            job = sched.scheduler.get_job(job_id)
            assert job is not None
            assert job.next_run_time == persisted
    finally:
        sched.scheduler.shutdown(wait=False)


@pytest.mark.asyncio
async def test_state_listener_persists_scheduler_next_run_time(temp_db) -> None:
    now = datetime.now(timezone.utc)
    sched = HotspotScheduler()
    sched.scheduler = create_scheduler()
    sched._register_knowledge_jobs(now)
    sched.scheduler.start(paused=True)
    try:
        job = sched.scheduler.get_job("intel_extraction")
        assert job is not None
        advanced = now + timedelta(hours=2)
        before = read_next_run("intel_extraction")
        job._modify(next_run_time=advanced)
        assert read_next_run("intel_extraction") == before
        sched._on_strict_hourly_state_changed(
            SimpleNamespace(job_id="intel_extraction")
        )
        assert read_next_run("intel_extraction") == advanced
    finally:
        sched.scheduler.shutdown(wait=False)


def test_max_instances_listener_records_strict_hourly_missed(temp_db) -> None:
    scheduled = datetime(2026, 1, 1, 3, 0, tzinfo=timezone.utc)
    sched = HotspotScheduler()
    sched.scheduler = create_scheduler()
    sched._attach_listeners()
    sched.scheduler._dispatch_event(
        JobSubmissionEvent(
            EVENT_JOB_MAX_INSTANCES,
            "intel_extraction",
            "default",
            [scheduled],
        )
    )

    row = get_connection().execute(
        "SELECT job_id, job_type, status, started_at, error FROM job_runs "
        "WHERE job_type='intel_extraction' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert row is not None
    assert row["job_id"] == f"max-instances-intel_extraction-{int(scheduled.timestamp())}"
    assert row["status"] == "missed"
    assert row["started_at"] == scheduled.isoformat()
    assert "max_instances" in row["error"]


def test_max_instances_listener_ignores_non_strict_jobs(temp_db) -> None:
    scheduled = datetime(2026, 1, 1, 3, 0, tzinfo=timezone.utc)
    sched = HotspotScheduler()
    sched.scheduler = create_scheduler()
    sched._attach_listeners()
    sched.scheduler._dispatch_event(
        JobSubmissionEvent(
            EVENT_JOB_MAX_INSTANCES,
            "collect_all",
            "default",
            [scheduled],
        )
    )

    count = get_connection().execute(
        "SELECT COUNT(*) FROM job_runs WHERE job_type='collect_all'"
    ).fetchone()[0]
    assert count == 0


@pytest.mark.asyncio
async def test_recovered_slots_run_within_grace_and_old_slot_is_missed(
    temp_db,
    monkeypatch,
) -> None:
    now = datetime(2026, 1, 1, 3, 0, tzinfo=timezone.utc)
    persisted = now - timedelta(minutes=90)
    write_next_run("intel_extraction", persisted)
    write_next_run("knowledge_intake", persisted)

    class _FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now if tz is not None else now.replace(tzinfo=None)

    monkeypatch.setattr("apscheduler.executors.base.datetime", _FrozenDatetime)
    sched = HotspotScheduler()
    sched.scheduler = create_scheduler()
    sched._register_knowledge_jobs(now)
    sched.scheduler.start(paused=True)
    try:
        job = sched.scheduler.get_job("intel_extraction")
        assert job is not None
        assert job.coalesce is False
        run_times = job._get_run_times(now)
        assert run_times == [
            now - timedelta(minutes=90),
            now - timedelta(minutes=30),
        ]

        ran: list[str] = []

        async def _fake_job() -> None:
            ran.append("ran")

        job._modify(func=_fake_job)
        events = await run_coroutine_job(job, "default", run_times, "test")
        assert ran == ["ran"]
        assert [e.code for e in events] == [EVENT_JOB_MISSED, EVENT_JOB_EXECUTED]
    finally:
        sched.scheduler.shutdown(wait=False)
