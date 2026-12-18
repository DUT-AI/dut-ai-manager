"""UpdateMeetingCommandHandler — update schedule and sync linked duties via Outbox."""

from __future__ import annotations

from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.application.support import load_users
from app.meeting.schemas import MeetingResponse, MeetingUpdate
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.contracts import UserQueryPort


class UpdateMeetingCommandHandler:
    def __init__(
        self,
        repository: MeetingRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
    ) -> None:
        self._repository = repository
        self._uow = uow
        self._user_query = user_query

    async def execute(self, meeting_id: int, data: MeetingUpdate) -> MeetingResponse:
        async with self._uow:
            meeting = await self._repository.get_by_id(meeting_id, for_update=True)
            if meeting is None:
                raise EntityNotFoundError(
                    "Không tìm thấy buổi họp", details={"meeting_id": meeting_id}
                )
            meeting.update_schedule(
                title=data.title,
                content=data.content,
                start_time=data.start_time,
                end_time=data.end_time,
                require_check_in=data.require_check_in,
                enable_evaluation=data.enable_evaluation,
                trainer_ids=data.trainer_ids,
                trainee_ids=data.trainee_ids,
            )
            await self._repository.save(meeting)
            self._uow.track(meeting, aggregate_type="meeting")
            await self._uow.commit()

        users = await load_users(
            self._user_query, (p.user_id for p in meeting.participants)
        )
        return MeetingResponse.from_domain(meeting, users)


__all__ = ["UpdateMeetingCommandHandler"]
