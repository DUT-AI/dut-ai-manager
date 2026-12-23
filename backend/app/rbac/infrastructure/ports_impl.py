"""Async SQL implementations of RBAC public ports and read projections."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rbac.application.dtos import (
    PermissionResponse,
    RoleApiKeyResponse,
    RoleResponse,
    UserRolesResponse,
)
from app.rbac.application.ports import RbacReadPort
from app.rbac.contracts import (
    ActorAuthorizationDto,
    ApiKeyPrincipalDto,
    RbacAssignmentPort,
    RbacQueryPort,
)
from app.rbac.domain.entity import RoleType
from app.rbac.infrastructure.model import (
    PermissionModel,
    RoleApiKeyModel,
    RoleModel,
    RolePermissionModel,
    UserRoleModel,
)
from app.shared.domain.exceptions import ValidationDomainError
from app.utils.password import verify_password


async def _permission_ids_for_role(session: AsyncSession, role_id: int) -> set[int]:
    return set(
        (
            await session.scalars(
                select(RolePermissionModel.permission_id).where(
                    RolePermissionModel.role_id == role_id,
                    RolePermissionModel.is_deleted.is_(False),
                )
            )
        ).all()
    )


async def _permission_names_for_roles(
    session: AsyncSession, role_ids: Sequence[int]
) -> list[str]:
    if not role_ids:
        return []
    stmt = (
        select(PermissionModel.name)
        .join(
            RolePermissionModel,
            RolePermissionModel.permission_id == PermissionModel.id,
        )
        .where(
            RolePermissionModel.role_id.in_(list(role_ids)),
            RolePermissionModel.is_deleted.is_(False),
        )
        .distinct()
        .order_by(PermissionModel.name.asc())
    )
    return list((await session.scalars(stmt)).all())


class SqlRbacQueryPort(RbacQueryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_user_authorization(self, user_id: int) -> ActorAuthorizationDto:
        role_rows = (
            await self._session.execute(
                select(RoleModel.id, RoleModel.name, RoleModel.is_superuser)
                .join(UserRoleModel, UserRoleModel.role_id == RoleModel.id)
                .where(UserRoleModel.user_id == user_id)
                .order_by(RoleModel.id.asc())
            )
        ).all()
        role_ids = [int(row.id) for row in role_rows]
        role_names = tuple(str(row.name) for row in role_rows)
        permissions = frozenset(
            await _permission_names_for_roles(self._session, role_ids)
        )
        is_superuser = any(bool(row.is_superuser) for row in role_rows)
        return ActorAuthorizationDto(
            user_id=user_id,
            role_names=role_names,
            permissions=permissions,
            is_superuser=is_superuser,
        )

    async def verify_api_key(self, raw_api_key: str) -> ApiKeyPrincipalDto | None:
        if not raw_api_key or not raw_api_key.startswith("sk-"):
            return None
        prefix = raw_api_key[:6]
        candidates = (
            await self._session.scalars(
                select(RoleApiKeyModel).where(
                    RoleApiKeyModel.prefix == prefix,
                    RoleApiKeyModel.is_active.is_(True),
                    RoleApiKeyModel.is_deleted.is_(False),
                )
            )
        ).all()
        for candidate in candidates:
            if not verify_password(raw_api_key, candidate.key_hash):
                continue
            role = await self._session.get(RoleModel, candidate.role_id)
            if role is None:
                continue
            permissions = frozenset(
                await _permission_names_for_roles(self._session, [candidate.role_id])
            )
            return ApiKeyPrincipalDto(
                key_id=candidate.id,
                name=candidate.name,
                role_names=(role.name,),
                permissions=permissions,
                is_superuser=bool(role.is_superuser),
            )
        return None


class SqlRbacAssignmentPort(RbacAssignmentPort):
    """SQL role-assignment adapter.

    ``set_user_roles``/``assign_default_role`` commit on their own (used by the
    RBAC HTTP endpoint and the worker). The ``replace_user_roles`` and
    ``ensure_default_role`` variants skip the commit so a caller's Unit of Work
    can persist user profile, role links and outbox events atomically.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _ensure_default_role(self, user_id: int) -> None:
        existing_any = (
            await self._session.scalars(
                select(UserRoleModel.id)
                .where(UserRoleModel.user_id == user_id)
                .limit(1)
            )
        ).first()
        if existing_any is not None:
            # Never stack the default teammate role on custom assignments.
            return

        role = (
            await self._session.scalars(
                select(RoleModel).where(
                    func.lower(RoleModel.name) == RoleType.TEAMMATE.value
                )
            )
        ).first()
        if role is None:
            role = RoleModel(
                name=RoleType.TEAMMATE.value,
                description="Thành viên",
                is_system=True,
                is_superuser=False,
            )
            self._session.add(role)
            await self._session.flush()

        existing = (
            await self._session.scalars(
                select(UserRoleModel).where(
                    UserRoleModel.user_id == user_id,
                    UserRoleModel.role_id == role.id,
                )
            )
        ).first()
        if existing is None:
            self._session.add(UserRoleModel(user_id=user_id, role_id=role.id))
        await self._session.flush()

    async def assign_default_role(self, user_id: int) -> None:
        await self._ensure_default_role(user_id)
        await self._session.commit()

    async def ensure_default_role(self, user_id: int) -> None:
        await self._ensure_default_role(user_id)

    async def _replace_user_roles(
        self, user_id: int, role_ids: Sequence[int]
    ) -> None:
        desired = list(dict.fromkeys(int(rid) for rid in role_ids))
        if desired:
            found = set(
                (
                    await self._session.scalars(
                        select(RoleModel.id).where(RoleModel.id.in_(desired))
                    )
                ).all()
            )
            missing = [rid for rid in desired if rid not in found]
            if missing:
                raise ValidationDomainError(
                    "Một hoặc nhiều vai trò không tồn tại",
                    details={"missing_role_ids": ",".join(str(x) for x in missing)},
                )
        await self._session.execute(
            delete(UserRoleModel).where(UserRoleModel.user_id == user_id)
        )
        for role_id in desired:
            self._session.add(UserRoleModel(user_id=user_id, role_id=role_id))
        await self._session.flush()

    async def set_user_roles(
        self, user_id: int, role_ids: Sequence[int]
    ) -> None:
        await self._replace_user_roles(user_id, role_ids)
        await self._session.commit()

    async def replace_user_roles(
        self, user_id: int, role_ids: Sequence[int]
    ) -> None:
        await self._replace_user_roles(user_id, role_ids)


