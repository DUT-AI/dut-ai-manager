"""Pure async SQL analytics projections for the ``report`` module."""

from __future__ import annotations

from datetime import date
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import AuthPrincipal
from app.homework.contracts import HomeworkQueryPort
from app.report.application.dtos import (
    ActivityTrendItemDto,
    DailySummaryDto,
    DashboardOverviewDto,
    MonthlyStatsDto,
    ParticipationReportDto,
    ReportResponseDto,
    TitleReportItemDto,
)
from app.report.application.ports import ReportReadPort
from app.report.contracts import MemberMonthlySummaryDto, ReportQueryPort
from app.report.infrastructure.read_models import (
    DashboardReadModel,
    LedgerReportReadModel,
    MemberMonthlySummaryReadModel,
    ParticipationReadModel,
    StatsReadModel,
    TitleReadModel,
)


class SqlReportQueryPort(ReportQueryPort, ReportReadPort):
    """Pure async SQL analytics queries with principal-scoped authorization."""

    def __init__(
        self, session: AsyncSession, homework_query: HomeworkQueryPort
    ) -> None:
        self._leaderboard = MemberMonthlySummaryReadModel(session)
        self._dashboard = DashboardReadModel(session, homework_query)
        self._stats = StatsReadModel(session)
        self._participation = ParticipationReadModel(session)
        self._ledgers = LedgerReportReadModel(session)
        self._titles = TitleReadModel(session)

    async def get_member_monthly_summary(
        self, principal: AuthPrincipal, user_id: int, month: int, year: int
    ) -> MemberMonthlySummaryDto:
        return await self._leaderboard.get_member_monthly_summary(
            principal, user_id, month, year
        )

    async def get_monthly_leaderboard(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[MemberMonthlySummaryDto]:
        return await self._leaderboard.get_monthly_leaderboard(principal, month, year)

    async def get_dashboard_overview(
        self, principal: AuthPrincipal, user_id: int, month: int, year: int
    ) -> DashboardOverviewDto:
        return await self._dashboard.get_dashboard_overview(
            principal, user_id, month, year
        )

    async def get_daily_summary(
        self, principal: AuthPrincipal, target_date: date
    ) -> DailySummaryDto:
        return await self._dashboard.get_daily_summary(principal, target_date)

    async def get_monthly_stats(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> MonthlyStatsDto:
        return await self._stats.get_monthly_stats(principal, month, year)

    async def get_participation_report(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        user_id: int | None = None,
    ) -> list[ParticipationReportDto]:
        return await self._participation.get_participation_report(
            principal, month, year, user_id
        )

    async def get_bonus_points_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto:
        return await self._ledgers.get_bonus_points_report(
            principal,
            month=month,
            year=year,
            start_date=start_date,
            end_date=end_date,
            keyword=keyword,
        )

    async def get_violations_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto:
        return await self._ledgers.get_violations_report(
            principal,
            month=month,
            year=year,
            start_date=start_date,
            end_date=end_date,
            keyword=keyword,
        )

    async def get_permission_requests_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto:
        return await self._ledgers.get_permission_requests_report(
            principal,
            month=month,
            year=year,
            start_date=start_date,
            end_date=end_date,
            keyword=keyword,
        )

    async def get_titles_report(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[TitleReportItemDto]:
        return await self._titles.get_titles_report(principal, month, year)

    async def get_user_current_title(
        self, principal: AuthPrincipal, user_id: int
    ) -> str | None:
        return await self._titles.get_user_current_title(principal, user_id)

    async def get_activity_trend(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        mode: Literal["week", "month"],
    ) -> list[ActivityTrendItemDto]:
        return await self._stats.get_activity_trend(principal, month, year, mode)


__all__ = ["SqlReportQueryPort"]
