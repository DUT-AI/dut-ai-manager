"""GetPermissionRequestsReportQueryHandler — permission request ranking report."""

from __future__ import annotations

from datetime import date

from app.core.principal import AuthPrincipal
from app.report.application.dtos import ReportResponseDto
from app.report.application.ports import ReportReadPort


class GetPermissionRequestsReportQueryHandler:
    def __init__(self, read_port: ReportReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None = None,
        year: int | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        keyword: str | None = None,
    ) -> ReportResponseDto:
        return await self._read_port.get_permission_requests_report(
            principal,
            month=month,
            year=year,
            start_date=start_date,
            end_date=end_date,
            keyword=keyword,
        )


__all__ = ["GetPermissionRequestsReportQueryHandler"]
