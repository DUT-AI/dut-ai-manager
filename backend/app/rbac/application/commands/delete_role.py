from __future__ import annotations

from app.rbac.application.ports import RoleRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteRoleCommandHandler:
    def __init__(self, repository: RoleRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, role_id: int) -> bool:
        async with self._uow:
            deleted = await self._repository.delete(role_id)
            if not deleted:
                raise EntityNotFoundError(
                    "Không tìm thấy vai trò", details={"role_id": role_id}
                )
            await self._uow.commit()
            return True


__all__ = ["DeleteRoleCommandHandler"]