class SqlRbacReadPort(RbacReadPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _permission_responses_for_role(
        self, role_id: int
    ) -> list[PermissionResponse]:
        rows = (
            await self._session.scalars(
                select(PermissionModel)
                .join(
                    RolePermissionModel,
                    RolePermissionModel.permission_id == PermissionModel.id,
                )
                .where(
                    RolePermissionModel.role_id == role_id,
                    RolePermissionModel.is_deleted.is_(False),
                )
                .order_by(PermissionModel.id.asc())
            )
        ).all()
        return [
            PermissionResponse(
                id=row.id,
                name=row.name,
                description=row.description,
                resource=row.resource,
                action=row.action,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
            for row in rows
        ]

    async def list_roles(self) -> list[RoleResponse]:
        roles = (
            await self._session.scalars(
                select(RoleModel).order_by(RoleModel.id.asc())
            )
        ).all()
        result: list[RoleResponse] = []
        for role in roles:
            result.append(
                RoleResponse(
                    id=role.id,
                    name=role.name,
                    description=role.description,
                    is_system=role.is_system,
                    is_superuser=role.is_superuser,
                    permissions=await self._permission_responses_for_role(role.id),
                    created_at=role.created_at,
                    updated_at=role.updated_at,
                )
            )
        return result

    async def get_role(self, role_id: int) -> RoleResponse | None:
        role = await self._session.get(RoleModel, role_id)
        if role is None:
            return None
        return RoleResponse(
            id=role.id,
            name=role.name,
            description=role.description,
            is_system=role.is_system,
            is_superuser=role.is_superuser,
            permissions=await self._permission_responses_for_role(role.id),
            created_at=role.created_at,
            updated_at=role.updated_at,
        )

    async def list_permissions(self) -> list[PermissionResponse]:
        rows = (
            await self._session.scalars(
                select(PermissionModel).order_by(
                    PermissionModel.resource.asc(),
                    PermissionModel.action.asc(),
                    PermissionModel.name.asc(),
                )
            )
        ).all()
        return [
            PermissionResponse(
                id=row.id,
                name=row.name,
                description=row.description,
                resource=row.resource,
                action=row.action,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
            for row in rows
        ]

    async def get_user_roles(self, user_id: int) -> UserRolesResponse:
        role_rows = (
            await self._session.execute(
                select(RoleModel.id, RoleModel.name)
                .join(UserRoleModel, UserRoleModel.role_id == RoleModel.id)
                .where(UserRoleModel.user_id == user_id)
                .order_by(RoleModel.id.asc())
            )
        ).all()
        role_ids = [int(row.id) for row in role_rows]
        role_names = [str(row.name) for row in role_rows]
        permissions = await _permission_names_for_roles(self._session, role_ids)
        return UserRolesResponse(
            user_id=user_id,
            role_ids=role_ids,
            role_names=role_names,
            permissions=permissions,
        )

    async def list_role_api_keys(self, role_id: int) -> list[RoleApiKeyResponse]:
        rows = (
            await self._session.scalars(
                select(RoleApiKeyModel)
                .where(
                    RoleApiKeyModel.role_id == role_id,
                    RoleApiKeyModel.is_deleted.is_(False),
                )
                .order_by(RoleApiKeyModel.id.asc())
            )
        ).all()
        return [
            RoleApiKeyResponse(
                id=row.id,
                name=row.name,
                prefix=row.prefix,
                is_active=row.is_active,
                created_at=row.created_at,
                role_id=row.role_id,
            )
            for row in rows
        ]


__all__ = [
    "SqlRbacAssignmentPort",
    "SqlRbacQueryPort",
    "SqlRbacReadPort",
]
