"""v0.11.0 B2 FR-5「审批一屏」API — 六步流状态与推进。

路由清单 (资源挂 advice 前缀, 不新增壳入口):
  GET  /api/v1/advice/{id}/flow             六步三态 (stepper 数据源, 只读派生)
  POST /api/v1/advice/{id}/flow/advance     执行一步决策闸 (①~⑥)

同批退役 (端点净减纪律, PRD FR-5): `POST /api/v1/advice/{id}/escalate` → 410,
其语义并入本流步骤① (advice_service.adopt = confirm+escalate, 幂等复用)。

错误口径: ApprovalFlowError.status 直映 HTTP (400 未知步 / 404 建议缺失 /
409 前置未满足或步失败); 步成功回执 {version, step, ok, artifact, detail, flow}。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Body, HTTPException

from backend.exceptions import HotspotException
from backend.services import approval_flow_service as flow
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/advice", tags=["advice"])


@router.get("/{advice_id}/flow", response_model=None)
async def get_flow(advice_id: str) -> dict[str, Any]:
    """六步状态汇总: steps[] = {n, key, label, status, detail}。只读无副作用。"""
    try:
        state = await asyncio.to_thread(flow.flow_state, advice_id)
    except flow.ApprovalFlowError as e:
        raise HTTPException(status_code=e.status, detail=e.reason) from e
    return {"version": API_VERSION, **state}


@router.post("/{advice_id}/flow/advance", response_model=None)
async def advance_flow(
    advice_id: str,
    payload: dict[str, Any] = Body(default_factory=dict),
) -> dict[str, Any]:
    """执行一步: body = {step: adopt|case|judgment|action|run|plan}。

    成功返回该步回执 + 最新六步状态; 业务拒绝 → HTTP 4xx {step, reason}。
    ①③④⑤ 内含 AI 生成 (create_with_ai / generate_plan_draft), 失败原样上抛,
    不假成功 (AI 降级时步标 failed, 人工兜底表单仍是既有独立路径)。
    """
    step = str(payload.get("step") or "")
    if step not in flow.STEP_KEYS:
        raise HTTPException(
            status_code=400,
            detail=f"step 须为 {'|'.join(flow.STEP_KEYS)} 之一, 收到: {step!r}",
        )
    try:
        result = await asyncio.to_thread(
            flow.advance, advice_id, step, operator="web")
        state = await asyncio.to_thread(flow.flow_state, advice_id)
    except flow.ApprovalFlowError as e:
        raise HTTPException(status_code=e.status,
                            detail={"step": e.step, "reason": e.reason}) from e
    except HotspotException:
        raise  # 业务异常 (含 LLM 降级 503) 走全局 handler 原语义, 不吞进 424
    except HTTPException:
        raise
    except Exception as e:  # 步内底层异常 (LLM/DB) → 424 Failed Dependency 语义
        raise HTTPException(
            status_code=424,
            detail={"step": step,
                    "reason": f"{type(e).__name__}: {e}"[:300]},
        ) from e
    return {"version": API_VERSION, **result, "flow": state}
