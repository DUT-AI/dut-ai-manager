from __future__ import annotations

from app.rbac.application.dtos import PermissionResponse, PermissionUpdate
from app.rbac.application.ports import PermissionRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError, ResourceConflictError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class UpdatePermissionCommandHandler:
    def __init__(
        self, repository: PermissionRepositoryPort, uow: AsyncUnitOfWork
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(
        self, permission_id: int, data: PermissionUpdate
    ) -> PermissionResponse:
        async with self._uow:
            permission = await self._repository.get_by_id(permission_id)
            if permission is None:
                raise EntityNotFoundError(
                    "Không tìm thấy quyền hạn",
                    details={"permission_id": permission_id},
                )
            if data.name is not None and data.name != permission.name:
                other = await self._repository.get_by_name(data.name)
                if other is not None and other.id != permission_id:
                    raise ResourceConflictError(
                        "Quyền hạn đã tồn tại", details={"name": data.name}
                    )
            permission.update_info(
                name=data.name,
                description=data.description,
                resource=data.resource,
                action=data.action,
            )
            updated = await self._repository.update(permission)
            await self._uow.commit()
            assert updated.id is not None
            return PermissionResponse(
                id=updated.id,
                name=updated.name,
                description=updated.description,
                resource=updated.resource,
                action=updated.action,
                created_at=updated.created_at,
                updated_at=updated.updated_at,
            )


__all__ = ["UpdatePermissionCommandHandler"]
