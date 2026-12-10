from datetime import UTC, date, datetime, timedelta
from typing import cast

from app.meeting.domain.constants import MEETING_ATTENDANCE_CHECK_DELAY_DAYS
from app.meeting.domain.events import (
    ParticipantAbsenceRecorded,
    ParticipantLateRecorded,
)
from app.meeting.domain.meeting import Meeting
from app.meeting.infrastructure.repository import (
    MeetingRepository,
    ParticipantRepository,
)
from app.permission_request.domain.value_objects import RequestCategory
from app.permission_request.infrastructure.repository import PermissionRequestRepository
from app.shared.domain.datetime_types import VN_TZ
from app.shared.domain.event_bus import DomainEvent, EventBus


class CheckMeetingAttendanceUseCase:
    """
    Kiểm tra điểm danh các buổi họp lúc 23:59 hàng ngày.
    Ủy quyền chốt trạng thái cho MeetingParticipant.finalize_attendance (SSOT)
    và phát tán Domain Events (ParticipantAbsenceRecorded, ParticipantLateRecorded).
    """

    def __init__(
        self,
        meeting_repo: MeetingRepository,
        participant_repo: ParticipantRepository,
        permission_repo: PermissionRequestRepository,
        event_bus: type[EventBus] = EventBus,
    ):
        self.meeting_repo = meeting_repo
        self.participant_repo = participant_repo
        self.permission_repo = permission_repo
        self.event_bus = event_bus

    async def execute(self, target_date: date | None = None) -> int:
        if target_date is None:
            now = datetime.now(UTC)
            today_vn = now.astimezone(VN_TZ).date()
            target_date = today_vn - timedelta(days=MEETING_ATTENDANCE_CHECK_DELAY_DAYS)

        meetings = self.meeting_repo.get_by_date(target_date)
        active_meetings = [m for m in meetings if m.require_check_in]
        if not active_meetings:
            return 0

        events_published_count = 0
        date_str = str(target_date)
        for meeting in active_meetings:
            events_published_count += await self._finalize_meeting(meeting, date_str)

        return events_published_count

    async def _finalize_meeting(self, meeting: Meeting, date_str: str) -> int:
        m_id = meeting.id or 0
        active_requests = self.permission_repo.get_active_meeting_requests_by_meeting(
            m_id
        )
        absence_user_ids = {
            req.created_by
            for req in active_requests
            if req.created_by is not None and req.category == RequestCategory.ABSENCE
        }
        late_arrival_by_user: dict[int, datetime] = {}
        for req in active_requests:
            if (
                req.created_by is not None
                and req.category == RequestCategory.LATE
                and req.start_time is not None
                and req.created_by not in late_arrival_by_user
            ):
                late_arrival_by_user[req.created_by] = req.start_time

        published = 0
        for participant in meeting.participants:
            prev_state = (
                participant.attendance_status,
                participant.punctuality_status,
                participant.check_out_at,
            )
            result = participant.finalize_attendance(
                meeting=meeting,
                has_absence_permission=(participant.user_id in absence_user_ids),
                late_expected_arrival=late_arrival_by_user.get(participant.user_id),
            )
            if result.skipped_by_manual_override:
                continue

            new_state = (
                participant.attendance_status,
                participant.punctuality_status,
                participant.check_out_at,
            )
            if new_state != prev_state:
                self.participant_repo.save(participant)

            if result.should_publish_absence:
                await self.event_bus.publish(
                    cast(
                        DomainEvent,
                        ParticipantAbsenceRecorded(
                            user_id=participant.user_id,
                            meeting_id=m_id,
                            meeting_title=meeting.title,
                            meeting_date=date_str,
                            start_time=meeting.start_time,
                        ),
                    )
                )
                published += 1
            elif result.should_publish_late and participant.check_in_at is not None:
                await self.event_bus.publish(
                    cast(
                        DomainEvent,
                        ParticipantLateRecorded(
                            user_id=participant.user_id,
                            meeting_id=m_id,
                            meeting_title=meeting.title,
                            check_in_at=participant.check_in_at,
                            start_time=meeting.start_time,
                        ),
                    )
                )
                published += 1

        return published
