"""Attendance rules for the meeting aggregate: check-in, permissions and violations.

Rule functions take the aggregate they operate on and preserve the original
ordering of state changes, version bumps and outbox events, so the
:class:`app.meeting.domain.meeting.Meeting` methods stay thin delegations.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from app.meeting.contracts import (
    MeetingEvaluationOverdueDetectedEvent,
    ParticipantCheckedInEvent,
    ParticipantUnexcusedAbsenceDetectedEvent,
    ParticipantUnexcusedLateDetectedEvent,
)
from app.meeting.domain.meeting_capacity import require_seats_available
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
)
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import EntityNotFoundError

if TYPE_CHECKING:
    from app.meeting.domain.meeting import Meeting
    from app.meeting.domain.participant import MeetingParticipant
    from app.meeting.domain.value_objects import AttendanceFinalizationResult

AttendanceState = tuple[AttendanceStatus, PunctualityStatus, datetime | None]


def require_roster_entry(meeting: Meeting, user_id: int) -> MeetingParticipant:
    """Return the roster entry for ``user_id`` or fail as a missing member."""
    participant = meeting.participant_for(user_id)
    if participant is None:
        raise EntityNotFoundError(
            "Không tìm thấy thành viên trong buổi họp",
            details={"meeting_id": meeting.id or 0, "user_id": user_id},
        )
    return participant


def require_trainee(meeting: Meeting, user_id: int) -> MeetingParticipant:
    """Return the trainee roster entry or fail as a missing trainee."""
    participant = meeting.participant_for(user_id)
    if participant is None or participant.role != ParticipantRole.TRAINEE:
        raise EntityNotFoundError(
            "Không tìm thấy học viên trong buổi họp",
            details={"meeting_id": meeting.id or 0, "user_id": user_id},
        )
    return participant


def cancel_trainee_enrollment(meeting: Meeting, user_id: int) -> None:
    """Drop a trainee from the roster, keeping the aggregate version in step."""
    participant = require_trainee(meeting, user_id)
    meeting.participants = [p for p in meeting.participants if p is not participant]
    meeting.bump_version()


def mark_excused_absence(meeting: Meeting, user_id: int) -> None:
    """Grant an excused absence once, releasing the trainee's seat."""
    participant = require_trainee(meeting, user_id)
    if participant.has_excused_absence:
        return
    participant.has_excused_absence = True
    participant.apply_excused_state(
        meeting,
        has_absence_permission=True,
        late_expected_arrival=participant.excused_late_until,
    )
    meeting.bump_version()


def revoke_excused_absence(meeting: Meeting, user_id: int) -> None:
    """Withdraw an excused absence when the freed seat can be reclaimed."""
    participant = require_trainee(meeting, user_id)
    if not participant.has_excused_absence:
        return
    require_seats_available(
        meeting.available_seats(),
        message="Không thể thu hồi phép vắng vì buổi họp đã hết chỗ",
        details={"meeting_id": meeting.id or 0, "user_id": user_id},
    )
    participant.has_excused_absence = False
    participant.excused_late_until = None
    participant.apply_excused_state(
        meeting,
        has_absence_permission=False,
        late_expected_arrival=None,
    )
    meeting.bump_version()


def set_excused_late_arrival(
    meeting: Meeting, user_id: int, expected_arrival_at: datetime
) -> None:
    """Record the arrival time a late check-in will be excused until."""
    participant = require_trainee(meeting, user_id)
    participant.excused_late_until = ensure_utc(expected_arrival_at)
    meeting.bump_version()


def clear_excused_late_arrival(meeting: Meeting, user_id: int) -> None:
    """Remove an excused late-arrival window when one exists."""
    participant = require_trainee(meeting, user_id)
    if participant.excused_late_until is None:
        return
    participant.excused_late_until = None
    meeting.bump_version()


def check_in(
    meeting: Meeting,
    user_id: int,
    checked_in_at: datetime,
    *,
    method: CheckInMethod = CheckInMethod.FACE,
    idempotency_key: str | None = None,
    image_url: str | None = None,
) -> tuple[MeetingParticipant, bool, str]:
    """Apply one check-in and record the integration event when it lands."""
    participant = require_roster_entry(meeting, user_id)
    success, message, _ = participant.record_check_in(
        meeting=meeting,
        check_in_time=checked_in_at,
        method=method,
        late_expected_arrival=participant.excused_late_until,
        image_url=image_url,
        event_id=idempotency_key,
    )
    if not success:
        return participant, False, message

    meeting.bump_version()
    if meeting.id is not None:
        meeting.record_event(
            checked_in_event(
                meeting_id=meeting.id,
                user_id=user_id,
                checked_in_at=ensure_utc(checked_in_at),
                punctuality_status=participant.punctuality_status,
            )
        )
    return participant, True, message


