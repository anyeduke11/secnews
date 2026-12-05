"""v1.7 Phase 2 — Reviews API (SM-2 间隔复习)。

路由：``GET /due`` 到期队列；``POST /{type}/{id}/grade`` 评分；``GET /stats`` 统计；
``POST /{type}/{id}`` 创建；``GET /{type}/{id}`` 查看状态。
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.repository.reviews_repo import ReviewRepository
from backend.services.review_service import (
    create_review,
    list_due,
    stats,
    submit_grade,
)
from backend.version import APP_VERSION as API_VERSION

router = APIRouter(prefix="/api/reviews", tags=["reviews"])


class GradeRequest(BaseModel):
    """评分请求体。grade 0-5 (0-2 失败, 3-5 通过)。"""

    grade: int = Field(..., ge=0, le=5, description="SM-2 评分 0-5")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _list_due(limit: int, enrich: bool, include_orphans: bool = False) -> dict:
    # Fetch a bounded personal-scale window before filtering so orphans do
    # not consume the caller's page limit and hide valid cards behind them.
    from backend.services.review_enrich import enrich_rows

    items = enrich_rows(list_due(limit=10000))
    if not include_orphans:
        items = [item for item in items if item.get("source_found") is not False]
    items = items[:limit]
    if not enrich:
        for item in items:
            for key in ("title", "url", "category", "excerpt"):
                item.pop(key, None)
    return {"version": API_VERSION, "count": len(items), "items": items}


def _grade(entity_type: str, entity_id: str, grade: int) -> dict:
    from backend.services.review_enrich import enrich_rows

    state = enrich_rows([{"entity_type": entity_type, "entity_id": entity_id}])[0]
    if state.get("source_found") is False:
        raise HTTPException(
            status_code=409,
            detail={"message": "源条目已删除，不能对孤儿复习卡评分"},
        )
    try:
        row = submit_grade(entity_type, entity_id, grade)
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"message": str(e)})

    # S5-1/S5-2: SM-2 评分 → 单向投影回 wiki frontmatter
    try:
        from backend.services.mastery_projection import project_review_to_wiki

        if row and isinstance(row, dict):
            # Bugfix: row 列名是 last_reviewed_at (见 migration 026),
            # 旧代码写 last_reviewed 永远拿到 None, 导致 md frontmatter
            # 的 last_reviewed 字段被回退到 'null' 写盘。
            project_review_to_wiki(
                entity_type=entity_type,
                entity_id=entity_id,
                easiness=float(row.get("easiness", 2.5)),
                repetitions=int(row.get("repetitions", 0)),
                last_reviewed=row.get("last_reviewed_at") or "",
                review_count=int(row.get("repetitions", 0)) + 1,
            )
    except Exception as e:
        import logging
        logging.getLogger("hotspot.reviews").warning(
            f"mastery projection failed for {entity_id}: {e}"
        )

    return {"version": API_VERSION, "status": "ok", "item": row}


def _create(entity_type: str, entity_id: str, interval_days: int) -> dict:
    row = create_review(entity_type, entity_id, initial_interval_days=interval_days)
    return {"version": API_VERSION, "item": row}


def _get(entity_type: str, entity_id: str) -> dict:
    row = ReviewRepository().get(entity_type, entity_id)
    if row is None:
        raise HTTPException(
            status_code=404,
            detail={"message": f"无复习记录: {entity_type}/{entity_id}"},
        )
    return {"version": API_VERSION, "item": row}


def _stats() -> dict:
    return {"version": API_VERSION, "stats": stats()}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@router.get("/due")
async def due_reviews(
    limit: int = Query(20, ge=1, le=200, description="最多返回条数"),
    enrich: int = Query(0, ge=0, le=1, description="1=附加 title/url/category/excerpt"),
    include_orphans: int = Query(0, ge=0, le=1, description="1=包含源条目已删除的孤儿卡（仅管理查询）"),
):
    """列出到期复习记录；默认排除源条目已删除的孤儿卡。"""
    return await asyncio.to_thread(_list_due, limit, bool(enrich), bool(include_orphans))


@router.post("/{entity_type}/{entity_id}/grade")
async def grade_review(entity_type: str, entity_id: str, req: GradeRequest):
    """提交评分 (0-5), 更新 SM-2 状态。"""
    return await asyncio.to_thread(_grade, entity_type, entity_id, req.grade)


@router.post("/{entity_type}/{entity_id}", status_code=201)
async def create_review_endpoint(
    entity_type: str,
    entity_id: str,
    interval_days: int = Query(1, ge=0, le=365, description="首次到期天数"),
):
    """为新学概念创建首条复习记录 (验收 1)。已存在则返回现有, 不覆盖。"""
    return await asyncio.to_thread(_create, entity_type, entity_id, interval_days)


@router.get("/{entity_type}/{entity_id}")
async def get_review(entity_type: str, entity_id: str):
    """查看某对象的复习状态。"""
    return await asyncio.to_thread(_get, entity_type, entity_id)


@router.get("/stats")
async def review_stats():
    """复习统计: 总数 / 到期数 / 平均 easiness。"""
    return await asyncio.to_thread(_stats)


__all__ = ["router"]
