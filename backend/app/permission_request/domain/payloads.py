"""Immutable discriminated-union payloads for ``permission_request``."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.permission_request.domain.value_objects import PermissionCategory
from app.shared.domain.datetime_types import ensure_utc


class BasePermissionPayload(BaseModel):
    """Base frozen Value Object for category-specific request payloads."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    category: PermissionCategory


class AbsencePayload(BasePermissionPayload):
    category: Literal[PermissionCategory.ABSENCE] = PermissionCategory.ABSENCE
    meeting_id: int = Field(gt=0)


class LatePayload(BasePermissionPayload):
    category: Literal[PermissionCategory.LATE] = PermissionCategory.LATE
    meeting_id: int = Field(gt=0)
    start_time: datetime

    @field_validator("start_time", mode="after")
    @classmethod
    def _normalize_start_time(cls, value: datetime) -> datetime:
        return ensure_utc(value)


class PostponePayload(BasePermissionPayload):
    category: Literal[PermissionCategory.POSTPONE] = PermissionCategory.POSTPONE
    homework_id: int = Field(gt=0)
    start_time: datetime
    old_deadline: datetime | None = None

    @field_validator("start_time", mode="after")
    @classmethod
    def _normalize_start_time(cls, value: datetime) -> datetime:
        return ensure_utc(value)

    @field_validator("old_deadline", mode="after")
    @classmethod
    def _normalize_old_deadline(cls, value: datetime | None) -> datetime | None:
        return ensure_utc(value) if value is not None else None


class ChangeMeetingPayload(BasePermissionPayload):
    category: Literal[PermissionCategory.CHANGE_MEETING] = (
        PermissionCategory.CHANGE_MEETING
    )
    meeting_id: int = Field(gt=0)
    old_meeting_id: int = Field(gt=0)


class JoinMeetingPayload(BasePermissionPayload):
    category: Literal[PermissionCategory.JOIN_MEETING] = (
        PermissionCategory.JOIN_MEETING
    )
    meeting_id: int = Field(gt=0)


class OtherPayload(BasePermissionPayload):
    category: Literal[PermissionCategory.OTHER] = PermissionCategory.OTHER


PermissionPayloadUnion = Annotated[
    AbsencePayload
    | LatePayload
    | PostponePayload
    | ChangeMeetingPayload
    | JoinMeetingPayload
    | OtherPayload,
    Field(discriminator="category"),
]

__all__ = [
    "AbsencePayload",
    "BasePermissionPayload",
    "ChangeMeetingPayload",
    "JoinMeetingPayload",
    "LatePayload",
    "OtherPayload",
    "PermissionPayloadUnion",
    "PostponePayload",
]
