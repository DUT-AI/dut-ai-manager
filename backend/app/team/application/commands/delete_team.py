"""DeleteTeamCommandHandler — hard-deletes a team and its membership rows."""

from __future__ import annotations

from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.team.application.ports import TeamRepositoryPort


class DeleteTeamCommandHandler:
    def __init__(self, repository: TeamRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, team_id: int) -> bool:
        async with self._uow:
            deleted = await self._repository.delete(team_id)
            if not deleted:
                raise EntityNotFoundError(
                    "Không tìm thấy nhóm", details={"team_id": team_id}
                )
            await self._uow.commit()
            return True


__all__ = ["DeleteTeamCommandHandler"]
