"""Wiki MCP tools 的业务实现；API 层只保留 HTTP 语义与路径白名单。"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from backend.logging_config import logger


def search_wiki(query: str, limit: int) -> dict[str, Any]:
    from backend.services.chunk_service import wiki_search_chunks

    results = []
    for item in wiki_search_chunks(query, limit):
        item["wiki_path"] = f"items/{item['item_id']}.md"
        results.append(item)
    return {"results": results, "total": len(results)}


def read_wiki_file(root: str, normalized: str) -> dict[str, Any]:
    full = os.path.join(root, normalized)
    real_root = os.path.realpath(root)
    if os.path.commonpath([os.path.realpath(full), real_root]) != real_root:
        raise PermissionError("路径穿越被拒绝")
    if not os.path.isfile(full):
        raise FileNotFoundError("文件不存在")
    with open(full, encoding="utf-8") as handle:
        content = handle.read()
    return {"path": normalized, "content": content, "size": len(content)}


def graph_wiki(root: str, concept: str, depth: int) -> dict[str, Any]:
    graph_file = os.path.join(root, "graph.json")
    adjacency: dict[str, list[str]] = {}
    if os.path.isfile(graph_file):
        try:
            with open(graph_file, encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict) and ("nodes" in data or "edges" in data):
                nodes = data.get("nodes", [])
                if isinstance(nodes, list):
                    for node in nodes:
                        node_id = node.get("id") if isinstance(node, dict) else node
                        if isinstance(node_id, str):
                            adjacency.setdefault(node_id, [])
                edges = data.get("edges", [])
                if isinstance(edges, list):
                    for edge in edges:
                        src, dst = edge.get("source"), edge.get("target")
                        if src and dst:
                            adjacency.setdefault(src, []).append(dst)
                            adjacency.setdefault(dst, []).append(src)
            elif isinstance(data, dict):
                adjacency = {key: value for key, value in data.items() if isinstance(value, list)}
        except Exception as exc:
            logger.warning(f"wiki_graph: failed to load graph.json: {exc}")

    key = concept.strip().lower()
    seen = {key}
    frontier = [key] if key in adjacency else []
    result: dict[str, list[str]] = {}
    for _ in range(depth):
        next_frontier: list[str] = []
        for node in frontier:
            neighbors = [item for item in adjacency.get(node, []) if item not in seen]
            result[node] = adjacency.get(node, [])
            for neighbor in neighbors:
                seen.add(neighbor)
                next_frontier.append(neighbor)
        frontier = next_frontier
        if not frontier:
            break
    return {"concept": key, "found": key in adjacency, "graph": result}


def trace_wiki(wiki_path: str, db_table: str, db_row_id: str, limit: int) -> dict[str, Any]:
    from backend.repository.wiki_event_repo import wiki_event_repo

    if wiki_path:
        events = wiki_event_repo.trace_by_wiki_path(wiki_path, limit)
    else:
        events = wiki_event_repo.trace_by_db_ref(db_table, db_row_id, limit)
    return {"events": events, "total": len(events)}


def write_wiki(
    item_id: str,
    title: str,
    content: str,
    source: str,
    source_url: str,
    tags: list[str],
) -> dict[str, Any]:
    from backend.repository.knowledge_repo import knowledge_repo
    from backend.services import ai_write_back

    now = datetime.now(timezone.utc).isoformat()
    existing = knowledge_repo.get_item(item_id)
    item = {
        "id": item_id,
        "title": title,
        "source": source or "mcp",
        "source_url": source_url,
        "tags": tags,
        "lifecycle": "kl:raw",
        "ingested_at": existing.ingested_at if existing is not None else now,
        "updated_at": now,
    }
    ai_write_back.write_item(item, content=content, agent="mcp:wiki_write")

    sync_id = None
    try:
        import pathlib

        from backend.services.knowledge_sync import ITEMS_DIR, sync_item_to_db

        sync_id = sync_item_to_db(pathlib.Path(ITEMS_DIR) / f"{item_id}.md")
    except Exception as exc:
        logger.warning(f"wiki_write index sync deferred for {item_id}: {exc}")
    return {
        "wiki_path": f"items/{item_id}.md",
        "item_id": item_id,
        "synced": sync_id is not None,
    }


__all__ = ["graph_wiki", "read_wiki_file", "search_wiki", "trace_wiki", "write_wiki"]
