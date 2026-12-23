"""ListTeamsQueryHandler — paginated teams enriched via ``UserQueryPort``."""

from __future__ import annotations

from app.team.application.dtos import TeamResponse
from app.team.application.mappers import team_to_response
from app.team.application.ports import TeamReadPort
from app.user.contracts import UserQueryPort


class ListTeamsQueryHandler:
    def __init__(
        self, read_port: TeamReadPort, user_query: UserQueryPort
    ) -> None:
        self._read_port = read_port
        self._user_query = user_query

    async def execute(
        self, *, page: int, page_size: int
    ) -> tuple[list[TeamResponse], int]:
        teams, total = await self._read_port.list_teams(
            page=page, page_size=page_size
        )
        responses = [
            await team_to_response(team, self._user_query) for team in teams
        ]
        return responses, total


__all__ = ["ListTeamsQueryHandler"]
