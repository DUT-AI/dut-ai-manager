"""Isolated User ORM model — owns the ``users`` table only."""

from __future__ import annotations

from sqlalchemy import Enum as SQLEnum
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyTimestampMixin,
)
from app.user.domain.entity import User, UserStatus


class UserModel(SQLAlchemyTimestampMixin, Base):
    """ORM mapping for ``users`` with zero cross-module relationships."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255))
    phone_number: Mapped[str | None] = mapped_column(String(20), default=None)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default="Asia/Ho_Chi_Minh"
    )
    status: Mapped[UserStatus] = mapped_column(
        SQLEnum(UserStatus, native_enum=False, length=50),
        default=UserStatus.ACTIVE,
    )
    discord_id: Mapped[str | None] = mapped_column(
        String(255), default=None, index=True
    )
    check_in_card_code: Mapped[str | None] = mapped_column(
        String(64), default=None, unique=True, index=True
    )
    zalo_id: Mapped[str | None] = mapped_column(String(255), default=None, index=True)
    zalo_bot_id: Mapped[str | None] = mapped_column(
        String(255), default=None, index=True
    )
    zalo_bind_code: Mapped[str | None] = mapped_column(
        String(10), default=None, index=True
    )
    avatar_url: Mapped[str | None] = mapped_column(default=None)

    def to_entity(self) -> User:
        return User(
            id=self.id,
            name=self.name,
            phone_number=self.phone_number,
            email=self.email,
            timezone=self.timezone,
            status=self.status,
            discord_id=self.discord_id,
            check_in_card_code=self.check_in_card_code,
            zalo_id=self.zalo_id,
            zalo_bot_id=self.zalo_bot_id,
            zalo_bind_code=self.zalo_bind_code,
            avatar_url=self.avatar_url,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: User) -> UserModel:
        return cls(
            id=entity.id,
            name=entity.name,
            phone_number=entity.phone_number,
            email=entity.email,
            timezone=entity.timezone,
            status=entity.status,
            discord_id=entity.discord_id,
            check_in_card_code=entity.check_in_card_code,
            zalo_id=entity.zalo_id,
            zalo_bot_id=entity.zalo_bot_id,
            zalo_bind_code=entity.zalo_bind_code,
            avatar_url=entity.avatar_url,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )
