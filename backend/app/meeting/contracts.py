"""Public contract for the ``meeting`` module (Tier 4 — depends_on: ["user", "team"])."""

from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.core.principal import AuthPrincipal
from app.shared.domain.events import IntegrationEvent


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class MeetingSummaryDto(_FrozenDto):
    id: int
    title: str
    start_time: datetime
    end_time: datetime
    max_seats: int
    available_seats: int
    require_check_in: bool


class ParticipantEnrollmentDto(_FrozenDto):
    meeting_id: int
    user_id: int
    role: str
    attendance_status: str
    punctuality_status: str
    has_excused_absence: bool
    excused_late_until: datetime | None


class CompletedActivityDto(_FrozenDto):
    user_id: int
    check_in_at: datetime
    check_out_at: datetime


class MeetingQueryPort(Protocol):
    async def get_meeting_summary(self, meeting_id: int) -> MeetingSummaryDto | None: ...

    async def get_participant_enrollment(
        self, meeting_id: int, user_id: int
    ) -> ParticipantEnrollmentDto | None: ...

    async def list_upcoming_for_actor(
        self, principal: AuthPrincipal, from_time: datetime
    ) -> list[MeetingSummaryDto]: ...

    async def list_completed_participants_since(
        self, since: datetime
    ) -> list[CompletedActivityDto]: ...


class MeetingEnrollmentPort(Protocol):
    async def enroll_trainee(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> ParticipantEnrollmentDto: ...

    async def cancel_trainee_enrollment(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> None: ...

    async def transfer_trainee(
        self,
        source_meeting_id: int,
        target_meeting_id: int,
        user_id: int,
        actor: AuthPrincipal,
    ) -> ParticipantEnrollmentDto: ...

    async def revert_transfer(
        self,
        source_meeting_id: int,
        target_meeting_id: int,
        user_id: int,
        actor: AuthPrincipal,
    ) -> None: ...

    async def mark_excused_absence(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> None: ...

    async def revoke_excused_absence(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> None: ...

    async def set_excused_late_arrival(
        self,
        meeting_id: int,
        user_id: int,
        expected_arrival_at: datetime,
        actor: AuthPrincipal,
    ) -> None: ...

    async def clear_excused_late_arrival(
        self, meeting_id: int, user_id: int, actor: AuthPrincipal
    ) -> None: ...


class MeetingCreatedEvent(IntegrationEvent):
    meeting_id: int
    title: str
    start_time: datetime
    end_time: datetime
    participant_ids: tuple[int, ...]


class MeetingScheduleUpdatedEvent(IntegrationEvent):
    meeting_id: int
    title: str
    start_time: datetime
    end_time: datetime


class TraineeEnrolledInMeetingEvent(IntegrationEvent):
    meeting_id: int
    user_id: int
    source: str


class TraineeTransferredMeetingEvent(IntegrationEvent):
    old_meeting_id: int
    new_meeting_id: int
    user_id: int


class ParticipantCheckedInEvent(IntegrationEvent):
    meeting_id: int
    user_id: int
    checked_in_at: datetime
    punctuality_status: str


class ParticipantUnexcusedAbsenceDetectedEvent(IntegrationEvent):
    meeting_id: int
    user_id: int
    occurred_at: datetime


class ParticipantUnexcusedLateDetectedEvent(IntegrationEvent):
    meeting_id: int
    user_id: int
    occurred_at: datetime
    late_minutes: int


class MeetingEvaluationOverdueDetectedEvent(IntegrationEvent):
    meeting_id: int
    user_id: int
    role: str
    deadline_at: datetime
