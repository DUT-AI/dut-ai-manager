"""GetMonthlyStatsQueryHandler — monthly activity dates."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.report.application.dtos import MonthlyStatsDto
from app.report.application.ports import ReportReadPort


class GetMonthlyStatsQueryHandler:
    def __init__(self, read_port: ReportReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> MonthlyStatsDto:
        return await self._read_port.get_monthly_stats(principal, month, year)


__all__ = ["GetMonthlyStatsQueryHandler"]
