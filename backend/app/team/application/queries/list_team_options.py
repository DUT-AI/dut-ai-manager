"""ListTeamOptionsQueryHandler — lightweight team options."""

from __future__ import annotations

from app.team.application.dtos import TeamOptionDto
from app.team.application.ports import TeamReadPort


class ListTeamOptionsQueryHandler:
    def __init__(self, read_port: TeamReadPort) -> None:
        self._read_port = read_port

    async def execute(self) -> list[TeamOptionDto]:
        return await self._read_port.list_options()


__all__ = ["ListTeamOptionsQueryHandler"]
