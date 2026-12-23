"""Frozen command DTOs and ledger DTO mapper for ``bonus_point``."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.bonus_point.contracts import BonusLedgerEntryDto
from app.bonus_point.domain.entity import BonusLedgerEntry
from app.shared.domain.datetime_types import UtcDateTime
from app.shared.domain.exceptions import ValidationDomainError


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class BonusAwardCreate(_FrozenDto):
    user_ids: list[int] = Field(min_length=1)
    points: int = Field(gt=0)
    activity_type: str = Field(min_length=1, max_length=50)
    reason: str = Field(min_length=1, max_length=500)
    occurred_at: UtcDateTime


class BonusReverseRequest(_FrozenDto):
    reason: str = Field(min_length=1, max_length=500)


class CalculateActivityRequest(_FrozenDto):
    since: UtcDateTime | None = None


def to_bonus_dto(entity: BonusLedgerEntry) -> BonusLedgerEntryDto:
    if entity.id is None:
        raise ValidationDomainError("Bút toán điểm thưởng phải có ID trước khi trả DTO")
    return BonusLedgerEntryDto(
        id=entity.id,
        user_id=entity.user_id,
        entry_type=entity.entry_type.value,
        points=entity.points,
        activity_type=entity.activity_type,
        reference_entry_id=entity.reference_entry_id,
        reason=entity.reason,
        occurred_at=entity.occurred_at,
    )


__all__ = [
    "BonusAwardCreate",
    "BonusReverseRequest",
    "CalculateActivityRequest",
    "to_bonus_dto",
]
