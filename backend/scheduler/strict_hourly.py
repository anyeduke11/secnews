"""A8②: 两个供给型 hourly job 的严格调度策略与跨重启锚点。

普通 job 继续使用 ``create_scheduler()`` 的全局策略 (coalesce=True,
misfire_grace_time=900s)。``intel_extraction`` / ``knowledge_intake`` 则要求:

- 每个小时槽都执行, 不把多个错过槽合并成一个;
- 槽位错过 1h 内仍补跑, 超过 1h 的槽由 APScheduler 落 ``missed``;
- 进程重启后保留原来的小时锚点, 不因每次 ``start_date=now`` 重置而丢失频率;
- 长时间停机只回放最近 24 个槽, 防止启动时产生无界补跑/漏跑记录。
- 语义为 **at-least-once**: 运行中的进程崩溃时锚点尚未推进, 重启可能重跑同一槽;
  不承诺 exactly-once, 业务侧须保持幂等。

锚点持久化在既有 ``settings`` KV 表中; 每次严格 hourly job 执行完成/失败/
错过/max_instances 后由 scheduler listener 写回下一次计划时间。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.logging_config import logger

STRICT_HOURLY_JOB_IDS = frozenset({"intel_extraction", "knowledge_intake"})
STRICT_HOURLY_GRACE_SECONDS = 3600
STRICT_HOURLY_MAX_RECOVERY_SLOTS = 24
_STATE_KEY_PREFIX = "scheduler.strict_hourly.next_run."


def _normalize(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def state_key(job_id: str) -> str:
    return f"{_STATE_KEY_PREFIX}{job_id}"


def read_next_run(job_id: str, settings_repo=None) -> datetime | None:
    """读取持久化的下一次计划时间; 缺失/损坏/DB 不可用均返回 None。"""
    try:
        if settings_repo is None:
            from backend.repository.settings_repo import SettingsRepository

            settings_repo = SettingsRepository()
        raw = settings_repo.get(state_key(job_id))
        if not isinstance(raw, str) or not raw.strip():
            return None
        return _normalize(datetime.fromisoformat(raw))
    except Exception as e:
        logger.warning(f"strict_hourly: read {job_id} state failed (ignored): {e}")
        return None


def write_next_run(job_id: str, when: datetime, settings_repo=None) -> None:
    """持久化下一次计划时间; 失败只告警, 不阻断 scheduler 启停。"""
    try:
        if settings_repo is None:
            from backend.repository.settings_repo import SettingsRepository

            settings_repo = SettingsRepository()
        settings_repo.set(state_key(job_id), _normalize(when).isoformat())
    except Exception as e:
        logger.warning(f"strict_hourly: write {job_id} state failed (ignored): {e}")


def effective_next_run_time(
    job_id: str,
    now: datetime,
    settings_repo=None,
) -> datetime:
    """返回重启后应使用的 next_run_time, 并写回持久化锚点。

    - 无历史状态: 当前时刻后 1h (与旧行为一致);
    - 有历史状态且仍在合理范围: 沿用原 next_run_time, 让 APScheduler 对
      1h 内槽补跑、对超窗槽落 missed;
    - 停机超过 24 个槽: 按整小时推进锚点, 只保留最近 24 个槽供恢复/记 missed;
    - 锚点比当前时间超前 >1h (通常为时钟回拨): 重置为当前时刻后 1h。
    """
    now = _normalize(now)
    persisted = read_next_run(job_id, settings_repo=settings_repo)
    effective = now + timedelta(hours=1)
    if persisted is not None:
        if persisted > now + timedelta(hours=1):
            effective = now + timedelta(hours=1)
        else:
            elapsed = now - persisted
            if elapsed >= timedelta(hours=STRICT_HOURLY_MAX_RECOVERY_SLOTS):
                whole_hours = int(elapsed.total_seconds() // 3600)
                effective = persisted + timedelta(
                    hours=whole_hours - (STRICT_HOURLY_MAX_RECOVERY_SLOTS - 1)
                )
            else:
                effective = persisted
    write_next_run(job_id, effective, settings_repo=settings_repo)
    return effective


__all__ = [
    "STRICT_HOURLY_GRACE_SECONDS",
    "STRICT_HOURLY_JOB_IDS",
    "STRICT_HOURLY_MAX_RECOVERY_SLOTS",
    "effective_next_run_time",
    "read_next_run",
    "state_key",
    "write_next_run",
]
