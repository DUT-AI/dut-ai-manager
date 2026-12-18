"""Isolated Account ORM model — no cross-module imports/relationships."""

from __future__ import annotations

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.auth.domain.entity import Account as AccountEntity
from app.shared.infrastructure.base_model import Base, SQLAlchemyTimestampMixin


class AccountModel(SQLAlchemyTimestampMixin, Base):
    """ORM mapping for ``accounts`` without any ``UserModel`` relationship."""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    hash_password: Mapped[str] = mapped_column(String(255))
    user_id: Mapped[int | None] = mapped_column(
        Integer, unique=True, index=True, default=None
    )

    def to_entity(self) -> AccountEntity:
        return AccountEntity(
            id=self.id,
            hash_password=self.hash_password,
            user_id=self.user_id,
            is_deleted=self.is_deleted,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    @classmethod
    def from_entity(cls, entity: AccountEntity) -> AccountModel:
        return cls(
            id=entity.id,
            hash_password=entity.hash_password,
            user_id=entity.user_id,
            is_deleted=entity.is_deleted,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


__all__ = ["AccountModel"]
