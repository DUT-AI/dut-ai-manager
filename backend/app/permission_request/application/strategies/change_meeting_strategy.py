"""CHANGE_MEETING strategy using MeetingQueryPort and MeetingEnrollmentPort."""

from __future__ import annotations

from datetime import datetime

from app.core.principal import AuthPrincipal
from app.meeting.contracts import MeetingEnrollmentPort, MeetingQueryPort
from app.permission_request.application.strategies.base import PermissionStrategy
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import ChangeMeetingPayload
from app.permission_request.domain.value_objects import PermissionCategory
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import (
    BusinessRuleViolationError,
    CapacityExceededError,
    EntityNotFoundError,
    ValidationDomainError,
)


class ChangeMeetingStrategy(PermissionStrategy):
    """Validate and sync trainee transfers between meetings."""

    def __init__(
        self,
        meeting_query: MeetingQueryPort,
        meeting_enrollment: MeetingEnrollmentPort,
    ) -> None:
        self._meeting_query = meeting_query
        self._meeting_enrollment = meeting_enrollment

    @property
    def category(self) -> PermissionCategory:
        return PermissionCategory.CHANGE_MEETING

    async def _validate_source(
        self,
        source_id: int,
        user_id: int,
        current_time: datetime,
    ) -> None:
        source = await self._meeting_query.get_meeting_summary(source_id)
        if source is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi sinh hoạt hiện tại",
                details={"meeting_id": source_id},
            )
        if current_time >= ensure_utc(source.start_time):
            raise BusinessRuleViolationError(
                "Không thể đổi từ buổi sinh hoạt đã bắt đầu hoặc đã kết thúc",
                details={"meeting_id": source_id},
            )
        source_participant = await self._meeting_query.get_participant_enrollment(
            source_id, user_id
        )
        if source_participant is None:
            raise BusinessRuleViolationError(
                "Bạn không có mặt trong danh sách tham gia của buổi sinh hoạt hiện tại",
                details={"meeting_id": source_id, "user_id": user_id},
            )
        if source_participant.attendance_status != "NOT_CHECKED_IN":
            raise BusinessRuleViolationError(
                "Không thể đổi buổi sinh hoạt khi bạn đã điểm danh hoặc đã được chốt trạng thái tham gia",
                details={"meeting_id": source_id, "user_id": user_id},
            )

    async def _validate_target(
        self,
        target_id: int,
        user_id: int,
        current_time: datetime,
    ) -> None:
        target = await self._meeting_query.get_meeting_summary(target_id)
        if target is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi họp đích",
                details={"meeting_id": target_id},
            )
        if current_time >= ensure_utc(target.start_time):
            raise BusinessRuleViolationError(
                "Không thể đổi sang buổi họp đã bắt đầu hoặc đã kết thúc",
                details={"meeting_id": target_id},
            )
        target_participant = await self._meeting_query.get_participant_enrollment(
            target_id, user_id
        )
        if target_participant is not None:
            raise BusinessRuleViolationError(
                "Bạn đã có mặt trong danh sách tham gia của buổi họp đích",
                details={"meeting_id": target_id, "user_id": user_id},
            )
        if target.available_seats <= 0:
            raise CapacityExceededError(
                f"Buổi họp đích đã hết chỗ ngồi (0/{target.max_seats})",
                details={
                    "meeting_id": target_id,
                    "available_seats": target.available_seats,
                    "max_seats": target.max_seats,
                },
            )

    async def validate(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
        now: datetime,
    ) -> None:
        match request.payload:
            case ChangeMeetingPayload(
                meeting_id=target_id, old_meeting_id=source_id
            ):
                pass
            case _:
                raise ValidationDomainError(
                    "Đơn CHANGE_MEETING phải dùng ChangeMeetingPayload"
                )

        if source_id == target_id:
            raise ValidationDomainError(
                "Không thể đổi sang cùng một buổi họp",
                details={"meeting_id": target_id},
            )

        current_time = ensure_utc(now)
        await self._validate_source(source_id, request.created_by, current_time)
        await self._validate_target(target_id, request.created_by, current_time)

    async def on_created(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        match request.payload:
            case ChangeMeetingPayload(
                meeting_id=target_id, old_meeting_id=source_id
            ):
                await self._meeting_enrollment.transfer_trainee(
                    source_id, target_id, request.created_by, actor
                )
            case _:
                raise ValidationDomainError(
                    "Đơn CHANGE_MEETING phải dùng ChangeMeetingPayload"
                )

    async def on_deleted(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        match request.payload:
            case ChangeMeetingPayload(
                meeting_id=target_id, old_meeting_id=source_id
            ):
                await self._meeting_enrollment.revert_transfer(
                    source_id, target_id, request.created_by, actor
                )
            case _:
                raise ValidationDomainError(
                    "Đơn CHANGE_MEETING phải dùng ChangeMeetingPayload"
                )


__all__ = ["ChangeMeetingStrategy"]
