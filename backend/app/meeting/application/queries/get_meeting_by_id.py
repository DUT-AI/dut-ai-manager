"""GetMeetingByIdQueryHandler — meeting detail with enriched roster."""

from __future__ import annotations

from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.application.support import load_users
from app.meeting.schemas import MeetingDetailResponse
from app.shared.domain.exceptions import EntityNotFoundError
from app.user.contracts import UserQueryPort


class GetMeetingByIdQueryHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._user_query = user_query

    async def execute(self, meeting_id: int) -> MeetingDetailResponse:
        meeting = await self._meeting_repo.get_by_id(meeting_id)
        if meeting is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi họp", details={"meeting_id": meeting_id}
            )
        users = await load_users(
            self._user_query, (p.user_id for p in meeting.participants)
        )
        return MeetingDetailResponse.from_domain(meeting, users)


__all__ = ["GetMeetingByIdQueryHandler"]
