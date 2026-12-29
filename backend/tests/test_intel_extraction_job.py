"""intel_extraction_job 回归: 单条轮询窗口 (D2) + gate 解绑 (B2 断点①)。

断言意图:
  - e2e 实测提取耗时波动 26~105s, 窗口过紧会把偶发慢响应的真实候选
    整条丢弃 (首轮 threat 锚点即撞 45/60s 窗口失败)。90s 是「不因慢响应漏产」
    的下限, 回退即视为回归。
  - B2: job 层**不再读** ``agent_engine`` gate —— gate 关闭时「资讯→情报」必须照常
    逐条建草案 (引擎优先语义下沉到 intel_service, 由 ai_hub 可见降级兜底)。旧行为
    是 gate 关即整条链停摆, 若复现本测试即失败。
"""
from __future__ import annotations

import pytest

import backend.extensions as extensions
import backend.services.intel_service as intel_service
from backend.scheduler.jobs import maintenance


@pytest.mark.asyncio
async def test_intel_extraction_job_uses_90s_poll_window(monkeypatch) -> None:
    captured: dict = {}
    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: True)
    monkeypatch.setattr(
        intel_service, "list_hotspot_candidates", lambda **_kw: [{"id": "h1"}]
    )

    def _fake_create(hotspot, **kwargs):
        captured.update(kwargs)
        return None

    monkeypatch.setattr(intel_service, "create_draft_from_hotspot", _fake_create)

    await maintenance.intel_extraction_job()

    assert captured.get("max_polls") == 90


@pytest.mark.asyncio
async def test_intel_extraction_job_runs_when_engine_gate_off(monkeypatch) -> None:
    """gate 关闭 → job 仍逐条建草案 (断点①「gate 关即停摆」不得复现)。"""
    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: False)
    seen: list[str] = []

    def _fake_create(hotspot, **_kwargs):
        seen.append(str(hotspot["id"]))
        return {"id": f"i-{hotspot['id']}"}

    monkeypatch.setattr(
        intel_service,
        "list_hotspot_candidates",
        lambda **_kw: [{"id": "h1"}, {"id": "h2"}],
    )
    monkeypatch.setattr(intel_service, "create_draft_from_hotspot", _fake_create)

    await maintenance.intel_extraction_job()

    assert seen == ["h1", "h2"]


@pytest.mark.asyncio
async def test_intel_extraction_job_single_failure_does_not_abort_batch(monkeypatch) -> None:
    """单条提取抛异常只记日志, 其余候选照常处理 (不中断整批)。"""
    seen: list[str] = []

    def _fake_create(hotspot, **_kwargs):
        seen.append(str(hotspot["id"]))
        if hotspot["id"] == "bad":
            raise RuntimeError("engine down")
        return {"id": "i-1"}

    monkeypatch.setattr(
        intel_service,
        "list_hotspot_candidates",
        lambda **_kw: [{"id": "ok1"}, {"id": "bad"}, {"id": "ok2"}],
    )
    monkeypatch.setattr(intel_service, "create_draft_from_hotspot", _fake_create)

    await maintenance.intel_extraction_job()

    assert seen == ["ok1", "bad", "ok2"]


@pytest.mark.asyncio
async def test_intel_extraction_job_rejected_anchor_not_auto_confirmed(
    temp_db, monkeypatch
) -> None:
    """Item #26/#34: 闸门 rejected 锚点即使 conf ≥ 0.9 也不 auto confirm; allowed 照常。"""
    from backend.repository import db

    conn = db.get_connection()
    for hid, gate in (("h-rej", "rejected"), ("h-ok", "allowed")):
        conn.execute(
            "INSERT INTO hotspots (id, title, source, url, category, published_at, "
            "fetched_at, ingested_at, intel_domain, gate_status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (hid, "t", "s", f"https://example.com/{hid}", "security",
             "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00",
             "2026-01-01T00:00:00+00:00", "vulnerability", gate),
        )
    conn.commit()

    monkeypatch.setattr(maintenance, "_intel_auto_confirm_conf", lambda: 0.9)
    monkeypatch.setattr(maintenance, "_intel_draft_queue_cap", lambda: 0)
    confirmed: list[str] = []
    monkeypatch.setattr(
        intel_service,
        "list_hotspot_candidates",
        lambda **_kw: [
            {"id": "h-rej", "gate_status": "rejected"},
            {"id": "h-ok", "gate_status": "allowed"},
        ],
    )
    monkeypatch.setattr(
        intel_service,
        "create_draft_from_hotspot",
        lambda hotspot, **_kw: {"id": f"i-{hotspot['id']}", "confidence": 0.95},
    )
    monkeypatch.setattr(
        intel_service,
        "confirm",
        lambda item_id, **_kw: confirmed.append(item_id),
    )

    result = await maintenance.intel_extraction_job()

    assert confirmed == ["i-h-ok"]
    assert result["created"] == 2
    assert result["confirmed"] == 1


