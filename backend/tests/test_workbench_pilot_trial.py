"""v0.11.0 B1 复核 R2-N1 回归: pilot escalate 目标必须联动 confirm-skip.

断言意图 (Rule 9):
  - 混合场景 (trial + 普通草稿): trial 草稿跳过 confirm 且保持 draft,
    escalate 取**首条已确认**草稿 → action=escalated、case 立项成功;
  - 全 trial 场景: 无 confirmed 草稿 → action 显式 skipped
    (detail=all_trial_pending_manual), 不拿未确认草稿去 escalate 造假错误;
  - 无草稿场景: action skipped=no_advice 语义不变。

修复前行为 (回归对照): advice_ids[0] 若为 trial 草稿, escalate 抛
``is draft, only confirmed can be escalated`` → action error 且吞掉本可立项的
confirmed 草稿。
"""
from __future__ import annotations

from backend.repository.advice_repo import AdviceRepository
from backend.services import advice_service
from backend.services.workbench_pilot_service import PilotConfig, run_hotspot


def _seed_draft(intel_id: str, advice_type: str, low_relevance: int) -> str:
    did = f"adv-{advice_type}-{low_relevance}"
    AdviceRepository().insert({
        "id": did,
        "profile_ref": "PROFPILOT0000000000000000001",
        "intel_ref": intel_id,
        "advice_type": advice_type,
        "body": {"items": [f"{advice_type} 动作"], "rationale": "演练理由"},
        "match_score": 0.4,
        "low_relevance": low_relevance,
        "status": "draft",
    })
    return did


def _patch_generate(monkeypatch, specs: list[tuple[str, int]]) -> list[str]:
    created: list[str] = []

    def _fake(intel_id, **kwargs):
        created.clear()
        created.extend(_seed_draft(intel_id, t, lr) for t, lr in specs)
        return [advice_service.get_draft(i) for i in created]

    monkeypatch.setattr(advice_service, "generate_for_intel", _fake)
    return created


def _config() -> PilotConfig:
    # 只跑 advice+action 两段: extraction 走规则抽取, knowledge 关闭,
    # 隔离出 N1 修复面。
    return PilotConfig(enable_extraction=False, enable_knowledge=False)


def _hotspot(anchor: str) -> dict:
    return {"id": anchor, "title": "nginx 高危漏洞", "summary": "nginx 1.25 存在远程缺陷"}


def test_pilot_mixed_trial_and_confirmed_escalates_confirmed(temp_db, monkeypatch) -> None:
    # trial 在前 — 修复前 advice_ids[0] 即 trial, escalate 必抛
    _patch_generate(monkeypatch, [("protection", 1), ("detection", 0)])
    trial_id, normal_id = "adv-protection-1", "adv-detection-0"

    res = run_hotspot(_hotspot("h-pilot-mix"), domain="vulnerability",
                      config=_config(), caller=lambda p: "{}")
    assert res.stages["advice"].ok, res.stages["advice"].detail
    # artifact_id 优先取已确认草稿
    assert res.stages["advice"].artifact_id == normal_id
    action = res.stages["action"]
    assert action.ok and action.detail == "escalated", action.detail
    assert res.case_id
    rows = {d: AdviceRepository().get(d) for d in (trial_id, normal_id)}
    assert rows[trial_id]["status"] == "draft", "trial 草稿不得被 pilot 代确认"
    assert rows[trial_id]["case_id"] is None
    assert rows[normal_id]["status"] == "confirmed"
    assert rows[normal_id]["case_id"] == res.case_id


def test_pilot_all_trial_skips_action_without_error(temp_db, monkeypatch) -> None:
    _patch_generate(monkeypatch, [("protection", 1)])

    res = run_hotspot(_hotspot("h-pilot-trial"), domain="vulnerability",
                      config=_config(), caller=lambda p: "{}")
    assert res.stages["advice"].ok  # 草稿本身产出了
    action = res.stages["action"]
    assert action.skipped and not action.ok
    assert action.detail == "all_trial_pending_manual"
    assert not action.detail.startswith("error:")
    assert res.case_id is None
    assert AdviceRepository().get("adv-protection-1")["status"] == "draft"


def test_pilot_no_draft_keeps_no_advice_skip(temp_db, monkeypatch) -> None:
    _patch_generate(monkeypatch, [])

    res = run_hotspot(_hotspot("h-pilot-empty"), domain="vulnerability",
                      config=_config(), caller=lambda p: "{}")
    action = res.stages["action"]
    assert action.skipped and not action.ok
    assert action.detail == "no_advice"
