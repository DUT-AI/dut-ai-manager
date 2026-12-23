from __future__ import annotations

import secrets

from app.rbac.application.dtos import RoleApiKeyCreate, RoleApiKeySecret
from app.rbac.application.ports import RoleApiKeyRepositoryPort, RoleRepositoryPort
from app.rbac.domain.entity import RoleApiKey
from app.shared.domain.exceptions import EntityNotFoundError, ValidationDomainError
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.utils.password import get_password_hash


class CreateRoleApiKeyCommandHandler:
    def __init__(
        self,
        api_key_repository: RoleApiKeyRepositoryPort,
        role_repository: RoleRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._api_key_repository = api_key_repository
        self._role_repository = role_repository
        self._uow = uow

    async def execute(
        self, data: RoleApiKeyCreate, *, role_id: int | None = None
    ) -> RoleApiKeySecret:
        resolved_role_id = role_id if role_id is not None else data.role_id
        if resolved_role_id is None:
            raise ValidationDomainError("Thiếu role_id để tạo API Key")
        async with self._uow:
            role = await self._role_repository.get_by_id(resolved_role_id)
            if role is None:
                raise EntityNotFoundError(
                    "Không tìm thấy vai trò", details={"role_id": resolved_role_id}
                )
            raw_key = f"sk-{secrets.token_urlsafe(32)}"
            api_key = RoleApiKey.issue(
                name=data.name,
                key_hash=get_password_hash(raw_key),
                prefix=raw_key[:6],
                role_id=resolved_role_id,
            )
            saved = await self._api_key_repository.add(api_key)
            await self._uow.commit()
            assert saved.id is not None
            return RoleApiKeySecret(
                id=saved.id,
                name=saved.name,
                prefix=saved.prefix,
                is_active=saved.is_active,
                created_at=saved.created_at,
                role_id=saved.role_id,
                secret_key=raw_key,
            )


__all__ = ["CreateRoleApiKeyCommandHandler"]
