"""Application ports implemented by ``rbac`` infrastructure adapters."""

from __future__ import annotations

from typing import Protocol

from app.rbac.application.dtos import (
    PermissionResponse,
    RoleApiKeyResponse,
    RoleResponse,
    UserRolesResponse,
)
from app.rbac.domain.entity import Permission, Role, RoleApiKey


class RoleRepositoryPort(Protocol):
    async def add(self, role: Role) -> Role: ...

    async def update(self, role: Role) -> Role: ...

    async def get_by_id(self, role_id: int) -> Role | None: ...

    async def get_by_name(self, name: str) -> Role | None: ...

    async def delete(self, role_id: int) -> bool: ...

    async def is_role_in_use(self, role_id: int) -> bool: ...

    async def replace_permissions(
        self, role_id: int, permission_ids: set[int]
    ) -> None: ...

    async def add_permission(self, role_id: int, permission_id: int) -> None: ...

    async def remove_permission(self, role_id: int, permission_id: int) -> bool: ...


class PermissionRepositoryPort(Protocol):
    async def add(self, permission: Permission) -> Permission: ...

    async def update(self, permission: Permission) -> Permission: ...

    async def get_by_id(self, permission_id: int) -> Permission | None: ...

    async def get_by_name(self, name: str) -> Permission | None: ...

    async def delete(self, permission_id: int) -> bool: ...


class RoleApiKeyRepositoryPort(Protocol):
    async def add(self, api_key: RoleApiKey) -> RoleApiKey: ...

    async def update(self, api_key: RoleApiKey) -> RoleApiKey: ...

    async def get_by_id(self, key_id: int) -> RoleApiKey | None: ...


class RbacReadPort(Protocol):
    async def list_roles(self) -> list[RoleResponse]: ...

    async def get_role(self, role_id: int) -> RoleResponse | None: ...

    async def list_permissions(self) -> list[PermissionResponse]: ...

    async def get_user_roles(self, user_id: int) -> UserRolesResponse: ...

    async def list_role_api_keys(self, role_id: int) -> list[RoleApiKeyResponse]: ...


__all__ = [
    "PermissionRepositoryPort",
    "RbacReadPort",
    "RoleApiKeyRepositoryPort",
    "RoleRepositoryPort",
]
