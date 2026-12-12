"""v1.0 T15 Signal API (Intel 入口真实化).

**待退役（2026-12-08, DEV-0531）**: `v1_signals` 自动采集桥已于 V3-2 停写,
前端生产代码对该端点 `fetch` 零调用（仅注释/测试描述串出现，属审计脚本
假阳性）。已登记入 C-5 冻结候选第三批
（`docs/v0.9.0/V0.9.0_C5_ENDPOINT_FREEZE_2026-12-06.md` §5），退役须先修
审计脚本消费口径再执行 410 垫片。移除前保留只读投影语义供历史数据查询。
设计来源 `docs/audit/DUAL_ONTOLOGY_KPI_MIGRATION_2026-12-08.md` §4.4。
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Query

from backend.services.signal_service import list_recent_signals
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/v1/signals", tags=["v1-signals"])


def _list(
    case_id: str | None = None, days: int = 7, limit: int = 50,
    subject_id: str | None = None,
) -> dict[str, Any]:
    items = list_recent_signals(days=days, case_id=case_id, limit=limit, subject_id=subject_id)
    return {
        "version": API_VERSION,
        "items": items,
        "total": len(items),
        "days": days,
    }


@router.get("", response_model=None)
async def list_signals(
    case_id: str | None = Query(None, max_length=26),
    days: int = Query(7, ge=1, le=90),
    limit: int = Query(50, ge=1, le=200),
    subject_id: str | None = Query(None, max_length=40),
) -> dict[str, Any]:
    """v0.8.5 D1.3: +subject_id 过滤 (Subject 抽屉下钻)."""
    return await asyncio.to_thread(_list, case_id, days, limit, subject_id)
