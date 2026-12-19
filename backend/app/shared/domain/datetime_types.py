"""
Unified Datetime Types & Parsers for Enterprise UTC Architecture.

Provides Pydantic types that auto-detect client datetime input:
- Naive strings (e.g. 'YYYY-MM-DDTHH:mm:ss') are interpreted as Vietnam time (Asia/Ho_Chi_Minh)
  and normalized to UTC aware.
- Aware strings (with 'Z' or '+HH:MM' offset) are converted directly to UTC aware.
"""

from datetime import UTC, date, datetime, time
from typing import Annotated, Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from pydantic import AfterValidator, BeforeValidator, PlainSerializer

DEFAULT_TIMEZONE = "Asia/Ho_Chi_Minh"
VN_TZ = ZoneInfo(DEFAULT_TIMEZONE)


def validate_iana_timezone(value: str) -> str:
    """Validate that a string is a valid IANA time zone identifier."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Timezone must not be empty")
    if cleaned not in available_timezones():
        raise ValueError(f"Invalid IANA timezone: {value}")
    try:
        ZoneInfo(cleaned)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Invalid IANA timezone: {value}") from exc
    return cleaned


IanaTimezone = Annotated[str, AfterValidator(validate_iana_timezone)]


def parse_to_utc_for_timezone(val: Any, user_timezone: str) -> datetime | None:
    """Normalize client datetime input into UTC using the specified IANA timezone for naive values."""
    if val is None:
        return None

    target_tz = ZoneInfo(validate_iana_timezone(user_timezone))

    if isinstance(val, str):
        val = val.strip()
        if not val:
            return None

        clean_val = val.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(clean_val)
        except ValueError:
            candidates = (
                val,
                val.replace("/", "-"),
                val.replace(" ", "T"),
                val.replace("/", "-").replace(" ", "T"),
            )
            for candidate in candidates:
                try:
                    dt = datetime.fromisoformat(candidate)
                    break
                except ValueError:
                    continue
            else:
                raise ValueError(f"Invalid datetime format: {val}")

    elif isinstance(val, datetime):
        dt = val
    elif isinstance(val, date):
        dt = datetime.combine(val, time.min)
    else:
        raise ValueError(f"Cannot parse value of type {type(val)} to datetime")

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=target_tz)

    return dt.astimezone(UTC)


def parse_to_utc(val: Any) -> datetime | None:
    """Normalize any client datetime representation into a timezone-aware UTC datetime."""
    return parse_to_utc_for_timezone(val, DEFAULT_TIMEZONE)


def serialize_to_iso(val: datetime | None) -> str | None:
    """Serialize UTC datetime to ISO 8601 string."""
    if val is None:
        return None
    return val.isoformat()


# Alias for explicit use in use cases
parse_datetime_to_utc = parse_to_utc
VIETNAM_TZ = VN_TZ


def to_user_time(dt: datetime, user_timezone: str) -> datetime:
    """Convert UTC-aware (or naive treated as UTC) datetime to the user's IANA timezone."""
    target_tz = ZoneInfo(validate_iana_timezone(user_timezone))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(target_tz)


def format_user_time_with_offset(
    dt: datetime,
    user_timezone: str,
    time_fmt: str = "%H:%M",
) -> str:
    """Format a datetime in the user's IANA timezone with an explicit UTC offset label."""
    local_dt = to_user_time(dt, user_timezone)
    offset = local_dt.utcoffset()
    if offset is None:
        return f"{local_dt.strftime(time_fmt)} UTC"

    total_seconds = int(offset.total_seconds())
    sign = "+" if total_seconds >= 0 else "-"
    abs_seconds = abs(total_seconds)
    hours, remainder = divmod(abs_seconds, 3600)
    minutes = remainder // 60

    offset_label = (
        f"UTC{sign}{hours}" if minutes == 0 else f"UTC{sign}{hours}:{minutes:02d}"
    )
    return f"{local_dt.strftime(time_fmt)} {offset_label}"


def to_vietnam_time(dt: datetime) -> datetime:
    """Convert UTC aware or naive datetime to Vietnam timezone aware datetime."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=VN_TZ)
    return dt.astimezone(VN_TZ)


def ensure_utc(dt: datetime) -> datetime:
    """Ensure datetime is UTC timezone-aware. Naive is treated as Asia/Ho_Chi_Minh."""
    if dt.tzinfo is not None:
        return dt.astimezone(UTC)
    return dt.replace(tzinfo=VN_TZ).astimezone(UTC)


# Ingestion type for request DTOs
UtcDateTime = Annotated[datetime, BeforeValidator(parse_to_utc)]

# Optional response serializer
IsoDateTime = Annotated[
    datetime | None, PlainSerializer(serialize_to_iso, return_type=str | None)
]
