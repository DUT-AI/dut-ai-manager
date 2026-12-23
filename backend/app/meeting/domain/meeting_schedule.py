"""Schedule, details and evaluation-window rules for the meeting aggregate.

Helpers resolve and validate field values without touching the aggregate; the
one command (`commit_details`) applies the bookkeeping of an update already
applied. :class:`app.meeting.domain.meeting.Meeting` keeps thin delegation
methods so its public API stays unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from app.meeting.contracts import MeetingScheduleUpdatedEvent
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import ValidationDomainError

if TYPE_CHECKING:
    from app.meeting.domain.meeting import Meeting


@dataclass(frozen=True, slots=True)
class MeetingFieldUpdate:
    """Resolved scalar field values produced by a details update."""

    title: str
    content: str | None
    description: str | None
    start_time: datetime
    end_time: datetime
    require_check_in: bool
    enable_evaluation: bool

    def apply_to(self, meeting: Meeting) -> None:
        """Assign the resolved values onto the aggregate."""
        meeting.title = self.title
        meeting.content = self.content
        meeting.description = self.description
        meeting.start_time = self.start_time
        meeting.end_time = self.end_time
        meeting.require_check_in = self.require_check_in
        meeting.enable_evaluation = self.enable_evaluation


def sync_description(
    content: str | None,
    description: str | None,
) -> tuple[str | None, str | None]:
    """Mirror ``content`` and the legacy ``description`` field, return both."""
    if description is not None and content is None:
        return description, description
    if content is not None and description is None:
        return content, content
    return content, description


def validate_schedule(start_time: datetime, end_time: datetime) -> None:
    """Reject a schedule whose end time is not after its start time."""
    if ensure_utc(start_time) >= ensure_utc(end_time):
        raise ValidationDomainError("Thời gian kết thúc phải sau thời gian bắt đầu")


def clean_title(title: str) -> str:
    """Strip and reject an empty meeting title."""
    cleaned = title.strip()
    if not cleaned:
        raise ValidationDomainError("Tên buổi họp không được để trống")
    return cleaned


def resolve_basic_fields(
    meeting: Meeting,
    *,
    title: str | None = None,
    content: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    require_check_in: bool | None = None,
    enable_evaluation: bool | None = None,
) -> MeetingFieldUpdate:
    """Resolve a partial details update without touching the aggregate."""
    return MeetingFieldUpdate(
        title=clean_title(title) if title is not None else meeting.title,
        content=meeting.content if content is None else content,
        description=content if content is not None else meeting.description,
        start_time=(
            ensure_utc(start_time) if start_time is not None else meeting.start_time
        ),
        end_time=ensure_utc(end_time) if end_time is not None else meeting.end_time,
        require_check_in=(
            require_check_in
            if require_check_in is not None
            else meeting.require_check_in
        ),
        enable_evaluation=(
            enable_evaluation
            if enable_evaluation is not None
            else meeting.enable_evaluation
        ),
    )


def resolve_update_content(content: str | None, description: str | None) -> str | None:
    """Map the ``description`` alias onto ``content`` for the update verbs."""
    if content is None and description is not None:
        return description
    return content


def has_schedule_changed(
    old_start: datetime,
    old_end: datetime,
    new_start: datetime,
    new_end: datetime,
) -> bool:
    """Whether either endpoint of the schedule moved."""
    if ensure_utc(new_start) != ensure_utc(old_start):
        return True
    return ensure_utc(new_end) != ensure_utc(old_end)


def commit_details(
    meeting: Meeting,
    *,
    old_start: datetime,
    old_end: datetime,
    updated_by: int | None,
) -> bool:
    """Validate an applied details update and record its schedule event."""
    validate_schedule(meeting.start_time, meeting.end_time)

    if updated_by is not None:
        meeting.updated_by = updated_by

    schedule_changed = has_schedule_changed(
        old_start, old_end, meeting.start_time, meeting.end_time
    )
    meeting.bump_version()
    if schedule_changed and meeting.id is not None:
        meeting.record_event(
            schedule_updated_event(
                meeting_id=meeting.id,
                title=meeting.title,
                start_time=meeting.start_time,
                end_time=meeting.end_time,
            )
        )
    return schedule_changed


def is_ongoing(
    start_time: datetime, end_time: datetime, current_time: datetime
) -> bool:
    """Whether ``current_time`` falls inside the scheduled window."""
    now = ensure_utc(current_time)
    return ensure_utc(start_time) <= now <= ensure_utc(end_time)


def is_finished(end_time: datetime, current_time: datetime) -> bool:
    """Whether the scheduled window has already ended."""
    return ensure_utc(current_time) > ensure_utc(end_time)


def evaluation_deadline(end_time: datetime, enable_evaluation: bool) -> datetime | None:
    """Evaluation deadline = end_time + 24h when evaluation is enabled."""
    if not enable_evaluation:
        return None
    return ensure_utc(end_time) + timedelta(hours=24)


def is_evaluation_open(
    start_time: datetime,
    enable_evaluation: bool,
    current_time: datetime,
) -> tuple[bool, str]:
    """Whether the two-way evaluation gate is open, with a reason message."""
    if not enable_evaluation:
        return False, "Buổi học không kích hoạt tính năng đánh giá 2 chiều."
    if ensure_utc(current_time) < ensure_utc(start_time):
        return False, "Buổi học chưa bắt đầu, chưa thể gửi đánh giá."
    return True, "Cổng đánh giá đang mở."


def is_evaluation_expired(
    end_time: datetime,
    enable_evaluation: bool,
    current_time: datetime,
) -> bool:
    """Whether the evaluation window has already closed."""
    if not enable_evaluation:
        return False
    deadline = evaluation_deadline(
        end_time=end_time, enable_evaluation=enable_evaluation
    )
    return deadline is not None and ensure_utc(current_time) > deadline


def schedule_updated_event(
    meeting_id: int,
    title: str,
    start_time: datetime,
    end_time: datetime,
) -> MeetingScheduleUpdatedEvent:
    """Build the integration event emitted after a schedule change."""
    return MeetingScheduleUpdatedEvent(
        meeting_id=meeting_id,
        title=title,
        start_time=ensure_utc(start_time),
        end_time=ensure_utc(end_time),
    )


__all__ = [
    "MeetingFieldUpdate",
    "clean_title",
    "evaluation_deadline",
    "has_schedule_changed",
    "is_evaluation_expired",
    "is_evaluation_open",
    "is_finished",
    "is_ongoing",
    "resolve_basic_fields",
    "resolve_update_content",
    "schedule_updated_event",
    "sync_description",
    "validate_schedule",
]