def check_out(
    meeting: Meeting,
    user_id: int,
    checked_out_at: datetime,
    *,
    idempotency_key: str | None = None,
) -> tuple[MeetingParticipant, bool, str]:
    """Apply one check-out through the participant state machine."""
    participant = require_roster_entry(meeting, user_id)
    success, message = participant.record_check_out(
        check_out_time=checked_out_at, event_id=idempotency_key
    )
    if success:
        meeting.bump_version()
    return participant, success, message


def attendance_state(participant: MeetingParticipant) -> AttendanceState:
    """Snapshot the attendance fields an automatic finalisation can change."""
    return (
        participant.attendance_status,
        participant.punctuality_status,
        participant.check_out_at,
    )


def should_publish_absence(
    result: AttendanceFinalizationResult,
    state_changed: bool,
) -> bool:
    """Whether an automatic finalisation must report an unexcused absence."""
    return result.should_publish_absence and state_changed


def should_publish_late(
    result: AttendanceFinalizationResult,
    state_changed: bool,
    participant: MeetingParticipant,
) -> bool:
    """Whether an automatic finalisation must report an unexcused lateness."""
    return (
        result.should_publish_late
        and state_changed
        and participant.check_in_at is not None
    )


def finalize_participant(
    meeting: Meeting,
    participant: MeetingParticipant,
    occurred_at: datetime | None = None,
) -> AttendanceFinalizationResult:
    """Finalize one participant in place and record outbox events on change."""
    previous = attendance_state(participant)
    result = participant.finalize_attendance(
        meeting=meeting,
        has_absence_permission=participant.has_excused_absence,
        late_expected_arrival=participant.excused_late_until,
    )
    if result.skipped_by_manual_override:
        return result

    state_changed = attendance_state(participant) != previous
    if state_changed:
        meeting.bump_version()
    event_time = occurred_at or meeting.end_time
    if should_publish_absence(result, state_changed):
        meeting.record_unexcused_absence(participant.user_id, event_time)
    elif should_publish_late(result, state_changed, participant):
        meeting.record_unexcused_late(
            participant.user_id,
            event_time,
            meeting.late_minutes(participant),
        )
    return result


def checked_in_event(
    meeting_id: int,
    user_id: int,
    checked_in_at: datetime,
    punctuality_status: PunctualityStatus,
) -> ParticipantCheckedInEvent:
    """Build the event emitted after a successful check-in."""
    return ParticipantCheckedInEvent(
        meeting_id=meeting_id,
        user_id=user_id,
        checked_in_at=ensure_utc(checked_in_at),
        punctuality_status=punctuality_status.value,
    )


def unexcused_absence_event(
    meeting_id: int,
    user_id: int,
    occurred_at: datetime,
) -> ParticipantUnexcusedAbsenceDetectedEvent:
    """Build the event reporting an unexcused absence."""
    return ParticipantUnexcusedAbsenceDetectedEvent(
        meeting_id=meeting_id,
        user_id=user_id,
        occurred_at=ensure_utc(occurred_at),
    )


def unexcused_late_event(
    meeting_id: int,
    user_id: int,
    occurred_at: datetime,
    late_minutes: int,
) -> ParticipantUnexcusedLateDetectedEvent:
    """Build the event reporting an unexcused late arrival."""
    return ParticipantUnexcusedLateDetectedEvent(
        meeting_id=meeting_id,
        user_id=user_id,
        occurred_at=ensure_utc(occurred_at),
        late_minutes=max(0, late_minutes),
    )


def evaluation_overdue_event(
    meeting_id: int,
    user_id: int,
    role: str,
    deadline_at: datetime,
) -> MeetingEvaluationOverdueDetectedEvent:
    """Build the event reporting an evaluation missed its deadline."""
    return MeetingEvaluationOverdueDetectedEvent(
        meeting_id=meeting_id,
        user_id=user_id,
        role=role,
        deadline_at=ensure_utc(deadline_at),
    )


__all__ = [
    "AttendanceState",
    "attendance_state",
    "cancel_trainee_enrollment",
    "check_in",
    "check_out",
    "checked_in_event",
    "clear_excused_late_arrival",
    "evaluation_overdue_event",
    "finalize_participant",
    "mark_excused_absence",
    "require_roster_entry",
    "require_trainee",
    "revoke_excused_absence",
    "set_excused_late_arrival",
    "should_publish_absence",
    "should_publish_late",
    "unexcused_absence_event",
    "unexcused_late_event",
]
