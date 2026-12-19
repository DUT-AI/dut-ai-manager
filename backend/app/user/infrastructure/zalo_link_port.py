"""Async adapter implementing ``UserZaloLinkPort`` on the ``users`` table."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.domain.exceptions import EntityNotFoundError
from app.user.contracts import UserSummaryDto, UserZaloLinkPort
from app.user.domain.entity import UserStatus
from app.user.infrastructure.model import UserModel


class SqlUserZaloLinkPort(UserZaloLinkPort):
    """Update Zalo linkage fields on the caller's request-scoped ``AsyncSession``."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def bind_zalo_id(self, user_id: int, zalo_id: str) -> None:
        cleaned = zalo_id.strip()
        if not cleaned:
            raise EntityNotFoundError(
                "Không tìm thấy người dùng để liên kết Zalo",
                details={"user_id": user_id},
            )
        result = await self._session.execute(
            update(UserModel)
            .where(UserModel.id == user_id, UserModel.is_deleted.is_(False))
            .values(zalo_id=cleaned, updated_at=datetime.now(UTC))
        )
        if cast(CursorResult, result).rowcount == 0:
            raise EntityNotFoundError(
                "Không tìm thấy người dùng", details={"user_id": user_id}
            )

    async def set_zalo_bind_code(self, user_id: int, bind_code: str) -> None:
        cleaned = bind_code.strip()
        result = await self._session.execute(
            update(UserModel)
            .where(UserModel.id == user_id, UserModel.is_deleted.is_(False))
            .values(zalo_bind_code=cleaned, updated_at=datetime.now(UTC))
        )
        if cast(CursorResult, result).rowcount == 0:
            raise EntityNotFoundError(
                "Người dùng không tồn tại", details={"user_id": user_id}
            )

    async def bind_zalo_bot_by_code(
        self, bind_code: str, zalo_bot_id: str
    ) -> UserSummaryDto | None:
        cleaned_code = bind_code.strip().upper()
        if not cleaned_code:
            return None
        stmt = select(UserModel).where(
            UserModel.zalo_bind_code == cleaned_code,
            UserModel.is_deleted.is_(False),
        )
        model = (await self._session.scalars(stmt)).first()
        if model is None:
            return None
        model.zalo_bot_id = zalo_bot_id.strip()
        model.zalo_bind_code = None
        model.updated_at = datetime.now(UTC)
        await self._session.flush()
        return UserSummaryDto(
            id=model.id,
            name=model.name,
            email=model.email,
            avatar_url=model.avatar_url,
            timezone=model.timezone,
            is_active=model.status == UserStatus.ACTIVE and not model.is_deleted,
        )


__all__ = ["SqlUserZaloLinkPort"]
