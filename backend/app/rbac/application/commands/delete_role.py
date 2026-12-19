from __future__ import annotations

from app.rbac.application.ports import RoleRepositoryPort
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ResourceConflictError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeleteRoleCommandHandler:
    def __init__(self, repository: RoleRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, role_id: int) -> bool:
        async with self._uow:
            role = await self._repository.get_by_id(role_id)
            if role is None:
                raise EntityNotFoundError(
                    "Không tìm thấy vai trò", details={"role_id": role_id}
                )
            role.ensure_deletable()
            if await self._repository.is_role_in_use(role_id):
                raise ResourceConflictError(
                    "Vai trò đang được gán cho người dùng hoặc API Key",
                    details={"role_id": role_id},
                )
            deleted = await self._repository.delete(role_id)
            if not deleted:
                raise EntityNotFoundError(
                    "Không tìm thấy vai trò", details={"role_id": role_id}
                )
            await self._uow.commit()
            return True


__all__ = ["DeleteRoleCommandHandler"]
