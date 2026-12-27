"""v0.11.0 FR-12 — advice 角色质检守卫 (role=advice × skill=advisor-qa)。

钉住六条:
1. 成功路径: 会话按 advice:{id}/advice/advisor-qa 建立, 结果消毒后合入
   body_json["qa"] 留痕 (checked_at/session_key/skill);
2. 引擎不可达 → fail-soft (ok=False engine_unavailable, body 不写脏);
3. 回合无 JSON → no_json, 不落 qa;
4. verdict 越枚举钉成 needs_fix 并追加 issue (有疑点交人工, 不静默放行);
5. advisor-qa skill 可发现 (list_skills 命中 + compose 注入正文);
6. 端点真实注册; 草稿不存在 → 404 (先于引擎触达)。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.config import config
from backend.repository import db
from backend.repository.advice_repo import AdviceRepository

ADVICE_ID = "ADVFR12000000000000000001"


@pytest.fixture
def temp_db(monkeypatch: pytest.MonkeyPatch, tmp_path):
    test_db = tmp_path / "test_fr12_advice_qa.db"
    monkeypatch.setattr(config, "db_path", test_db)
    db.close_db()
    db.init_db()
    yield test_db
    db.close_db()


@pytest.fixture
def repo(temp_db: Path) -> AdviceRepository:
    r = AdviceRepository()
    r.insert({
        "id": ADVICE_ID,
        "profile_ref": "P" * 26,
        "intel_ref": "I" * 26,
        "knowledge_refs": [],
        "advice_type": "protection",
        "body": {"type": "protection", "items": ["升级 nginx 至 1.27.x"]},
        "match_score": 0.62,
        "status": "draft",
    })
    return r


class StubClient:
    """AgentEngineClient 替身: 记录调用 + 按脚本回会话状态。"""

    def __init__(self, *, unavailable=False, scripts=None, raise_engine_error=False):
        self.calls: list[tuple] = []
        self.unavailable = unavailable
        self.scripts = list(scripts or [])
        self.raise_engine_error = raise_engine_error
        self.closed = False

    def use_session(self, key, role, *, skill=None, tools=None):
        from backend.agent_engine.client import EngineClientError
        self.calls.append(("use_session", key, role, skill, tools))
        if self.raise_engine_error:
            raise EngineClientError("down")
        return {"session_id": "s-1", "session_file": "", "mode": "create", "key": key}

    def send_prompt(self, session_id, text):
        self.calls.append(("send_prompt", session_id, text))
        return {}

    def get_session(self, session_id):
        self.calls.append(("get_session", session_id))
        if self.unavailable:
            from backend.agent_engine.client import EngineClientError
            raise EngineClientError("poll down")
        return self.scripts.pop(0) if self.scripts else {"status": "done", "events": []}

    def close(self):
        self.closed = True


def _done_with(text: str) -> dict:
    return {"status": "done", "events": [{"payload": {"text": text}}]}


def _body_qa(repo: AdviceRepository) -> dict | None:
    row = repo.get(ADVICE_ID)
    return json.loads(row["body_json"]).get("qa")


def _run_qa(repo, client):
    from backend.services import advice_qa_service
    return advice_qa_service.qa_draft(
        ADVICE_ID, repo=repo, client=client, poll_interval=0, max_polls=3,
    )


# ------------------------------------------------------------------ 1 成功
def test_qa_success_writes_trace(repo: AdviceRepository):
    client = StubClient(scripts=[
        {"status": "running", "events": []},
        _done_with(json.dumps({
            "verdict": "needs_fix",
            "issues": ["detection 类缺「需验证」标注"],
            "summary": "建议可用但标注不全",
        }, ensure_ascii=False)),
    ])
    out = _run_qa(repo, client)
    assert client.calls[0] == ("use_session", f"advice:{ADVICE_ID}", "advice", "advisor-qa", [])
    assert out["ok"] is True and out["verdict"] == "needs_fix"
    assert out["session_key"] == f"advice:{ADVICE_ID}" and out["mode"] == "create"
    qa = _body_qa(repo)
    assert qa is not None
    assert qa["verdict"] == "needs_fix"
    # 复核 A34: 持久化形状必须与即时响应同 schema — 缺 ok 会让前端刷新后误判为失败
    assert qa["ok"] is True and qa["error"] is None
    assert qa["skill"] == "advisor-qa" and qa["role"] == "advice"
    assert qa["checked_at"]
    # 原 body 内容保留 (合入不覆盖)
    row = repo.get(ADVICE_ID)
    body = json.loads(row["body_json"])
    assert body["items"] == ["升级 nginx 至 1.27.x"] or body["type"] == "protection"


def test_qa_prompt_is_data_block_only(repo: AdviceRepository):
    """用户消息只放草稿数据 (角色卡在 systemPrompt), 且带 advice_type/body。"""
    client = StubClient(scripts=[_done_with('{"verdict":"pass","issues":[],"summary":"可确认"}')])
    _run_qa(repo, client)
    prompt = next(c[2] for c in client.calls if c[0] == "send_prompt")
    assert "待质检建议草稿" in prompt and "protection" in prompt
    assert "安全顾问建议模板" not in prompt  # 生成模板不应混入 QA 消息


# ------------------------------------------------------------------ 2/3 失败面
def test_engine_unavailable_failsoft_repo_untouched(repo: AdviceRepository):
    before = repo.get(ADVICE_ID)["body_json"]
    out = _run_qa(repo, StubClient(raise_engine_error=True))
    assert out["ok"] is False and out["error"] == "engine_unavailable"
    assert repo.get(ADVICE_ID)["body_json"] == before  # 不留脏痕


def test_no_json_round_not_written(repo: AdviceRepository):
    client = StubClient(scripts=[
        {"status": "done", "events": [{"payload": {"text": "质检完成, 整体不错。"}}]}
    ])
    out = _run_qa(repo, client)
    assert out["ok"] is False and out["error"] == "no_json"
    assert _body_qa(repo) is None


def test_timeout_failsoft(repo: AdviceRepository):
    client = StubClient(scripts=[{"status": "running", "events": []}] * 3)
    out = _run_qa(repo, client)
    assert out["ok"] is False and out["error"] == "timeout"
    assert _body_qa(repo) is None


def test_poll_engine_error_midway(repo: AdviceRepository):
    out = _run_qa(repo, StubClient(unavailable=True))
    assert out["ok"] is False and out["error"] == "engine_unavailable"
    assert _body_qa(repo) is None


# ------------------------------------------------------------------ 4 消毒钉值
def test_illegal_verdict_pinned_needs_fix(repo: AdviceRepository):
    client = StubClient(scripts=[
        _done_with('{"verdict":"awesome","issues":[],"summary":"x"}')
    ])
    out = _run_qa(repo, client)
    assert out["ok"] is True and out["verdict"] == "needs_fix"
    assert any("verdict 非法值" in s for s in out["issues"]), out["issues"]
    assert _body_qa(repo)["verdict"] == "needs_fix"


def test_issues_and_summary_sanitized(repo: AdviceRepository):
    client = StubClient(scripts=[_done_with(
        json.dumps({"verdict": "reject", "issues": ["y" * 300, ""], "summary": "s" * 900})
    )])
    out = _run_qa(repo, client)
    assert out["issues"] == ["y" * 100]  # 空串剔除 + 单条截断
    assert len(out["summary"]) == 400


# ------------------------------------------------------------------ 5 skill 面
def test_advisor_qa_skill_discoverable():
    from backend.agent_engine.skills import compose_system_prompt, list_skills, resolve_skill

    assert "advisor-qa" in list_skills()
    path = resolve_skill("advisor-qa")
    assert path is not None and path.parent.name == "advice_skills"
    prompt = compose_system_prompt("advisor-qa")
    assert prompt and "质检" in prompt


def test_write_qa_missing_row_returns_zero(repo: AdviceRepository):
    assert repo.write_qa("NOPE0000000000000000000000", {"verdict": "pass"}) == 0


# ------------------------------------------------------------------ 6 端点
def test_endpoint_registered_and_404(temp_db: Path):
    from fastapi.testclient import TestClient

    from backend.main import app

    assert "/api/v1/advice/{advice_id}/qa" in app.openapi()["paths"]
    client = TestClient(app)
    resp = client.post("/api/v1/advice/NONEXIST000000000000000001/qa")
    assert resp.status_code == 404  # get_draft 先于引擎触达
