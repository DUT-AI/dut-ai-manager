from datetime import UTC, datetime
from typing import cast

from fastapi import HTTPException

from app.core.config import settings
from app.meeting.domain.entity import MeetingParticipant
from app.meeting.domain.value_objects import (
    AttendanceStatus,
    ParticipantRole,
    PunctualityStatus,
)
from app.meeting.infrastructure.repository import (
    MeetingRepository,
    ParticipantRepository,
)
from app.permission_request.application.strategies.base import PermissionStrategy
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.events import MeetingParticipantTransferred
from app.permission_request.domain.payloads import ChangeMeetingPayload
from app.permission_request.domain.value_objects import RequestCategory
from app.permission_request.infrastructure.repository import PermissionRequestRepository
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.event_bus import DomainEvent, EventBus


class ChangeMeetingStrategy(PermissionStrategy[ChangeMeetingPayload]):
    """
    Strategy handling meeting transfer requests (CHANGE_MEETING).
    - Validates that both source and target meetings have not started, user is not checked in, and target has seats.
    - Moves participant from source meeting to target meeting preserving their original role.
    - Cancels active ABSENCE/LATE requests in source meeting and publishes MeetingParticipantTransferred.
    - Rolls back participant transfer on deletion only if both meetings have not started, user has not checked in, and source has seats.
    """

    def __init__(
        self,
        permission_repo: PermissionRequestRepository,
        meeting_repo: MeetingRepository,
        participant_repo: ParticipantRepository,
        event_bus: type[EventBus] = EventBus,
    ):
        self.permission_repo = permission_repo
        self.meeting_repo = meeting_repo
        self.participant_repo = participant_repo
        self.event_bus = event_bus

    @property
    def category(self) -> RequestCategory:
        return RequestCategory.CHANGE_MEETING

    def _validate_source_meeting(
        self, old_meeting_id: int, user_id: int | None, current_time: datetime
    ) -> None:
        old_meeting = self.meeting_repo.get_by_id(old_meeting_id)
        if not old_meeting:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy buổi sinh hoạt hiện tại đã chọn",
            )
        if current_time >= ensure_utc(old_meeting.start_time):
            raise HTTPException(
                status_code=400,
                detail="Không thể đổi từ buổi sinh hoạt đã bắt đầu hoặc đã kết thúc",
            )

        old_participant = next(
            (p for p in old_meeting.participants if p.user_id == user_id),
            None,
        )
        if not old_participant:
            raise HTTPException(
                status_code=400,
                detail="Bạn không có mặt trong danh sách tham gia của buổi sinh hoạt hiện tại đã chọn",
            )
        if old_participant.attendance_status != AttendanceStatus.NOT_CHECKED_IN:
            raise HTTPException(
                status_code=400,
                detail="Không thể đổi buổi sinh hoạt khi bạn đã điểm danh hoặc đã được chốt trạng thái tham gia",
            )

    def _validate_target_meeting(
        self, meeting_id: int, user_id: int | None, current_time: datetime
    ) -> None:
        meeting_b = self.meeting_repo.get_meeting_with_lock(meeting_id)
        if not meeting_b:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi họp đích")

        if current_time >= ensure_utc(meeting_b.start_time):
            raise HTTPException(
                status_code=400,
                detail="Không thể đổi sang buổi họp đã bắt đầu hoặc đã kết thúc",
            )

        absence_user_ids = self.permission_repo.get_absence_user_ids_by_meeting(
            meeting_id
        )
        available_seats = meeting_b.calculate_available_seats(
            max_seats=settings.MAX_SEATS,
            absence_user_ids=absence_user_ids,
        )
        is_already_in_b = any(
            p.user_id == user_id for p in meeting_b.participants
        )
        if not is_already_in_b and available_seats <= 0:
            raise HTTPException(
                status_code=400,
                detail=f"Buổi họp đích đã hết chỗ ngồi (0/{settings.MAX_SEATS})",
            )

    def validate(
        self,
        request: PermissionRequest[ChangeMeetingPayload],
        now: datetime | None = None,
    ) -> None:
        meeting_id = request.payload.meeting_id
        old_meeting_id = request.payload.old_meeting_id
        user_id = request.created_by

        if not old_meeting_id:
            raise HTTPException(
                status_code=400,
                detail="Vui lòng chọn buổi sinh hoạt hiện tại",
            )
        if not meeting_id:
            raise HTTPException(
                status_code=400,
                detail="Vui lòng chọn buổi họp đích muốn chuyển đến",
            )
        if old_meeting_id == meeting_id:
            raise HTTPException(
                status_code=400, detail="Không thể đổi sang cùng một buổi họp"
            )

        current_time = ensure_utc(now) if now else datetime.now(UTC)
        self._validate_source_meeting(old_meeting_id, user_id, current_time)
        self._validate_target_meeting(meeting_id, user_id, current_time)

    def _resolve_preserved_role(self, meeting_id: int, user_id: int) -> ParticipantRole:
        participant = self.participant_repo.get_by_meeting_and_user(
            meeting_id, user_id
        )
        return (
            participant.role
            if participant is not None
            else ParticipantRole.TRAINEE
        )

    async def on_created(
        self, request: PermissionRequest[ChangeMeetingPayload], user_id: int
    ) -> None:
        meeting_id = request.payload.meeting_id
        old_meeting_id = request.payload.old_meeting_id

        preserved_role = ParticipantRole.TRAINEE
        if old_meeting_id:
            preserved_role = self._resolve_preserved_role(old_meeting_id, user_id)
            self.participant_repo.remove_participant(
                meeting_id=old_meeting_id, user_id=user_id
            )
            self.permission_repo.cancel_active_requests_by_meeting(
                user_id=user_id, meeting_id=old_meeting_id
            )

        self.participant_repo.add_participant(
            MeetingParticipant(
                user_id=user_id,
                meeting_id=meeting_id,
                role=preserved_role,
                attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                punctuality_status=PunctualityStatus.PENDING,
            )
        )

        await self.event_bus.publish(
            cast(
                DomainEvent,
                MeetingParticipantTransferred(
                    request_id=cast(int, request.id),
                    user_id=user_id,
                    old_meeting_id=old_meeting_id,
                    new_meeting_id=meeting_id,
                    note=request.note,
                ),
            )
        )

    def on_deleted(
        self,
        request: PermissionRequest[ChangeMeetingPayload],
        user_id: int,
        now: datetime | None = None,
    ) -> None:
        new_meeting_id = request.payload.meeting_id
        old_meeting_id = request.payload.old_meeting_id
        if not new_meeting_id or not old_meeting_id:
            raise HTTPException(
                status_code=400,
                detail="Thiếu thông tin buổi sinh hoạt để hoàn tác đơn đổi buổi",
            )

        current_time = ensure_utc(now) if now else datetime.now(UTC)

        old_meeting = self.meeting_repo.get_meeting_with_lock(old_meeting_id)
        if not old_meeting:
            raise HTTPException(
                status_code=400,
                detail="Không tìm thấy buổi sinh hoạt cũ để hoàn tác",
            )

        new_meeting = self.meeting_repo.get_by_id(new_meeting_id)
        if not new_meeting:
            raise HTTPException(
                status_code=400,
                detail="Không tìm thấy buổi sinh hoạt mới để hoàn tác",
            )

        if current_time >= ensure_utc(old_meeting.start_time) or current_time >= ensure_utc(
            new_meeting.start_time
        ):
            raise HTTPException(
                status_code=400,
                detail="Không thể xóa đơn đổi buổi khi buổi sinh hoạt cũ hoặc mới đã bắt đầu",
            )

        new_participant = self.participant_repo.get_by_meeting_and_user(
            new_meeting_id, user_id
        )
        if new_participant is None:
            raise HTTPException(
                status_code=400,
                detail="Không tìm thấy thành viên tại buổi sinh hoạt mới để hoàn tác",
            )

        if new_participant.attendance_status != AttendanceStatus.NOT_CHECKED_IN:
            raise HTTPException(
                status_code=400,
                detail="Không thể xóa đơn đổi buổi vì bạn đã điểm danh hoặc đã được chốt trạng thái tại buổi sinh hoạt mới",
            )

        is_already_in_old = any(
            p.user_id == user_id for p in old_meeting.participants
        )
        if not is_already_in_old:
            absence_user_ids = self.permission_repo.get_absence_user_ids_by_meeting(
                old_meeting_id
            )
            available_seats = old_meeting.calculate_available_seats(
                max_seats=settings.MAX_SEATS,
                absence_user_ids=absence_user_ids,
            )
            if available_seats <= 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"Buổi sinh hoạt cũ đã hết chỗ ngồi (0/{settings.MAX_SEATS}), không thể hoàn tác",
                )

        preserved_role = new_participant.role
        self.participant_repo.remove_participant(
            meeting_id=new_meeting_id, user_id=user_id
        )
        self.participant_repo.add_participant(
            MeetingParticipant(
                user_id=user_id,
                meeting_id=old_meeting_id,
                role=preserved_role,
                attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                punctuality_status=PunctualityStatus.PENDING,
            )
        )
