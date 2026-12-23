"""ListMeetingsQueryHandler — paged/calendar meeting listing."""

from __future__ import annotations

from datetime import date

from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.application.support import load_users
from app.meeting.schemas import MeetingResponse
from app.user.contracts import UserQueryPort


class ListMeetingsQueryHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._user_query = user_query

    async def execute(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> tuple[list[MeetingResponse], int]:
        is_calendar_view = start_date is not None and end_date is not None
        meetings, total = await self._meeting_repo.list_paged(
            page=page,
            page_size=page_size,
            start_date=start_date,
            end_date=end_date,
            all_records=is_calendar_view,
        )
        user_ids: set[int] = set()
        for meeting in meetings:
            user_ids.update(p.user_id for p in meeting.trainers)
        users = await load_users(self._user_query, user_ids)
        return [MeetingResponse.from_domain(m, users) for m in meetings], total


__all__ = ["ListMeetingsQueryHandler"]
