"""Immutable bonus-point ledger aggregate root."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.bonus_point.contracts import (
    BonusPointAwardedEvent,
    BonusPointReversedEvent,
)
from app.bonus_point.domain.value_objects import (
    BonusEntryType,
    BonusSourceType,
)
from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.events import DomainEvent
from app.shared.domain.exceptions import ValidationDomainError


class BonusLedgerEntry(AggregateRoot[int]):
    """Append-only ledger entry: AWARD (+points) or REVERSAL (-points)."""

    user_id: int = Field(gt=0)
    entry_type: BonusEntryType
    points: int
    activity_type: str = Field(min_length=1, max_length=50)
    reference_entry_id: int | None = None
    source_type: BonusSourceType
    source_id: str | None = None
    reason: str = Field(min_length=1, max_length=500)
    occurred_at: datetime
    created_by: int | None = None
    updated_by: int | None = None

    @field_validator("occurred_at", mode="after")
    @classmethod
    def _normalize_occurred_at(cls, value: datetime) -> datetime:
        return ensure_utc(value)

    @model_validator(mode="after")
    def _validate_ledger_invariants(self) -> BonusLedgerEntry:
        if self.entry_type == BonusEntryType.AWARD:
            if self.points <= 0 or self.reference_entry_id is not None:
                raise ValidationDomainError(
                    "Bút toán AWARD phải có points > 0 và reference_entry_id=None"
                )
        else:
            if self.points >= 0 or self.reference_entry_id is None:
                raise ValidationDomainError(
                    "Bút toán REVERSAL phải có points < 0 và reference_entry_id"
                )
        return self

    def assign_id(self, entry_id: int) -> None:
        """Bind a persisted id and patch pending event ids."""
        self.id = entry_id
        patched: list[DomainEvent] = []
        for event in self._pending_events:
            if isinstance(event, BonusPointAwardedEvent):
                patched.append(
                    BonusPointAwardedEvent(
                        entry_id=entry_id,
                        user_id=event.user_id,
                        points=event.points,
                        activity_type=event.activity_type,
                        reason=event.reason,
                    )
                )
            elif isinstance(event, BonusPointReversedEvent):
                patched.append(
                    BonusPointReversedEvent(
                        reversal_entry_id=entry_id,
                        original_entry_id=event.original_entry_id,
                        user_id=event.user_id,
                        reversed_points=event.reversed_points,
                        reason=event.reason,
                    )
                )
            else:
                patched.append(event)
        self._pending_events = patched

    @classmethod
    def create_award(
        cls,
        *,
        user_id: int,
        points: int,
        activity_type: str,
        reason: str,
        occurred_at: datetime,
        source_type: BonusSourceType,
        source_id: str | None = None,
        created_by: int | None = None,
        entry_id: int | None = None,
    ) -> BonusLedgerEntry:
        """Create an immutable AWARD (+points) entry."""
        if points <= 0:
            raise ValidationDomainError(
                "Số điểm thưởng AWARD phải lớn hơn 0",
                details={"points": points},
            )
        cleaned_activity = activity_type.strip()
        if not cleaned_activity:
            raise ValidationDomainError("Vui lòng nhập loại hoạt động cộng điểm")
        cleaned_reason = reason.strip()
        if not cleaned_reason:
            raise ValidationDomainError("Vui lòng nhập lý do cộng điểm")
        normalized_at = ensure_utc(occurred_at)
        entry = cls(
            id=entry_id,
            user_id=user_id,
            entry_type=BonusEntryType.AWARD,
            points=points,
            activity_type=cleaned_activity,
            reference_entry_id=None,
            source_type=source_type,
            source_id=source_id,
            reason=cleaned_reason,
            occurred_at=normalized_at,
            created_by=created_by,
        )
        entry.record_event(
            BonusPointAwardedEvent(
                entry_id=entry_id or 0,
                user_id=user_id,
                points=points,
                activity_type=cleaned_activity,
                reason=cleaned_reason,
            )
        )
        return entry

    @classmethod
    def create_reversal(
        cls,
        original_entry: BonusLedgerEntry,
        *,
        reason: str,
        actor_id: int,
        occurred_at: datetime,
        entry_id: int | None = None,
    ) -> BonusLedgerEntry:
        """Create an immutable REVERSAL (-points) entry referencing one AWARD."""
        if original_entry.entry_type != BonusEntryType.AWARD:
            raise ValidationDomainError(
                "Chỉ có thể hoàn tác bút toán AWARD",
                details={"entry_id": original_entry.id or 0},
            )
        if original_entry.id is None:
            raise ValidationDomainError(
                "Bút toán AWARD phải có ID trước khi hoàn tác"
            )
        cleaned_reason = reason.strip()
        if not cleaned_reason:
            raise ValidationDomainError("Vui lòng nhập lý do hoàn tác điểm")
        normalized_at = ensure_utc(occurred_at)
        entry = cls(
            id=entry_id,
            user_id=original_entry.user_id,
            entry_type=BonusEntryType.REVERSAL,
            points=-original_entry.points,
            activity_type=original_entry.activity_type,
            reference_entry_id=original_entry.id,
            source_type=BonusSourceType.ADMIN_REVERSAL,
            source_id=None,
            reason=cleaned_reason,
            occurred_at=normalized_at,
            created_by=actor_id,
        )
        entry.record_event(
            BonusPointReversedEvent(
                reversal_entry_id=entry_id or 0,
                original_entry_id=original_entry.id,
                user_id=original_entry.user_id,
                reversed_points=original_entry.points,
                reason=cleaned_reason,
            )
        )
        return entry


__all__ = ["BonusLedgerEntry"]
