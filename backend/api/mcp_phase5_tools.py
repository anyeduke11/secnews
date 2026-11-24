"""v0.6 Phase 5 commit 3 — MCP tool 扩展 (原 5 个, dsh_* 2 个随 2026-11-21 A5 退役).

设计
----
- 复用现有 FastAPI 端点 (/api/kl/pipeline/*) 作为底层实现,
  在 MCP 入口处提供更紧致、agent 友好的 input/output schema。
- 通过 fastapi-mcp 注册到 MCP server (operation_id 见 mcp_config.py)。
- 由 feature_gates 'mcp' 控制注册 (与已有 mcp_* 路由一致)。

tool 清单
---------
- kl_enqueue    POST /api/mcp/kl/enqueue       推进单个 item 到下一阶段
- kl_status     GET  /api/mcp/kl/status        漏斗 + 队列 + 错误 + 计数
- kl_retry      POST /api/mcp/kl/retry         重试错误任务
- ~~dsh_analyze~~ / ~~dsh_session~~  已随 dsh 退役 (v0.8.10 P0-a, 2026-11-21)
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger("hotspot.api.mcp_phase5")

# 3 个 kl_* tool: /api/mcp/kl/*  (与既有 /api/kl/pipeline/* 区分,
# 此处专供 MCP agent 调用, input 更紧致, output 精简)
kl_router = APIRouter(prefix="/api/mcp/kl", tags=["mcp-kl-tools"])


# ===========================================================================
# KL 工具 — Input/Output 模型
# ===========================================================================
class KlEnqueueInput(BaseModel):
    """kl_enqueue — 推进单个 item 到下一阶段 (由 kl_state_machine 校验合法性)。

    等价于 POST /api/kl/pipeline/advance, input 收紧为必填 item_id。
    """
    item_id: str = Field(..., min_length=1, description="knowledge_item id (wiki file stem)")


class KlRetryInput(BaseModel):
    """kl_retry — 重试 error 任务 (可选按 wiki_id 过滤)。

    等价于 POST /api/kl/pipeline/retry, input 可选 wiki_id。
    """
    wiki_id: str | None = Field(None, description="可选, 仅重试指定 wiki_id 的错误任务")


# ===========================================================================
# KL 端点
# ===========================================================================
@kl_router.post("/enqueue")
async def kl_enqueue(req: KlEnqueueInput) -> dict[str, Any]:
    """推进单个 item 到下一阶段 (kl_state_machine 校验)."""
    try:
        from backend.kl_pipeline.runtime import get_production_pipeline
        pipeline = get_production_pipeline()
    except Exception as e:
        logger.warning("kl_enqueue: pipeline unavailable: %s", e)
        raise HTTPException(
            status_code=503,
            detail={"message": f"KL pipeline unavailable: {e}"},
        )

    try:
        new_stage = pipeline.advance(req.item_id)
        return {"item_id": req.item_id, "new_stage": new_stage}
    except ValueError as e:
        raise HTTPException(status_code=404, detail={"message": str(e)})


@kl_router.get("/status")
def kl_status() -> dict[str, Any]:
    """返回漏斗 + 队列 + 错误 + 计数 (与 /api/kl/pipeline/stats 等价)."""
    try:
        from backend.kl_pipeline.obs.funnel import funnel_stats
        from backend.kl_pipeline.runtime import (
            get_production_pipeline,
            get_production_wiki_fs,
        )
        from backend.services.wiki_stats_service import token_ledger_summary
        from backend.wiki_fs.liveness import liveness_counts
        pipeline = get_production_pipeline()
        wiki_fs = get_production_wiki_fs()
        return {
            "funnel": funnel_stats(wiki_fs),
            "queue": pipeline.queue.stats(),
            "errors": pipeline.queue.errors(limit=10),
            "alive": liveness_counts(wiki_fs),
            "ledger": token_ledger_summary(),
        }
    except Exception as e:
        logger.warning("kl_status: stats failed: %s", e)
        raise HTTPException(
            status_code=503,
            detail={"message": f"KL stats unavailable: {e}"},
        )


@kl_router.post("/retry")
async def kl_retry(req: KlRetryInput) -> dict[str, Any]:
    """重试错误任务 (可选按 wiki_id 过滤)."""
    try:
        from backend.kl_pipeline.runtime import get_production_pipeline
        pipeline = get_production_pipeline()
        count = pipeline.retry_errors(req.wiki_id)
        return {"retried": count, "wiki_id": req.wiki_id}
    except Exception as e:
        logger.warning("kl_retry: retry failed: %s", e)
        raise HTTPException(
            status_code=503,
            detail={"message": f"KL retry failed: {e}"},
        )


__all__ = ["kl_router"]
