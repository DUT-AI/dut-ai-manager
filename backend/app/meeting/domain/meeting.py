"""Meeting aggregate root — pure Pydantic domain, no framework imports."""

from __future__ import annotations

from datetime import datetime
from typing import ClassVar

from pydantic import Field, model_validator

from app.core.config import settings
from app.meeting.contracts import MeetingCreatedEvent
from app.meeting.domain import attendance_rules, meeting_capacity, meeting_schedule
from app.meeting.domain.attendance_policy import AttendancePolicy
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceFinalizationResult,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
)
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import ValidationDomainError


class Meeting(AggregateRoot[int]):
    """Meeting / class session aggregate owning its roster and seat capacity.

    ``max_seats`` is a per-meeting capacity ceiling. The physical lab capacity is
    still governed by ``settings.MAX_SEATS``; the field exists so a meeting can be
    constrained further without a schema change (the legacy schema never stored a
    per-meeting seat column).
    """

    LATE_GRACE_MINUTES: ClassVar[int] = AttendancePolicy.LATE_GRACE_MINUTES

    title: str
    content: str | None = None
    description: str | None = None
    location: str | None = None
    start_time: datetime
    end_time: datetime
    require_check_in: bool = True
    enable_evaluation: bool = False
    max_seats: int = Field(default_factory=lambda: settings.MAX_SEATS)
    participants: list[MeetingParticipant] = Field(default_factory=list)
    created_by: int | None = None
    updated_by: int | None = None

    @model_validator(mode="after")
    def _sync_description_and_validate_schedule(self) -> Meeting:
        self.content, self.description = meeting_schedule.sync_description(
            self.content, self.description
        )
        meeting_schedule.validate_schedule(self.start_time, self.end_time)
        return self

    @property
    def trainers(self) -> list[MeetingParticipant]:
        return [p for p in self.participants if p.role == ParticipantRole.TRAINER]

    @property
    def trainees(self) -> list[MeetingParticipant]:
        return [p for p in self.participants if p.role == ParticipantRole.TRAINEE]

    @property
    def evaluation_deadline(self) -> datetime | None:
        """Evaluation deadline = end_time + 24h when evaluation is enabled."""
        return meeting_schedule.evaluation_deadline(
            self.end_time, self.enable_evaluation
        )

    def is_trainer(self, user_id: int) -> bool:
        return any(p.user_id == user_id for p in self.trainers)

    def is_trainee(self, user_id: int) -> bool:
        return any(p.user_id == user_id for p in self.trainees)

    def is_ongoing(self, current_time: datetime) -> bool:
        return meeting_schedule.is_ongoing(self.start_time, self.end_time, current_time)

    def is_finished(self, current_time: datetime) -> bool:
        return meeting_schedule.is_finished(self.end_time, current_time)

    def is_late(self, check_in_time: datetime) -> bool:
        return AttendancePolicy.is_late(self, check_in_time)

    def is_evaluation_open(self, current_time: datetime) -> tuple[bool, str]:
        return meeting_schedule.is_evaluation_open(
            self.start_time, self.enable_evaluation, current_time
        )

    def is_evaluation_expired(self, current_time: datetime) -> bool:
        return meeting_schedule.is_evaluation_expired(
            self.end_time, self.enable_evaluation, current_time
        )

    def available_seats(self) -> int:
        """Seats left = max_seats - active trainees without an excused absence."""
        return meeting_capacity.available_seats(self.trainees, self.max_seats)

    def calculate_available_seats(
        self,
        max_seats: int | None = None,
        absence_user_ids: set[int] | None = None,
    ) -> int:
        """Backward-compatible seat calculation used by read projections."""
        limit = self.max_seats if max_seats is None else max_seats
        return meeting_capacity.calculate_available_seats(
            self.trainees, limit, absence_user_ids
        )

    def _participant(self, user_id: int) -> MeetingParticipant | None:
        return next((p for p in self.participants if p.user_id == user_id), None)

    def participant_for(self, user_id: int) -> MeetingParticipant | None:
        """Return the roster entry for ``user_id`` (any role)."""
        return self._participant(user_id)

    def get_participant(self, user_id: int) -> MeetingParticipant | None:
        """Backward-compatible alias for :meth:`participant_for`."""
        return self._participant(user_id)

    def _require_trainee(self, user_id: int) -> MeetingParticipant:
        return attendance_rules.require_trainee(self, user_id)

    def assign_participants(
        self,
        *,
        trainer_ids: list[int] | None = None,
        trainee_ids: list[int] | None = None,
    ) -> None:
        """Replace the roster during meeting creation/update (trainer wins duplicates)."""
        self.participants = meeting_capacity.resolve_roster(
            trainer_ids,
            trainee_ids,
            existing={p.user_id: p for p in self.participants},
            max_seats=self.max_seats,
        )

    def add_participant(
        self, user_id: int, role: ParticipantRole = ParticipantRole.TRAINEE
    ) -> MeetingParticipant:
        return meeting_capacity.add_participant(self, user_id, role)

    def enroll_trainee(self, user_id: int, source: str = "SELF") -> MeetingParticipant:
        """Enroll one trainee, enforcing duplicate and capacity rules."""
        return meeting_capacity.enroll_trainee(self, user_id, source)

    def cancel_trainee_enrollment(self, user_id: int) -> None:
        attendance_rules.cancel_trainee_enrollment(self, user_id)

    def mark_excused_absence(self, user_id: int) -> None:
        attendance_rules.mark_excused_absence(self, user_id)

    def revoke_excused_absence(self, user_id: int) -> None:
        attendance_rules.revoke_excused_absence(self, user_id)

    def set_excused_late_arrival(
        self, user_id: int, expected_arrival_at: datetime
    ) -> None:
        attendance_rules.set_excused_late_arrival(self, user_id, expected_arrival_at)

    def clear_excused_late_arrival(self, user_id: int) -> None:
        attendance_rules.clear_excused_late_arrival(self, user_id)

    def check_in(
        self,
        user_id: int,
        checked_in_at: datetime,
        *,
        method: CheckInMethod = CheckInMethod.FACE,
        idempotency_key: str | None = None,
        image_url: str | None = None,
    ) -> tuple[MeetingParticipant, bool, str]:
        """Delegate to the participant entity and emit the integration event."""
        return attendance_rules.check_in(
            self,
            user_id,
            checked_in_at,
            method=method,
            idempotency_key=idempotency_key,
            image_url=image_url,
        )

    def check_out(
        self,
        user_id: int,
        checked_out_at: datetime,
        *,
        idempotency_key: str | None = None,
    ) -> tuple[MeetingParticipant, bool, str]:
        return attendance_rules.check_out(
            self, user_id, checked_out_at, idempotency_key=idempotency_key
        )

    def update_details(
        self,
        *,
        title: str | None = None,
        content: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        require_check_in: bool | None = None,
        enable_evaluation: bool | None = None,
        trainer_ids: list[int] | None = None,
        trainee_ids: list[int] | None = None,
        updated_by: int | None = None,
    ) -> bool:
        """Update mutable meeting fields; return whether the schedule changed."""
        old_start, old_end = self.start_time, self.end_time

        self._apply_basic_fields(
            title=title,
            content=content,
            start_time=start_time,
            end_time=end_time,
            require_check_in=require_check_in,
            enable_evaluation=enable_evaluation,
        )
        if trainer_ids is not None or trainee_ids is not None:
            meeting_capacity.update_roster(self, trainer_ids, trainee_ids)

        return meeting_schedule.commit_details(
            self, old_start=old_start, old_end=old_end, updated_by=updated_by
        )

    def _apply_basic_fields(
        self,
        *,
        title: str | None,
        content: str | None,
        start_time: datetime | None,
        end_time: datetime | None,
        require_check_in: bool | None,
        enable_evaluation: bool | None,
    ) -> None:
        meeting_schedule.resolve_basic_fields(
            self,
            title=title,
            content=content,
            start_time=start_time,
            end_time=end_time,
            require_check_in=require_check_in,
            enable_evaluation=enable_evaluation,
        ).apply_to(self)

    def update_schedule(
        self,
        *,
        title: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        content: str | None = None,
        description: str | None = None,
        location: str | None = None,
        require_check_in: bool | None = None,
        enable_evaluation: bool | None = None,
        trainer_ids: list[int] | None = None,
        trainee_ids: list[int] | None = None,
        updated_by: int | None = None,
    ) -> bool:
        """Phase 4 verb for :meth:`update_details` (returns schedule_changed)."""
        if location is not None:
            self.location = location
        return self.update_details(
            title=title,
            content=meeting_schedule.resolve_update_content(content, description),
            start_time=start_time,
            end_time=end_time,
            require_check_in=require_check_in,
            enable_evaluation=enable_evaluation,
            trainer_ids=trainer_ids,
            trainee_ids=trainee_ids,
            updated_by=updated_by,
        )

    def record_created_event(self, participant_ids: list[int]) -> None:
        if self.id is None:
            raise ValidationDomainError("Buổi họp phải có ID trước khi phát sự kiện")
        self.record_event(
            MeetingCreatedEvent(
                meeting_id=self.id,
                title=self.title,
                start_time=ensure_utc(self.start_time),
                end_time=ensure_utc(self.end_time),
                participant_ids=tuple(sorted(set(participant_ids))),
            )
        )

    def record_unexcused_absence(self, user_id: int, occurred_at: datetime) -> None:
        if self.id is None:
            return
        self.record_event(
            attendance_rules.unexcused_absence_event(self.id, user_id, occurred_at)
        )

    def record_unexcused_late(
        self, user_id: int, occurred_at: datetime, late_minutes: int
    ) -> None:
        if self.id is None:
            return
        self.record_event(
            attendance_rules.unexcused_late_event(
                self.id, user_id, occurred_at, late_minutes
            )
        )

    def record_evaluation_overdue(
        self, user_id: int, role: str, deadline_at: datetime
    ) -> None:
        if self.id is None:
            return
        self.record_event(
            attendance_rules.evaluation_overdue_event(
                self.id, user_id, role, deadline_at
            )
        )

    def finalize_participant(
        self,
        participant: MeetingParticipant,
        *,
        occurred_at: datetime | None = None,
    ) -> AttendanceFinalizationResult:
        """Finalize one participant in place and record outbox events on change."""
        return attendance_rules.finalize_participant(self, participant, occurred_at)

    def late_minutes(self, participant: MeetingParticipant) -> int:
        return meeting_capacity.late_minutes(self.start_time, participant.check_in_at)

    def is_joined(self, participant: MeetingParticipant) -> bool:
        return meeting_capacity.is_joined(participant)

    def excused_absence_user_ids(self) -> set[int]:
        return meeting_capacity.excused_absence_user_ids(self.participants)

    def has_excused_late(self, user_id: int) -> bool:
        return meeting_capacity.has_excused_late(self._participant(user_id))

    def punctuality_for(self, user_id: int) -> PunctualityStatus | None:
        return meeting_capacity.punctuality_for(self._participant(user_id))


Meeting.model_rebuild()

__all__ = ["Meeting"]
