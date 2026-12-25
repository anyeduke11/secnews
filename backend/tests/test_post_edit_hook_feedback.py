"""A2 (自动化评审 2026-12-24): post-edit 钩子对写端点/契约文件的即时提示.

契约束 (plan A2):
  - 改 backend/api/*_api.py → 提示跑定向 route-smoke;
  - 改 frontend/src/api/*.ts → 提示跑跨端契约测试;
  - warn-only (notes 只做 additionalContext), 不在钩子里跑任何全量测试.
"""
from __future__ import annotations

from scripts.hooks import post_edit_quality as peq


def _payload(rel: str) -> dict:
    return {"tool_input": {"file_path": str(peq.ROOT / rel)}}


def test_backend_api_edit_prompts_targeted_route_smoke(monkeypatch):
    monkeypatch.setattr(peq, "_run", lambda *a, **k: (0, ""))

    notes = peq.check(_payload("backend/api/action_ops_api.py"))

    assert any("test_route_smoke" in n for n in notes), notes


def test_frontend_api_edit_prompts_contract_test(monkeypatch):
    monkeypatch.setattr(peq, "_run", lambda *a, **k: (0, ""))

    notes = peq.check(_payload("frontend/src/api/advice.ts"))

    assert any("contract" in n for n in notes), notes


def test_unrelated_edit_has_no_route_or_contract_promt(monkeypatch):
    monkeypatch.setattr(peq, "_run", lambda *a, **k: (0, ""))

    notes = peq.check(_payload("backend/utils/time.py"))

    assert not any("test_route_smoke" in n for n in notes)
    assert not any("contract" in n for n in notes)
