"""Public contract for the ``team`` module (Tier 2 — depends_on: ["user"])."""

from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, ConfigDict


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class TeamSummaryDto(_FrozenDto):
    id: int
    team_name: str
    leader_id: int | None
    member_ids: tuple[int, ...]


class TeamQueryPort(Protocol):
    async def get_team(self, team_id: int) -> TeamSummaryDto | None: ...

    async def get_teams_by_ids(
        self, team_ids: Sequence[int]
    ) -> dict[int, TeamSummaryDto]: ...

    async def get_user_team_ids(self, user_id: int) -> list[int]: ...
