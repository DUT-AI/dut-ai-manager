"""Async write repository for the ``user`` aggregate."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ResourceConflictError,
)
from app.user.application.ports import UserRepositoryPort
from app.user.domain.entity import User
from app.user.infrastructure.model import UserModel


class AsyncUserRepository(UserRepositoryPort):
    """Command-side repository bound to the request/UoW AsyncSession."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, user: User) -> User:
        model = UserModel.from_entity(user)
        self.session.add(model)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise ResourceConflictError(
                "Email hoặc mã thẻ check-in đã tồn tại",
                details={"email": user.email},
            ) from exc
        if model.id is not None:
            user.assign_id(model.id)
        user.created_at = model.created_at
        user.updated_at = model.updated_at
        return user

    async def update(self, user: User) -> User:
        if user.id is None:
            raise EntityNotFoundError("Không tìm thấy người dùng")
        model = await self.session.get(UserModel, user.id)
        if model is None or model.is_deleted:
            raise EntityNotFoundError(
                "Không tìm thấy người dùng", details={"user_id": user.id}
            )
        model.name = user.name
        model.email = user.email
        model.phone_number = user.phone_number
        model.timezone = user.timezone
        model.status = user.status
        model.discord_id = user.discord_id
        model.check_in_card_code = user.check_in_card_code
        model.zalo_id = user.zalo_id
        model.zalo_bot_id = user.zalo_bot_id
        model.zalo_bind_code = user.zalo_bind_code
        model.avatar_url = user.avatar_url
        self.session.add(model)
        await self.session.flush()
        user.updated_at = model.updated_at
        return user

    async def get_by_id(self, user_id: int) -> User | None:
        model = await self.session.get(UserModel, user_id)
        if model is None or model.is_deleted:
            return None
        return model.to_entity()

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(UserModel).where(
            func.lower(UserModel.email) == email.strip().lower(),
            UserModel.is_deleted.is_(False),
        )
        model = await self.session.scalars(stmt)
        found = model.first()
        return found.to_entity() if found else None

    async def get_by_check_in_card_code(self, code: str) -> User | None:
        cleaned = code.strip()
        if not cleaned:
            return None
        stmt = select(UserModel).where(
            UserModel.check_in_card_code == cleaned,
            UserModel.is_deleted.is_(False),
        )
        found = await self.session.scalars(stmt)
        model = found.first()
        return model.to_entity() if model else None


__all__ = ["AsyncUserRepository"]
