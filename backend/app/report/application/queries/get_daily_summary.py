"""GetDailySummaryQueryHandler — daily activity summary."""

from __future__ import annotations

from datetime import date

from app.core.principal import AuthPrincipal
from app.report.application.dtos import DailySummaryDto
from app.report.application.ports import ReportReadPort


class GetDailySummaryQueryHandler:
    def __init__(self, read_port: ReportReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self, principal: AuthPrincipal, target_date: date
    ) -> DailySummaryDto:
        return await self._read_port.get_daily_summary(principal, target_date)


__all__ = ["GetDailySummaryQueryHandler"]
