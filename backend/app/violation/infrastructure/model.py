"""Isolated ORM model for ``violations`` (schema head 053)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.domain.datetime_types import ensure_utc
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
)
from app.violation.domain.constants import (
    ViolationEntryType,
    ViolationSourceType,
)
from app.violation.domain.entity import ViolationLedgerEntry


class ViolationModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for ``violations`` without soft-delete or user relationships."""

    __tablename__ = "violations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    reason: Mapped[str] = mapped_column(String(500))
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), index=True
    )
    entry_type: Mapped[str] = mapped_column(String(20))
    weight_delta: Mapped[int] = mapped_column(Integer)
    reference_entry_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("violations.id"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(String(40))
    source_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    def to_entity(self) -> ViolationLedgerEntry:
        return ViolationLedgerEntry(
            id=self.id,
            user_id=self.user_id,
            entry_type=ViolationEntryType(self.entry_type),
            weight_delta=self.weight_delta,
            reference_entry_id=self.reference_entry_id,
            source_type=ViolationSourceType(self.source_type),
            source_id=self.source_id,
            reason=self.reason,
            occurred_at=ensure_utc(self.date),
            created_by=self.created_by,
            updated_by=self.updated_by,
            created_at=self.created_at or datetime.now(UTC),
            updated_at=self.updated_at or datetime.now(UTC),
        )

    @classmethod
    def from_entity(cls, entity: ViolationLedgerEntry) -> ViolationModel:
        return cls(
            id=entity.id,
            reason=entity.reason,
            date=ensure_utc(entity.occurred_at),
            user_id=entity.user_id,
            entry_type=entity.entry_type.value,
            weight_delta=entity.weight_delta,
            reference_entry_id=entity.reference_entry_id,
            source_type=entity.source_type.value,
            source_id=entity.source_id,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


__all__ = ["ViolationModel"]
