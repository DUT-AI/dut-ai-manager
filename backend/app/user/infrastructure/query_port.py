"""Pure async SQL projections implementing user's public and read ports."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import bindparam, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.user.application.dtos import (
    UserOptionDto,
    UserResponseDto,
    UserStatus,
)
from app.user.application.ports import UserReadPort
from app.user.contracts import UserContactDto, UserQueryPort, UserSummaryDto
from app.user.infrastructure.model import UserModel


def _is_active(status: UserStatus, is_deleted: bool) -> bool:
    return status == UserStatus.ACTIVE and not is_deleted


def _summary_from_row(row: Any) -> UserSummaryDto:
    return UserSummaryDto(
        id=row.id,
        name=row.name,
        email=row.email,
        avatar_url=row.avatar_url,
        timezone=row.timezone,
        is_active=_is_active(row.status, row.is_deleted),
    )


def _response_from_model(
    model: UserModel,
    *,
    role_ids: Sequence[int] = (),
    role_names: Sequence[str] = (),
    permissions: Sequence[str] = (),
) -> UserResponseDto:
    return UserResponseDto(
        id=model.id,
        name=model.name,
        email=model.email,
        phone_number=model.phone_number,
        status=model.status,
        discord_id=model.discord_id,
        timezone=model.timezone,
        avatar_url=model.avatar_url,
        zalo_bot_id=model.zalo_bot_id,
        role_ids=list(role_ids),
        role_names=list(role_names),
        permissions=list(permissions),
        check_in_card_code_configured=bool(model.check_in_card_code),
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


async def _load_roles_for_users(
    session: AsyncSession, user_ids: Sequence[int]
) -> dict[int, tuple[list[int], list[str]]]:
    """Batch-load role ids/names from the RBAC junction table (read-only)."""
    if not user_ids:
        return {}
    ids = list(dict.fromkeys(int(uid) for uid in user_ids))
    stmt = text(
        "SELECT ur.user_id AS user_id, r.id AS role_id, r.name AS role_name "
        "FROM user_roles ur "
        "JOIN roles r ON r.id = ur.role_id "
        "WHERE ur.user_id IN :user_ids "
        "ORDER BY r.id ASC"
    ).bindparams(bindparam("user_ids", expanding=True))
    rows = (await session.execute(stmt, {"user_ids": ids})).all()
    result: dict[int, tuple[list[int], list[str]]] = {
        uid: ([], []) for uid in ids
    }
    for row in rows:
        role_ids, role_names = result[int(row.user_id)]
        role_ids.append(int(row.role_id))
        role_names.append(str(row.role_name))
    return result


async def _load_permissions_for_users(
    session: AsyncSession, user_ids: Sequence[int]
) -> dict[int, list[str]]:
    """Batch-load effective permission names granted through RBAC roles."""
    if not user_ids:
        return {}
    ids = list(dict.fromkeys(int(uid) for uid in user_ids))
    stmt = text(
        "SELECT DISTINCT ur.user_id AS user_id, p.name AS permission_name "
        "FROM user_roles ur "
        "JOIN role_permissions rp "
        "ON rp.role_id = ur.role_id AND rp.is_deleted = false "
        "JOIN permissions p ON p.id = rp.permission_id "
        "WHERE ur.user_id IN :user_ids "
        "ORDER BY p.name ASC"
    ).bindparams(bindparam("user_ids", expanding=True))
    rows = (await session.execute(stmt, {"user_ids": ids})).all()
    result: dict[int, list[str]] = {uid: [] for uid in ids}
    for row in rows:
        result[int(row.user_id)].append(str(row.permission_name))
    return result


class SqlUserQueryPort(UserQueryPort, UserReadPort):
    """Read-side SQL projections on a request-scoped AsyncSession."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_summary(self, user_id: int) -> UserSummaryDto | None:
        stmt = select(
            UserModel.id,
            UserModel.name,
            UserModel.email,
            UserModel.avatar_url,
            UserModel.timezone,
            UserModel.status,
            UserModel.is_deleted,
        ).where(UserModel.id == user_id, UserModel.is_deleted.is_(False))
        row = (await self.session.execute(stmt)).first()
        return _summary_from_row(row) if row else None

    async def get_summaries_by_ids(
        self, user_ids: Sequence[int]
    ) -> dict[int, UserSummaryDto]:
        ids = list(dict.fromkeys(user_ids))
        if not ids:
            return {}
        stmt = select(
            UserModel.id,
            UserModel.name,
            UserModel.email,
            UserModel.avatar_url,
            UserModel.timezone,
            UserModel.status,
            UserModel.is_deleted,
        ).where(UserModel.id.in_(ids), UserModel.is_deleted.is_(False))
        rows = (await self.session.execute(stmt)).all()
        return {row.id: _summary_from_row(row) for row in rows}

    async def get_contact(self, user_id: int) -> UserContactDto | None:
        stmt = select(
            UserModel.id,
            UserModel.name,
            UserModel.email,
            UserModel.discord_id,
            UserModel.zalo_id,
            UserModel.zalo_bot_id,
            UserModel.timezone,
            UserModel.status,
            UserModel.is_deleted,
            UserModel.check_in_card_code,
        ).where(UserModel.id == user_id, UserModel.is_deleted.is_(False))
        row = (await self.session.execute(stmt)).first()
        if row is None:
            return None
        return UserContactDto(
            id=row.id,
            name=row.name,
            email=row.email,
            discord_id=row.discord_id,
            zalo_id=row.zalo_id,
            zalo_bot_id=row.zalo_bot_id,
            timezone=row.timezone,
            is_active=_is_active(row.status, row.is_deleted),
            check_in_card_code_configured=bool(row.check_in_card_code),
        )

    async def list_active_user_ids(self) -> list[int]:
        stmt = (
            select(UserModel.id)
            .where(
                UserModel.is_deleted.is_(False),
                UserModel.status == UserStatus.ACTIVE,
            )
            .order_by(UserModel.id.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_summary_by_email(self, email: str) -> UserSummaryDto | None:
        cleaned = (email or "").strip().lower()
        if not cleaned:
            return None
        stmt = (
            select(
                UserModel.id,
                UserModel.name,
                UserModel.email,
                UserModel.avatar_url,
                UserModel.timezone,
                UserModel.status,
                UserModel.is_deleted,
            )
            .where(
                func.lower(UserModel.email) == cleaned,
                UserModel.is_deleted.is_(False),
            )
            .limit(1)
        )
        row = (await self.session.execute(stmt)).first()
        return _summary_from_row(row) if row else None

    async def get_summary_by_card_code(
        self, card_code: str
    ) -> UserSummaryDto | None:
        cleaned = (card_code or "").strip()
        if not cleaned:
            return None
        stmt = (
            select(
                UserModel.id,
                UserModel.name,
                UserModel.email,
                UserModel.avatar_url,
                UserModel.timezone,
                UserModel.status,
                UserModel.is_deleted,
            )
            .where(
                UserModel.check_in_card_code == cleaned,
                UserModel.is_deleted.is_(False),
            )
            .limit(1)
        )
        row = (await self.session.execute(stmt)).first()
        return _summary_from_row(row) if row else None

    async def get_summary_by_phone_numbers(
        self, phone_numbers: Sequence[str]
    ) -> UserSummaryDto | None:
        candidates = [p.strip() for p in phone_numbers if p and p.strip()]
        if not candidates:
            return None
        stmt = (
            select(
                UserModel.id,
                UserModel.name,
                UserModel.email,
                UserModel.avatar_url,
                UserModel.timezone,
                UserModel.status,
                UserModel.is_deleted,
            )
            .where(
                UserModel.phone_number.in_(candidates),
                UserModel.is_deleted.is_(False),
            )
            .limit(1)
        )
        row = (await self.session.execute(stmt)).first()
        return _summary_from_row(row) if row else None

    async def list_users(
        self,
        *,
        page: int,
        page_size: int,
        keyword: str | None = None,
        role: str | None = None,
        status: UserStatus | None = None,
    ) -> tuple[list[UserResponseDto], int]:
        conditions: list[Any] = [UserModel.is_deleted.is_(False)]
        if keyword:
            pattern = f"%{keyword.strip()}%"
            conditions.append(
                or_(
                    UserModel.name.ilike(pattern),
                    UserModel.email.ilike(pattern),
                )
            )
        if status:
            conditions.append(UserModel.status == status)
        if role:
            conditions.append(
                text(
                    "EXISTS (SELECT 1 FROM user_roles ur "
                    "JOIN roles r ON r.id = ur.role_id "
                    "WHERE ur.user_id = users.id "
                    "AND lower(r.name) = lower(:role_filter))"
                ).bindparams(role_filter=role)
            )

        total = (
            await self.session.scalar(
                select(func.count(UserModel.id)).where(*conditions)
            )
            or 0
        )
        offset = (page - 1) * page_size
        stmt = (
            select(UserModel)
            .where(*conditions)
            .order_by(UserModel.created_at.desc(), UserModel.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        models = (await self.session.scalars(stmt)).all()
        if not models:
            return [], int(total)
        user_ids = [int(model.id) for model in models]
        roles_map = await _load_roles_for_users(self.session, user_ids)
        permissions_map = await _load_permissions_for_users(
            self.session, user_ids
        )
        responses = []
        for model in models:
            role_ids, role_names = roles_map.get(int(model.id), ([], []))
            responses.append(
                _response_from_model(
                    model,
                    role_ids=role_ids,
                    role_names=role_names,
                    permissions=permissions_map.get(int(model.id), []),
                )
            )
        return responses, int(total)

    async def get_user_detail(self, user_id: int) -> UserResponseDto | None:
        stmt = select(UserModel).where(
            UserModel.id == user_id, UserModel.is_deleted.is_(False)
        )
        model = (await self.session.scalars(stmt)).first()
        if model is None:
            return None
        roles_map = await _load_roles_for_users(self.session, [int(model.id)])
        permissions_map = await _load_permissions_for_users(
            self.session, [int(model.id)]
        )
        role_ids, role_names = roles_map.get(int(model.id), ([], []))
        return _response_from_model(
            model,
            role_ids=role_ids,
            role_names=role_names,
            permissions=permissions_map.get(int(model.id), []),
        )

    async def list_options(self) -> list[UserOptionDto]:
        stmt = (
            select(
                UserModel.id,
                UserModel.name,
                UserModel.email,
                UserModel.avatar_url,
            )
            .where(
                UserModel.is_deleted.is_(False),
                UserModel.status == UserStatus.ACTIVE,
            )
            .order_by(UserModel.name.asc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            UserOptionDto(
                id=row.id,
                name=row.name,
                email=row.email,
                avatar_url=row.avatar_url,
            )
            for row in rows
        ]


__all__ = ["SqlUserQueryPort"]
