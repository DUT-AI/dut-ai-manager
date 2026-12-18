"""Meeting aggregate root — pure Pydantic domain, no framework imports."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import ClassVar

from pydantic import Field, model_validator

from app.core.config import settings
from app.meeting.contracts import (
    MeetingCreatedEvent,
    MeetingEvaluationOverdueDetectedEvent,
    MeetingScheduleUpdatedEvent,
    ParticipantCheckedInEvent,
    ParticipantUnexcusedAbsenceDetectedEvent,
    ParticipantUnexcusedLateDetectedEvent,
    TraineeEnrolledInMeetingEvent,
)
from app.meeting.domain.attendance_policy import AttendancePolicy
from app.meeting.domain.participant import MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceFinalizationResult,
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
)
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import (
    CapacityExceededError,
    EntityNotFoundError,
    ResourceConflictError,
    ValidationDomainError,
)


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
        if self.description is not None and self.content is None:
            self.content = self.description
        elif self.content is not None and self.description is None:
            self.description = self.content
        if ensure_utc(self.start_time) >= ensure_utc(self.end_time):
            raise ValidationDomainError(
                "Thời gian kết thúc phải sau thời gian bắt đầu"
            )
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
        if not self.enable_evaluation:
            return None
        return ensure_utc(self.end_time) + timedelta(hours=24)

    def is_trainer(self, user_id: int) -> bool:
        return any(p.user_id == user_id for p in self.trainers)

    def is_trainee(self, user_id: int) -> bool:
        return any(p.user_id == user_id for p in self.trainees)

    def is_ongoing(self, current_time: datetime) -> bool:
        now = ensure_utc(current_time)
        return ensure_utc(self.start_time) <= now <= ensure_utc(self.end_time)

    def is_finished(self, current_time: datetime) -> bool:
        return ensure_utc(current_time) > ensure_utc(self.end_time)

    def is_late(self, check_in_time: datetime) -> bool:
        return AttendancePolicy.is_late(self, check_in_time)

    def is_evaluation_open(self, current_time: datetime) -> tuple[bool, str]:
        if not self.enable_evaluation:
            return False, "Buổi học không kích hoạt tính năng đánh giá 2 chiều."
        if ensure_utc(current_time) < ensure_utc(self.start_time):
            return False, "Buổi học chưa bắt đầu, chưa thể gửi đánh giá."
        return True, "Cổng đánh giá đang mở."

    def is_evaluation_expired(self, current_time: datetime) -> bool:
        if not self.enable_evaluation:
            return False
        deadline = self.evaluation_deadline
        return deadline is not None and ensure_utc(current_time) > deadline

    def available_seats(self) -> int:
        """Seats left = max_seats - active trainees without an excused absence."""
        occupied = len(
            [
                participant
                for participant in self.trainees
                if not participant.has_excused_absence
            ]
        )
        return max(0, self.max_seats - occupied)

    def calculate_available_seats(
        self,
        max_seats: int | None = None,
        absence_user_ids: set[int] | None = None,
    ) -> int:
        """Backward-compatible seat calculation used by read projections."""
        limit = self.max_seats if max_seats is None else max_seats
        excused = absence_user_ids or set()
        occupied = len(
            [
                participant
                for participant in self.trainees
                if not participant.has_excused_absence
                and participant.user_id not in excused
            ]
        )
        return max(0, limit - occupied)

    def _participant(self, user_id: int) -> MeetingParticipant | None:
        return next((p for p in self.participants if p.user_id == user_id), None)

    def participant_for(self, user_id: int) -> MeetingParticipant | None:
        """Return the roster entry for ``user_id`` (any role)."""
        return self._participant(user_id)

    def get_participant(self, user_id: int) -> MeetingParticipant | None:
        """Backward-compatible alias for :meth:`participant_for`."""
        return self._participant(user_id)

    def _require_trainee(self, user_id: int) -> MeetingParticipant:
        participant = self._participant(user_id)
        if participant is None or participant.role != ParticipantRole.TRAINEE:
            raise EntityNotFoundError(
                "Không tìm thấy học viên trong buổi họp",
                details={"meeting_id": self.id or 0, "user_id": user_id},
            )
        return participant

    def assign_participants(
        self,
        *,
        trainer_ids: list[int] | None = None,
        trainee_ids: list[int] | None = None,
    ) -> None:
        """Replace the roster during meeting creation/update (trainer wins duplicates)."""
        trainers = {int(uid) for uid in (trainer_ids or []) if int(uid) > 0}
        trainees = {
            int(uid)
            for uid in (trainee_ids or [])
            if int(uid) > 0 and int(uid) not in trainers
        }
        if len(trainees) > self.max_seats:
            raise CapacityExceededError(
                "Số học viên vượt quá sức chứa của buổi họp",
                details={"max_seats": self.max_seats, "requested": len(trainees)},
            )

        existing = {p.user_id: p for p in self.participants}
        new_participants: list[MeetingParticipant] = []
        for user_id in sorted(trainers):
            participant = existing.get(user_id) or MeetingParticipant(user_id=user_id)
            participant.role = ParticipantRole.TRAINER
            new_participants.append(participant)
        for user_id in sorted(trainees):
            participant = existing.get(user_id) or MeetingParticipant(user_id=user_id)
            participant.role = ParticipantRole.TRAINEE
            new_participants.append(participant)

        self.participants = new_participants

    def add_participant(
        self, user_id: int, role: ParticipantRole = ParticipantRole.TRAINEE
    ) -> MeetingParticipant:
        participant = MeetingParticipant(user_id=user_id, role=role)
        if self.id is not None:
            participant.meeting_id = self.id
        self.participants.append(participant)
        return participant

    def enroll_trainee(
        self, user_id: int, source: str = "SELF"
    ) -> MeetingParticipant:
        """Enroll one trainee, enforcing duplicate and capacity rules."""
        if user_id <= 0:
            raise ValidationDomainError(
                "Mã học viên không hợp lệ", details={"user_id": user_id}
            )

        existing = self._participant(user_id)
        if existing is not None:
            if existing.role == ParticipantRole.TRAINEE:
                raise ResourceConflictError(
                    "Học viên đã được ghi danh vào buổi họp này",
                    details={"meeting_id": self.id or 0, "user_id": user_id},
                )
            raise ResourceConflictError(
                "Người dùng đã là Trainer của buổi họp này",
                details={"meeting_id": self.id or 0, "user_id": user_id},
            )

        if self.available_seats() <= 0:
            raise CapacityExceededError(
                "Buổi họp đã hết chỗ",
                details={"meeting_id": self.id or 0, "max_seats": self.max_seats},
            )

        participant = self.add_participant(user_id, ParticipantRole.TRAINEE)
        if self.id is not None:
            participant.meeting_id = self.id
        self.bump_version()
        if self.id is not None:
            self.record_event(
                TraineeEnrolledInMeetingEvent(
                    meeting_id=self.id, user_id=user_id, source=source
                )
            )
        return participant

    def cancel_trainee_enrollment(self, user_id: int) -> None:
        participant = self._require_trainee(user_id)
        self.participants = [p for p in self.participants if p is not participant]
        self.bump_version()

    def mark_excused_absence(self, user_id: int) -> None:
        participant = self._require_trainee(user_id)
        if participant.has_excused_absence:
            return
        participant.has_excused_absence = True
        self.bump_version()

    def revoke_excused_absence(self, user_id: int) -> None:
        participant = self._require_trainee(user_id)
        if not participant.has_excused_absence:
            return
        if self.available_seats() <= 0:
            raise CapacityExceededError(
                "Không thể thu hồi phép vắng vì buổi họp đã hết chỗ",
                details={"meeting_id": self.id or 0, "user_id": user_id},
            )
        participant.has_excused_absence = False
        participant.excused_late_until = None
        self.bump_version()

    def set_excused_late_arrival(
        self, user_id: int, expected_arrival_at: datetime
    ) -> None:
        participant = self._require_trainee(user_id)
        participant.excused_late_until = ensure_utc(expected_arrival_at)
        self.bump_version()

    def clear_excused_late_arrival(self, user_id: int) -> None:
        participant = self._require_trainee(user_id)
        if participant.excused_late_until is None:
            return
        participant.excused_late_until = None
        self.bump_version()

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
        participant = self._participant(user_id)
        if participant is None:
            raise EntityNotFoundError(
                "Không tìm thấy thành viên trong buổi họp",
                details={"meeting_id": self.id or 0, "user_id": user_id},
            )

        success, message, _ = participant.record_check_in(
            meeting=self,
            check_in_time=checked_in_at,
            method=method,
            late_expected_arrival=participant.excused_late_until,
            image_url=image_url,
            event_id=idempotency_key,
        )
        if not success:
            return participant, False, message

        self.bump_version()
        if self.id is not None:
            self.record_event(
                ParticipantCheckedInEvent(
                    meeting_id=self.id,
                    user_id=user_id,
                    checked_in_at=ensure_utc(checked_in_at),
                    punctuality_status=participant.punctuality_status.value,
                )
            )
        return participant, True, message

    def check_out(
        self,
        user_id: int,
        checked_out_at: datetime,
        *,
        idempotency_key: str | None = None,
    ) -> tuple[MeetingParticipant, bool, str]:
        participant = self._participant(user_id)
        if participant is None:
            raise EntityNotFoundError(
                "Không tìm thấy thành viên trong buổi họp",
                details={"meeting_id": self.id or 0, "user_id": user_id},
            )
        success, message = participant.record_check_out(
            check_out_time=checked_out_at, event_id=idempotency_key
        )
        if success:
            self.bump_version()
        return participant, success, message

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
        old_start = ensure_utc(self.start_time)
        old_end = ensure_utc(self.end_time)

        self._apply_basic_fields(
            title=title,
            content=content,
            start_time=start_time,
            end_time=end_time,
            require_check_in=require_check_in,
            enable_evaluation=enable_evaluation,
        )
        if trainer_ids is not None or trainee_ids is not None:
            self.assign_participants(
                trainer_ids=(
                    trainer_ids
                    if trainer_ids is not None
                    else [p.user_id for p in self.trainers]
                ),
                trainee_ids=(
                    trainee_ids
                    if trainee_ids is not None
                    else [p.user_id for p in self.trainees]
                ),
            )

        if ensure_utc(self.start_time) >= ensure_utc(self.end_time):
            raise ValidationDomainError(
                "Thời gian kết thúc phải sau thời gian bắt đầu"
            )

        if updated_by is not None:
            self.updated_by = updated_by

        schedule_changed = (
            ensure_utc(self.start_time) != old_start
            or ensure_utc(self.end_time) != old_end
        )
        self.bump_version()
        if schedule_changed and self.id is not None:
            self.record_event(
                MeetingScheduleUpdatedEvent(
                    meeting_id=self.id,
                    title=self.title,
                    start_time=ensure_utc(self.start_time),
                    end_time=ensure_utc(self.end_time),
                )
            )
        return schedule_changed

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
        if title is not None:
            cleaned = title.strip()
            if not cleaned:
                raise ValidationDomainError("Tên buổi họp không được để trống")
            self.title = cleaned
        if content is not None:
            self.content = content
            self.description = content
        if start_time is not None:
            self.start_time = ensure_utc(start_time)
        if end_time is not None:
            self.end_time = ensure_utc(end_time)
        if require_check_in is not None:
            self.require_check_in = require_check_in
        if enable_evaluation is not None:
            self.enable_evaluation = enable_evaluation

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
        if content is None and description is not None:
            content = description
        if location is not None:
            self.location = location
        return self.update_details(
            title=title,
            content=content,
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
            ParticipantUnexcusedAbsenceDetectedEvent(
                meeting_id=self.id,
                user_id=user_id,
                occurred_at=ensure_utc(occurred_at),
            )
        )

    def record_unexcused_late(
        self, user_id: int, occurred_at: datetime, late_minutes: int
    ) -> None:
        if self.id is None:
            return
        self.record_event(
            ParticipantUnexcusedLateDetectedEvent(
                meeting_id=self.id,
                user_id=user_id,
                occurred_at=ensure_utc(occurred_at),
                late_minutes=max(0, late_minutes),
            )
        )

    def finalize_participant(
        self,
        participant: MeetingParticipant,
        *,
        occurred_at: datetime | None = None,
    ) -> AttendanceFinalizationResult:
        """Finalize one participant in place and record outbox events on change."""
        previous = (
            participant.attendance_status,
            participant.punctuality_status,
            participant.check_out_at,
        )
        result = participant.finalize_attendance(
            meeting=self,
            has_absence_permission=participant.has_excused_absence,
            late_expected_arrival=participant.excused_late_until,
        )
        if result.skipped_by_manual_override:
            return result
        current = (
            participant.attendance_status,
            participant.punctuality_status,
            participant.check_out_at,
        )
        if previous != current:
            self.bump_version()
        event_time = occurred_at or self.end_time
        if result.should_publish_absence and previous != current:
            self.record_unexcused_absence(participant.user_id, event_time)
        elif (
            result.should_publish_late
            and previous != current
            and participant.check_in_at is not None
        ):
            self.record_unexcused_late(
                participant.user_id,
                event_time,
                self.late_minutes(participant),
            )
        return result

    def record_evaluation_overdue(
        self, user_id: int, role: str, deadline_at: datetime
    ) -> None:
        if self.id is None:
            return
        self.record_event(
            MeetingEvaluationOverdueDetectedEvent(
                meeting_id=self.id,
                user_id=user_id,
                role=role,
                deadline_at=ensure_utc(deadline_at),
            )
        )

    def late_minutes(self, participant: MeetingParticipant) -> int:
        if participant.check_in_at is None:
            return 0
        delta = ensure_utc(participant.check_in_at) - ensure_utc(self.start_time)
        return max(0, int(delta.total_seconds() // 60))

    def is_joined(self, participant: MeetingParticipant) -> bool:
        return participant.attendance_status in (
            AttendanceStatus.CHECKED_IN,
            AttendanceStatus.CHECKED_OUT,
        )

    def excused_absence_user_ids(self) -> set[int]:
        return {
            p.user_id for p in self.participants if p.has_excused_absence
        }

    def has_excused_late(self, user_id: int) -> bool:
        participant = self._participant(user_id)
        return participant is not None and participant.excused_late_until is not None

    def punctuality_for(self, user_id: int) -> PunctualityStatus | None:
        participant = self._participant(user_id)
        return participant.punctuality_status if participant is not None else None


Meeting.model_rebuild()

__all__ = ["Meeting"]
