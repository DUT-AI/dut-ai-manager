from __future__ import annotations

from app.rbac.application.ports import RoleApiKeyRepositoryPort
from app.shared.domain.exceptions import EntityNotFoundError
from app.shared.domain.unit_of_work import AsyncUnitOfWork


class RevokeRoleApiKeyCommandHandler:
    def __init__(
        self, repository: RoleApiKeyRepositoryPort, uow: AsyncUnitOfWork
    ) -> None:
        self._repository = repository
        self._uow = uow

    async def execute(self, api_key_id: int) -> bool:
        async with self._uow:
            api_key = await self._repository.get_by_id(api_key_id)
            if api_key is None:
                raise EntityNotFoundError(
                    "Không tìm thấy API Key", details={"api_key_id": api_key_id}
                )
            api_key.revoke()
            await self._repository.update(api_key)
            await self._uow.commit()
            return True


__all__ = ["RevokeRoleApiKeyCommandHandler"]
