"""SQLAlchemy ORM mapping for the ``outbox_events`` table (Migration 050)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.shared.domain.events import DomainEvent
from app.shared.domain.outbox import OutboxEventRecord, OutboxStatus
from app.shared.domain.uuid_utils import uuid7
from app.shared.infrastructure.base_model import Base


class OutboxEventModel(Base):
    """1-to-1 ORM mapping of the transactional outbox table."""

    __tablename__ = "outbox_events"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(150), nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(80), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB(astext_type=Text()), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=OutboxStatus.PENDING.value
    )
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(
        Integer, nullable=False, default=settings.OUTBOX_MAX_RETRIES
    )
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )

    __table_args__ = (
        Index(
            "ix_outbox_events_poll",
            "available_at",
            "created_at",
            postgresql_where=text("status = 'PENDING'"),
        ),
        Index("ix_outbox_events_aggregate", "aggregate_type", "aggregate_id"),
        Index(
            "ix_outbox_events_dead_letter",
            "created_at",
            postgresql_where=text("status = 'DEAD_LETTER'"),
        ),
    )

    def to_record(self) -> OutboxEventRecord:
        """Convert this ORM row into its immutable domain snapshot."""
        return OutboxEventRecord(
            id=self.id,
            event_type=self.event_type,
            aggregate_type=self.aggregate_type,
            aggregate_id=self.aggregate_id,
            payload=dict(self.payload),
            status=OutboxStatus(self.status),
            retry_count=self.retry_count,
            max_retries=self.max_retries,
            available_at=self.available_at,
            processed_at=self.processed_at,
            last_error=self.last_error,
            created_at=self.created_at,
        )

    @classmethod
    def from_record(cls, record: OutboxEventRecord) -> OutboxEventModel:
        """Build an ORM row from an immutable domain snapshot."""
        return cls(
            id=record.id,
            event_type=record.event_type,
            aggregate_type=record.aggregate_type,
            aggregate_id=record.aggregate_id,
            payload=record.payload,
            status=record.status.value,
            retry_count=record.retry_count,
            max_retries=record.max_retries,
            available_at=record.available_at,
            processed_at=record.processed_at,
            last_error=record.last_error,
            created_at=record.created_at,
        )


def _snake_case(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


_EVENT_TYPE_OVERRIDES: dict[str, str] = {
    "MeetingCreatedEvent": "meeting.created",
    "MeetingScheduleUpdatedEvent": "meeting.schedule_updated",
    "TraineeEnrolledInMeetingEvent": "meeting.trainee_enrolled",
    "TraineeTransferredMeetingEvent": "meeting.trainee_transferred",
    "ParticipantUnexcusedAbsenceDetectedEvent": "meeting.unexcused_absence_detected",
    "ParticipantUnexcusedLateDetectedEvent": "meeting.unexcused_late_detected",
    "MeetingEvaluationOverdueDetectedEvent": "meeting.evaluation_overdue",
    "HomeworkAssignedEvent": "homework.assigned",
    "HomeworkGradedEvent": "homework.graded",
    "HomeworkOverdueDetectedEvent": "homework.overdue_detected",
    "DutyScheduledEvent": "duty.scheduled",
    "DutyEvidenceSubmittedEvent": "duty.evidence_submitted",
    "DutyOverdueDetectedEvent": "duty.overdue_detected",
    "PermissionRequestSubmittedEvent": "permission_request.submitted",
    "PermissionRequestApprovedEvent": "permission_request.approved",
    "PermissionRequestRejectedEvent": "permission_request.rejected",
    "PermissionRequestCancelledEvent": "permission_request.cancelled",
    "ViolationChargedEvent": "violation.charged",
    "ViolationWaivedEvent": "violation.waived",
    "BonusPointAwardedEvent": "bonus_point.awarded",
    "BonusPointReversedEvent": "bonus_point.reversed",
}


def resolve_event_type(event: DomainEvent, *, aggregate_type: str) -> str:
    """Derive the stable ``<module>.<event_name>.v1`` event type."""
    declared = getattr(event, "event_type", "")
    if isinstance(declared, str) and declared:
        return declared

    override = _EVENT_TYPE_OVERRIDES.get(type(event).__name__)
    if override is not None:
        return f"{override}.v1"

    module = type(event).__module__.split(".")
    module_name = module[1] if len(module) > 1 and module[0] == "app" else aggregate_type
    event_name = type(event).__name__.removesuffix("Event")
    return f"{module_name}.{_snake_case(event_name)}.v1"


def build_outbox_record(
    event: DomainEvent,
    *,
    aggregate_type: str,
    aggregate_id: str,
    available_at: datetime | None = None,
    max_retries: int | None = None,
) -> OutboxEventRecord:
    """Create a ``PENDING`` outbox snapshot from a domain event."""
    now = datetime.now(UTC)
    return OutboxEventRecord(
        id=uuid7(),
        event_type=resolve_event_type(event, aggregate_type=aggregate_type),
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=event.model_dump(mode="json"),
        status=OutboxStatus.PENDING,
        retry_count=0,
        max_retries=max_retries or settings.OUTBOX_MAX_RETRIES,
        available_at=available_at or now,
        processed_at=None,
        last_error=None,
        created_at=now,
    )


__all__ = [
    "OutboxEventModel",
    "build_outbox_record",
    "resolve_event_type",
]
