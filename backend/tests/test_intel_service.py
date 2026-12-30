"""v0.8.10 P2 情报链 service 测试.

断言意图 (Rule 9):
  - 引擎可用 → 产出草案且非法实体被剔除 (情报质量由校验兜底);
  - 引擎不可用/超时/非 JSON → 一律 None, 绝不产半截假情报 (fail-open);
  - 锚点幂等 → 同一资讯不重复产情报;
  - 人工确认/驳回/修正 → 状态机只允许 draft 变更, 驳回写 dislike 负反馈。
"""
from __future__ import annotations

import json

import pytest

import backend.extensions as extensions
from backend.exceptions import ConflictException, InvalidParamException, NotFoundException
from backend.repository import db
from backend.services import intel_service


class FakeClient:
    """最小 AgentEngineClient 桩: 记录调用, 按预设返回会话快照。"""

    def __init__(self, *, status: str = "idle", text: str | None = None) -> None:
        self.status = status
        self.text = text
        self.roles: list[str] = []
        self.keys: list[str] = []
        self.skills: list[str] = []
        self.tools: list[object] = []
        self.prompts: list[tuple[str, str]] = []
        self.closed = False

    def create_session(self, role: str, *, tools=None) -> dict:
        self.roles.append(role)
        self.tools.append(tools)
        return {"id": "s1"}

    def use_session(self, key, role, *, skill=None, system_prompt=None, tools=None) -> dict:
        """v26 命名会话桩: 只记参数, 不起真索引。"""
        self.roles.append(role)
        self.keys.append(key)
        self.skills.append(skill or "")
        self.tools.append(tools)
        return {"session_id": "s1", "mode": "create", "key": key}

    def send_prompt(self, session_id: str, prompt: str) -> None:
        self.prompts.append((session_id, prompt))

    def get_session(self, session_id: str) -> dict:
        events = []
        if self.text is not None:
            events = [{
                "seq": 1,
                "type": "message",
                "payload": {"content": [{"type": "text", "text": self.text}]},
            }]
        return {"status": self.status, "events": events}

    def close(self) -> None:
        self.closed = True


def _hotspot(domain: str = "vulnerability", hid: str = "h1") -> dict:
    return {"id": hid, "title": "某网关未授权访问", "summary": "植入后门", "source": "test",
            "url": "https://example.com/a", "intel_domain": domain}


def _no_sleep(_: float) -> None:
    return None


@pytest.fixture()
def repo(temp_db):
    return intel_service.IntelRepository()


def test_extract_success_persists_cleaned_draft(repo) -> None:
    """引擎返回合法 JSON → 建草案; 非法 CVE 被剔除, match_reasons 说明原因。"""
    payload = {
        "summary": "OpenSSH 存在预认证 RCE",
        "cve_ids": ["CVE-2024-6387", "not-a-cve"],
        "severity": "critical",
        "confidence": 0.9,
    }
    client = FakeClient(status="idle", text=json.dumps(payload))

    item = intel_service.create_draft_from_hotspot(
        _hotspot(), repo=repo, client=client, sleep=_no_sleep, max_polls=3
    )

    assert item is not None
    assert item["status"] == "draft"
    assert item["created_by"] == "agent"
    assert item["item_type"] == "vulnerability"
    assert item["confidence"] == pytest.approx(0.9)
    assert item["payload"]["cve_ids"] == ["CVE-2024-6387"]
    assert any("CVE" in r for r in item["match_reasons"])
    assert client.roles == ["intel"]
    assert client.tools == [[]]  # v0.11.0 卡 A: 纯文本提取会话不装配工具
    # 幂等: 同一锚点再提取直接跳过, 不再调引擎
    again = intel_service.create_draft_from_hotspot(
        _hotspot(), repo=repo, client=client, sleep=_no_sleep, max_polls=3
    )
    assert again is None
    assert len(client.roles) == 1


def test_extract_timeout_returns_none_without_row(repo) -> None:
    """始终 running → 轮询上限后 None, 库中不留草案。"""
    client = FakeClient(status="running")
    item = intel_service.create_draft_from_hotspot(
        _hotspot(), repo=repo, client=client, sleep=_no_sleep, max_polls=2
    )
    assert item is None
    assert repo.list_items() == []