@pytest.mark.asyncio
async def test_intel_extraction_job_pending_error_unknown_not_auto_confirmed(
    temp_db, monkeypatch
) -> None:
    """Item #34: 仅 allowed 可自动确认; pending/error/未知/缺失快照状态全部拒绝。"""
    from backend.repository import db

    conn = db.get_connection()
    for hid, gate in (
        ("h-allowed", "allowed"),
        ("h-pending", "pending"),
        ("h-error", "error"),
        ("h-unknown", "weird"),
        ("h-empty", ""),
    ):
        conn.execute(
            "INSERT INTO hotspots (id, title, source, url, category, published_at, "
            "fetched_at, ingested_at, intel_domain, gate_status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (hid, "t", "s", f"https://example.com/{hid}", "security",
             "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00",
             "2026-01-01T00:00:00+00:00", "vulnerability", gate),
        )
    conn.commit()

    monkeypatch.setattr(maintenance, "_intel_auto_confirm_conf", lambda: 0.9)
    monkeypatch.setattr(maintenance, "_intel_draft_queue_cap", lambda: 0)
    confirmed: list[str] = []
    monkeypatch.setattr(
        intel_service,
        "list_hotspot_candidates",
        lambda **_kw: [
            {"id": "h-allowed", "gate_status": "allowed"},
            {"id": "h-pending", "gate_status": "pending"},
            {"id": "h-error", "gate_status": "error"},
            {"id": "h-unknown", "gate_status": "weird"},
            {"id": "h-empty", "gate_status": ""},
            {"id": "h-missing-key"},
        ],
    )
    monkeypatch.setattr(
        intel_service,
        "create_draft_from_hotspot",
        lambda hotspot, **_kw: {"id": f"i-{hotspot['id']}", "confidence": 0.95},
    )
    monkeypatch.setattr(
        intel_service,
        "confirm",
        lambda item_id, **_kw: confirmed.append(item_id),
    )

    result = await maintenance.intel_extraction_job()

    assert confirmed == ["i-h-allowed"]
    assert result["created"] == 6
    assert result["confirmed"] == 1


@pytest.mark.asyncio
async def test_intel_extraction_job_gate_read_failure_fails_closed(
    temp_db, monkeypatch
) -> None:
    """Item #34: 确认前读库异常必须 fail-closed (不确认) 并记 warning 日志。"""
    from backend.logging_config import logger as loguru_logger
    from backend.repository import db

    conn = db.get_connection()
    conn.execute("DROP TABLE hotspots")
    conn.commit()

    monkeypatch.setattr(maintenance, "_intel_auto_confirm_conf", lambda: 0.9)
    monkeypatch.setattr(maintenance, "_intel_draft_queue_cap", lambda: 0)
    confirmed: list[str] = []
    monkeypatch.setattr(
        intel_service,
        "list_hotspot_candidates",
        lambda **_kw: [{"id": "h-ok", "gate_status": "allowed"}],
    )
    monkeypatch.setattr(
        intel_service,
        "create_draft_from_hotspot",
        lambda hotspot, **_kw: {"id": "i-h-ok", "confidence": 0.95},
    )
    monkeypatch.setattr(
        intel_service,
        "confirm",
        lambda item_id, **_kw: confirmed.append(item_id),
    )

    messages: list[str] = []
    handler_id = loguru_logger.add(messages.append, level="WARNING", format="{message}")
    try:
        result = await maintenance.intel_extraction_job()
    finally:
        loguru_logger.remove(handler_id)

    assert confirmed == []
    assert result["created"] == 1
    assert result["confirmed"] == 0
    assert any("fail-closed" in m and "h-ok" in m for m in messages)


@pytest.mark.asyncio
async def test_intel_extraction_job_gate_flipped_to_rejected_mid_batch_not_confirmed(
    temp_db, monkeypatch
) -> None:
    """Item #26 竞态: 候选快照 pending, 确认前库里已被 gate 改判 rejected → 不确认。"""
    from backend.repository import db

    conn = db.get_connection()
    conn.execute(
        "INSERT INTO hotspots (id, title, source, url, category, published_at, "
        "fetched_at, ingested_at, intel_domain, gate_status) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("h-race", "t", "s", "https://example.com/race", "security",
         "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00",
         "2026-01-01T00:00:00+00:00", "vulnerability", "rejected"),
    )
    conn.commit()

    monkeypatch.setattr(maintenance, "_intel_auto_confirm_conf", lambda: 0.9)
    monkeypatch.setattr(maintenance, "_intel_draft_queue_cap", lambda: 0)
    confirmed: list[str] = []
    monkeypatch.setattr(
        intel_service,
        "list_hotspot_candidates",
        lambda **_kw: [{"id": "h-race", "gate_status": "pending"}],  # 快照过期
    )
    monkeypatch.setattr(
        intel_service,
        "create_draft_from_hotspot",
        lambda hotspot, **_kw: {"id": "i-race", "confidence": 0.95},
    )
    monkeypatch.setattr(
        intel_service,
        "confirm",
        lambda item_id, **_kw: confirmed.append(item_id),
    )

    result = await maintenance.intel_extraction_job()

    assert confirmed == []
    assert result["created"] == 1
    assert result["confirmed"] == 0
