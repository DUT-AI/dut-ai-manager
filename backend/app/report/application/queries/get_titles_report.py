"""GetTitlesReportQueryHandler — monthly title report."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.report.application.dtos import TitleReportItemDto
from app.report.application.ports import ReportReadPort


class GetTitlesReportQueryHandler:
    def __init__(self, read_port: ReportReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[TitleReportItemDto]:
        return await self._read_port.get_titles_report(principal, month, year)


__all__ = ["GetTitlesReportQueryHandler"]
