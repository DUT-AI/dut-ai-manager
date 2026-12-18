from __future__ import annotations

from app.rbac.application.dtos import PermissionCreate, PermissionResponse
from app.rbac.application.ports import PermissionRepositoryPort
from app.rbac.domain.entity import Permission
from app.shared.domain.exceptions import ResourceConflictError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class CreatePermissionCommandHandler:
    def __init__(
        self, repository: PermissionRepositoryPort, uow: AsyncUnitOfWork
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, data: PermissionCreate) -> PermissionResponse:
        async with self._uow:
            if await self._repository.get_by_name(data.name) is not None:
                raise ResourceConflictError(
                    "Quyền hạn đã tồn tại", details={"name": data.name}
                )
            permission = Permission.create(
                name=data.name,
                description=data.description,
                resource=data.resource,
                action=data.action,
            )
            saved = await self._repository.add(permission)
            await self._uow.commit()
            assert saved.id is not None
            return PermissionResponse(
                id=saved.id,
                name=saved.name,
                description=saved.description,
                resource=saved.resource,
                action=saved.action,
                created_at=saved.created_at,
                updated_at=saved.updated_at,
            )


__all__ = ["CreatePermissionCommandHandler"]
