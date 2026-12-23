"""Vietnam-timezone month/year projection for monthly statistics."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from app.shared.domain.datetime_types import ensure_utc

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def stats_period(occurred_at: datetime) -> tuple[int, int]:
    """Return ``(year, month)`` of a UTC timestamp in Asia/Ho_Chi_Minh."""
    local = ensure_utc(occurred_at).astimezone(_VN_TZ)
    return local.year, local.month


__all__ = ["stats_period"]
