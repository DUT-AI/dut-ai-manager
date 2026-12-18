"""DeleteMeetingCommandHandler — hard-delete a meeting and its roster."""

from __future__ import annotations

from app.meeting.application.ports import MeetingRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteMeetingCommandHandler:
    def __init__(
        self, repository: MeetingRepositoryPort, uow: AsyncUnitOfWork
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, meeting_id: int) -> bool:
        async with self._uow:
            meeting = await self._repository.get_by_id(meeting_id, for_update=True)
            if meeting is None:
                raise EntityNotFoundError(
                    "Không tìm thấy buổi học", details={"meeting_id": meeting_id}
                )
            deleted = await self._repository.delete(meeting_id)
            await self._uow.commit()
        return deleted


__all__ = ["DeleteMeetingCommandHandler"]
