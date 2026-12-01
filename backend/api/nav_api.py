"""v0.8.11 B3 导航效率埋点 API — POST 批量接收 / GET 时间窗聚合。

**无条件注册** (core, 与 intel/workflow 同区): 埋点不依赖任何 feature gate;
统计页 ``/secnews/analytics`` 的导航效率卡消费 GET /api/v1/nav/stats。

路由 (V0.8.11_PLAN §6/§7):
  - POST /api/v1/nav/events  批量写入 (单批 ≤ MAX_BATCH; event 四类由 Literal 校验)
  - GET  /api/v1/nav/stats   导航效率聚合 (各 menu/chip 点击分布 / 路径数 / PV / CTR)

DB 访问一律下沉 ``backend.services.nav_service`` (api/AGENTS.md 硬约束 #3)。
"""
from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from backend.services import nav_service
from backend.services.nav_service import MAX_BATCH
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/nav", tags=["nav"])


class NavEventIn(BaseModel):
    """单条导航埋点。event 四类由 Literal 校验; layer/target 落 meta JSON。"""

    event: Literal["page_view", "chip_click", "tab_click", "card_click"]
    path: str | None = None
    ref_path: str | None = None
    layer: str | None = None
    target: str | None = None
    meta: dict[str, Any] | None = None


class NavEventsBatch(BaseModel):
    """批量埋点信封 (sendBeacon / fetch keepalive 提交体)。"""

    events: list[NavEventIn] = Field(..., max_length=MAX_BATCH)


@router.post("/events", status_code=201, response_model=None)
async def post_events(body: NavEventsBatch) -> dict[str, Any]:
    """批量接收导航埋点 (fire-and-forget 上报); 返回实际落库条数。"""
    recorded = await asyncio.to_thread(
        nav_service.record_events,
        [e.model_dump() for e in body.events],
    )
    return {"version": API_VERSION, "ok": True, "recorded": recorded}


@router.get("/stats", response_model=None)
async def nav_stats(days: int = Query(30, ge=1, le=365)) -> dict[str, Any]:
    """导航效率聚合: 时间窗 (days) 内 event/menu/chip 分布 + 路径数 + CTR。"""
    result = await asyncio.to_thread(nav_service.stats, days)
    return {"version": API_VERSION, **result}
