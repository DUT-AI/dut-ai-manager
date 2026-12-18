"""CheckMeetingAttendanceCommandHandler — end-of-day attendance finalization."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING

from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.domain.constants import MEETING_ATTENDANCE_CHECK_DELAY_DAYS
from app.shared.domain.datetime_types import VN_TZ
from app.shared.domain.unit_of_work import AsyncUnitOfWork

if TYPE_CHECKING:
    from app.meeting.domain.meeting import Meeting
    from app.meeting.domain.participant import MeetingParticipant


class CheckMeetingAttendanceCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._uow = uow

    async def execute(self, target_date: date | None = None) -> int:
        target_date = self._resolve_target_date(target_date)
        meetings = await self._meeting_repo.list_by_date(target_date)
        active_meetings = [m for m in meetings if m.require_check_in]
        if not active_meetings:
            return 0

        now = datetime.now(UTC)
        published = 0
        for meeting in active_meetings:
            if meeting.id is None:
                continue
            published += await self._finalize_meeting(meeting.id, now)
        return published

    @staticmethod
    def _resolve_target_date(target_date: date | None) -> date:
        if target_date is not None:
            return target_date
        now = datetime.now(UTC)
        today_vn = now.astimezone(VN_TZ).date()
        return today_vn - timedelta(days=MEETING_ATTENDANCE_CHECK_DELAY_DAYS)

    async def _finalize_meeting(self, meeting_id: int, now: datetime) -> int:
        async with self._uow:
            locked = await self._meeting_repo.get_by_id(
                meeting_id, for_update=True
            )
            if locked is None:
                return 0
            published = 0
            for participant in locked.participants:
                published += self._finalize_participant(
                    locked, participant, now
                )
            await self._meeting_repo.save(locked)
            self._uow.track(locked, aggregate_type="meeting")
            await self._uow.commit()
        return published

    @staticmethod
    def _finalize_participant(
        meeting: Meeting,
        participant: MeetingParticipant,
        now: datetime,
    ) -> int:
        previous = (
            participant.attendance_status,
            participant.punctuality_status,
            participant.check_out_at,
        )
        result = meeting.finalize_participant(participant, occurred_at=now)
        if result.skipped_by_manual_override:
            return 0
        current = (
            participant.attendance_status,
            participant.punctuality_status,
            participant.check_out_at,
        )
        if previous == current:
            return 0
        if result.should_publish_absence:
            return 1
        if (
            result.should_publish_late
            and participant.check_in_at is not None
        ):
            return 1
        return 0


__all__ = ["CheckMeetingAttendanceCommandHandler"]
