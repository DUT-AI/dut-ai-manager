"""Frozen command DTOs and ledger DTO mapper for ``violation``."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.shared.domain.datetime_types import UtcDateTime
from app.shared.domain.exceptions import ValidationDomainError
from app.violation.contracts import ViolationLedgerEntryDto
from app.violation.domain.entity import ViolationLedgerEntry


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class ViolationChargeCreate(_FrozenDto):
    user_ids: list[int] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=500)
    occurred_at: UtcDateTime


class ViolationWaiveRequest(_FrozenDto):
    reason: str = Field(min_length=1, max_length=500)


class BulkWaiveRequest(_FrozenDto):
    entry_ids: list[int] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=500)


def to_ledger_dto(entity: ViolationLedgerEntry) -> ViolationLedgerEntryDto:
    if entity.id is None:
        raise ValidationDomainError("Bút toán vi phạm phải có ID trước khi trả DTO")
    return ViolationLedgerEntryDto(
        id=entity.id,
        user_id=entity.user_id,
        entry_type=entity.entry_type.value,
        weight_delta=entity.weight_delta,
        reference_entry_id=entity.reference_entry_id,
        source_type=entity.source_type.value,
        source_id=entity.source_id,
        reason=entity.reason,
        occurred_at=entity.occurred_at,
    )


__all__ = [
    "BulkWaiveRequest",
    "ViolationChargeCreate",
    "ViolationWaiveRequest",
    "to_ledger_dto",
]
