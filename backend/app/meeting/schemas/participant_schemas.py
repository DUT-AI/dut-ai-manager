from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from app.meeting.domain.value_objects import (
    AttendanceStatus,
    CheckInMethod,
    ParticipantRole,
    PunctualityStatus,
)
from app.permission_request.domain.value_objects import RequestCategory
from app.shared.domain.datetime_types import UtcDateTime

if TYPE_CHECKING:
    from app.meeting.domain.participant import MeetingParticipant
    from app.permission_request.domain.entity import PermissionRequestUnion


class CheckInWithCardRequest(BaseModel):
    """Body check-in quẹt thẻ tại quầy (không cần đăng nhập)."""

    card_code: str = Field(..., min_length=1, description="Mã thẻ check-in")


class CheckOutRequest(BaseModel):
    user_id: int = Field(..., description="ID của user cần check-out")
    occurred_at: str | None = None
    check_out_at: str | None = None
    checkout_at: str | None = None
    check_out_time: str | None = None
    checkout_time: str | None = None
    timestamp: str | None = None
    client_time: str | None = None
    # External hardware compatibility exception (card reader / AI camera clients):
    # DB columns are already consolidated to check_in_event_id / check_out_event_id;
    # keep accepting client_event_id, event_id, idempotency_key on ingress until devices migrate.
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
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    role: ParticipantRole = ParticipantRole.TRAINEE
    user_name: str
    user_avatar_url: str | None = None
    attendance_status: AttendanceStatus
    punctuality_status: PunctualityStatus
    check_in_method: CheckInMethod | None = None
    is_manual_override: bool = False
    check_in_at: UtcDateTime | None = None
    check_out_at: UtcDateTime | None = None
    link_image: str | None = None
    pending_permission_category: RequestCategory | None = None
    expected_arrival_time: UtcDateTime | None = None

    @classmethod
    def from_domain(
        cls,
        p: "MeetingParticipant",
        pending_permission: "PermissionRequestUnion | None" = None,
    ) -> "ParticipantResponse":
        if p.id is None:
            raise ValueError("Participant thiếu id")

        user_name = p.user.name if p.user else ""
        user_avatar = p.user.avatar_url if p.user else None

        pending_category = (
            pending_permission.category if pending_permission is not None else None
        )
        expected_arrival = (
            pending_permission.start_time
            if pending_permission is not None
            and pending_permission.category == RequestCategory.LATE
            else None
        )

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
            pending_permission_category=pending_category,
            expected_arrival_time=expected_arrival,
        )


class UpdateParticipantStatusRequest(BaseModel):
    attendance_status: AttendanceStatus
    punctuality_status: PunctualityStatus
    check_in_at: UtcDateTime | None = None
    check_out_at: UtcDateTime | None = None


class BatchCheckInParticipantsRequest(BaseModel):
    user_ids: list[int] | None = None


__all__ = [
    "BatchCheckInParticipantsRequest",
    "CheckInWithCardRequest",
    "CheckOutRequest",
    "ParticipantResponse",
    "UpdateParticipantStatusRequest",
]
