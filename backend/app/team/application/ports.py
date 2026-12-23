"""Application ports implemented by ``team`` infrastructure adapters."""

from __future__ import annotations

from typing import Protocol

from app.team.application.dtos import TeamOptionDto
from app.team.domain.entity import Team


class TeamRepositoryPort(Protocol):
    async def add(self, team: Team) -> Team: ...

    async def update(self, team: Team) -> Team: ...

    async def delete(self, team_id: int) -> bool: ...

    async def get_by_id(self, team_id: int) -> Team | None: ...

    async def get_by_name(self, team_name: str) -> Team | None: ...


class TeamReadPort(Protocol):
    async def list_teams(
        self, *, page: int, page_size: int
    ) -> tuple[list[Team], int]: ...

    async def get_team(self, team_id: int) -> Team | None: ...

    async def list_options(self) -> list[TeamOptionDto]: ...


__all__ = ["TeamReadPort", "TeamRepositoryPort"]
