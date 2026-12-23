"""Isolated ORM model for ``bonus_points`` (schema head 053)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.bonus_point.domain.entity import BonusLedgerEntry
from app.bonus_point.domain.value_objects import BonusEntryType, BonusSourceType
from app.shared.domain.datetime_types import ensure_utc
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
)


class BonusPointModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``bonus_points`` without soft-delete or user relationships."""

    __tablename__ = "bonus_points"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    points: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(500))
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), index=True
    )
    entry_type: Mapped[str] = mapped_column(String(20))
    reference_entry_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("bonus_points.id"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(String(40))
    source_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    def to_entity(self) -> BonusLedgerEntry:
        return BonusLedgerEntry(
            id=self.id,
            user_id=self.user_id,
            entry_type=BonusEntryType(self.entry_type),
            points=self.points,
            activity_type=self.type,
            reference_entry_id=self.reference_entry_id,
            source_type=BonusSourceType(self.source_type),
            source_id=self.source_id,
            reason=self.reason,
            occurred_at=ensure_utc(self.date),
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at or datetime.now(UTC),
            updated_at=self.updated_at or datetime.now(UTC),
        )

    @classmethod
    def from_entity(cls, entity: BonusLedgerEntry) -> BonusPointModel:
        return cls(
            id=entity.id,
            points=entity.points,
            reason=entity.reason,
            date=ensure_utc(entity.occurred_at),
            type=entity.activity_type,
            user_id=entity.user_id,
            entry_type=entity.entry_type.value,
            reference_entry_id=entity.reference_entry_id,
            source_type=entity.source_type.value,
            source_id=entity.source_id,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


__all__ = ["BonusPointModel"]
