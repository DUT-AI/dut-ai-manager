"""UpdateParticipantStatusCommandHandler — manual participant status override."""

from __future__ import annotations

from datetime import UTC, datetime

from app.meeting.application.ports import (
    MeetingRepositoryPort,
    ParticipantRepositoryPort,
)
from app.meeting.domain.value_objects import PunctualityStatus
from app.meeting.schemas import (
    ParticipantResponse,
    UpdateParticipantStatusRequest,
)
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort


class UpdateParticipantStatusCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        participant_repo: ParticipantRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._participant_repo = participant_repo
        self._uow = uow
        self._user_query = user_query

    async def execute(
        self, meeting_id: int, user_id: int, data: UpdateParticipantStatusRequest
    ) -> ParticipantResponse:
        async with self._uow:
            meeting = await self._meeting_repo.get_by_id(
                meeting_id, for_update=True
            )
            if meeting is None:
                raise EntityNotFoundError(
                    "Không tìm thấy buổi họp", details={"meeting_id": meeting_id}
                )

            participant = next(
                (p for p in meeting.participants if p.user_id == user_id), None
            )
            if participant is None:
                raise EntityNotFoundError(
                    f"Không tìm thấy thành viên {user_id} trong buổi họp",
                    details={"meeting_id": meeting_id, "user_id": user_id},
                )

            has_absence_permission = participant.has_excused_absence
            now = datetime.now(UTC)
            meeting_start = ensure_utc(meeting.start_time)
            meeting_end = ensure_utc(meeting.end_time)
            if data.punctuality_status == PunctualityStatus.ON_TIME:
                default_check_in_at = meeting_start
            else:
                default_check_in_at = (
                    now if meeting_start <= now <= meeting_end else meeting_start
                )

            check_in_at = (
                ensure_utc(data.check_in_at)
                if data.check_in_at is not None
                else None
            )
            check_out_at = (
                ensure_utc(data.check_out_at)
                if data.check_out_at is not None
                else None
            )

            participant.apply_manual_override(
                meeting=meeting,
                attendance_status=data.attendance_status,
                punctuality_status=data.punctuality_status,
                check_in_at=check_in_at,
                check_out_at=check_out_at,
                has_absence_permission=has_absence_permission,
                default_check_in_at=default_check_in_at,
            )
            saved = await self._participant_repo.save(participant)
            await self._uow.commit()

        summary = await self._user_query.get_summary(user_id)
        return ParticipantResponse.from_domain(saved, summary)


__all__ = ["UpdateParticipantStatusCommandHandler"]