def test_extract_error_and_non_json_return_none(repo) -> None:
    """引擎报错 / 无 JSON 文本 → None (不伪造情报)。"""
    assert intel_service.create_draft_from_hotspot(
        _hotspot(hid="h2"), repo=repo, client=FakeClient(status="error"), sleep=_no_sleep
    ) is None
    assert intel_service.create_draft_from_hotspot(
        _hotspot(hid="h3"), repo=repo, client=FakeClient(text="抱歉, 我无法判断"),
        sleep=_no_sleep,
    ) is None
    assert repo.list_items() == []


def test_extract_template_echo_returns_none(repo) -> None:
    """模型原样回显技能模板提示词 → 判提取失败, 不留草案 (上轮演练实际踩中)。"""
    payload = {"summary": "一句话技术要点（≤80字）", "confidence": 0.0}
    client = FakeClient(status="idle", text=json.dumps(payload))

    assert intel_service.create_draft_from_hotspot(
        _hotspot(hid="tpl-1"), repo=repo, client=client, sleep=_no_sleep
    ) is None
    assert repo.list_items() == []


def test_extract_short_real_summary_still_succeeds(repo) -> None:
    """短但真实的情报摘要不含提示词 → 不误杀。"""
    payload = {"summary": "OpenSSH 预认证 RCE", "confidence": 0.8}

    item = intel_service.create_draft_from_hotspot(
        _hotspot(hid="short-1"),
        repo=repo,
        client=FakeClient(status="idle", text=json.dumps(payload)),
        sleep=_no_sleep,
    )

    assert item is not None and item["status"] == "draft"


def test_extract_real_summary_containing_json_word_still_succeeds(repo) -> None:
    """含 json/schema 字样的真实短摘要不得因子串匹配被误杀 (复核实证)。"""
    for hid, summary in (
        ("real-json-1", "Fastjson 反序列化致 RCE"),
        ("real-json-2", "JSON Schema 校验绕过致越权"),
    ):
        payload = {"summary": summary, "confidence": 0.8}
        item = intel_service.create_draft_from_hotspot(
            _hotspot(hid=hid),
            repo=repo,
            client=FakeClient(status="idle", text=json.dumps(payload)),
            sleep=_no_sleep,
        )
        assert item is not None, summary


def test_extract_skips_other_domain_without_engine(repo) -> None:
    """非四域 (other) → 不调引擎。"""
    client = FakeClient(text=json.dumps({"summary": "x"}))
    assert intel_service.create_draft_from_hotspot(
        _hotspot(domain="other"), repo=repo, client=client, sleep=_no_sleep
    ) is None
    assert client.roles == []


def test_validate_entities_rejects_nonconforming(repo) -> None:
    """threat_intel: 非法 TTP / IOC 被剔除并记录理由。"""
    cleaned, reasons = intel_service.validate_entities(
        "threat_intel",
        {"ttps": ["T1190", "TACO"], "iocs": [
            {"type": "ip", "value": "1.2.3.4"},
            {"type": "bogus", "value": "x"},
        ]},
    )
    assert cleaned["ttps"] == ["T1190"]
    assert cleaned["iocs"] == [{"type": "ip", "value": "1.2.3.4"}]
    assert len(reasons) == 2


def test_manual_confirm_then_reject_flow(temp_db) -> None:
    """人工创建 → 确认; 二次确认 409; 驳回仅对 draft。"""
    item = intel_service.create_manual(
        intel_domain="threat_intel",
        anchor_hotspot_id="h-manual",
        payload={"summary": "APT 活动", "ttps": ["T1190"]},
    )
    assert item["created_by"] == "human"

    confirmed = intel_service.confirm(item["id"])
    assert confirmed["status"] == "confirmed"
    with pytest.raises(ConflictException):
        intel_service.confirm(item["id"])

    other = intel_service.create_manual(
        intel_domain="security_tech", anchor_hotspot_id="h-2",
        payload={"summary": "新技术"},
    )
    rejected = intel_service.reject(other["id"], "与安全无关")
    assert rejected["status"] == "rejected"
    assert rejected["reject_reason"] == "与安全无关"


