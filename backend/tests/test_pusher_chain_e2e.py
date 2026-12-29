"""B2 推手链路端到端: 资讯 → 情报草案 → (确认) → 建议草案。

断言意图 (Rule 9):
  - 两个定时 job (``intel_extraction`` / ``advice_auto_tick``) 串起来即产出可行动
    草稿, 全程不经任何 API 人工触发 —— 断点②「advice 纯手动」的回归防线;
  - ``agent_engine`` gate 开 = 引擎链出草案, gate 关 = ai_hub 降级链出草案,
    两条路都必须走完全程 —— 断点①「gate 关整条链停摆」的回归防线;
  - 第二轮 tick 不得重复产建议 (幂等锚点在服务层生效到调度层)。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

import backend.extensions as extensions
import backend.services.intel_service as intel_service
from backend.repository import db
from backend.scheduler.jobs import maintenance
from backend.services import org_profile_service

# 情报段产出 (nginx + 金融 命中画像词 → match_score ≥ 0.5 闸门)
_INTEL_PAYLOAD = {
    "summary": "nginx 1.25 存在未授权访问缺陷, 金融行业大量网关受影响",
    "cve_ids": ["CVE-2024-6387"],
    "severity": "high",
    "confidence": 0.9,
}
# 建议段产出 (三类)
_ADVICE_PAYLOAD = {
    "protection": {"items": ["将 nginx 升级到 1.26 并收敛暴露面"], "rationale": "受影响版本"},
    "detection": {"items": ["监控网关 443 异常响应"], "rationale": "攻击面"},
    "emergency": {"items": ["隔离受影响网关节点"], "rationale": "止损"},
}
_ADVICE_TYPES = ["detection", "emergency", "protection"]


class FakeEngineClient:
    """最小引擎桩: 会话即 idle 并返回单条文本事件 (提取 JSON)。"""

    def __init__(self, text: str) -> None:
        self.text = text
        self.roles: list[str] = []
        self.tools: list[object] = []

    def create_session(self, role: str, *, tools=None) -> dict:
        self.roles.append(role)
        self.tools.append(tools)
        return {"id": "s-e2e"}

    def use_session(self, key, role, *, skill=None, system_prompt=None, tools=None) -> dict:
        """v26 命名会话桩 (intel_service 生产路径改走 use_session)。"""
        self.roles.append(role)
        self.tools.append(tools)
        return {"session_id": "s-e2e", "mode": "create", "key": key}

    def send_prompt(self, session_id: str, prompt: str) -> None:
        return None

    def get_session(self, session_id: str) -> dict:
        return {
            "status": "idle",
            "events": [{
                "seq": 1,
                "type": "message",
                "payload": {"content": [{"type": "text", "text": self.text}]},
            }],
        }

    def close(self) -> None:
        return None


def _setup_chain(hid: str = "h-e2e") -> None:
    """种一条 2h 窗口内的四域资讯 + 一个命中它的活跃画像。"""
    now = datetime.now(timezone.utc).isoformat()
    conn = db.get_connection()
    conn.execute(
        "INSERT INTO hotspots (id, title, summary, source, url, category, published_at,"
        " fetched_at, ingested_at, intel_domain, gate_status) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (hid, "nginx 未授权访问缺陷", "nginx 1.25 高危缺陷", "test",
         f"https://example.com/{hid}", "security", now, now, now, "vulnerability",
         "allowed"),
    )
    conn.commit()
    org_profile_service.create_profile(
        name="某城商行", industry="金融", tech_stack=["nginx"],
        compliance_obligations=["等保2.0"],
    )


def _stub_ai_hub(monkeypatch) -> dict[str, int]:
    """ai_hub 直调桩: 按 task 分发情报/建议两段假响应, 记录调用次数。

    同时置 pi 通道不可用, 保证本文件全部走确定性 ai_hub 桩 (本机装有 pi CLI 时
    否则会真调外部模型, 测试变慢且不可复现)。
    """
    from backend.services import llm_pi_service
    from backend.services.ai_hub.service import ai_service

    monkeypatch.setattr(llm_pi_service, "available", lambda: False)
    seen: dict[str, int] = {}

    async def _fake(**kwargs):
        task = str(kwargs.get("task"))
        seen[task] = seen.get(task, 0) + 1
        payload = _INTEL_PAYLOAD if task == "intel_extraction" else _ADVICE_PAYLOAD
        return json.dumps(payload, ensure_ascii=False)

    monkeypatch.setattr(ai_service, "generate_text", _fake)
    return seen


def _advice_rows() -> list[dict]:
    rows = db.get_connection().execute(
        "SELECT advice_type, status, intel_ref FROM advice_drafts ORDER BY advice_type"
    ).fetchall()
    return [dict(r) for r in rows]


async def _run_pusher_chain() -> list[dict]:
    """按调度顺序跑: 提取(自动确认) → 建议 tick → 二轮 tick (去重)。

    v0.8.12 起情报确认由 confidence 门槛自动完成 (人工节点已剥离), 故第一段
    断言落在 ``confirmed`` 而非 ``draft`` —— 验证的是「无人介入即可被下游消费」。
    """
    await maintenance.intel_extraction_job()
    confirmed = intel_service.list_items(status="confirmed")["items"]
    assert len(confirmed) == 1, "第一段断链: 资讯未自动产出并确认情报"

    await maintenance.advice_auto_tick_job()
    first = _advice_rows()
    await maintenance.advice_auto_tick_job()
    assert _advice_rows() == first, "第二段断链: 二轮 tick 重复生成建议"
    return first


@pytest.mark.asyncio
async def test_full_chain_engine_path(temp_db, monkeypatch) -> None:
    """gate 开 → 情报段走引擎链 (建议段沿用 service 既有 ai_hub 逻辑)。"""
    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: True)
    _setup_chain()
    client = FakeEngineClient(json.dumps(_INTEL_PAYLOAD, ensure_ascii=False))
    monkeypatch.setattr("backend.agent_engine.client.client_from_config", lambda: client)
    seen = _stub_ai_hub(monkeypatch)

    advice = await _run_pusher_chain()

    assert client.roles == ["intel"]
    assert client.tools == [[]]  # v0.11.0 卡 A: 情报提取会话不装配工具
    assert [r["advice_type"] for r in advice] == _ADVICE_TYPES
    assert {r["status"] for r in advice} == {"draft"}
    assert advice[0]["intel_ref"]  # 建议回链到情报条目
    # 去重必须发生在 LLM 调用之前: 二轮 tick 三类全覆盖 → 不再烧 token
    assert seen.get("scenario_advice") == 1


@pytest.mark.asyncio
async def test_full_chain_ai_hub_path_when_gate_off(temp_db, monkeypatch) -> None:
    """gate 关 → 全链仍跑通: 情报段走 ai_hub 降级, 建议段照常产出。"""
    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: False)

    def _no_engine():
        raise AssertionError("gate 关闭时不应创建引擎客户端")

    monkeypatch.setattr("backend.agent_engine.client.client_from_config", _no_engine)
    _setup_chain(hid="h-e2e-off")
    seen = _stub_ai_hub(monkeypatch)

    advice = await _run_pusher_chain()

    assert seen.get("intel_extraction") == 1
    assert seen.get("scenario_advice") == 1
    assert [r["advice_type"] for r in advice] == _ADVICE_TYPES


@pytest.mark.asyncio
async def test_advice_tick_skips_intel_without_profile(temp_db, monkeypatch) -> None:
    """无活跃画像命中 → 建议段 0 产出但不报错 (匹配闸门仍在 service 层)。"""
    monkeypatch.setattr(extensions, "is_extension_enabled", lambda _name: False)
    _setup_chain(hid="h-e2e-nomatch")
    conn = db.get_connection()
    conn.execute("DELETE FROM org_profiles")
    conn.commit()
    _stub_ai_hub(monkeypatch)

    await maintenance.intel_extraction_job()
    confirmed = intel_service.list_items(status="confirmed")["items"]
    assert len(confirmed) == 1, "自动确认未生效 (confidence 0.9 ≥ 门槛)"
    await maintenance.advice_auto_tick_job()

    assert _advice_rows() == []
