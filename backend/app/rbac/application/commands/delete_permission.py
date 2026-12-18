from __future__ import annotations

from app.rbac.application.ports import PermissionRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class DeletePermissionCommandHandler:
    def __init__(
        self, repository: PermissionRepositoryPort, uow: AsyncUnitOfWork
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, permission_id: int) -> bool:
        async with self._uow:
            deleted = await self._repository.delete(permission_id)
            if not deleted:
                raise EntityNotFoundError(
                    "Không tìm thấy quyền hạn",
                    details={"permission_id": permission_id},
                )
            await self._uow.commit()
            return True


__all__ = ["DeletePermissionCommandHandler"]
