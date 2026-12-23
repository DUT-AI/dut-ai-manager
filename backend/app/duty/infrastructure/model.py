"""Isolated CleaningDuty ORM model — no cross-module relationships/imports."""

from __future__ import annotations

from datetime import UTC, date, datetime, time

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text, Time
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from app.duty.domain.entity import CleaningDuty, DutyChecklistItem, DutyStatus
from app.shared.infrastructure.base_model import (
    Base,
    SQLAlchemyAuditTimestampMixin,
)


class DutyChecklistJSON(TypeDecorator[list[DutyChecklistItem]]):
    """Strongly-typed JSONB column mapping ``list[DutyChecklistItem]``."""

    impl = JSONB
    cache_ok = True

    def process_bind_param(
        self, value: object, dialect: object
    ) -> list[dict[str, object]] | None:
        if value is None:
            return None
        if isinstance(value, list):
            items: list[dict[str, object]] = []
            for raw in value:
                if isinstance(raw, DutyChecklistItem):
                    items.append(dict(raw.model_dump()))
            return items
        return []

    def process_result_value(
        self, value: object, dialect: object
    ) -> list[DutyChecklistItem] | None:
        if value is None:
            return None
        if not isinstance(value, list):
            return []
        result: list[DutyChecklistItem] = []
        for raw in value:
            if isinstance(raw, DutyChecklistItem):
                result.append(raw)
            elif isinstance(raw, dict):
                result.append(DutyChecklistItem.model_validate(raw))
        return result


def _ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class CleaningDutyModel(SQLAlchemyAuditTimestampMixin, Base):
    """ORM mapping for the ``cleaning_duties`` table."""

    __tablename__ = "cleaning_duties"
    __table_args__ = (
        Index("ix_cleaning_duties_team_id_gin", "team_id", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    duty_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    team_id: Mapped[list[int]] = mapped_column(JSONB, nullable=False, default=list)
    meeting_id: Mapped[int | None] = mapped_column(
        ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default=DutyStatus.PENDING.value
    )

    responsible_ids: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    random_round: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    checklist: Mapped[list[DutyChecklistItem]] = mapped_column(
        DutyChecklistJSON, nullable=False, default=list
    )

    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_image_urls: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    submitted_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rejected_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    rejected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    def to_entity(self) -> CleaningDuty:
        return CleaningDuty(
            id=self.id,
            duty_date=self.duty_date,
            start_time=self.start_time,
            end_time=self.end_time,
            team_ids=list(self.team_id or []),
            meeting_id=self.meeting_id,
            status=DutyStatus(self.status),
            responsible_ids=list(self.responsible_ids or []),
            random_round=self.random_round or 1,
            checklist=list(self.checklist or []),
            note=self.note,
            evidence_image_urls=list(self.evidence_image_urls or []),
            submitted_by=self.submitted_by,
            submitted_at=_ensure_utc(self.submitted_at),
            rejection_reason=self.rejection_reason,
            approved_by=self.approved_by,
            approved_at=_ensure_utc(self.approved_at),
            rejected_by=self.rejected_by,
            rejected_at=_ensure_utc(self.rejected_at),
            created_at=self.created_at,
            updated_at=self.updated_at,
            created_by=self.created_by,
            updated_by=self.updated_by,
        )

    @classmethod
    def from_entity(cls, entity: CleaningDuty) -> CleaningDutyModel:
        return cls(
            id=entity.id,
            duty_date=entity.duty_date,
            start_time=entity.start_time,
            end_time=entity.end_time,
            team_id=list(entity.team_ids),
            meeting_id=entity.meeting_id,
            status=entity.status.value,
            responsible_ids=list(entity.responsible_ids),
            random_round=entity.random_round or 1,
            checklist=list(entity.checklist),
            note=entity.note,
            evidence_image_urls=list(entity.evidence_image_urls),
            submitted_by=entity.submitted_by,
            submitted_at=entity.submitted_at,
            rejection_reason=entity.rejection_reason,
            approved_by=entity.approved_by,
            approved_at=entity.approved_at,
            rejected_by=entity.rejected_by,
            rejected_at=entity.rejected_at,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
            created_by=entity.created_by,
            updated_by=entity.updated_by,
        )


__all__ = ["CleaningDutyModel", "DutyChecklistJSON"]
