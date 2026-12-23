"""Async Permission Catalog synchronization with advisory lock and pruning."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import NamedTuple

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.permissions import PermissionSpec, get_permission_catalog

ADVISORY_LOCK_KEY = 860860
SYSTEM_ROLES: tuple[tuple[str, str, bool, bool], ...] = (
    ("superadmin", "Quản trị viên tối cao", True, True),
    ("teammate", "Thành viên", True, False),
)


class _ExistingPermissionRow(NamedTuple):
    """Typed projection of one row from the ``permissions`` table."""

    id: int
    name: str
    resource: str
    action: str
    description: str | None


class _ExistingRoleRow(NamedTuple):
    """Typed projection of one row from the ``roles`` table."""

    id: int
    is_system: bool
    is_superuser: bool


@dataclass(frozen=True, slots=True)
class PermissionSyncResult:
    """Summary returned by one idempotent catalog sync run."""

    created: int
    updated: int
    deleted: int
    system_roles_ensured: int


class PermissionCatalogSyncService:
    """Upsert catalog permissions, prune stale rows and ensure system roles."""

    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        self._session_factory = session_factory

    async def execute(self) -> PermissionSyncResult:
        catalog = get_permission_catalog()
        catalog_names = {spec.code for spec in catalog}

        async with self._session_factory() as session:
            async with session.begin():
                await session.execute(
                    text("SELECT pg_advisory_xact_lock(:key)"),
                    {"key": ADVISORY_LOCK_KEY},
                )

                existing_rows = (
                    await session.execute(
                        text(
                            "SELECT id, name, resource, action, description "
                            "FROM permissions"
                        )
                    )
                ).all()
                existing_by_name: dict[str, _ExistingPermissionRow] = {
                    str(row.name): _ExistingPermissionRow(
                        id=int(row.id),
                        name=str(row.name),
                        resource=str(row.resource),
                        action=str(row.action),
                        description=(
                            None if row.description is None
                            else str(row.description)
                        ),
                    )
                    for row in existing_rows
                }

                created = 0
                updated = 0
                for spec in catalog:
                    await self._upsert_permission(
                        session, spec, existing_by_name
                    )
                    if spec.code not in existing_by_name:
                        created += 1
                    else:
                        row = existing_by_name[spec.code]
                        if (
                            row.resource != spec.resource
                            or row.action != spec.action
                            or row.description != spec.description
                        ):
                            updated += 1

                stale_names = sorted(set(existing_by_name) - catalog_names)
                deleted = 0
                for stale_name in stale_names:
                    stale_id = int(existing_by_name[stale_name].id)
                    await session.execute(
                        text(
                            "DELETE FROM role_permissions "
                            "WHERE permission_id = :permission_id"
                        ),
                        {"permission_id": stale_id},
                    )
                    await session.execute(
                        text("DELETE FROM permissions WHERE id = :permission_id"),
                        {"permission_id": stale_id},
                    )
                    deleted += 1

                system_roles_ensured = await self._ensure_system_roles(session)

        return PermissionSyncResult(
            created=created,
            updated=updated,
            deleted=deleted,
            system_roles_ensured=system_roles_ensured,
        )

    async def _upsert_permission(
        self,
        session: AsyncSession,
        spec: PermissionSpec,
        existing_by_name: Mapping[str, _ExistingPermissionRow],
    ) -> None:
        if spec.code not in existing_by_name:
            await session.execute(
                text(
                    "INSERT INTO permissions "
                    "(name, description, resource, action, created_at, updated_at) "
                    "VALUES (:name, :description, :resource, :action, NOW(), NOW())"
                ),
                {
                    "name": spec.code,
                    "description": spec.description,
                    "resource": spec.resource,
                    "action": spec.action,
                },
            )
            return
        row = existing_by_name[spec.code]
        if (
            str(row.resource) == spec.resource
            and str(row.action) == spec.action
            and row.description == spec.description
        ):
            return
        await session.execute(
            text(
                "UPDATE permissions "
                "SET resource = :resource, action = :action, "
                "description = :description, updated_at = NOW() "
                "WHERE name = :name"
            ),
            {
                "name": spec.code,
                "description": spec.description,
                "resource": spec.resource,
                "action": spec.action,
            },
        )

    async def _ensure_system_roles(
        self, session: AsyncSession
    ) -> int:
        ensured = 0
        for name, description, is_system, is_superuser in SYSTEM_ROLES:
            role_row = (
                await session.execute(
                    text(
                        "SELECT id, is_system, is_superuser FROM roles "
                        "WHERE LOWER(name) = LOWER(:name)"
                    ),
                    {"name": name},
                )
            ).first()
            if role_row is None:
                await session.execute(
                    text(
                        "INSERT INTO roles "
                        "(name, description, is_system, is_superuser, "
                        "created_at, updated_at) "
                        "VALUES (:name, :description, :is_system, "
                        ":is_superuser, NOW(), NOW())"
                    ),
                    {
                        "name": name,
                        "description": description,
                        "is_system": is_system,
                        "is_superuser": is_superuser,
                    },
                )
                ensured += 1
                continue
            existing_role = _ExistingRoleRow(
                id=int(role_row.id),
                is_system=bool(role_row.is_system),
                is_superuser=bool(role_row.is_superuser),
            )
            if (
                existing_role.is_system != is_system
                or existing_role.is_superuser != is_superuser
            ):
                await session.execute(
                    text(
                        "UPDATE roles SET is_system = :is_system, "
                        "is_superuser = :is_superuser, updated_at = NOW() "
                        "WHERE id = :role_id"
                    ),
                    {
                        "role_id": existing_role.id,
                        "is_system": is_system,
                        "is_superuser": is_superuser,
                    },
                )
            ensured += 1
        return ensured


__all__ = [
    "ADVISORY_LOCK_KEY",
    "PermissionCatalogSyncService",
    "PermissionSyncResult",
    "SYSTEM_ROLES",
]
