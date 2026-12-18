"""BatchCheckInCommandHandler — admin/trainer batch manual check-in."""

from __future__ import annotations

from datetime import UTC, datetime

from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.application.support import load_users
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    PunctualityStatus,
)
from app.meeting.schemas import ParticipantResponse
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort


class BatchCheckInCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._uow = uow
        self._user_query = user_query

    async def execute(
        self, meeting_id: int, user_ids: list[int] | None = None
    ) -> list[ParticipantResponse]:
        updated_ids: list[int] = []
        async with self._uow:
            meeting = await self._meeting_repo.get_by_id(
                meeting_id, for_update=True
            )
            if meeting is None:
                raise EntityNotFoundError(
                    "Không tìm thấy buổi họp", details={"meeting_id": meeting_id}
                )

            now = datetime.now(UTC)
            check_in_at = min(now, ensure_utc(meeting.start_time))
            target_ids = set(user_ids) if user_ids else None

            updated = []
            for participant in meeting.participants:
                if participant.attendance_status != AttendanceStatus.NOT_CHECKED_IN:
                    continue
                if target_ids is not None:
                    if participant.user_id not in target_ids:
                        continue
                elif participant.punctuality_status == PunctualityStatus.ABSENT_EXCUSED:
                    continue
                participant.apply_manual_override(
                    meeting=meeting,
                    attendance_status=AttendanceStatus.CHECKED_IN,
                    punctuality_status=PunctualityStatus.ON_TIME,
                    check_in_at=check_in_at,
                )
                updated.append(participant)
                updated_ids.append(participant.user_id)

            await self._meeting_repo.save(meeting)
            self._uow.track(meeting, aggregate_type="meeting")
            await self._uow.commit()

        users = await load_users(self._user_query, updated_ids)
        return [
            ParticipantResponse.from_domain(p, users.get(p.user_id))
            for p in updated
        ]


__all__ = ["BatchCheckInCommandHandler"]