def test_reject_records_dislike_on_anchor(temp_db) -> None:
    """驳回把锚点资讯写入 interest dislike (负反馈), 失败也不影响驳回。"""
    calls: list[tuple[str, str]] = []

    class FakeInterest:
        def record_signal(self, item_id: str, signal_type: str) -> None:
            calls.append((item_id, signal_type))

    item = intel_service.create_manual(
        intel_domain="security_tech", anchor_hotspot_id="h-dislike",
        payload={"summary": "x"},
    )
    intel_service.reject(item["id"], interest=FakeInterest())

    class BoomInterest:
        def record_signal(self, *_: object) -> None:
            raise RuntimeError("engine down")

    item2 = intel_service.create_manual(
        intel_domain="security_tech", anchor_hotspot_id="h-2", payload={"summary": "y"},
    )
    # 负反馈异常仅 warning, 驳回仍成功
    assert intel_service.reject(item2["id"], interest=BoomInterest())["status"] == "rejected"
    assert calls == [("h-dislike", "dislike")]


def test_update_payload_only_draft_and_revalidates(temp_db) -> None:
    """修正仅 draft 可用; payload 重新校验后非法 CVE 被剔除。"""
    item = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-patch",
        payload={"summary": "旧", "cve_ids": ["CVE-2024-1111"]},
    )
    updated = intel_service.update_payload(
        item["id"], {"summary": "新", "cve_ids": ["CVE-2024-2222", "bad"]}
    )
    assert updated["payload"]["summary"] == "新"
    assert updated["payload"]["cve_ids"] == ["CVE-2024-2222"]
    with pytest.raises(InvalidParamException):
        intel_service.update_payload(item["id"], {})

    intel_service.confirm(item["id"])
    with pytest.raises(ConflictException):
        intel_service.update_payload(item["id"], {"summary": "x"})


def test_create_manual_rejects_other_and_duplicate_anchor(temp_db) -> None:
    """other 域不可建情报; 同一锚点重复创建 409。"""
    with pytest.raises(InvalidParamException):
        intel_service.create_manual(
            intel_domain="other", anchor_hotspot_id="h-x", payload={"summary": "x"}
        )
    intel_service.create_manual(
        intel_domain="security_tech", anchor_hotspot_id="h-dup", payload={"summary": "x"}
    )
    with pytest.raises(ConflictException):
        intel_service.create_manual(
            intel_domain="security_tech", anchor_hotspot_id="h-dup", payload={"summary": "y"}
        )


def test_not_found_and_list_counts(temp_db) -> None:
    """不存在 → 404; list 按 (status, domain) 聚合计数。"""
    assert intel_service.list_items(status="draft")["counts"] == {}
    with pytest.raises(NotFoundException):
        intel_service.confirm("nope")

    a = intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-a", payload={"summary": "a"},
    )
    intel_service.create_manual(
        intel_domain="threat_intel", anchor_hotspot_id="h-b", payload={"summary": "b"},
    )
    intel_service.confirm(a["id"])

    counts = intel_service.list_items()["counts"]
    assert counts["draft"]["threat_intel"] == 1
    assert counts["confirmed"]["vulnerability"] == 1
    with pytest.raises(InvalidParamException):
        intel_service.list_items(status="bogus")


def test_list_hotspot_candidates_filters_domain_and_anchored(temp_db) -> None:
    """候选 = 四域 + 闸门 allowed + 未被锚定 + 窗口内; other/已锚定 均排除。"""
    conn = db.get_connection()
    for hid, domain in (("h-vuln", "vulnerability"), ("h-other", "other")):
        conn.execute(
            "INSERT INTO hotspots (id, title, source, url, category, published_at, "
            "fetched_at, ingested_at, intel_domain, gate_status) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (hid, "t", "s", "https://example.com", "security",
             "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00",
             "2026-01-01T00:00:00+00:00", domain, "allowed"),
        )
    conn.commit()

    candidates = intel_service.list_hotspot_candidates(since_iso="2000-01-01T00:00:00+00:00")
    assert [c["id"] for c in candidates] == ["h-vuln"]

    intel_service.create_manual(
        intel_domain="vulnerability", anchor_hotspot_id="h-vuln", payload={"summary": "x"}
    )
    assert intel_service.list_hotspot_candidates(since_iso="2000-01-01T00:00:00+00:00") == []


