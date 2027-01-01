"""v0.8.10 P5 SLA 跟踪 — 三类时限生成 / 临期提醒 / 逾期告警。

三类规则 (实施计划 P5 C3, owner 裁决 Q3=B):
  - ``vuln_fix``           : 已确认漏洞情报, due = created_at + severity 档位时限
  - ``obligation_deadline``: 画像合规义务, due = profile.updated_at + 义务关键词档位
  - ``advice_due``         : draft 状态建议, due = created_at + advice_type 档位

状态机: active → reminded(临期, 只提醒一次) → overdue(逾期, 按 ref+日 去重告警)
        → closed(对象消失 / 已升格 / 已处置)。
失败语义: 告警与 SSE 均 fail-soft (log 不抛), 主链不被告警链路拖垮。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.exceptions import InvalidParamException
from backend.logging_config import logger
from backend.repository.advice_repo import AdviceRepository
from backend.repository.db import get_connection
from backend.repository.intel_repo import IntelRepository
from backend.repository.workflow_sla_repo import WorkflowSlaRepository

_log = logger.bind(component="workflow_sla")

SEVERITY_HOURS: dict[str, int] = {
    "critical": 24,
    "high": 72,
    "medium": 168,
    "low": 720,
}
DEFAULT_VULN_HOURS = 168

OBLIGATION_RULES: tuple[tuple[tuple[str, ...], int], ...] = (
    (("PCI",), 90),
    (("GDPR", "隐私", "个人信息"), 365),
    (("等保", "MLPS", "网络安全等级保护"), 180),
    (("数据安全法", "数安法"), 180),
)
DEFAULT_OBLIGATION_DAYS = 90

ADVICE_HOURS: dict[str, int] = {
    "emergency": 24,
    "detection": 72,
    "protection": 168,
}
DEFAULT_ADVICE_HOURS = 168

DEFAULT_LEAD_HOURS = 24

SLA_STATUSES: tuple[str, ...] = ("active", "reminded", "overdue", "closed")
SLA_TYPES: tuple[str, ...] = ("vuln_fix", "obligation_deadline", "advice_due")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_ts(raw: Any) -> datetime | None:
    if not raw:
        return None
    text = str(raw).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _loads(raw: Any) -> dict[str, Any]:
    try:
        data = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _loads_list(raw: Any) -> list[Any]:
    try:
        data = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


def _sla_id(tracked_ref: str, sla_type: str) -> str:
    digest = hashlib.sha1(f"{tracked_ref}|{sla_type}".encode()).hexdigest()[:16]
    return f"sla-{digest}"


def _obligation_days(obligation: str) -> int:
    for keywords, days in OBLIGATION_RULES:
        if any(k.lower() in obligation.lower() for k in keywords):
            return days
    return DEFAULT_OBLIGATION_DAYS


class SlaTrackerService:
    """workflow_slas 的生成 / 评估 / 查询 (同步上下文)。"""

    def __init__(
        self,
        *,
        sla_repo: WorkflowSlaRepository | None = None,
        intel_repo: IntelRepository | None = None,
        advice_repo: AdviceRepository | None = None,
    ) -> None:
        self._repo = sla_repo or WorkflowSlaRepository()
        self._intel = intel_repo or IntelRepository()
        self._advice = advice_repo or AdviceRepository()

    # ------------------------------------------------------------------
    # 目标采集
    # ------------------------------------------------------------------
    def _desired_slas(self) -> list[dict[str, Any]]:
        desired: list[dict[str, Any]] = []
        for row in self._intel.list_items(status="confirmed", limit=2000):
            if row["intel_domain"] != "vulnerability":
                continue
            payload = _loads(row["payload"])
            severity = str(payload.get("severity") or "").lower()
            hours = SEVERITY_HOURS.get(severity, DEFAULT_VULN_HOURS)
            base = _parse_ts(row["created_at"])
            if base is None:
                continue
            desired.append(
                {
                    "id": _sla_id(row["id"], "vuln_fix"),
                    "tracked_ref": row["id"],
                    "ref_type": "intel",
                    "sla_type": "vuln_fix",
                    "title": f"漏洞修复: {payload.get('title') or row['id']} ({severity or 'unknown'})",
                    "due_at": _iso(base + timedelta(hours=hours)),
                }
            )
        for row in get_connection().execute(
            "SELECT id, name, compliance_obligations_json, updated_at FROM org_profiles "
            "WHERE status = 'active' ORDER BY created_at ASC"
        ).fetchall():
            base = _parse_ts(row["updated_at"])
            if base is None:
                continue
            for obligation in _loads_list(row["compliance_obligations_json"]):
                if not isinstance(obligation, str) or not obligation.strip():
                    continue
                ref = f"{row['id']}/{obligation}"
                days = _obligation_days(obligation)
                desired.append(
                    {
                        "id": _sla_id(ref, "obligation_deadline"),
                        "tracked_ref": ref,
                        "ref_type": "org_profile",
                        "sla_type": "obligation_deadline",
                        "title": f"{row['name']} 合规期限: {obligation}",
                        "due_at": _iso(base + timedelta(days=days)),
                    }
                )
        for row in self._advice.list_drafts(status="draft", limit=2000):
            hours = ADVICE_HOURS.get(row["advice_type"], DEFAULT_ADVICE_HOURS)
            base = _parse_ts(row["created_at"])
            if base is None:
                continue
            desired.append(
                {
                    "id": _sla_id(row["id"], "advice_due"),
                    "tracked_ref": row["id"],
                    "ref_type": "advice",
                    "sla_type": "advice_due",
                    "title": f"建议响应: {row['advice_type']}",
                    "due_at": _iso(base + timedelta(hours=hours)),
                }
            )
        return desired

    # ------------------------------------------------------------------
    # 同步
    # ------------------------------------------------------------------
    def sync(self, *, now: datetime | None = None) -> dict[str, int]:
        now = now or _utcnow()
        desired = self._desired_slas()
        existing = {
            (r["tracked_ref"], r["sla_type"]): r for r in self._repo.list_slas(limit=10000)
        }
        created = updated = reopened = closed = 0
        for item in desired:
            key = (item["tracked_ref"], item["sla_type"])
            row = existing.pop(key, None)
            if row is None:
                self._repo.insert(item)
                created += 1
                continue
            if row["due_at"] != item["due_at"] or row["title"] != item["title"]:
                self._repo.update_schedule(row["id"], due_at=item["due_at"], title=item["title"])
                updated += 1
            if row["status"] == "closed":
                self._repo.set_status(row["id"], "active")
                reopened += 1
            elif row["status"] == "overdue" and _parse_ts(item["due_at"]) > now:
                self._repo.set_status(row["id"], "active")
        for row in existing.values():
            if row["status"] != "closed":
                self._repo.set_status(row["id"], "closed")
                closed += 1
        return {
            "desired": len(desired),
            "created": created,
            "updated": updated,
            "reopened": reopened,
            "closed": closed,
        }

    # ------------------------------------------------------------------
    # 评估
    # ------------------------------------------------------------------
    def evaluate(self, *, now: datetime | None = None) -> dict[str, int]:
        now = now or _utcnow()
        stats = {"scanned": 0, "overdue": 0, "reminded": 0, "alerts": 0, "sse": 0}
        for row in self._repo.list_slas(limit=10000):
            if row["status"] == "closed":
                continue
            stats["scanned"] += 1
            due = _parse_ts(row["due_at"])
            if due is None:
                continue
            lead = int(_loads(row["remind_policy"]).get("lead_hours") or DEFAULT_LEAD_HOURS)
            if due <= now:
                if row["status"] != "overdue":
                    self._repo.set_status(row["id"], "overdue")
                    stats["overdue"] += 1
                if self._should_alert(row["tracked_ref"], now):
                    self._fire_overdue(row, due, now)
                    stats["alerts"] += 1
            elif (due - now) <= timedelta(hours=lead) and not row["last_reminded_at"]:
                self._repo.mark_reminded(row["id"])
                stats["reminded"] += 1
                if self._publish_reminder(row):
                    stats["sse"] += 1
        return stats

    def _should_alert(self, tracked_ref: str, now: datetime) -> bool:
        """按 ref + 日去重: 24h 内同 ref 已告警则跳过。"""
        key = f"workflow-sla:{tracked_ref}"
        row = get_connection().execute(
            "SELECT 1 FROM observability_alerts WHERE metric = ? AND acked = 0 "
            "AND cooldown_until > ? AND detail LIKE ? LIMIT 1",
            ("workflow.sla_overdue", now.isoformat(), f'%{key}%'),
        ).fetchone()
        return row is None

    def _fire_overdue(self, row: Any, due: datetime, now: datetime) -> None:
        try:
            from backend.services.observability_alert_service import fire_alert_sync

            hours = round((now - due).total_seconds() / 3600.0, 1)
            fire_alert_sync(
                metric="workflow.sla_overdue",
                level="warn",
                value=hours,
                detail={
                    "sla_id": row["id"],
                    "tracked_ref": row["tracked_ref"],
                    "sla_type": row["sla_type"],
                    "title": row["title"],
                    "due_at": row["due_at"],
                    "overdue_hours": hours,
                },
                source="workflow",
                threshold=0.0,
                dedupe_key=f"workflow-sla:{row['tracked_ref']}",
            )
        except Exception as e:
            _log.error(f"overdue alert failed: {e}")

    def _publish_reminder(self, row: Any) -> bool:
        payload = {
            "sla_id": row["id"],
            "tracked_ref": row["tracked_ref"],
            "sla_type": row["sla_type"],
            "title": row["title"],
            "due_at": row["due_at"],
        }
        try:
            from backend.core.events import publish_event

            async def _emit() -> None:
                await publish_event("workflow.sla_reminder", payload)

            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop and loop.is_running():
                loop.create_task(_emit())
            else:
                asyncio.run(_emit())
            return True
        except Exception as e:
            _log.debug(f"reminder publish failed: {e}")
            return False

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------
    def list_slas(
        self, *, status: str | None = None, sla_type: str | None = None, limit: int = 200
    ) -> list[dict[str, Any]]:
        if status and status not in SLA_STATUSES:
            raise InvalidParamException(f"invalid status: {status}")
        if sla_type and sla_type not in SLA_TYPES:
            raise InvalidParamException(f"invalid sla_type: {sla_type}")
        result = []
        for row in self._repo.list_slas(status=status, sla_type=sla_type, limit=limit):
            data = dict(row)
            data["remind_policy"] = _loads(data.get("remind_policy"))
            result.append(data)
        return result

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in self._repo.count_by_status():
            counts[row["status"]] = counts.get(row["status"], 0) + int(row["cnt"])
        return counts


_service: SlaTrackerService | None = None


def get_sla_tracker_service() -> SlaTrackerService:
    global _service
    if _service is None:
        _service = SlaTrackerService()
    return _service
