"""GetActiveDutiesByMeetingQueryHandler — duties attached to a meeting."""

from __future__ import annotations

from app.duty.contracts import DutyQueryPort, DutyScheduleSummaryDto


class GetActiveDutiesByMeetingQueryHandler:
    def __init__(self, query_port: DutyQueryPort) -> None:
        self._query_port = query_port

    async def execute(self, meeting_id: int) -> list[DutyScheduleSummaryDto]:
        return await self._query_port.get_active_duties_by_meeting(meeting_id)


__all__ = ["GetActiveDutiesByMeetingQueryHandler"]
