"""SetRolePermissionsCommandHandler — replace a role's full permission set."""

from __future__ import annotations

from app.rbac.application.dtos import RolePermissionsUpdate, RoleResponse
from app.rbac.application.ports import RbacReadPort, RoleRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class SetRolePermissionsCommandHandler:
    def __init__(
        self,
        repository: RoleRepositoryPort,
        read_port: RbacReadPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._read_port = read_port
        self._uow = uow

    async def execute(
        self, role_id: int, data: RolePermissionsUpdate
    ) -> RoleResponse:
        async with self._uow:
            role = await self._repository.get_by_id(role_id)
            if role is None:
                raise EntityNotFoundError(
                    "Không tìm thấy vai trò", details={"role_id": role_id}
                )
            role.replace_permissions(set(data.permission_ids))
            await self._repository.replace_permissions(
                role_id, role.permission_ids
            )
            await self._uow.commit()
        result = await self._read_port.get_role(role_id)
        if result is None:
            raise EntityNotFoundError(
                "Không tìm thấy vai trò", details={"role_id": role_id}
            )
        return result


__all__ = ["SetRolePermissionsCommandHandler"]
