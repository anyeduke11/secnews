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
