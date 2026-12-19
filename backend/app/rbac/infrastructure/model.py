"""Isolated RBAC ORM models — no cross-module relationships/imports."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.rbac.domain.entity import Permission, Role, RoleApiKey
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
    SQLAlchemyTimestampMixin,
)


class PermissionModel(SQLAlchemyAuditTimestampMixin, Base):
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), default=None)
    resource: Mapped[str] = mapped_column(String(100), index=True)
    action: Mapped[str] = mapped_column(String(50))

    role_permissions: Mapped[list[RolePermissionModel]] = relationship(
        back_populates="permission"
    )

    def to_entity(self) -> Permission:
        return Permission(
            id=self.id,
            name=self.name,
            description=self.description,
            resource=self.resource,
            action=self.action,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: Permission) -> PermissionModel:
        return cls(
            id=entity.id,
            name=entity.name,
            description=entity.description,
            resource=entity.resource,
            action=entity.action,
            created_at=entity.created_at or datetime.now(UTC),
            updated_at=entity.updated_at or datetime.now(UTC),
        )


class RoleApiKeyModel(SQLAlchemyTimestampMixin, Base):
    __tablename__ = "role_api_keys"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255))
    key_hash: Mapped[str] = mapped_column(String(255), index=True)
    prefix: Mapped[str] = mapped_column(String(10))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), index=True)

    role: Mapped[RoleModel] = relationship(back_populates="api_keys")

    def to_entity(self) -> RoleApiKey:
        return RoleApiKey(
            id=self.id,
            name=self.name,
            key_hash=self.key_hash,
            prefix=self.prefix,
            is_active=self.is_active,
            role_id=self.role_id,
            created_at=self.created_at,
            updated_at=self.updated_at,
            is_deleted=self.is_deleted,
        )

    @classmethod
    def from_entity(cls, entity: RoleApiKey) -> RoleApiKeyModel:
        return cls(
            id=entity.id,
            name=entity.name,
            key_hash=entity.key_hash,
            prefix=entity.prefix,
            is_active=entity.is_active,
            role_id=entity.role_id,
            created_at=entity.created_at or datetime.now(UTC),
            updated_at=entity.updated_at or datetime.now(UTC),
            is_deleted=entity.is_deleted or False,
        )


class RolePermissionModel(SQLAlchemyTimestampMixin, Base):
    __tablename__ = "role_permissions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), index=True)
    permission_id: Mapped[int] = mapped_column(
        ForeignKey("permissions.id"), index=True
    )

    role: Mapped[RoleModel] = relationship(back_populates="role_permissions")
    permission: Mapped[PermissionModel] = relationship(
        back_populates="role_permissions"
    )



class RoleModel(SQLAlchemyAuditTimestampMixin, Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), default=None)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    role_permissions: Mapped[list[RolePermissionModel]] = relationship(
        back_populates="role"
    )
    api_keys: Mapped[list[RoleApiKeyModel]] = relationship(back_populates="role")

    def to_entity(self, permission_ids: set[int] | None = None) -> Role:
        resolved_permissions = (
            set(permission_ids)
            if permission_ids is not None
            else {
                link.permission_id
                for link in self.role_permissions
                if not link.is_deleted
            }
        )
        return Role(
            id=self.id,
            name=self.name,
            description=self.description,
            permission_ids=resolved_permissions,
            is_system=self.is_system,
            is_superuser=self.is_superuser,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: Role) -> RoleModel:
        return cls(
            id=entity.id,
            name=entity.name,
            description=entity.description,
            is_system=entity.is_system,
            is_superuser=entity.is_superuser,
            created_at=entity.created_at or datetime.now(UTC),
            updated_at=entity.updated_at or datetime.now(UTC),
        )


class UserRoleModel(SQLAlchemyAuditTimestampMixin, Base):
    """Junction table ``user_roles`` owned by the ``rbac`` module."""

    __tablename__ = "user_roles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id", ondelete="CASCADE"), index=True
    )


__all__ = [
    "PermissionModel",
    "RoleApiKeyModel",
    "RoleModel",
    "RolePermissionModel",
    "UserRoleModel",
]
