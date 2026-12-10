from datetime import UTC, datetime

from fastapi import status

from app.meeting.domain.entity import MeetingParticipant
from app.meeting.domain.value_objects import AttendanceStatus, PunctualityStatus
from app.meeting.infrastructure.repository import (
    MeetingRepository,
    ParticipantRepository,
)
from app.permission_request.domain.value_objects import RequestCategory
from app.permission_request.infrastructure.repository import PermissionRequestRepository
from app.shared.application.response import BadRequestException
from app.shared.domain.datetime_types import ensure_utc, parse_datetime_to_utc


class UpdateParticipantStatusUseCase:
    """Cập nhật thủ công trạng thái thành viên trong meeting (Creator/Admin)."""

    def __init__(
        self,
        meeting_repo: MeetingRepository,
        participant_repo: ParticipantRepository,
        permission_repo: PermissionRequestRepository,
    ):
        self.meeting_repo = meeting_repo
        self.participant_repo = participant_repo
        self.permission_repo = permission_repo

    def execute(
        self,
        meeting_id: int,
        user_id: int,
        attendance_status: AttendanceStatus,
        punctuality_status: PunctualityStatus,
        check_in_at: datetime | None = None,
        check_out_at: datetime | None = None,
    ) -> MeetingParticipant:
        meeting = self.meeting_repo.get_by_id(meeting_id)
        if not meeting:
            raise BadRequestException(
                "Không tìm thấy buổi họp", status_code=status.HTTP_404_NOT_FOUND
            )

        participant = self.participant_repo.get_by_meeting_and_user(
            meeting_id=meeting_id, user_id=user_id
        )
        if not participant:
            raise BadRequestException(
                f"Không tìm thấy thành viên {user_id} trong buổi họp",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        if participant.user is None:
            participant.user = next(
                (
                    p.user
                    for p in meeting.participants
                    if p.user_id == user_id and p.user is not None
                ),
                None,
            )

        normalized_check_in_at = (
            parse_datetime_to_utc(check_in_at) if check_in_at is not None else None
        )
        normalized_check_out_at = (
            parse_datetime_to_utc(check_out_at) if check_out_at is not None else None
        )

        active_requests = self.permission_repo.get_active_meeting_requests(
            user_id=user_id, meeting_id=meeting_id
        )
        has_absence_permission = any(
            req.category == RequestCategory.ABSENCE for req in active_requests
        )

        now = datetime.now(UTC)
        meeting_start = ensure_utc(meeting.start_time)
        meeting_end = ensure_utc(meeting.end_time)
        if punctuality_status == PunctualityStatus.ON_TIME:
            default_check_in_at = meeting_start
        else:
            default_check_in_at = (
                now if meeting_start <= now <= meeting_end else meeting_start
            )

        try:
            participant.apply_manual_override(
                meeting=meeting,
                attendance_status=attendance_status,
                punctuality_status=punctuality_status,
                check_in_at=normalized_check_in_at,
                check_out_at=normalized_check_out_at,
                has_absence_permission=has_absence_permission,
                default_check_in_at=default_check_in_at,
            )
        except ValueError as exc:
            raise BadRequestException(
                str(exc), status_code=status.HTTP_400_BAD_REQUEST
            ) from exc

        return self.participant_repo.save(participant)
