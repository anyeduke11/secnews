"""Cache API — clear/reset in-memory caches for troubleshooting."""

from __future__ import annotations

import logging

from fastapi import APIRouter

from backend.cache import detail_cache, list_cache

log = logging.getLogger("hotspot.api.cache")
router = APIRouter(prefix="/api/cache", tags=["cache"])


@router.post("/clear")
async def clear_cache():
    """Clear all in-memory caches (list, detail, URL resolver)."""
    from backend.quality.final_url_resolver import clear_cache as clear_url_cache

    list_cache.clear()
    detail_cache.clear()
    clear_url_cache()

    log.info("All caches cleared")
    return {"status": "ok", "message": "All caches cleared"}


@router.get("/stats")
async def cache_stats():
    """Get current cache statistics."""
    from backend.cache import hit_rate
    from backend.cache import stats as cache_stats_fn

    return {
        # stats() 自 v0.4 起已含 "size" 键; 此前额外调用不存在的 .size() 方法
        # 导致本端点稳定 500 (API_FULLSWEEP_2026-12-16 D1)。
        "list_cache": list_cache.stats(),
        "detail_cache": detail_cache.stats(),
        "hit_rate": hit_rate(),
        "overall": cache_stats_fn(),
    }
