"""Frozen Pydantic V2 schemas for meeting participants and attendance."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
)
from app.shared.domain.datetime_types import UtcDateTime

if TYPE_CHECKING:
    from app.meeting.domain.participant import MeetingParticipant
    from app.user.contracts import UserSummaryDto


class CheckInWithCardRequest(BaseModel):
    """Body check-in quẹt thẻ tại quầy (không cần đăng nhập)."""

    model_config = ConfigDict(frozen=True)

    card_code: str = Field(..., min_length=1, description="Mã thẻ check-in")


class CheckOutRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: int = Field(..., description="ID của user cần check-out")
    occurred_at: str | None = None
    check_out_at: str | None = None
    checkout_at: str | None = None
    check_out_time: str | None = None
    checkout_time: str | None = None
    timestamp: str | None = None
    client_time: str | None = None
    client_event_id: str | None = None
    event_id: str | None = None
    idempotency_key: str | None = None

    def get_client_time(self) -> str | None:
        return (
            self.occurred_at
            or self.check_out_at
            or self.checkout_at
            or self.check_out_time
            or self.checkout_time
            or self.timestamp
            or self.client_time
        )

    def get_idempotency_key(self) -> str | None:
        return self.client_event_id or self.event_id or self.idempotency_key


class ParticipantResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    user_id: int
    role: ParticipantRole = ParticipantRole.TRAINEE
    user_name: str = ""
    user_avatar_url: str | None = None
    attendance_status: AttendanceStatus
    punctuality_status: PunctualityStatus
    check_in_method: CheckInMethod | None = None
    is_manual_override: bool = False
    check_in_at: UtcDateTime | None = None
    check_out_at: UtcDateTime | None = None
    link_image: str | None = None
    has_excused_absence: bool = False
    excused_late_until: UtcDateTime | None = None

    @classmethod
    def from_domain(
        cls,
        p: MeetingParticipant,
        user_summary: UserSummaryDto | None = None,
    ) -> ParticipantResponse:
        if p.id is None:
            raise ValueError("Participant thiếu id")

        if user_summary is not None:
            user_name = user_summary.name
            user_avatar = user_summary.avatar_url
        elif p.user is not None:
            user_name = p.user.name
            user_avatar = p.user.avatar_url
        else:
            user_name = ""
            user_avatar = None

        return cls(
            id=p.id,
            user_id=p.user_id,
            role=p.role,
            user_name=user_name,
            user_avatar_url=user_avatar,
            attendance_status=p.attendance_status,
            punctuality_status=p.punctuality_status,
            check_in_method=p.check_in_method,
            is_manual_override=p.is_manual_override,
            check_in_at=p.check_in_at,
            check_out_at=p.check_out_at,
            link_image=p.link_image,
            has_excused_absence=p.has_excused_absence,
            excused_late_until=p.excused_late_until,
        )


class UpdateParticipantStatusRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    attendance_status: AttendanceStatus
    punctuality_status: PunctualityStatus
    check_in_at: UtcDateTime | None = None
    check_out_at: UtcDateTime | None = None


class BatchCheckInParticipantsRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_ids: list[int] | None = None


__all__ = [
    "BatchCheckInParticipantsRequest",
    "CheckInWithCardRequest",
    "CheckOutRequest",
    "ParticipantResponse",
    "UpdateParticipantStatusRequest",
]
