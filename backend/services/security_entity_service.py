"""Security 实体取数服务 — `/api/security/entities/{id}` 的业务层下沉。

v0.11.0 P0-1（复核 A6 回改）：api 层单文件 ≤150 行守卫下，`get_entity` 的取数与
异常语义下沉至此。**404 必须在取数 try 之外抛**，否则会被 `except Exception`
吞成 500（API_FULLSWEEP 2026-12-16 D2）。
"""
from __future__ import annotations

from typing import Any

from backend.exceptions import InternalException, NotFoundException
from backend.repository.security_repo import SecurityRepository


def get_entity_or_404(entity_id: str) -> dict[str, Any]:
    """取单个安全实体；不存在抛 NotFoundException，取数异常抛 InternalException。"""
    try:
        row = SecurityRepository().get_entity(entity_id)
    except Exception as exc:
        raise InternalException(f"get entity failed: {exc}")
    if not row:
        raise NotFoundException(f"entity {entity_id} not found")
    return row
