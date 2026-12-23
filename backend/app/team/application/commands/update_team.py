"""UpdateTeamCommandHandler — renames team and replaces membership."""

from __future__ import annotations

from app.shared.domain.exceptions import EntityNotFoundError, ResourceConflictError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.application.dtos import TeamResponse, TeamUpdate
from app.team.application.mappers import team_to_response, validate_member_ids
from app.team.application.ports import TeamRepositoryPort
from app.user.contracts import UserQueryPort


class UpdateTeamCommandHandler:
    def __init__(
        self,
        repository: TeamRepositoryPort,
        user_query: UserQueryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._user_query = user_query
        self._uow = uow

    async def execute(self, team_id: int, data: TeamUpdate) -> TeamResponse:
        async with self._uow:
            team = await self._repository.get_by_id(team_id)
            if team is None:
                raise EntityNotFoundError(
                    "Không tìm thấy nhóm", details={"team_id": team_id}
                )
            if data.team_name is not None:
                cleaned = data.team_name.strip()
                if cleaned != team.team_name:
                    other = await self._repository.get_by_name(cleaned)
                    if other is not None and other.id != team_id:
                        raise ResourceConflictError(
                            "Tên nhóm đã tồn tại", details={"team_name": cleaned}
                        )
                team.rename(data.team_name)
            if data.member_ids is not None:
                await validate_member_ids(data.member_ids, self._user_query)
                team.replace_members(data.member_ids)
            updated = await self._repository.update(team)
            await self._uow.commit()
        return await team_to_response(updated, self._user_query)


__all__ = ["UpdateTeamCommandHandler"]