def test_list_hotspot_candidates_only_allows_gate_allowed(temp_db) -> None:
    """Item #34: 仅 gate_status='allowed' 进入候选; pending/error/rejected/未知全拒。"""
    conn = db.get_connection()
    for hid, gate in (
        ("h-allowed", "allowed"),
        ("h-pending", "pending"),
        ("h-error", "error"),
        ("h-rejected", "rejected"),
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

    candidates = intel_service.list_hotspot_candidates(
        since_iso="2000-01-01T00:00:00+00:00", limit=10
    )

    assert {c["id"] for c in candidates} == {"h-allowed"}
    # 候选带出 gate_status, 供自动确认前 gate 硬闸判定
    assert all(c["gate_status"] == "allowed" for c in candidates)


# ---------------------------------------------------------------------------
# B2 / R2 路由: 引擎优先 (gate 开) vs ai_hub 可见降级 (gate 关)
# ---------------------------------------------------------------------------
def _stub_ai_hub(monkeypatch, payload: dict) -> dict:
    """把 ai_hub 直调换成可控桩, 返回 {task: 调用次数}。"""
    from backend.services.ai_hub.service import ai_service

    calls: dict[str, int] = {}

    async def _fake(**kwargs):
        task = str(kwargs.get("task"))
        calls[task] = calls.get(task, 0) + 1
        return json.dumps(payload, ensure_ascii=False)

    monkeypatch.setattr(ai_service, "generate_text", _fake)
    return calls


def test_gate_off_falls_back_to_ai_hub_and_still_drafts(repo, monkeypatch) -> None:
    """gate 关 → 不得创建引擎客户端, 走 ai_hub 直调并照样产出草案。"""
    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: False)

    def _no_engine():
        raise AssertionError("gate 关闭时不应创建引擎客户端")

    monkeypatch.setattr("backend.agent_engine.client.client_from_config", _no_engine)
    calls = _stub_ai_hub(monkeypatch, {
        "summary": "OpenSSH 预认证 RCE, 影响 9.x 版本",
        "cve_ids": ["CVE-2024-6387"],
        "severity": "high",
        "confidence": 0.8,
    })

    item = intel_service.create_draft_from_hotspot(
        _hotspot(hid="h-gate-off"), repo=repo, sleep=_no_sleep
    )

    assert item is not None and item["status"] == "draft"
    assert item["payload"]["cve_ids"] == ["CVE-2024-6387"]
    assert calls.get("intel_extraction") == 1


def test_gate_on_prefers_engine_and_skips_ai_hub(repo, monkeypatch) -> None:
    """gate 开 → 引擎链被调 (intel 会话 + 用完关闭), ai_hub 直调不得触达。"""
    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: True)
    client = FakeClient(status="idle", text=json.dumps(
        {"summary": "Fastjson 反序列化致 RCE", "confidence": 0.7}, ensure_ascii=False
    ))
    monkeypatch.setattr("backend.agent_engine.client.client_from_config", lambda: client)
    calls = _stub_ai_hub(monkeypatch, {"summary": "不该出现", "confidence": 0.9})

    item = intel_service.create_draft_from_hotspot(
        _hotspot(hid="h-gate-on"), repo=repo, sleep=_no_sleep
    )

    assert item is not None and item["created_by"] == "agent"
    assert client.roles == ["intel"]
    assert client.closed is True
    assert calls == {}


def test_engine_error_falls_back_visibly_to_ai_hub(repo, monkeypatch) -> None:
    """gate 开但引擎不可达 (EngineClientError) → 降级 ai_hub, 仍出草案 (R2 不静默)。"""
    from backend.agent_engine.client import EngineClientError

    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: True)

    class _BoomClient(FakeClient):
        def create_session(self, role: str, **_kw) -> dict:
            raise EngineClientError("engine unreachable")

        def use_session(self, key, role, **_kw) -> dict:
            raise EngineClientError("engine unreachable")

    monkeypatch.setattr(
        "backend.agent_engine.client.client_from_config",
        lambda: _BoomClient(status="idle", text=None),
    )
    calls = _stub_ai_hub(monkeypatch, {"summary": "SaltStack 目录遍历", "confidence": 0.6})

    item = intel_service.create_draft_from_hotspot(
        _hotspot(hid="h-engine-err"), repo=repo, sleep=_no_sleep
    )

    assert item is not None
    assert calls.get("intel_extraction") == 1


def test_anonymous_session_also_gets_no_tools(monkeypatch) -> None:
    """退化匿名会话 (hotspot 无 id) 同样声明 tools=[] (v0.11.0 卡 A)。"""
    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: True)
    client = FakeClient(status="idle", text='{"summary": "x", "confidence": 0.5}')

    out = intel_service._engine_extract(
        {"title": "t", "summary": "s"}, "vulnerability",
        client=client, sleep=_no_sleep, max_polls=2,
    )

    assert out == {"summary": "x", "confidence": 0.5}
    assert client.roles == ["intel"]
    assert client.tools == [[]]
