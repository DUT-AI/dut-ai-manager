"""ListDutiesQueryHandler — admin paginated duty list enriched."""

from __future__ import annotations

from datetime import date

from app.duty.application.dtos import DutyResponse
from app.duty.application.mappers import enrich_duties
from app.duty.application.ports import DutyReadPort
from app.meeting.contracts import MeetingQueryPort
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class ListDutiesQueryHandler:
    def __init__(
        self,
        read_port: DutyReadPort,
        team_query: TeamQueryPort,
        user_query: UserQueryPort,
        meeting_query: MeetingQueryPort,
    ) -> None:
        self._read_port = read_port
        self._team_query = team_query
        self._user_query = user_query
        self._meeting_query = meeting_query

    async def execute(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        team_id: int | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[DutyResponse], int]:
        duties, total = await self._read_port.list_duties(
            start_date=start_date,
            end_date=end_date,
            team_id=team_id,
            status=status,
            page=page,
            page_size=page_size,
        )
        responses = await enrich_duties(
            duties,
            team_query=self._team_query,
            user_query=self._user_query,
            meeting_query=self._meeting_query,
        )
        return responses, total


__all__ = ["ListDutiesQueryHandler"]
