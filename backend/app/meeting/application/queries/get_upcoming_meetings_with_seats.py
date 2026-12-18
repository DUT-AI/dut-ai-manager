"""GetUpcomingMeetingsWithSeatsQueryHandler — upcoming meetings + seat availability."""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.config import settings
from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.schemas import MeetingSeatAvailabilityDto


class GetUpcomingMeetingsWithSeatsQueryHandler:
    def __init__(self, meeting_repo: MeetingRepositoryPort) -> None:
        self._meeting_repo = meeting_repo

    async def execute(
        self,
        from_date: datetime | None = None,
        user_id: int | None = None,
    ) -> list[MeetingSeatAvailabilityDto]:
        start_threshold = from_date or datetime.now(UTC)
        upcoming = await self._meeting_repo.list_upcoming(start_threshold, 50)
        upcoming.sort(key=lambda m: m.start_time)

        max_seats = settings.MAX_SEATS
        results: list[MeetingSeatAvailabilityDto] = []
        for meeting in upcoming:
            occupied = len(
                [
                    p
                    for p in meeting.trainees
                    if not p.has_excused_absence
                ]
            )
            available = max(0, max_seats - occupied)
            is_participating = (
                user_id is not None
                and any(p.user_id == user_id for p in meeting.participants)
            )
            results.append(
                MeetingSeatAvailabilityDto(
                    id=meeting.id or 0,
                    title=meeting.title,
                    start_time=meeting.start_time,
                    end_time=meeting.end_time,
                    max_seats=max_seats,
                    occupied_seats=occupied,
                    available_seats=available,
                    is_full=available <= 0,
                    is_participating=is_participating,
                )
            )
        return results


__all__ = ["GetUpcomingMeetingsWithSeatsQueryHandler"]
