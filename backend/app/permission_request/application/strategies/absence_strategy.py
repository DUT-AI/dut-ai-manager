"""ABSENCE strategy using MeetingQueryPort and MeetingEnrollmentPort."""

from __future__ import annotations

from datetime import datetime

from app.core.principal import AuthPrincipal
from app.meeting.contracts import MeetingEnrollmentPort, MeetingQueryPort
from app.permission_request.application.ports import PermissionRequestRepositoryPort
from app.permission_request.application.strategies.base import PermissionStrategy
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import AbsencePayload
from app.permission_request.domain.value_objects import PermissionCategory
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import (
    BusinessRuleViolationError,
    EntityNotFoundError,
    ValidationDomainError,
)


class AbsenceStrategy(PermissionStrategy):
    """Validate and sync excused absence through the meeting facade."""

    def __init__(
        self,
        permission_repo: PermissionRequestRepositoryPort,
        meeting_query: MeetingQueryPort,
        meeting_enrollment: MeetingEnrollmentPort,
    ) -> None:
        self._permission_repo = permission_repo
        self._meeting_query = meeting_query
        self._meeting_enrollment = meeting_enrollment

    @property
    def category(self) -> PermissionCategory:
        return PermissionCategory.ABSENCE

    async def validate(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
        now: datetime,
    ) -> None:
        match request.payload:
            case AbsencePayload(meeting_id=meeting_id):
                pass
            case _:
                raise ValidationDomainError("Đơn ABSENCE phải dùng AbsencePayload")

        meeting = await self._meeting_query.get_meeting_summary(meeting_id)
        if meeting is None:
            raise EntityNotFoundError(
                "Không tìm thấy buổi sinh hoạt",
                details={"meeting_id": meeting_id},
            )
        current_time = ensure_utc(now)
        if current_time >= ensure_utc(meeting.start_time):
            raise BusinessRuleViolationError(
                "Không thể xin vắng khi buổi sinh hoạt đã bắt đầu hoặc đã kết thúc",
                details={"meeting_id": meeting_id},
            )

        participant = await self._meeting_query.get_participant_enrollment(
            meeting_id, request.created_by
        )
        if participant is None:
            raise BusinessRuleViolationError(
                "Bạn không thuộc danh sách tham gia buổi sinh hoạt này",
                details={"meeting_id": meeting_id, "user_id": request.created_by},
            )
        if participant.attendance_status != "NOT_CHECKED_IN":
            raise BusinessRuleViolationError(
                "Không thể xin vắng vì bạn đã điểm danh hoặc đã được chốt trạng thái tham gia",
                details={"meeting_id": meeting_id, "user_id": request.created_by},
            )

        if await self._permission_repo.exists_active_meeting_request(
            request.created_by, meeting_id, exclude_request_id=request.id
        ):
            raise BusinessRuleViolationError(
                "Bạn đã có đơn xin vắng hoặc xin đi trễ cho buổi sinh hoạt này",
                details={"meeting_id": meeting_id, "user_id": request.created_by},
            )

    async def on_created(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        match request.payload:
            case AbsencePayload(meeting_id=meeting_id):
                await self._meeting_enrollment.mark_excused_absence(
                    meeting_id, request.created_by, actor
                )
            case _:
                raise ValidationDomainError("Đơn ABSENCE phải dùng AbsencePayload")

    async def on_deleted(
        self,
        request: PermissionRequest,
        actor: AuthPrincipal,
    ) -> None:
        match request.payload:
            case AbsencePayload(meeting_id=meeting_id):
                await self._meeting_enrollment.revoke_excused_absence(
                    meeting_id, request.created_by, actor
                )
            case _:
                raise ValidationDomainError("Đơn ABSENCE phải dùng AbsencePayload")


__all__ = ["AbsenceStrategy"]
