"""Knowledge 深读兼容视图 — v1_knowledge → 旧 KnowledgeItem 形状.

v0.11.0 FR-13: 生产知识已迁到 ``v1_knowledge`` 主表, 旧 ``knowledge_items``
表可能为 0 行。深读接口 (``GET /api/knowledge/items/{id}``) 在旧表查不到时
回退 v1 主表, 前端 ``DeepReadMode`` 只认旧形状, 故在此做投影。

放在 service 层而非 api 层的原因: api 层禁止直调 repository
(``backend/api/AGENTS.md`` 硬约束 3) 且单文件 ≤150 行
(``backend/tests/test_api_layer_guard.py``)。
"""
from __future__ import annotations

import sqlite3
from typing import Any

from backend.repository.v1_knowledge_repo import V1KnowledgeRepository


def get_v1_item_view(item_id: str) -> dict[str, Any] | None:
    """v1_knowledge 行 → 旧 KnowledgeItem 兼容视图 (不存在返回 None).

    正文直接取 ``v1_knowledge.body``, 不依赖 markdown 文件;
    ``content_tier`` 按正文是否非空给 ``full`` / ``stub``。
    """
    try:
        k = V1KnowledgeRepository().get(item_id)
    except sqlite3.OperationalError:  # 旧测试库未跑 migration 102
        return None
    if k is None:
        return None
    body = str(k.get("body") or "")
    return {
        "id": k["id"],
        "title": k["title"],
        "source": "v1_knowledge",
        "source_url": None,
        "domain": None,
        "topic": None,
        "type": k.get("kind"),
        "difficulty": None,
        "tags": [],
        "concepts": [],
        "mastery": 0,
        "compiled": 0,
        "ingested_at": k.get("created_at"),
        "updated_at": k.get("updated_at"),
        "lifecycle": k.get("status"),
        "content": body,
        "content_tier": "full" if body.strip() else "stub",
    }
