from datetime import UTC, datetime

from fastapi import status

from app.meeting.domain.entity import MeetingParticipant
from app.meeting.domain.value_objects import AttendanceStatus, PunctualityStatus
from app.meeting.infrastructure.repository import (
    MeetingRepository,
    ParticipantRepository,
)
from app.shared.application.response import BadRequestException
from app.shared.domain.datetime_types import ensure_utc


class BatchCheckInParticipantsUseCase:
    """Admin/Trainer batch check-in for unchecked-in participants in a single transaction."""

    def __init__(
        self,
        meeting_repo: MeetingRepository,
        participant_repo: ParticipantRepository,
    ):
        self.meeting_repo = meeting_repo
        self.participant_repo = participant_repo

    def execute(
        self,
        meeting_id: int,
        user_ids: list[int] | None = None,
    ) -> list[MeetingParticipant]:
        meeting = self.meeting_repo.get_by_id(meeting_id)
        if not meeting:
            raise BadRequestException(
                "Không tìm thấy buổi họp", status_code=status.HTTP_404_NOT_FOUND
            )

        now = datetime.now(UTC)
        check_in_at = min(now, ensure_utc(meeting.start_time))

        target_ids = set(user_ids) if user_ids else None
        candidates = [
            p
            for p in meeting.participants
            if p.attendance_status == AttendanceStatus.NOT_CHECKED_IN
            and (
                (target_ids is not None and p.user_id in target_ids)
                or (
                    target_ids is None
                    and p.punctuality_status != PunctualityStatus.ABSENT_EXCUSED
                )
            )
        ]

        updated_participants: list[MeetingParticipant] = []
        for participant in candidates:
            participant.apply_manual_override(
                meeting=meeting,
                attendance_status=AttendanceStatus.CHECKED_IN,
                punctuality_status=PunctualityStatus.ON_TIME,
                check_in_at=check_in_at,
            )
            saved = self.participant_repo.save(participant)
            updated_participants.append(saved)

        return updated_participants
