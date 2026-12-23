"""Seat-capacity, roster and punctuality rules for the meeting aggregate.

Pure helpers resolve seat counts, roster ids and lateness from the values they
are given; the enrolment commands take the meeting they operate on. Either way
:class:`app.meeting.domain.meeting.Meeting` keeps thin delegation methods so its
public API stays unchanged.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import TYPE_CHECKING

from app.meeting.contracts import TraineeEnrolledInMeetingEvent
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    ParticipantRole,
    PunctualityStatus,
)
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import (
    CapacityExceededError,
    ResourceConflictError,
    ValidationDomainError,
)

if TYPE_CHECKING:
    from app.meeting.domain.meeting import Meeting


def occupied_seats(trainees: Iterable[MeetingParticipant]) -> int:
    """Seats held by trainees — an excused absence releases the seat."""
    return len([p for p in trainees if not p.has_excused_absence])


def available_seats(trainees: Iterable[MeetingParticipant], max_seats: int) -> int:
    """Seats left = ``max_seats`` - active trainees without an excused absence."""
    return max(0, max_seats - occupied_seats(trainees))


def calculate_available_seats(
    trainees: Iterable[MeetingParticipant],
    max_seats: int,
    absence_user_ids: set[int] | None = None,
) -> int:
    """Backward-compatible seat calculation used by read projections."""
    excused = absence_user_ids or set()
    occupied = len(
        [p for p in trainees if not p.has_excused_absence and p.user_id not in excused]
    )
    return max(0, max_seats - occupied)


def require_seats_available(
    available: int,
    *,
    message: str,
    details: dict[str, int],
) -> None:
    """Reject the caller when the meeting has no seat left."""
    if available <= 0:
        raise CapacityExceededError(message, details=details)


def require_trainee_enrolment(
    existing: MeetingParticipant | None,
    *,
    meeting_id: int,
    user_id: int,
) -> None:
    """Reject an enrolment that duplicates an existing roster entry."""
    if existing is None:
        return
    if existing.role == ParticipantRole.TRAINEE:
        raise ResourceConflictError(
            "Học viên đã được ghi danh vào buổi họp này",
            details={"meeting_id": meeting_id, "user_id": user_id},
        )
    raise ResourceConflictError(
        "Người dùng đã là Trainer của buổi họp này",
        details={"meeting_id": meeting_id, "user_id": user_id},
    )


def resolve_roster(
    trainer_ids: list[int] | None,
    trainee_ids: list[int] | None,
    *,
    existing: Mapping[int, MeetingParticipant],
    max_seats: int,
) -> list[MeetingParticipant]:
    """Resolve the roster for a meeting creation/update.

    Positive ids only, trainers win duplicates, the seat ceiling is enforced and
    already known participant entities are reused so their attendance state
    survives the roster replacement.
    """
    trainers = {int(uid) for uid in (trainer_ids or []) if int(uid) > 0}
    trainees = {
        int(uid)
        for uid in (trainee_ids or [])
        if int(uid) > 0 and int(uid) not in trainers
    }
    if len(trainees) > max_seats:
        raise CapacityExceededError(
            "Số học viên vượt quá sức chứa của buổi họp",
            details={"max_seats": max_seats, "requested": len(trainees)},
        )

    roster: list[MeetingParticipant] = []
    for user_id in sorted(trainers):
        participant = existing.get(user_id) or MeetingParticipant(user_id=user_id)
        participant.role = ParticipantRole.TRAINER
        roster.append(participant)
    for user_id in sorted(trainees):
        participant = existing.get(user_id) or MeetingParticipant(user_id=user_id)
        participant.role = ParticipantRole.TRAINEE
        roster.append(participant)
    return roster


def update_roster(
    meeting: Meeting,
    trainer_ids: list[int] | None,
    trainee_ids: list[int] | None,
) -> None:
    """Replace the roster, preserving the side that was not submitted."""
    trainers = (
        trainer_ids
        if trainer_ids is not None
        else [
            p.user_id for p in meeting.participants if p.role == ParticipantRole.TRAINER
        ]
    )
    trainees = (
        trainee_ids
        if trainee_ids is not None
        else [
            p.user_id for p in meeting.participants if p.role == ParticipantRole.TRAINEE
        ]
    )
    meeting.assign_participants(trainer_ids=trainers, trainee_ids=trainees)


def add_participant(
    meeting: Meeting,
    user_id: int,
    role: ParticipantRole = ParticipantRole.TRAINEE,
) -> MeetingParticipant:
    """Append a roster entry, stamping the meeting id once the meeting is saved."""
    participant = MeetingParticipant(user_id=user_id, role=role)
    if meeting.id is not None:
        participant.meeting_id = meeting.id
    meeting.participants.append(participant)
    return participant


def enroll_trainee(
    meeting: Meeting,
    user_id: int,
    source: str = "SELF",
) -> MeetingParticipant:
    """Enroll one trainee, enforcing duplicate and capacity rules."""
    if user_id <= 0:
        raise ValidationDomainError(
            "Mã học viên không hợp lệ", details={"user_id": user_id}
        )

    require_trainee_enrolment(
        meeting.participant_for(user_id), meeting_id=meeting.id or 0, user_id=user_id
    )
    require_seats_available(
        meeting.available_seats(),
        message="Buổi họp đã hết chỗ",
        details={"meeting_id": meeting.id or 0, "max_seats": meeting.max_seats},
    )

    participant = add_participant(meeting, user_id, ParticipantRole.TRAINEE)
    if meeting.id is not None:
        participant.meeting_id = meeting.id
    meeting.bump_version()
    if meeting.id is not None:
        meeting.record_event(
            TraineeEnrolledInMeetingEvent(
                meeting_id=meeting.id, user_id=user_id, source=source
            )
        )
    return participant


def late_minutes(start_time: datetime, check_in_at: datetime | None) -> int:
    """Whole minutes between the meeting start and a participant check-in."""
    if check_in_at is None:
        return 0
    delta = ensure_utc(check_in_at) - ensure_utc(start_time)
    return max(0, int(delta.total_seconds() // 60))


def excused_absence_user_ids(participants: Iterable[MeetingParticipant]) -> set[int]:
    """User ids on the roster holding an excused absence."""
    return {p.user_id for p in participants if p.has_excused_absence}


def has_excused_late(participant: MeetingParticipant | None) -> bool:
    """Whether a roster entry carries an excused late-arrival window."""
    return participant is not None and participant.excused_late_until is not None


def is_joined(participant: MeetingParticipant) -> bool:
    """Whether a participant physically checked in (or out)."""
    return participant.attendance_status in (
        AttendanceStatus.CHECKED_IN,
        AttendanceStatus.CHECKED_OUT,
    )


def punctuality_for(
    participant: MeetingParticipant | None,
) -> PunctualityStatus | None:
    """Punctuality of a roster entry, or ``None`` when there is no entry."""
    return participant.punctuality_status if participant is not None else None


__all__ = [
    "add_participant",
    "available_seats",
    "calculate_available_seats",
    "enroll_trainee",
    "excused_absence_user_ids",
    "has_excused_late",
    "is_joined",
    "late_minutes",
    "occupied_seats",
    "punctuality_for",
    "require_seats_available",
    "require_trainee_enrolment",
    "resolve_roster",
    "update_roster",
]
