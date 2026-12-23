"""Frozen DTOs and API schemas for the ``permission_request`` module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.homework.contracts import HomeworkSummaryDto
from app.meeting.contracts import MeetingSummaryDto
from app.permission_request.contracts import PermissionRequestSummaryDto
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import PermissionPayloadUnion
from app.permission_request.domain.value_objects import (
    PermissionCategory,
    PermissionStatus,
)
from app.shared.domain.datetime_types import UtcDateTime
from app.shared.domain.exceptions import ValidationDomainError
from app.user.contracts import UserSummaryDto


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class PermissionRequestSubmitRequest(_FrozenDto):
    category: PermissionCategory
    note: str = Field(min_length=1, max_length=500)
    homework_id: int | None = None
    meeting_id: int | None = None
    old_meeting_id: int | None = None
    start_time: UtcDateTime | None = None


class PermissionRequestApproveRequest(_FrozenDto):
    decision_note: str | None = None


class PermissionRequestRejectRequest(_FrozenDto):
    decision_note: str = Field(min_length=1, max_length=500)


class PermissionRequestCancelRequest(_FrozenDto):
    cancel_reason: str = Field(min_length=1, max_length=500)


class PermissionRequestDetailDto(_FrozenDto):
    id: int
    user_id: int
    user: UserSummaryDto | None = None
    category: PermissionCategory
    status: PermissionStatus
    payload: PermissionPayloadUnion
    note: str
    meeting_id: int | None
    meeting: MeetingSummaryDto | None = None
    old_meeting_id: int | None
    old_meeting: MeetingSummaryDto | None = None
    homework_id: int | None
    homework: HomeworkSummaryDto | None = None
    start_time: datetime | None
    decided_by: int | None
    decided_by_user: UserSummaryDto | None = None
    decided_at: datetime | None
    decision_note: str | None
    cancelled_by: int | None
    cancelled_by_user: UserSummaryDto | None = None
    cancelled_at: datetime | None
    cancel_reason: str | None
    created_at: datetime
    updated_at: datetime


def to_detail_dto(entity: PermissionRequest) -> PermissionRequestDetailDto:
    if entity.id is None:
        raise ValidationDomainError("Đơn xin phép phải có ID trước khi trả DTO")
    return PermissionRequestDetailDto(
        id=entity.id,
        user_id=entity.created_by,
        category=entity.category,
        status=entity.status,
        payload=entity.payload,
        note=entity.note,
        meeting_id=entity.meeting_id,
        old_meeting_id=entity.old_meeting_id,
        homework_id=entity.homework_id,
        start_time=entity.start_time,
        decided_by=entity.decided_by,
        decided_at=entity.decided_at,
        decision_note=entity.decision_note,
        cancelled_by=entity.cancelled_by,
        cancelled_at=entity.cancelled_at,
        cancel_reason=entity.cancel_reason,
        created_at=entity.created_at,
        updated_at=entity.updated_at,
    )


def to_summary_dto(entity: PermissionRequest) -> PermissionRequestSummaryDto:
    if entity.id is None:
        raise ValidationDomainError("Đơn xin phép phải có ID trước khi trả DTO")
    return PermissionRequestSummaryDto(
        id=entity.id,
        user_id=entity.created_by,
        category=entity.category.value,
        status=entity.status.value,
        meeting_id=entity.meeting_id,
        old_meeting_id=entity.old_meeting_id,
        homework_id=entity.homework_id,
        start_time=entity.start_time,
        note=entity.note,
        created_at=entity.created_at,
    )


__all__ = [
    "PermissionRequestApproveRequest",
    "PermissionRequestCancelRequest",
    "PermissionRequestDetailDto",
    "PermissionRequestRejectRequest",
    "PermissionRequestSubmitRequest",
    "to_detail_dto",
    "to_summary_dto",
]
