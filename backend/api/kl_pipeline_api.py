"""KL Pipeline REST API — wiki items, pipeline control, concepts, graph.

Routes for the KL knowledge pipeline: import, inbox scan, pipeline
control (drain/advance/retry), item CRUD, concept listing, and graph.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.kl_pipeline import KLPipeline
from backend.logging_config import logger
from backend.wiki_fs import WikiFs

router = APIRouter(prefix="/api/kl", tags=["kl-pipeline"])


def _get_wiki_fs() -> WikiFs:
    from backend.kl_pipeline.runtime import get_production_wiki_fs
    return get_production_wiki_fs()


def _log_ingest_event(kind: str, item_id: str, payload: dict) -> None:
    """导入留痕 wiki_events (DB=事件管理层)。失败不阻塞导入本身。"""
    try:
        from backend.repository.wiki_event_repo import wiki_event_repo
        wiki_event_repo.log(
            kind=kind,
            wiki_path=f"items/{item_id}.md",
            agent="api:kl_import",
            payload=payload,
        )
    except Exception as exc:
        logger.warning(f"kl import wiki_events log failed: {exc}")


def _get_pipeline() -> KLPipeline:
    from backend.kl_pipeline.runtime import get_production_pipeline
    return get_production_pipeline()


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------
class ImportUrlRequest(BaseModel):
    url: str


class ImportBookmarksRequest(BaseModel):
    html: str


class AdvanceRequest(BaseModel):
    item_id: str


class RetryRequest(BaseModel):
    wiki_id: str | None = None


class UpdateItemRequest(BaseModel):
    fm: dict | None = None
    body: str | None = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@router.post("/import/url")
def import_url(req: ImportUrlRequest) -> dict:
    """Import a URL as a new wiki item (fetch → kl:raw)."""
    wiki_fs = _get_wiki_fs()
    # For Phase 0, we create a stub item. Full fetch is in Phase 1.
    result = wiki_fs.ingest_url(req.url, title=req.url, text="")
    _log_ingest_event("ingest_url", result["id"], {"url": req.url})
    pipeline = _get_pipeline()
    pipeline.kickoff(result["id"])
    return result


@router.post("/import/bookmarks", deprecated=True, include_in_schema=False)
def import_bookmarks(req: ImportBookmarksRequest) -> dict:
    """Import Netscape bookmark HTML."""
    wiki_fs = _get_wiki_fs()
    result = wiki_fs.import_bookmarks(req.html)
    if result.get("added"):
        _log_ingest_event("ingest_bookmarks", "batch", {
            "added": result.get("added"), "dup": result.get("dup"),
        })
    return result


@router.post("/inbox/scan")
def scan_inbox() -> dict:
    """Scan inbox/ and move items to items/ or quarantine/."""
    wiki_fs = _get_wiki_fs()
    result = wiki_fs.scan_inbox()
    # S1-5: 扫描后附带 quarantine 清单，前端一次性拿到处置结果
    result["quarantine_files"] = wiki_fs.list_quarantine()
    return result


@router.get("/inbox/list")
def list_inbox() -> dict:
    """S1-5: 列出 inbox/ 待处理文件。"""
    return {"files": _get_wiki_fs().list_inbox()}


@router.get("/quarantine/list")
def list_quarantine() -> dict:
    """S1-5: 列出 quarantine/ 隔离区文件。"""
    return {"files": _get_wiki_fs().list_quarantine()}


@router.get("/pipeline/stats")
async def pipeline_stats() -> dict:
    """Funnel + queue + dead-letter + alive + token ledger stats.

    口径 (v0.6.3 P0-1 卡顿根治): ``funnel`` 读 **DB 投影**
    ``warm.knowledge_items.lifecycle`` (T1–T5 触发器读写的那张表, 管线
    真实口径); 治理 T3 增 ``throughput`` 流量口径。组装在
    ``wiki_stats_service.pipeline_stats_snapshot`` — api 层薄转发,
    to_thread 保证连接线程亲和 (不在事件循环上直跑)。
    """
    import asyncio

    from backend.services.wiki_stats_service import pipeline_stats_snapshot

    return await asyncio.to_thread(
        pipeline_stats_snapshot, _get_pipeline(), _get_wiki_fs()
    )


@router.get("/liveness", deprecated=True, include_in_schema=False)
async def liveness_stats() -> dict:
    """书签存活三态分布 (md frontmatter 口径, 30s TTL 缓存 + to_thread)。"""
    import asyncio

    from backend.services.wiki_stats_service import liveness_from_md_cached

    return await asyncio.to_thread(liveness_from_md_cached, _get_wiki_fs())


@router.post("/liveness/sweep")
async def liveness_sweep() -> dict:
    """手动触发一次书签存活批扫 (HEAD+GET 兜底, 三态写回 frontmatter)。

    网络密集操作 → asyncio.to_thread, 不阻塞事件循环。
    """
    import asyncio

    from backend.wiki_fs.liveness import sweep_liveness

    wiki_fs = _get_wiki_fs()
    stats = await asyncio.to_thread(sweep_liveness, wiki_fs)
    _log_ingest_event("liveness_sweep", "batch", dict(stats))
    return stats


@router.post("/pipeline/drain", deprecated=True, include_in_schema=False)
def drain_pipeline() -> dict:
    """Manually consume due pipeline tasks."""
    pipeline = _get_pipeline()
    return pipeline.drain_due()


@router.post("/pipeline/advance", deprecated=True, include_in_schema=False)
def advance_item(req: AdvanceRequest) -> dict:
    """Advance a single item to its next stage."""
    pipeline = _get_pipeline()
    try:
        new_stage = pipeline.advance(req.item_id)
        return {"item_id": req.item_id, "new_stage": new_stage}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail={"message": str(exc)})


@router.post("/pipeline/retry", deprecated=True, include_in_schema=False)
def retry_errors(req: RetryRequest) -> dict:
    """Retry error tasks (optionally filtered by wiki_id)."""
    pipeline = _get_pipeline()
    count = pipeline.retry_errors(req.wiki_id)
    return {"retried": count}


@router.get("/items/{item_id}", deprecated=True, include_in_schema=False)
def get_item(item_id: str) -> dict:
    """Get a wiki item's frontmatter + body."""
    wiki_fs = _get_wiki_fs()
    try:
        doc = wiki_fs.read_item(item_id)
    except ValueError:
        # P0-F: 非法 item_id (穿越/白名单外) → 400, 校验在 wiki_fs.store 单点
        raise HTTPException(status_code=400, detail={"message": "invalid item_id"})
    if doc is None:
        raise HTTPException(status_code=404, detail={"message": "item not found", "missing": item_id})
    return doc


