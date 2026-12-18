from __future__ import annotations

from app.rbac.application.ports import PermissionRepositoryPort, RoleRepositoryPort
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ResourceConflictError,
)
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class AssignPermissionToRoleCommandHandler:
    def __init__(
        self,
        role_repository: RoleRepositoryPort,
        permission_repository: PermissionRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._role_repository = role_repository
        self._permission_repository = permission_repository
        self._uow = uow

    async def execute(self, role_id: int, permission_id: int) -> bool:
        async with self._uow:
            role = await self._role_repository.get_by_id(role_id)
            if role is None:
                raise EntityNotFoundError(
                    "Không tìm thấy vai trò", details={"role_id": role_id}
                )
            permission = await self._permission_repository.get_by_id(permission_id)
            if permission is None:
                raise EntityNotFoundError(
                    "Không tìm thấy quyền hạn",
                    details={"permission_id": permission_id},
                )
            if permission_id in role.permission_ids:
                raise ResourceConflictError("Quyền hạn đã được gán cho vai trò này")
            role.grant_permission(permission_id)
            await self._role_repository.add_permission(role_id, permission_id)
            await self._uow.commit()
            return True


__all__ = ["AssignPermissionToRoleCommandHandler"]
