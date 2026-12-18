"""GetTeamByIdQueryHandler — team detail enriched via ``UserQueryPort``."""

from __future__ import annotations

from app.shared.domain.exceptions import EntityNotFoundError
from app.team.application.dtos import TeamResponse
from app.team.application.mappers import team_to_response
from app.team.application.ports import TeamReadPort
from app.user.contracts import UserQueryPort


class GetTeamByIdQueryHandler:
    def __init__(
        self, read_port: TeamReadPort, user_query: UserQueryPort
    ) -> None:
        self._read_port = read_port
        self._user_query = user_query

    async def execute(self, team_id: int) -> TeamResponse:
        team = await self._read_port.get_team(team_id)
        if team is None:
            raise EntityNotFoundError(
                "Không tìm thấy nhóm", details={"team_id": team_id}
            )
        return await team_to_response(team, self._user_query)


__all__ = ["GetTeamByIdQueryHandler"]
