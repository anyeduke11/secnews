"""Shared UTC timestamp helper.

Single source for the ISO-8601 UTC ''now'' string that was previously
duplicated as a private ``_now_iso`` in 33 modules (services / repository /
api / scheduler / domain).  Consolidating them removes copy-paste drift and
gives one place to change the timestamp format.

Callers keep the ``_now_iso`` name locally via ``from backend.utils.time
import now_iso as _now_iso`` so existing call sites and monkeypatch targets
still resolve.
"""
from __future__ import annotations

from datetime import datetime, timezone


def now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


__all__ = ["now_iso"]
