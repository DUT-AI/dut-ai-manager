"""GetLeaderboardQueryHandler — monthly member leaderboard."""

from __future__ import annotations

from app.core.principal import AuthPrincipal
from app.report.contracts import MemberMonthlySummaryDto, ReportQueryPort


class GetLeaderboardQueryHandler:
    def __init__(self, query_port: ReportQueryPort) -> None:
        self._query_port = query_port

    async def execute(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[MemberMonthlySummaryDto]:
        return await self._query_port.get_monthly_leaderboard(
            principal, month, year
        )


__all__ = ["GetLeaderboardQueryHandler"]
