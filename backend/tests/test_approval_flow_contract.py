"""P1-3 后端契约：/flow/advance 的真实响应形状必须是 {step, ok, artifact, detail, flow:{steps}}。"""
from __future__ import annotations

from backend.tests.test_approval_flow import _seed_advice, client  # noqa: F401


def test_advance_response_nests_flow_state(client, monkeypatch):  # noqa: F811
    advice_id = _seed_advice()
    r = client.post(f"/api/v1/advice/{advice_id}/flow/advance", json={"step": "adopt"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is True and body["step"] == "adopt"
    assert "flow" in body and "steps" in body["flow"], body
    assert len(body["flow"]["steps"]) == 6
    assert body["flow"]["steps"][0]["status"] == "done"
    # step=adopt 会同时创建 Case；case 步骤状态为 done（adopt 后链 1+2 完成）
    assert body["flow"]["steps"][1]["status"] == "done"
    # 顶层不含 steps（前端 API 必须从 flow 解包，不能假定扁平静态）
    assert "steps" not in body
