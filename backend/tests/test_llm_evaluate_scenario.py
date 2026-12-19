"""S6 验证 — /api/llm/evaluate 加 scenario 入参 (v0.7.4-image).

重点:
- scenario=None → 走老路径, 零回归
- scenario=deep → resolve_scenario_model(DEEP) → model 注入 result
- scenario=light → resolve_scenario_model(LIGHT) → model 注入 result
- scenario=foo → 200 ok=false error (非法值不抛 500)
- 响应含 provider + model 字段
"""
from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture()
def client() -> Iterator:
    from backend.api.llm_status import router

    app = FastAPI()
    app.include_router(router)
    yield TestClient(app)


def test_evaluate_without_scenario_uses_legacy_path(client):
    """scenario=None: 走老路径, evaluate_article 不被 scenario 解析链干扰."""
    fake = {
        "ok": True,
        "provider": "sensenova",
        "quality_score": 8.0,
        "verdict": "good",
        "key_points": ["a"],
        "summary": "ok",
    }

    async def fake_evaluate(*_a, **_kw):
        return fake

    with patch("backend.services.ai_hub.evaluate_article", new=fake_evaluate):
        r = client.post(
            "/api/llm/evaluate",
            json={"content": "x" * 20, "title": "t"},
        )
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True
    assert d["provider"] == "sensenova"
    # 老路径不注入 model 字段 (yaml 自行决定, 由 _eval_model 拿)
    assert "model" not in d


def test_evaluate_with_scenario_deep_picks_t3_summary(client, monkeypatch):
    """scenario=deep → provider/model 跟随 yaml t3_summary 并实际传入 evaluate_article。"""
    fake = {
        "ok": True,
        "provider": "sensenova",
        "quality_score": 8.5,
        "verdict": "deep",
        "key_points": ["a"],
        "summary": "ok",
    }
    captured = {}

    async def fake_evaluate(*_a, **kw):
        captured.update(kw)
        return fake

    monkeypatch.delenv("HOTSPOT_SCENARIO_DEEP_MODEL", raising=False)
    from pathlib import Path

    import yaml
    yaml_path = Path(__file__).resolve().parents[2] / "config" / "llm.yaml"
    ov = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))[
        "task_overrides"
    ]["t3_summary"]
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value=""
    ), patch("backend.services.ai_hub.evaluate_article", new=fake_evaluate):
        r = client.post(
            "/api/llm/evaluate",
            json={"content": "x" * 20, "scenario": "deep"},
        )
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True
    assert d["model"] == ov["model"], (
        f"scenario=deep 应得 yaml t3_summary.model={ov['model']!r}, 实际 {d.get('model')!r}"
    )
    assert d["provider"] == ov["provider"]
    # 2026-12-19 修复: model 必须真正传给 evaluate_article（此前仅结果回写 label,
    # 实际出站仍用 provider.models.score）。
    assert captured.get("provider") == ov["provider"]
    assert captured.get("model") == ov["model"]


def test_evaluate_with_scenario_light_follows_t1_score(client, monkeypatch):
    """scenario=light → provider/model 跟随 yaml t1_score。"""
    fake = {
        "ok": True, "provider": "agnes", "quality_score": 7.0,
        "verdict": "ok", "key_points": ["a"], "summary": "ok",
    }
    captured = {}

    async def fake_evaluate(*_a, **kw):
        captured.update(kw)
        return fake

    monkeypatch.delenv("HOTSPOT_SCENARIO_LIGHT_MODEL", raising=False)
    from pathlib import Path

    import yaml
    yaml_path = Path(__file__).resolve().parents[2] / "config" / "llm.yaml"
    ov = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))[
        "task_overrides"
    ]["t1_score"]
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value=""
    ), patch("backend.services.ai_hub.evaluate_article", new=fake_evaluate):
        r = client.post(
            "/api/llm/evaluate",
            json={"content": "x" * 20, "scenario": "light"},
        )
    assert r.status_code == 200
    d = r.json()
    assert d["model"] == ov["model"]
    assert d["provider"] == ov["provider"]
    assert captured.get("provider") == ov["provider"]
    assert captured.get("model") == ov["model"]


def test_evaluate_with_scenario_and_provider_pairs_model(client, monkeypatch):
    """scenario + 显式 provider 同传：model 取该 provider 的场景档位，不错配。"""
    captured = {}

    async def fake_evaluate(*_a, **kw):
        captured.update(kw)
        return {
            "ok": True, "provider": kw.get("provider"), "quality_score": 7.0,
            "verdict": "ok", "key_points": ["a"], "summary": "ok",
        }

    from pathlib import Path

    import yaml
    yaml_path = Path(__file__).resolve().parents[2] / "config" / "llm.yaml"
    cfg = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    monkeypatch.delenv("HOTSPOT_SCENARIO_LIGHT_MODEL", raising=False)
    monkeypatch.delenv("HOTSPOT_SCENARIO_DEEP_MODEL", raising=False)
    with patch(
        "backend.services.ai_hub.scenarios._settings_lookup", return_value=""
    ), patch("backend.services.ai_hub.evaluate_article", new=fake_evaluate):
        r1 = client.post(
            "/api/llm/evaluate",
            json={"content": "x" * 20, "scenario": "light", "provider": "qiniu"},
        )
        assert r1.status_code == 200
        assert captured["provider"] == "qiniu"
        assert captured["model"] == cfg["providers"]["qiniu"]["models"]["score"]
        r2 = client.post(
            "/api/llm/evaluate",
            json={"content": "x" * 20, "scenario": "deep", "provider": "agnes"},
        )
        assert r2.status_code == 200
        assert captured["provider"] == "agnes"
        assert captured["model"] == cfg["providers"]["agnes"]["models"]["summary"]


def test_evaluate_with_invalid_scenario_returns_ok_false(client):
    """scenario='foo' → 200 ok=false (严格模式, 不 500)."""
    r = client.post(
        "/api/llm/evaluate",
        json={"content": "x" * 20, "scenario": "foo"},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is False
    assert "invalid scenario" in d["error"]
