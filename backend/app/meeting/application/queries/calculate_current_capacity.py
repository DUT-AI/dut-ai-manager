"""CalculateCurrentCapacityQueryHandler — live capacity monitor projection."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.meeting.application.ports import MeetingRepositoryPort
from app.meeting.domain.value_objects import CapacityMonitor


class CalculateCurrentCapacityQueryHandler:
    INCOMING_WINDOW_MINUTES = 30
    OUTGOING_WINDOW_MINUTES = 10

    def __init__(self, meeting_repo: MeetingRepositoryPort) -> None:
        self._meeting_repo = meeting_repo

    async def execute(self) -> CapacityMonitor:
        now = datetime.now(UTC)
        incoming_end = now + timedelta(minutes=self.INCOMING_WINDOW_MINUTES)
        outgoing_end = now + timedelta(minutes=self.OUTGOING_WINDOW_MINUTES)

        n_current = await self._meeting_repo.count_present_participants(now)
        n_incoming = await self._meeting_repo.count_upcoming_participants(
            now, incoming_end
        )
        n_outgoing = await self._meeting_repo.count_departing_participants(
            now, outgoing_end
        )
        return CapacityMonitor.calculate(
            n_current=n_current,
            n_incoming=n_incoming,
            n_outgoing=n_outgoing,
        )


__all__ = ["CalculateCurrentCapacityQueryHandler"]
