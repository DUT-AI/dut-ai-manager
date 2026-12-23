from __future__ import annotations

from app.rbac.application.dtos import RoleResponse, RoleUpdate
from app.rbac.application.ports import RbacReadPort, RoleRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError, ResourceConflictError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class UpdateRoleCommandHandler:
    def __init__(
        self,
        repository: RoleRepositoryPort,
        read_port: RbacReadPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._repository = repository
        self._read_port = read_port
        self._uow = uow

    async def execute(self, role_id: int, data: RoleUpdate) -> RoleResponse:
        async with self._uow:
            role = await self._repository.get_by_id(role_id)
            if role is None:
                raise EntityNotFoundError(
                    "Không tìm thấy vai trò", details={"role_id": role_id}
                )
            original_name = role.name
            if data.name is not None and data.name != original_name:
                if role.is_system:
                    role.update_info(
                        name=data.name, description=data.description
                    )
                other = await self._repository.get_by_name(data.name)
                if other is not None and other.id != role_id:
                    raise ResourceConflictError(
                        "Vai trò đã tồn tại", details={"name": data.name}
                    )
            role.update_info(name=data.name, description=data.description)
            await self._repository.update(role)
            await self._uow.commit()
        result = await self._read_port.get_role(role_id)
        if result is None:
            raise EntityNotFoundError(
                "Không tìm thấy vai trò", details={"role_id": role_id}
            )
        return result


__all__ = ["UpdateRoleCommandHandler"]
