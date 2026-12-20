"""Internal read port implemented by ``report`` infrastructure."""

from __future__ import annotations

from datetime import date
from typing import Literal, Protocol

from app.core.principal import AuthPrincipal
from app.report.application.dtos import (
    ActivityTrendItemDto,
    DailySummaryDto,
    DashboardOverviewDto,
    MonthlyStatsDto,
    ParticipationReportDto,
    ReportResponseDto,
    TitleReportItemDto,
)


class ReportReadPort(Protocol):
    async def get_dashboard_overview(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int,
        year: int,
    ) -> DashboardOverviewDto: ...

    async def get_daily_summary(
        self, principal: AuthPrincipal, target_date: date
    ) -> DailySummaryDto: ...

    async def get_monthly_stats(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> MonthlyStatsDto: ...

    async def get_participation_report(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        user_id: int | None = None,
    ) -> list[ParticipationReportDto]: ...

    async def get_bonus_points_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto: ...

    async def get_violations_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto: ...

    async def get_permission_requests_report(
        self,
        principal: AuthPrincipal,
        *,
        month: int | None,
        year: int | None,
        start_date: date | None,
        end_date: date | None,
        keyword: str | None,
    ) -> ReportResponseDto: ...

    async def get_titles_report(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[TitleReportItemDto]: ...

    async def get_user_current_title(
        self, principal: AuthPrincipal, user_id: int
    ) -> str | None: ...

    async def get_activity_trend(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        mode: Literal["week", "month"],
    ) -> list[ActivityTrendItemDto]: ...


__all__ = ["ReportReadPort"]