@router.put("/items/{item_id}", deprecated=True, include_in_schema=False)
def update_item(item_id: str, req: UpdateItemRequest) -> dict:
    """Update a wiki item's frontmatter (one-way projection)."""
    wiki_fs = _get_wiki_fs()
    try:
        doc = wiki_fs.read_item(item_id)
    except ValueError:
        raise HTTPException(status_code=400, detail={"message": "invalid item_id"})
    if doc is None:
        raise HTTPException(status_code=404, detail={"message": "item not found", "missing": item_id})
    if req.fm is not None:
        doc["fm"].update(req.fm)
    if req.body is not None:
        doc["body"] = req.body
    try:
        wiki_fs.write_item(item_id, doc)
    except ValueError:
        raise HTTPException(status_code=400, detail={"message": "invalid item_id"})
    return {"status": "ok"}


@router.get("/concepts", deprecated=True, include_in_schema=False)
def list_concepts() -> dict:
    """List all concept cards."""
    wiki_fs = _get_wiki_fs()
    concepts = wiki_fs.list_concepts()
    return {"concepts": concepts, "total": len(concepts)}


@router.get("/graph", deprecated=True, include_in_schema=False)
def get_graph() -> dict:
    """Return knowledge graph edges."""
    import json
    from pathlib import Path
    wiki_fs = _get_wiki_fs()
    graph_path = Path(wiki_fs.root) / "graph.json"
    if graph_path.exists():
        try:
            return json.loads(graph_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return {"nodes": {}, "edges": {}}
