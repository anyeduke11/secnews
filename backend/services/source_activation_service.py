"""系统源启停 / 复活语义 (DEV-0535, 复核 P2-N6).

从 ``backend/api/source_system_api.py`` 抽出 (API 层 150 行治理 + 语义可测)。

背景: 迁移 155/157 把退役源写成 ``status='disabled'|'retired'`` 且
``enabled=0``。采集器有终态闸 (dead/retired/disabled 一律跳过, 见
``collectors/base.py``), 因此「只把 enabled 改回 1」= 开关是开的、但永远不抓。

本模块把「开启」定义成有语义的状态迁移:

- ``disabled`` / ``retired`` + 开启 → ``grace``: 立即回到轮转, 由健康机按
  真实产出升 ``active``; 不直接写 active, 避免把未验证的源标成健康
  (与 ``source_prober`` 的 grace 漏斗一致)。
- ``dead`` 不在本路径复活: 死源复活走每日 03:00/03:30 探活漏斗, 手工强开
  会制造「复活 → 再死」抖动 (理由同 ``source_revival_service`` 头注)。
- 关闭只写 ``enabled=0``, 不动 status (随时可再开)。
"""
from __future__ import annotations

from backend.repository.source_cleanup_log_repo import SourceCleanupLogRepository
from backend.repository.source_scheduler_repo import SourceSchedulerRepository

# 可被「开启」操作复活的状态 (dead 明确排除, 见模块头注)
REVIVABLE_STATUSES = ("disabled", "retired")


def _audit(source_ident: str, reason: str, executed_by: str) -> None:
    """审计落点 (先于任何 UPDATE 调用)。"""
    SourceCleanupLogRepository().add(
        source_layer="crawler_sources",
        source_ident=source_ident,
        reason=reason,
        executed_by=executed_by,
    )


def set_source_enabled(
    sid: str,
    enabled: bool,
    *,
    executed_by: str = "owner",
    repo: SourceSchedulerRepository | None = None,
) -> dict | None:
    """启停系统源; 开启时按需复活终态 status。

    Returns:
        源不存在 → ``None``; 否则返回
        ``{"id", "enabled", "revived", "previous_status"}``。

    Raises:
        RuntimeError: UPDATE 未命中任何行。
    """
    repo = repo or SourceSchedulerRepository()
    row = repo.get_by_id(sid)
    if row is None:
        return None

    ident = str(row.get("name") or sid)
    current_status = str(row.get("status") or "")
    fields: dict = {"enabled": 1 if enabled else 0}
    revived = enabled and current_status in REVIVABLE_STATUSES
    if revived:
        fields.update(
            status="grace",
            consecutive_failures=0,
            grace_rounds=0,
            cooldown_until=None,
            last_error=None,
        )

    reason = f"toggle_enabled={str(enabled).lower()}"
    if revived:
        reason += f", status {current_status or 'empty'}→grace"
    _audit(ident, reason, executed_by=executed_by)

    if not repo.update_health_state(sid, **fields):
        raise RuntimeError(f"toggle failed for id={sid}")
    return {
        "id": sid,
        "enabled": enabled,
        "revived": revived,
        "previous_status": current_status,
    }


__all__ = ["REVIVABLE_STATUSES", "set_source_enabled"]
