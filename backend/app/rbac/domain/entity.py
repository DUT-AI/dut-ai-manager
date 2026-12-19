"""RBAC domain aggregates — pure Pydantic, zero framework imports."""

from __future__ import annotations

from enum import StrEnum

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.exceptions import (
    BusinessRuleViolationError,
    ValidationDomainError,
)


class RoleType(StrEnum):
    """Default role names recognised by the system."""

    ADMIN = "admin"
    LEADER = "leader"
    TEAMMATE = "teammate"


class Role(AggregateRoot[int]):
    """Role aggregate root owning its permission assignment set."""

    name: str
    description: str | None = None
    permission_ids: set[int] = set()
    is_system: bool = False
    is_superuser: bool = False

    @staticmethod
    def _validate_name(name: str) -> str:
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValidationDomainError("Tên vai trò không được để trống")
        if len(cleaned) > 255:
            raise ValidationDomainError("Tên vai trò tối đa 255 ký tự")
        return cleaned

    @classmethod
    def create(cls, *, name: str, description: str | None = None) -> Role:
        return cls(name=cls._validate_name(name), description=description)

    def update_info(
        self, *, name: str | None = None, description: str | None = None
    ) -> None:
        if name is not None:
            cleaned = self._validate_name(name)
            if self.is_system and cleaned.lower() != self.name.lower():
                raise BusinessRuleViolationError(
                    "Không thể đổi tên vai trò mặc định của hệ thống"
                )
            self.name = cleaned
        if description is not None:
            self.description = description

    def ensure_deletable(self) -> None:
        if self.is_system:
            raise BusinessRuleViolationError(
                "Không thể xóa vai trò mặc định của hệ thống"
            )

    def replace_permissions(self, permission_ids: set[int]) -> None:
        self.permission_ids = set(permission_ids)

    def grant_permission(self, permission_id: int) -> None:
        self.permission_ids.add(permission_id)

    def revoke_permission(self, permission_id: int) -> None:
        self.permission_ids.discard(permission_id)


class Permission(AggregateRoot[int]):
    """Permission aggregate root (resource:action)."""

    name: str
    description: str | None = None
    resource: str
    action: str

    @staticmethod
    def _validate_name(name: str) -> str:
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValidationDomainError("Tên quyền hạn không được để trống")
        if len(cleaned) > 100:
            raise ValidationDomainError("Tên quyền hạn tối đa 100 ký tự")
        return cleaned

    @classmethod
    def create(
        cls,
        *,
        name: str,
        description: str | None,
        resource: str,
        action: str,
    ) -> Permission:
        if not (resource or "").strip() or not (action or "").strip():
            raise ValidationDomainError("Resource và action không được để trống")
        return cls(
            name=cls._validate_name(name),
            description=description,
            resource=resource.strip(),
            action=action.strip(),
        )

    def update_info(
        self,
        *,
        name: str | None = None,
        description: str | None = None,
        resource: str | None = None,
        action: str | None = None,
    ) -> None:
        if name is not None:
            self.name = self._validate_name(name)
        if description is not None:
            self.description = description
        if resource is not None:
            if not resource.strip():
                raise ValidationDomainError("Resource không được để trống")
            self.resource = resource.strip()
        if action is not None:
            if not action.strip():
                raise ValidationDomainError("Action không được để trống")
            self.action = action.strip()


class RoleApiKey(AggregateRoot[int]):
    """API Key attached to a Role (soft-revocable)."""

    name: str
    key_hash: str
    prefix: str
    role_id: int
    is_active: bool = True
    is_deleted: bool = False

    @classmethod
    def issue(
        cls,
        *,
        name: str,
        key_hash: str,
        prefix: str,
        role_id: int,
    ) -> RoleApiKey:
        cleaned = (name or "").strip()
        if not cleaned:
            raise ValidationDomainError("Tên API Key không được để trống")
        return cls(
            name=cleaned,
            key_hash=key_hash,
            prefix=prefix,
            role_id=role_id,
        )

    def revoke(self) -> None:
        self.is_active = False
        self.is_deleted = True


__all__ = ["Permission", "Role", "RoleApiKey", "RoleType"]
