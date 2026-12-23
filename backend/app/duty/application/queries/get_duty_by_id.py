"""GetDutyByIdQueryHandler — single duty enriched."""

from __future__ import annotations

from app.duty.application.dtos import DutyResponse
from app.duty.application.mappers import enrich_duty
from app.duty.application.ports import DutyReadPort
from app.meeting.contracts import MeetingQueryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.team.contracts import TeamQueryPort
from app.user.contracts import UserQueryPort


class GetDutyByIdQueryHandler:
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

    async def execute(self, duty_id: int) -> DutyResponse:
        duty = await self._read_port.get_duty(duty_id)
        if duty is None:
            raise EntityNotFoundError(
                "Ca trực nhật không tồn tại", details={"duty_id": duty_id}
            )
        return await enrich_duty(
            duty,
            team_query=self._team_query,
            user_query=self._user_query,
            meeting_query=self._meeting_query,
        )


__all__ = ["GetDutyByIdQueryHandler"]
