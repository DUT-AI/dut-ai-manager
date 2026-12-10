from datetime import UTC, datetime

from fastapi import HTTPException

from app.meeting.domain.meeting import Meeting
from app.meeting.domain.value_objects import AttendanceStatus
from app.meeting.infrastructure.repository import (
    MeetingRepository,
    ParticipantRepository,
)
from app.permission_request.application.strategies.base import PermissionStrategy
from app.permission_request.domain.entity import PermissionRequest
from app.permission_request.domain.payloads import LatePayload
from app.permission_request.domain.value_objects import RequestCategory
from app.permission_request.infrastructure.repository import PermissionRequestRepository
from app.shared.domain.datetime_types import ensure_utc


class LateStrategy(PermissionStrategy[LatePayload]):
    """Strategy handling meeting late-arrival permission requests (LATE)."""

    def __init__(
        self,
        permission_repo: PermissionRequestRepository,
        meeting_repo: MeetingRepository,
        participant_repo: ParticipantRepository,
    ):
        self.permission_repo = permission_repo
        self.meeting_repo = meeting_repo
        self.participant_repo = participant_repo

    @property
    def category(self) -> RequestCategory:
        return RequestCategory.LATE

    def _validate_participant_and_conflicts(
        self,
        meeting: Meeting,
        meeting_id: int,
        user_id: int | None,
        request_id: int | None,
    ) -> None:
        participant = next(
            (p for p in meeting.participants if p.user_id == user_id),
            None,
        )
        if not participant:
            raise HTTPException(
                status_code=400,
                detail="Bạn không thuộc danh sách tham gia buổi sinh hoạt này",
            )

        if participant.attendance_status != AttendanceStatus.NOT_CHECKED_IN:
            raise HTTPException(
                status_code=400,
                detail="Không thể xin đi trễ vì bạn đã điểm danh hoặc đã được chốt trạng thái tham gia",
            )

        if user_id:
            active_requests = self.permission_repo.get_active_meeting_requests(
                user_id=user_id,
                meeting_id=meeting_id,
                exclude_request_id=request_id,
            )
            if active_requests:
                raise HTTPException(
                    status_code=400,
                    detail="Bạn đã có đơn xin vắng hoặc xin đi trễ cho buổi sinh hoạt này. Vui lòng hủy đơn hiện tại trước khi tạo đơn mới",
                )

    def validate(
        self,
        request: PermissionRequest[LatePayload],
        now: datetime | None = None,
    ) -> None:
        meeting_id = request.payload.meeting_id
        arrival_time = ensure_utc(request.payload.start_time)

        if not meeting_id:
            raise HTTPException(
                status_code=400,
                detail="Vui lòng chọn buổi sinh hoạt cần xin đi trễ",
            )
        if not arrival_time:
            raise HTTPException(
                status_code=400,
                detail="Vui lòng chọn thời gian dự kiến đến buổi sinh hoạt",
            )

        meeting = self.meeting_repo.get_by_id(meeting_id)
        if not meeting:
            raise HTTPException(status_code=404, detail="Không tìm thấy buổi sinh hoạt")

        current_time = ensure_utc(now) if now else datetime.now(UTC)
        meeting_start = ensure_utc(meeting.start_time)
        meeting_end = ensure_utc(meeting.end_time)

        if current_time >= meeting_start:
            raise HTTPException(
                status_code=400,
                detail="Không thể xin đi trễ khi buổi sinh hoạt đã bắt đầu hoặc đã kết thúc",
            )
        if arrival_time <= meeting_start:
            raise HTTPException(
                status_code=400,
                detail="Thời gian dự kiến đến phải sau giờ bắt đầu của buổi sinh hoạt",
            )
        if arrival_time > meeting_end:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Thời gian dự kiến đến không được vượt quá lúc kết thúc buổi họp"
                ),
            )

        self._validate_participant_and_conflicts(
            meeting=meeting,
            meeting_id=meeting_id,
            user_id=request.created_by,
            request_id=request.id,
        )

    async def on_created(
        self, request: PermissionRequest[LatePayload], user_id: int
    ) -> None:
        # Keep attendance_status=NOT_CHECKED_IN and punctuality_status=PENDING until physical check-in.
        return None

    def on_deleted(self, request: PermissionRequest[LatePayload], user_id: int) -> None:
        meeting_id = request.payload.meeting_id
        if not meeting_id or not user_id:
            return
        meeting = self.meeting_repo.get_by_id(meeting_id)
        participant = self.participant_repo.get_by_meeting_and_user(
            meeting_id, user_id
        )
        if not meeting or not participant:
            return

        remaining = self.permission_repo.get_active_meeting_requests(
            user_id=user_id,
            meeting_id=meeting_id,
            exclude_request_id=request.id,
        )
        has_absence = any(r.category == RequestCategory.ABSENCE for r in remaining)
        late_req = next(
            (r for r in remaining if r.category == RequestCategory.LATE),
            None,
        )
        participant.apply_permission_state(
            meeting=meeting,
            has_absence_permission=has_absence,
            late_expected_arrival=late_req.start_time if late_req else None,
        )
        self.participant_repo.save(participant)
