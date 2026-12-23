"""CreateTeamCommandHandler — validates members via ``UserQueryPort``."""

from __future__ import annotations

from app.shared.domain.exceptions import ResourceConflictError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.application.dtos import TeamCreate, TeamResponse
from app.team.application.mappers import team_to_response, validate_member_ids
from app.team.application.ports import TeamRepositoryPort
from app.team.domain.entity import Team
from app.user.contracts import UserQueryPort


class CreateTeamCommandHandler:
    def __init__(
        self,
        repository: TeamRepositoryPort,
        user_query: UserQueryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._user_query = user_query
        self._uow = uow

    async def execute(self, data: TeamCreate) -> TeamResponse:
        async with self._uow:
            team = Team.create(
                team_name=data.team_name, member_ids=data.member_ids
            )
            existing = await self._repository.get_by_name(team.team_name)
            if existing is not None:
                raise ResourceConflictError(
                    "Tên nhóm đã tồn tại", details={"team_name": team.team_name}
                )
            await validate_member_ids(team.member_ids, self._user_query)
            saved = await self._repository.add(team)
            await self._uow.commit()
        return await team_to_response(saved, self._user_query)


__all__ = ["CreateTeamCommandHandler"]
