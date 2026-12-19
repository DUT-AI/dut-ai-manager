"""Frozen Pydantic V2 DTOs for the ``rbac`` module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class RoleApiKeyCreate(_FrozenDto):
    name: str
    role_id: int | None = None


class RoleApiKeyResponse(_FrozenDto):
    id: int
    name: str
    prefix: str
    is_active: bool
    created_at: datetime
    role_id: int


class RoleApiKeySecret(RoleApiKeyResponse):
    secret_key: str


class PermissionBase(_FrozenDto):
    name: str
    description: str | None = None
    resource: str
    action: str


class PermissionResponse(PermissionBase):
    id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RoleBase(_FrozenDto):
    name: str
    description: str | None = None


class RoleCreate(RoleBase):
    pass


class RoleUpdate(_FrozenDto):
    name: str | None = None
    description: str | None = None


class RoleResponse(RoleBase):
    id: int
    is_system: bool = False
    is_superuser: bool = False
    permissions: list[PermissionResponse] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RolePermissionsUpdate(_FrozenDto):
    permission_ids: list[int] = Field(default_factory=list)


class RolePermissionLink(_FrozenDto):
    role_id: int
    permission_id: int


class UserRolesUpdate(_FrozenDto):
    role_ids: list[int] = Field(default_factory=list)


class UserRolesResponse(_FrozenDto):
    user_id: int
    role_ids: list[int] = Field(default_factory=list)
    role_names: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)


__all__ = [
    "PermissionBase",
    "PermissionResponse",
    "RoleApiKeyCreate",
    "RoleApiKeyResponse",
    "RoleApiKeySecret",
    "RoleBase",
    "RoleCreate",
    "RolePermissionLink",
    "RolePermissionsUpdate",
    "RoleResponse",
    "RoleUpdate",
    "UserRolesResponse",
    "UserRolesUpdate",
]
