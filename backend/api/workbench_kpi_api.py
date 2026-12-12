"""workbench_kpi_api — 工作台 KPI 面板 (v0.8.12 B4.1 / FR-P1-02 / AC-15)。

路由清单:
- GET  /api/v1/workbench/kpi          K1~K5 日粒度聚合 (?days=N, 默认 7, 1~90)

口径实现与 harness (scripts/ablation_workbench.py) 对齐说明全部在
services/workbench_kpi_service.py 的 NOTES —— 随响应 notes 透传给面板 tooltip,
路由层只读聚合、无写操作、不落 SQL (AGENTS.md 分层纪律)。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Query

from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/workbench", tags=["workbench"])


@router.get("/kpi")
async def get_workbench_kpi(
    days: int = Query(7, ge=1, le=90, description="聚合窗口天数 (UTC 日粒度)"),
) -> dict[str, Any]:
    """近 N 天逐日 K1 决策完成率 / K2 建议覆盖率 / K3 可执行度 / K4 人工干预 / K5 阻断可审计率。

    响应: {version, days, window, items:[{date, k1..k5 各含 value+numerator+denominator}], notes,
           kernels:{k1 转化率+溯源率, k2 回执率, k3 boost_applied},
           daily:{triage, execute, reuse} 今日三件事}
    kernels = D7/W-6 三内核（与 drill_v3.py / run_receipt_stats 同源可复跑）；旧 K1~K5
    在前端折叠为「决策漏斗」。daily = v0.10.0 FR-1 三件事计数（一列一 SQL）。
    """
    from backend.services import kernel_kpi_service, workbench_kpi_service
    result = await asyncio.to_thread(workbench_kpi_service.get_daily_kpi, days)
    kernels = await asyncio.to_thread(kernel_kpi_service.kernel_kpis, days)
    daily = await asyncio.to_thread(workbench_kpi_service.daily_cockpit)
    return {"version": API_VERSION, **result, "kernels": kernels, "daily": daily}
