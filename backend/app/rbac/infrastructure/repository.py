"""Async write repositories for the ``rbac`` module."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rbac.application.ports import (
    PermissionRepositoryPort,
    RoleApiKeyRepositoryPort,
    RoleRepositoryPort,
)
from app.rbac.domain.entity import Permission, Role, RoleApiKey
from app.rbac.infrastructure.model import (
    PermissionModel,
    RoleApiKeyModel,
    RoleModel,
    RolePermissionModel,
    UserRoleModel,
)
from app.shared.domain.exceptions import ValidationDomainError


class AsyncRoleRepository(RoleRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, role: Role) -> Role:
        model = RoleModel.from_entity(role)
        self._session.add(model)
        await self._session.flush()
        role.id = model.id
        role.created_at = model.created_at
        role.updated_at = model.updated_at
        return role

    async def update(self, role: Role) -> Role:
        if role.id is None:
            return role
        model = await self._session.get(RoleModel, role.id)
        if model is None:
            return role
        model.name = role.name
        model.description = role.description
        self._session.add(model)
        await self._session.flush()
        role.updated_at = model.updated_at
        return role

    async def get_by_id(self, role_id: int) -> Role | None:
        model = await self._session.get(RoleModel, role_id)
        if model is None:
            return None
        permission_ids = set(
            (
                await self._session.scalars(
                    select(RolePermissionModel.permission_id).where(
                        RolePermissionModel.role_id == role_id,
                        RolePermissionModel.is_deleted.is_(False),
                    )
                )
            ).all()
        )
        return model.to_entity(permission_ids)

    async def get_by_name(self, name: str) -> Role | None:
        model = (
            await self._session.scalars(
                select(RoleModel).where(RoleModel.name == name)
            )
        ).first()
        if model is None:
            return None
        permission_ids = set(
            (
                await self._session.scalars(
                    select(RolePermissionModel.permission_id).where(
                        RolePermissionModel.role_id == model.id,
                        RolePermissionModel.is_deleted.is_(False),
                    )
                )
            ).all()
        )
        return model.to_entity(permission_ids)

    async def delete(self, role_id: int) -> bool:
        model = await self._session.get(RoleModel, role_id)
        if model is None:
            return False
        await self._session.execute(
            delete(UserRoleModel).where(UserRoleModel.role_id == role_id)
        )
        await self._session.execute(
            delete(RolePermissionModel).where(RolePermissionModel.role_id == role_id)
        )
        await self._session.execute(
            delete(RoleApiKeyModel).where(RoleApiKeyModel.role_id == role_id)
        )
        await self._session.delete(model)
        await self._session.flush()
        return True

    async def is_role_in_use(self, role_id: int) -> bool:
        user_count = int(
            await self._session.scalar(
                select(func.count(UserRoleModel.id)).where(
                    UserRoleModel.role_id == role_id
                )
            )
            or 0
        )
        api_key_count = int(
            await self._session.scalar(
                select(func.count(RoleApiKeyModel.id)).where(
                    RoleApiKeyModel.role_id == role_id,
                    RoleApiKeyModel.is_deleted.is_(False),
                )
            )
            or 0
        )
        return user_count > 0 or api_key_count > 0

    async def replace_permissions(
        self, role_id: int, permission_ids: set[int]
    ) -> None:
        desired = {int(pid) for pid in permission_ids}
        if desired:
            found = set(
                (
                    await self._session.scalars(
                        select(PermissionModel.id).where(
                            PermissionModel.id.in_(desired)
                        )
                    )
                ).all()
            )
            missing = sorted(desired - found)
            if missing:
                raise ValidationDomainError(
                    "Một hoặc nhiều quyền hạn không tồn tại",
                    details={"missing_permission_ids": ",".join(str(x) for x in missing)},
                )
        await self._session.execute(
            delete(RolePermissionModel).where(RolePermissionModel.role_id == role_id)
        )
        for permission_id in sorted(desired):
            self._session.add(
                RolePermissionModel(role_id=role_id, permission_id=permission_id)
            )
        await self._session.flush()

    async def add_permission(self, role_id: int, permission_id: int) -> None:
        self._session.add(
            RolePermissionModel(role_id=role_id, permission_id=permission_id)
        )
        await self._session.flush()

    async def remove_permission(self, role_id: int, permission_id: int) -> bool:
        link = (
            await self._session.scalars(
                select(RolePermissionModel).where(
                    RolePermissionModel.role_id == role_id,
                    RolePermissionModel.permission_id == permission_id,
                    RolePermissionModel.is_deleted.is_(False),
                )
            )
        ).first()
        if link is None:
            return False
        await self._session.delete(link)
        await self._session.flush()
        return True


class AsyncPermissionRepository(PermissionRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, permission: Permission) -> Permission:
        model = PermissionModel.from_entity(permission)
        self._session.add(model)
        await self._session.flush()
        permission.id = model.id
        permission.created_at = model.created_at
        permission.updated_at = model.updated_at
        return permission

    async def update(self, permission: Permission) -> Permission:
        if permission.id is None:
            return permission
        model = await self._session.get(PermissionModel, permission.id)
        if model is None:
            return permission
        model.name = permission.name
        model.description = permission.description
        model.resource = permission.resource
        model.action = permission.action
        self._session.add(model)
        await self._session.flush()
        permission.updated_at = model.updated_at
        return permission

    async def get_by_id(self, permission_id: int) -> Permission | None:
        model = await self._session.get(PermissionModel, permission_id)
        return model.to_entity() if model is not None else None

    async def get_by_name(self, name: str) -> Permission | None:
        model = (
            await self._session.scalars(
                select(PermissionModel).where(PermissionModel.name == name)
            )
        ).first()
        return model.to_entity() if model is not None else None

    async def delete(self, permission_id: int) -> bool:
        model = await self._session.get(PermissionModel, permission_id)
        if model is None:
            return False
        await self._session.execute(
            delete(RolePermissionModel).where(
                RolePermissionModel.permission_id == permission_id
            )
        )
        await self._session.delete(model)
        await self._session.flush()
        return True


class AsyncRoleApiKeyRepository(RoleApiKeyRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, api_key: RoleApiKey) -> RoleApiKey:
        model = RoleApiKeyModel.from_entity(api_key)
        self._session.add(model)
        await self._session.flush()
        api_key.id = model.id
        api_key.created_at = model.created_at
        api_key.updated_at = model.updated_at
        return api_key

    async def update(self, api_key: RoleApiKey) -> RoleApiKey:
        if api_key.id is None:
            return api_key
        model = await self._session.get(RoleApiKeyModel, api_key.id)
        if model is None:
            return api_key
        model.name = api_key.name
        model.key_hash = api_key.key_hash
        model.prefix = api_key.prefix
        model.is_active = api_key.is_active
        model.is_deleted = api_key.is_deleted
        model.role_id = api_key.role_id
        self._session.add(model)
        await self._session.flush()
        api_key.updated_at = model.updated_at
        return api_key

    async def get_by_id(self, key_id: int) -> RoleApiKey | None:
        model = await self._session.get(RoleApiKeyModel, key_id)
        if model is None or model.is_deleted:
            return None
        return model.to_entity()


__all__ = [
    "AsyncPermissionRepository",
    "AsyncRoleApiKeyRepository",
    "AsyncRoleRepository",
]
