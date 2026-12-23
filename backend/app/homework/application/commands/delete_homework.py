"""DeleteHomeworkCommandHandler — hard-deletes a homework with cascade."""

from __future__ import annotations

from app.homework.domain.ports import HomeworkRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteHomeworkCommandHandler:
    def __init__(
        self, homework_repo: HomeworkRepositoryPort, uow: AsyncUnitOfWork
    ) -> None:
        self._homework_repo = homework_repo
        self._uow = uow

    async def execute(self, homework_id: int) -> bool:
        async with self._uow:
            existing = await self._homework_repo.get_by_id(homework_id)
            if existing is None:
                raise EntityNotFoundError(
                    "Homework not found", details={"homework_id": homework_id}
                )
            deleted = await self._homework_repo.delete(homework_id)
            await self._uow.commit()
            return deleted


__all__ = ["DeleteHomeworkCommandHandler"]
