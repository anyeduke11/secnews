"""v0.11.0 FR-8 — Run 回执静态查询端点 (builtin_fetch 只读面).

R-1 人工回执四端点 (claim/start/finish/cancel, 写) 留在 ``run_api.py``;
本文件只补**读**: Pi 引擎白名单禁 ``{param}`` 路径模板, 而 run 详情/回执
原路径是 ``/api/v1/runs/{run_id}`` —— 故另立新前缀 ``/api/v1/run-receipts``
(静态路径 + query 参数), 避免与 ``/{run_id}`` 动态路由的注册顺序契约纠缠。

- GET /api/v1/run-receipts?run_id=  单 run 回执 (三件套账本读面)
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from backend.services.run_service import RunNotFoundError, RunService
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/run-receipts", tags=["v1-runs"])


def _get_receipt(run_id: str) -> dict[str, Any]:
    """run 存在性校验在前 (404), 回执行可为 null (未落账 = 诚实空态)。"""
    try:
        svc = RunService()
        run = svc.get(run_id)
    except RunNotFoundError as e:
        raise HTTPException(status_code=404, detail={"code": "E_NOT_FOUND", "message": str(e)})
    receipt = svc.get_receipt(run_id)
    return {
        "version": API_VERSION,
        "run_id": run_id,
        "run_status": run["status"],
        "receipt": receipt,
        "has_artifacts": bool(run.get("artifact_ids")),
    }


@router.get("", response_model=None)
async def read_receipt(run_id: str = Query(..., min_length=1, max_length=40)) -> dict[str, Any]:
    return await asyncio.to_thread(_get_receipt, run_id)


__all__ = ["router"]
