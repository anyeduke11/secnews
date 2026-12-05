"""Wiki MCP tools — llm-wiki-2.0 消费工具族。

- POST /api/wiki/search    wiki_search  — FTS5 全文搜 items/chunks
- GET  /api/wiki/read      wiki_read    — 读单个 .md 全文
- GET  /api/wiki/graph     wiki_graph   — 概念邻接 (graph.json BFS k=1)
- GET  /api/wiki/trace     db_trace     — 反查事件对应 (wiki_events)
- POST /api/wiki/write     wiki_write   — agent 持久产物写回 (经 ai_write_back 单写路径)
"""
from __future__ import annotations

import os
import re

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.services.wiki_tools_service import (
    graph_wiki,
    read_wiki_file,
    search_wiki,
    trace_wiki,
    write_wiki,
)
from backend.wiki_fs.paths import wiki_root

router = APIRouter(prefix="/api/wiki", tags=["wiki-tools"])
_PATH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_/]*[A-Za-z0-9_]\.md$")
_ALLOWED_ROOTS = ("items", "concepts", "learning", "content", "summaries")


def _knowledge_dir() -> str:
    return str(wiki_root())


class WikiSearchInput(BaseModel):
    """wiki_search — 全文搜索 llm-wiki-2.0。"""

    q: str = Field(..., min_length=1, description="查询关键词 (中英文均可)")
    limit: int = Field(20, ge=1, le=50, description="返回条数上限")


@router.post("/search")
def wiki_search(req: WikiSearchInput):
    """FTS5 全文搜索知识条目 chunks (中文 trigram / ASCII unicode61 / LIKE 回退)。"""
    return search_wiki(req.q.strip(), req.limit)


@router.get("/read")
def wiki_read(path: str = Query(..., min_length=1, description="相对 Wiki 根的路径")):
    """读取 llm-wiki-2.0 单个 .md 文件全文 (含 frontmatter)。"""
    raw_path = path.replace("\\", "/")
    if raw_path.startswith("/") or ".." in raw_path.split("/"):
        raise HTTPException(status_code=400, detail="路径穿越被拒绝")
    normalized = os.path.normpath(raw_path)
    if not _PATH_RE.fullmatch(normalized):
        raise HTTPException(status_code=400, detail="path 仅允许 字母/数字/-_/.md 组合")
    if normalized.split("/", 1)[0] not in _ALLOWED_ROOTS:
        raise HTTPException(status_code=400, detail=f"path 必须位于 {_ALLOWED_ROOTS} 之下")
    try:
        return read_wiki_file(_knowledge_dir(), normalized)
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/graph")
def wiki_graph(
    concept: str = Query(..., min_length=1, description="概念名 (小写连字符)"),
    depth: int = Query(1, ge=1, le=2, description="BFS 深度 (1-2)"),
):
    """从 Wiki 根 graph.json 取概念邻接 (BFS k=depth)。"""
    return graph_wiki(_knowledge_dir(), concept, depth)


class DbTraceInput(BaseModel):
    """db_trace — 反查知识条目的事件来源。"""

    wiki_path: str = Field("", description="按知识文件路径反查 (如 items/a1b2c3.md)")
    db_table: str = Field("", description="按运营层表反查 (如 hotspots)")
    db_row_id: str = Field("", description="配合 db_table 使用")
    limit: int = Field(50, ge=1, le=200)


@router.post("/trace")
async def db_trace(req: DbTraceInput):
    """查 wiki_events 事件对应表 — 一条知识是由哪次采集/哪个 agent 产生的。"""
    if not req.wiki_path and not (req.db_table and req.db_row_id):
        raise HTTPException(status_code=400, detail="需要 wiki_path 或 (db_table + db_row_id)")
    return trace_wiki(req.wiki_path, req.db_table, req.db_row_id, req.limit)


class WikiWriteInput(BaseModel):
    """wiki_write — 新建/更新 knowledge item (md 真源 + SQLite 索引)。"""

    item_id: str = Field(..., min_length=1, max_length=120, description="条目 ID (即文件名 stem)")
    title: str = Field(..., min_length=1, description="标题")
    content: str = Field("", description="Markdown 正文 (不含 frontmatter)")
    source: str = Field("mcp", description="来源标识")
    source_url: str = Field("", description="原文 URL (可选)")
    tags: list[str] = Field(default_factory=list, description="标签")


@router.post("/write")
async def wiki_write(req: WikiWriteInput):
    """agent 持久产物写回 llm-wiki-2.0 — 经 ai_write_back 单一写路径。"""
    if not re.fullmatch(r"[a-z0-9][a-z0-9\-_]*", req.item_id):
        raise HTTPException(status_code=400, detail="item_id 仅允许 小写字母/数字/-_")
    try:
        return write_wiki(req.item_id, req.title, req.content, req.source, req.source_url, req.tags)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"md 写入失败: {exc}")


__all__ = ["router"]
