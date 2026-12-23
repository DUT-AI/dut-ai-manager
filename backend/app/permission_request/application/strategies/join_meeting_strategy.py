"""JOIN_MEETING strategy using MeetingQueryPort and MeetingEnrollmentPort."""

from __future__ import annotations

from datetime import datetime

from app.core.principal import AuthPrincipal
from app.meeting.contracts import MeetingEnrollmentPort, MeetingQueryPort
from app.permission_request.application.strategies.base import PermissionStrategy
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import JoinMeetingPayload
from app.permission_request.domain.value_objects import PermissionCategory
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import (
    BusinessRuleViolationError,
    CapacityExceededError,
    EntityNotFoundError,
    ValidationDomainError,
)


class JoinMeetingStrategy(PermissionStrategy):
    """Validate and sync trainee enrollment into a meeting."""

    def __init__(
        self,
        meeting_query: MeetingQueryPort,
        meeting_enrollment: MeetingEnrollmentPort,
    ) -> None:
        self._meeting_query = meeting_query
        self._meeting_enrollment = meeting_enrollment

    @property
    def category(self) -> PermissionCategory:
        return PermissionCategory.JOIN_MEETING

    async def validate(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
        now: datetime,
    ) -> None:
        match request.payload:
            case JoinMeetingPayload(meeting_id=meeting_id):
                pass
            case _:
                raise ValidationDomainError(
                    "Đơn JOIN_MEETING phải dùng JoinMeetingPayload"
                )

        meeting = await self._meeting_query.get_meeting_summary(meeting_id)
        if meeting is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi sinh hoạt đã chọn",
                details={"meeting_id": meeting_id},
            )
        current_time = ensure_utc(now)
        if current_time >= ensure_utc(meeting.start_time):
            raise BusinessRuleViolationError(
                "Không thể xin tham gia buổi sinh hoạt đã bắt đầu hoặc đã kết thúc",
                details={"meeting_id": meeting_id},
            )

        participant = await self._meeting_query.get_participant_enrollment(
            meeting_id, request.created_by
        )
        if participant is not None:
            raise BusinessRuleViolationError(
                "Bạn đã có mặt trong danh sách tham gia của buổi sinh hoạt này",
                details={"meeting_id": meeting_id, "user_id": request.created_by},
            )
        if meeting.available_seats <= 0:
            raise CapacityExceededError(
                f"Buổi sinh hoạt đã hết chỗ ngồi (0/{meeting.max_seats})",
                details={
                    "meeting_id": meeting_id,
                    "available_seats": meeting.available_seats,
                    "max_seats": meeting.max_seats,
                },
            )

    async def on_created(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        match request.payload:
            case JoinMeetingPayload(meeting_id=meeting_id):
                await self._meeting_enrollment.enroll_trainee(
                    meeting_id, request.created_by, actor
                )
            case _:
                raise ValidationDomainError(
                    "Đơn JOIN_MEETING phải dùng JoinMeetingPayload"
                )

    async def on_deleted(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        match request.payload:
            case JoinMeetingPayload(meeting_id=meeting_id):
                await self._meeting_enrollment.cancel_trainee_enrollment(
                    meeting_id, request.created_by, actor
                )
            case _:
                raise ValidationDomainError(
                    "Đơn JOIN_MEETING phải dùng JoinMeetingPayload"
                )


__all__ = ["JoinMeetingStrategy"]
