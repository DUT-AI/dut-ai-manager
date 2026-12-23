from __future__ import annotations

from app.rbac.application.ports import RoleRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class RemovePermissionFromRoleCommandHandler:
    def __init__(self, repository: RoleRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, role_id: int, permission_id: int) -> bool:
        async with self._uow:
            removed = await self._repository.remove_permission(role_id, permission_id)
            if not removed:
                raise EntityNotFoundError(
                    "Quyền hạn chưa được gán cho vai trò này",
                    details={
                        "role_id": role_id,
                        "permission_id": permission_id,
                    },
                )
            await self._uow.commit()
            return True


__all__ = ["RemovePermissionFromRoleCommandHandler"]
