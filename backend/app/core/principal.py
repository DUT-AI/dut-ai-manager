"""
Auth Principal Model — pure Pydantic model representing an authenticated actor (User or API Key/System).
Decoupled from UserEntity domain entity.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.shared.domain.exceptions import ForbiddenError


class PrincipalType(StrEnum):
    USER = "USER"
    API_KEY = "API_KEY"


class AuthPrincipal(BaseModel):
    """
    Immutable authenticated principal for Gateway and Worker requests.

    Authorization decisions depend ONLY on ``is_superuser`` and the permission
    codes granted by the principal's roles. ``role_names`` is retained solely
    for UI display and must never be used for permission checks.
    """

    model_config = ConfigDict(frozen=True)

    actor_id: int | None = None
    actor_type: PrincipalType
    name: str
    email: str | None = None
    timezone: str = "Asia/Ho_Chi_Minh"
    is_superuser: bool = False
    role_names: list[str] = Field(default_factory=list)
    permissions: frozenset[str] = Field(default_factory=frozenset)

    def has_permission(self, permission: str | StrEnum) -> bool:
        """Check whether this principal holds one permission code."""
        code = permission.value if isinstance(permission, StrEnum) else permission
        return self.is_superuser or code in self.permissions

    def has_any_permission(self, *permissions: str | StrEnum) -> bool:
        """Return True when at least one permission is granted."""
        return any(self.has_permission(permission) for permission in permissions)

    def has_all_permissions(self, *permissions: str | StrEnum) -> bool:
        """Return True when every permission is granted."""
        return all(self.has_permission(permission) for permission in permissions)

    def can_access_user_resource(
        self,
        owner_user_id: int,
        *,
        manage_permission: str | StrEnum,
    ) -> bool:
        """Allow the resource owner OR a principal holding the manage permission."""
        if self.is_superuser or self.has_permission(manage_permission):
            return True
        return (
            self.is_user
            and self.id is not None
            and self.id == owner_user_id
        )

    def require_user_resource_access(
        self,
        owner_user_id: int,
        *,
        manage_permission: str | StrEnum,
        message: str = "Bạn không có quyền truy cập tài nguyên của người dùng khác",
    ) -> None:
        """Raise ``ForbiddenError`` when owner/manage access is not granted."""
        if not self.can_access_user_resource(
            owner_user_id, manage_permission=manage_permission
        ):
            code = (
                manage_permission.value
                if isinstance(manage_permission, StrEnum)
                else manage_permission
            )
            raise ForbiddenError(
                message,
                details={
                    "owner_user_id": owner_user_id,
                    "permission": code,
                },
            )

    @property
    def is_user(self) -> bool:
        """Check if the principal is a human user."""
        return self.actor_type == PrincipalType.USER

    @property
    def is_api_key(self) -> bool:
        """Check if the principal is a system/service account via API Key."""
        return self.actor_type == PrincipalType.API_KEY

    @property
    def id(self) -> int | None:
        """
        Backwards-compatible user ID accessor.
        Returns user ID if principal is a human user, otherwise None for API Key.
        """
        return self.actor_id if self.is_user else None

    @property
    def user_id(self) -> int:
        """
        Get user ID safely.
        Raises 403 Forbidden if accessed by a machine/API Key principal.
        """
        if not self.is_user or self.actor_id is None:
            raise ForbiddenError(
                "Thao tác chỉ dành cho tài khoản người dùng cá nhân"
            )
        return self.actor_id
