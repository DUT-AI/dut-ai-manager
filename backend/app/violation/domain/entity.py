"""Immutable violation ledger aggregate root."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.shared.domain.aggregate import AggregateRoot
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.events import DomainEvent
from app.shared.domain.exceptions import ValidationDomainError
from app.violation.contracts import ViolationChargedEvent, ViolationWaivedEvent
from app.violation.domain.constants import (
    ViolationEntryType,
    ViolationSourceType,
)


class ViolationLedgerEntry(AggregateRoot[int]):
    """Append-only ledger entry: CHARGE (+1) or WAIVER (-1)."""

    user_id: int = Field(gt=0)
    entry_type: ViolationEntryType
    weight_delta: int
    reference_entry_id: int | None = None
    source_type: ViolationSourceType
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
    def _validate_ledger_invariants(self) -> ViolationLedgerEntry:
        if self.entry_type == ViolationEntryType.CHARGE:
            if self.weight_delta != 1 or self.reference_entry_id is not None:
                raise ValidationDomainError(
                    "Bút toán CHARGE phải có weight_delta=1 và reference_entry_id=None"
                )
        else:
            if self.weight_delta != -1 or self.reference_entry_id is None:
                raise ValidationDomainError(
                    "Bút toán WAIVER phải có weight_delta=-1 và reference_entry_id"
                )
        return self

    def assign_id(self, entry_id: int) -> None:
        """Bind a persisted id and patch pending event ids."""
        self.id = entry_id
        patched: list[DomainEvent] = []
        for event in self._pending_events:
            if isinstance(event, ViolationChargedEvent):
                patched.append(
                    ViolationChargedEvent(
                        entry_id=entry_id,
                        user_id=event.user_id,
                        source_type=event.source_type,
                        reason=event.reason,
                        occurred_at=event.occurred_at,
                    )
                )
            elif isinstance(event, ViolationWaivedEvent):
                patched.append(
                    ViolationWaivedEvent(
                        waiver_entry_id=entry_id,
                        original_entry_id=event.original_entry_id,
                        user_id=event.user_id,
                        reason=event.reason,
                        occurred_at=event.occurred_at,
                    )
                )
            else:
                patched.append(event)
        self._pending_events = patched

    @classmethod
    def create_charge(
        cls,
        *,
        user_id: int,
        source_type: ViolationSourceType,
        source_id: str | None,
        reason: str,
        occurred_at: datetime,
        created_by: int | None = None,
        entry_id: int | None = None,
    ) -> ViolationLedgerEntry:
        """Create an immutable CHARGE (+1) entry."""
        cleaned_reason = reason.strip()
        if not cleaned_reason:
            raise ValidationDomainError("Vui lòng nhập lý do vi phạm")
        normalized_at = ensure_utc(occurred_at)
        entry = cls(
            id=entry_id,
            user_id=user_id,
            entry_type=ViolationEntryType.CHARGE,
            weight_delta=1,
            reference_entry_id=None,
            source_type=source_type,
            source_id=source_id,
            reason=cleaned_reason,
            occurred_at=normalized_at,
            created_by=created_by,
        )
        entry.record_event(
            ViolationChargedEvent(
                entry_id=entry_id or 0,
                user_id=user_id,
                source_type=source_type.value,
                reason=cleaned_reason,
                occurred_at=normalized_at,
            )
        )
        return entry

    @classmethod
    def create_waiver(
        cls,
        original_entry: ViolationLedgerEntry,
        *,
        reason: str,
        actor_id: int,
        occurred_at: datetime,
        entry_id: int | None = None,
    ) -> ViolationLedgerEntry:
        """Create an immutable WAIVER (-1) entry referencing one CHARGE."""
        if original_entry.entry_type != ViolationEntryType.CHARGE:
            raise ValidationDomainError(
                "Chỉ có thể gỡ phạt bút toán CHARGE",
                details={"entry_id": original_entry.id or 0},
            )
        if original_entry.id is None:
            raise ValidationDomainError(
                "Bút toán CHARGE phải có ID trước khi gỡ phạt"
            )
        cleaned_reason = reason.strip()
        if not cleaned_reason:
            raise ValidationDomainError("Vui lòng nhập lý do gỡ phạt")
        normalized_at = ensure_utc(occurred_at)
        entry = cls(
            id=entry_id,
            user_id=original_entry.user_id,
            entry_type=ViolationEntryType.WAIVER,
            weight_delta=-1,
            reference_entry_id=original_entry.id,
            source_type=ViolationSourceType.ADMIN_WAIVER,
            source_id=None,
            reason=cleaned_reason,
            occurred_at=normalized_at,
            created_by=actor_id,
        )
        entry.record_event(
            ViolationWaivedEvent(
                waiver_entry_id=entry_id or 0,
                original_entry_id=original_entry.id,
                user_id=original_entry.user_id,
                reason=cleaned_reason,
                occurred_at=normalized_at,
            )
        )
        return entry


__all__ = ["ViolationLedgerEntry"]
