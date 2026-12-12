"""v0.11.0 FR-2c — AI 产出 provider 标注测试 (D17=a: 降级/来源可见是一等状态).

断言意图 (Rule 9):
  - ai_hub 统一记录入口 record_llm_call 成功调用 → contextvar 快照可读 (provider,model);
  - record_llm_call 失败调用 (ok=False) → 不覆盖快照 (不得把失败 provider 记成产出来源);
  - clear_last_llm_provider → 快照清空, 避免跨轮张冠李戴;
  - advice 生成: 真实链 caller (record 后返回) → draft.provider = 实际 provider;
  - advice 生成: 注入 caller (不经 ai_hub) → draft.provider = None (如实缺标注, 不伪造)。
"""
from __future__ import annotations

import json

from backend.repository.advice_repo import AdviceRepository
from backend.repository.advice_suppress_repo import AdviceSuppressRepository
from backend.repository.intel_repo import IntelRepository
from backend.repository.org_profile_repo import OrgProfileRepository
from backend.services import advice_service, intel_service, org_profile_service
from backend.services.ai_hub.usage import (
    clear_last_llm_provider,
    get_last_llm_provider,
    record_llm_call,
)


def _profile(repo, *, industry: str, tech: list[str], compliance: list[str]) -> dict:
    return org_profile_service.create_profile(
        name=f"某{industry}单位",
        industry=industry,
        tech_stack=tech,
        compliance_obligations=compliance,
        repo=repo,
    )


def _intel(anchor: str) -> dict:
    item = intel_service.create_manual(
        intel_domain="vulnerability",
        anchor_hotspot_id=anchor,
        payload={"summary": "nginx 1.25 在金融行业广泛部署, 存在高危缺陷", "severity": "high"},
    )
    intel_service.confirm(item["id"])
    return intel_service.list_items(status="confirmed")["items"][0]


_OUTPUT = json.dumps(
    {
        "protection": {"items": ["将 nginx 升级到 1.26"], "rationale": "受影响版本"},
        "detection": {"items": ["监控 443 端口异常响应"], "rationale": "攻击面"},
        "emergency": {"items": ["隔离网关节点"], "rationale": "止损"},
    },
    ensure_ascii=False,
)


# --------------------------------------------------------------------------
# contextvar 单元测试
# --------------------------------------------------------------------------
def test_record_llm_call_success_sets_snapshot(temp_db) -> None:
    clear_last_llm_provider()
    assert get_last_llm_provider() is None
    record_llm_call(provider="sensenova", model="sn-x", task="scenario_advice", ok=True)
    assert get_last_llm_provider() == ("sensenova", "sn-x")


def test_record_llm_call_failure_does_not_overwrite(temp_db) -> None:
    # 复核 R1-P8: 真正测「不覆盖」——先建立成功快照, 再用失败调用试图覆盖, 断言保留。
    clear_last_llm_provider()
    record_llm_call(provider="pi", model="pi-m", task="scenario_advice", ok=True)
    assert get_last_llm_provider() == ("pi", "pi-m")
    # 失败调用不得覆盖既有成功快照 (否则产出物会挂上失败的 provider 名, 来源失真)
    record_llm_call(provider="agnes", model="a", task="scenario_advice", ok=False, error="429")
    assert get_last_llm_provider() == ("pi", "pi-m"), "失败调用不得覆盖既有成功快照"


def test_clear_resets_snapshot(temp_db) -> None:
    record_llm_call(provider="pi", model="m", task="scenario_advice", ok=True)
    clear_last_llm_provider()
    assert get_last_llm_provider() is None


def test_snapshot_survives_asyncio_run_boundary(temp_db) -> None:
    # FR-2 核心假设: _default_ai_caller 经 asyncio.run 起新 loop, record 在协程内
    # (loop 线程 = 调用线程) 执行, 线程局部须回传到外层同步读取点。contextvar 会在
    # 此边界丢失, 本测试即锁定「用线程局部而非 contextvar」的决策不回退。
    import asyncio

    clear_last_llm_provider()

    async def _fake_generate() -> str:
        record_llm_call(provider="sensenova", model="sn", task="scenario_advice", ok=True)
        return "ok"

    result = asyncio.run(_fake_generate())
    assert result == "ok"
    assert get_last_llm_provider() == ("sensenova", "sn"), (
        "asyncio.run 边界丢失 provider 快照 → 说明误用 contextvar, 必须改回线程局部"
    )


# --------------------------------------------------------------------------
# advice 生成端到端
# --------------------------------------------------------------------------
def _generate(profile: dict, intel: dict, caller) -> list[dict]:
    return advice_service.generate_for_intel(
        intel["id"],
        profile_ref=profile["id"],
        repo=AdviceRepository(),
        profile_repo=OrgProfileRepository(),
        intel_repo=IntelRepository(),
        suppress_repo=AdviceSuppressRepository(),
        ai_caller=caller,
    )


def test_real_chain_advice_lands_provider(temp_db) -> None:
    # caller 模拟真实 ai_hub 路径: 先 record 成功, 再返回文本
    def caller(prompt: str) -> str:
        record_llm_call(provider="sensenova", model="sn", task="scenario_advice", ok=True)
        return _OUTPUT

    profile = _profile(OrgProfileRepository(), industry="金融", tech=["nginx"], compliance=[])
    created = _generate(profile, _intel("h-fr2-a"), caller)
    assert created is not None and len(created) == 3
    assert all(d["provider"] == "sensenova" for d in created), "真实链必须落实际 provider"


def test_injected_caller_without_aihub_marks_none(temp_db) -> None:
    # 注入 caller 不经 ai_hub → 无 provider 记录 → 如实 None, 不伪造
    def caller(prompt: str) -> str:
        return _OUTPUT

    profile = _profile(OrgProfileRepository(), industry="金融", tech=["nginx"], compliance=[])
    created = _generate(profile, _intel("h-fr2-b"), caller)
    assert created is not None and len(created) == 3
    assert all(d["provider"] is None for d in created), "无真实调用不得臆造 provider"
