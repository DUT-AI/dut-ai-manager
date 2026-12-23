"""GetActivityTrendQueryHandler — weekly/monthly activity trend."""

from __future__ import annotations

from typing import Literal

from app.core.principal import AuthPrincipal
from app.report.application.dtos import ActivityTrendItemDto
from app.report.application.ports import ReportReadPort


class GetActivityTrendQueryHandler:
    def __init__(self, read_port: ReportReadPort) -> None:
        self._read_port = read_port

    async def execute(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        mode: Literal["week", "month"] = "week",
    ) -> list[ActivityTrendItemDto]:
        return await self._read_port.get_activity_trend(
            principal, month, year, mode
        )


__all__ = ["GetActivityTrendQueryHandler"]
