"""
Auth Principal Model — pure Pydantic model representing an authenticated actor (User or API Key/System).
Decoupled from UserEntity domain entity.
"""

from collections.abc import Iterable
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.shared.domain.exceptions import ForbiddenError

_MANAGER_ROLES = frozenset({"admin", "superadmin", "leader", "manager"})


class PrincipalType(StrEnum):
    USER = "USER"
    API_KEY = "API_KEY"


class AuthPrincipal(BaseModel):
    """
    Represents an authenticated principal (actor) in the request context.
    Can be a human user (authenticated via JWT) or a system/service (authenticated via API Key).
    """

    model_config = ConfigDict(frozen=True)

    actor_id: int | None = None
    actor_type: PrincipalType
    name: str
    email: str | None = None
    timezone: str = "Asia/Ho_Chi_Minh"
    role_names: list[str] = Field(default_factory=list)
    permissions: set[str] = Field(default_factory=set)

    def has_any_role(self, roles: Iterable[str]) -> bool:
        """Return True if any of the principal's roles matches ``roles`` (case-insensitive)."""
        normalized = {role.lower() for role in roles}
        return any(role.lower() in normalized for role in self.role_names)

    @property
    def is_manager(self) -> bool:
        """Return True if the principal holds an administrative or manager role."""
        return self.has_any_role(_MANAGER_ROLES)

    def has_permission(self, permission_name: str) -> bool:
        """
        Check if the principal has a specific permission.
        Admin role automatically grants all permissions.
        """
        if any(r.lower() == "admin" for r in self.role_names):
            return True
        return permission_name in self.permissions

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
