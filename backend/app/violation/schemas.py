"""Frozen API request schemas for the ``violation`` module."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.shared.domain.datetime_types import UtcDateTime


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class ViolationChargeCreateSchema(_FrozenDto):
    user_ids: list[int] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=500)
    occurred_at: UtcDateTime


class ViolationWaiveSchema(_FrozenDto):
    reason: str = Field(min_length=1, max_length=500)


class BulkWaiveSchema(_FrozenDto):
    entry_ids: list[int] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=500)


__all__ = [
    "BulkWaiveSchema",
    "ViolationChargeCreateSchema",
    "ViolationWaiveSchema",
]
