"""KL Pipeline REST API — wiki items import, inbox scan, pipeline stats, liveness sweep.

v0.11.0 R1 剃刀批次 (决策卡 1=A): 旧 KL legacy 9 个隐藏 handler 已删除, 对应
路径转 410 五键信封 (见 ``backend/main._RETIRED_PREFIXES``) — 概念列表 / 知识
图谱 / 书签导入 / items 直读写 / liveness 直读 / pipeline advance·drain·retry。
存活面: import/url · inbox · quarantine · pipeline/stats · liveness/sweep。
"""
from __future__ import annotations

from fastapi import APIRouter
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
