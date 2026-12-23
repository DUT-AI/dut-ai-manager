"""DeactivateUserCommandHandler — soft-deactivates a user."""

from __future__ import annotations

from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.user.application.ports import UserRepositoryPort


class DeactivateUserCommandHandler:
    def __init__(self, repository: UserRepositoryPort, unit_of_work: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = unit_of_work

    async def execute(self, user_id: int) -> bool:
        async with self._uow:
            user = await self._repository.get_by_id(user_id)
            if user is None:
                raise EntityNotFoundError(
                    "Không tìm thấy người dùng", details={"user_id": user_id}
                )
            user.deactivate()
            self._uow.track(user, aggregate_type="user")
            await self._repository.update(user)
            await self._uow.commit()
            return True


__all__ = ["DeactivateUserCommandHandler"]
