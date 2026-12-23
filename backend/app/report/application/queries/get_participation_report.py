"""GetParticipationReportQueryHandler — participation analysis/leaderboard."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.report.application.dtos import ParticipationReportDto
from app.report.application.ports import ReportReadPort


class GetParticipationReportQueryHandler:
    def __init__(self, read_port: ReportReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        user_id: int | None = None,
    ) -> list[ParticipationReportDto]:
        return await self._read_port.get_participation_report(
            principal, month, year, user_id
        )


__all__ = ["GetParticipationReportQueryHandler"]
