"""GetDashboardOverviewQueryHandler — self-scoped monthly dashboard overview."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.report.application.dtos import DashboardOverviewDto
from app.report.application.ports import ReportReadPort


class GetDashboardOverviewQueryHandler:
    def __init__(self, read_port: ReportReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int,
        year: int,
    ) -> DashboardOverviewDto:
        return await self._read_port.get_dashboard_overview(
            principal, user_id, month, year
        )


__all__ = ["GetDashboardOverviewQueryHandler"]
