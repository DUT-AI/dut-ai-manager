from __future__ import annotations

from app.rbac.application.dtos import RoleCreate, RoleResponse
from app.rbac.application.ports import RoleRepositoryPort
from app.rbac.domain.entity import Role
from app.shared.domain.exceptions import ResourceConflictError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class CreateRoleCommandHandler:
    def __init__(self, repository: RoleRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, data: RoleCreate) -> RoleResponse:
        async with self._uow:
            if await self._repository.get_by_name(data.name) is not None:
                raise ResourceConflictError(
                    "Vai trò đã tồn tại", details={"name": data.name}
                )
            role = Role.create(name=data.name, description=data.description)
            saved = await self._repository.add(role)
            await self._uow.commit()
            assert saved.id is not None
            return RoleResponse(
                id=saved.id,
                name=saved.name,
                description=saved.description,
                is_system=saved.is_system,
                is_superuser=saved.is_superuser,
                created_at=saved.created_at,
                updated_at=saved.updated_at,
            )


__all__ = ["CreateRoleCommandHandler"]
