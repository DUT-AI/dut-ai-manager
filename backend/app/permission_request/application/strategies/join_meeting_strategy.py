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
from app.permission_request.domain.events import MeetingParticipantJoined
from app.permission_request.domain.payloads import JoinMeetingPayload
from app.permission_request.domain.value_objects import RequestCategory
from app.permission_request.infrastructure.repository import PermissionRequestRepository
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.event_bus import DomainEvent, EventBus


class JoinMeetingStrategy(PermissionStrategy[JoinMeetingPayload]):
    """
    Strategy handling join meeting requests (JOIN_MEETING).
    - Validates the target meeting exists, has not started, and the user is not already a participant.
    - Auto-approves by registering the user as a TRAINEE participant without touching other meetings.
    - Rolls back the participant on deletion only if the meeting has not started and the user has not checked in.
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
        return RequestCategory.JOIN_MEETING

    def validate(
        self,
        request: PermissionRequest[JoinMeetingPayload],
        now: datetime | None = None,
    ) -> None:
        meeting_id = request.payload.meeting_id
        user_id = request.created_by

        if not meeting_id:
            raise HTTPException(
                status_code=400,
                detail="Vui lòng chọn buổi sinh hoạt muốn tham gia",
            )

        current_time = ensure_utc(now) if now else datetime.now(UTC)

        meeting = self.meeting_repo.get_meeting_with_lock(meeting_id)
        if not meeting:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy buổi sinh hoạt đã chọn",
            )

        if current_time >= ensure_utc(meeting.start_time):
            raise HTTPException(
                status_code=400,
                detail="Không thể xin tham gia buổi sinh hoạt đã bắt đầu hoặc đã kết thúc",
            )

        is_already_in_meeting = any(
            p.user_id == user_id for p in meeting.participants
        )
        if is_already_in_meeting:
            raise HTTPException(
                status_code=400,
                detail="Bạn đã có mặt trong danh sách tham gia của buổi sinh hoạt này",
            )

        absence_user_ids = self.permission_repo.get_absence_user_ids_by_meeting(
            meeting_id
        )
        available_seats = meeting.calculate_available_seats(
            max_seats=settings.MAX_SEATS,
            absence_user_ids=absence_user_ids,
        )
        if available_seats <= 0:
            raise HTTPException(
                status_code=400,
                detail=f"Buổi sinh hoạt đã hết chỗ ngồi (0/{settings.MAX_SEATS})",
            )

    async def on_created(
        self, request: PermissionRequest[JoinMeetingPayload], user_id: int
    ) -> None:
        meeting_id = request.payload.meeting_id

        self.participant_repo.add_participant(
            MeetingParticipant(
                user_id=user_id,
                meeting_id=meeting_id,
                role=ParticipantRole.TRAINEE,
                attendance_status=AttendanceStatus.NOT_CHECKED_IN,
                punctuality_status=PunctualityStatus.PENDING,
            )
        )

        await self.event_bus.publish(
            cast(
                DomainEvent,
                MeetingParticipantJoined(
                    request_id=cast(int, request.id),
                    user_id=user_id,
                    meeting_id=meeting_id,
                    note=request.note,
                ),
            )
        )

    def on_deleted(
        self,
        request: PermissionRequest[JoinMeetingPayload],
        user_id: int,
        now: datetime | None = None,
    ) -> None:
        meeting_id = request.payload.meeting_id

        current_time = ensure_utc(now) if now else datetime.now(UTC)

        meeting = self.meeting_repo.get_by_id(meeting_id)
        if not meeting:
            raise HTTPException(
                status_code=400,
                detail="Không tìm thấy buổi sinh hoạt để hoàn tác",
            )

        if current_time >= ensure_utc(meeting.start_time):
            raise HTTPException(
                status_code=400,
                detail="Không thể xóa đơn xin tham gia khi buổi sinh hoạt đã bắt đầu hoặc đã kết thúc",
            )

        participant = self.participant_repo.get_by_meeting_and_user(
            meeting_id, user_id
        )
        if participant is None:
            raise HTTPException(
                status_code=400,
                detail="Không tìm thấy thành viên tại buổi sinh hoạt để hoàn tác",
            )

        if participant.attendance_status != AttendanceStatus.NOT_CHECKED_IN:
            raise HTTPException(
                status_code=400,
                detail="Không thể xóa đơn xin tham gia vì bạn đã điểm danh hoặc đã được chốt trạng thái tại buổi sinh hoạt",
            )

        self.participant_repo.remove_participant(
            meeting_id=meeting_id, user_id=user_id
        )


__all__ = ["JoinMeetingStrategy"]
