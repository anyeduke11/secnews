"""Phase 12 — Alert API v2 (DEV-0494 退役后仅剩未读计数).

端点:
- GET    /api/alerts/v2/unread-count    未读告警数 (首页今日闭环「行动」chip 消费)

已退役 (DEV-0494, owner 裁决「先退役后端废弃接口」):
- GET  /api/alerts/v2            告警列表 — 前端告警浏览 tab 随 DEV-0484 清理删除
- PUT  /api/alerts/v2/{id}/read  标记已读        ┐
- PUT  /api/alerts/v2/read-all   全部标记已读    ├ 消费方 NewsAlertList 已删, 处置逻辑退役
- PUT  /api/alerts/v2/{id}/resolve 标记已解决    ┘
- POST /api/alerts/v2/evaluate   手动触发规则评估 — 评估由 scheduler tick 自动执行

注册序契约仍保留 (v2 先于 v1 注册, 见 _registry_flags.py): unread-count
同样会被 v1 GET /api/alerts/{alert_id} 吞掉。
"""
from __future__ import annotations

from fastapi import APIRouter, Query

from backend.services.alert_service import (
    NEWS_ALERT_RULE_TYPES,
    unread_alert_count,
)

router = APIRouter(prefix="/api/alerts/v2", tags=["alerts-v2"])


@router.get("/unread-count")
def unread_count(scope: str = Query("all")):
    """未读告警数. scope=news → 仅资讯告警 4 规则 (首页徽标用)."""
    if scope == "news":
        return {"count": unread_alert_count(rule_types=NEWS_ALERT_RULE_TYPES)}
    return {"count": unread_alert_count()}


__all__ = ["router"]
