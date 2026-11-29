"""intel_extraction_job 单条轮询窗口回归 (D2)。

断言意图: e2e 实测提取耗时波动 26~105s, 窗口过紧会把偶发慢响应的真实候选
整条丢弃 (首轮 threat 锚点即撞 45/60s 窗口失败)。90s 是「不因慢响应漏产」
的下限, 回退即视为回归。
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
