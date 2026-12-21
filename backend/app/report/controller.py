"""Thin async FastAPI router for the pure-CQRS ``report`` module."""

from __future__ import annotations

from datetime import date
from typing import Literal

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Query

from app.core.deps import CurrentUser
from app.report.application.commands import RecalculateMonthlyStatsCommandHandler
from app.report.application.dtos import (
    ActivityTrendItemDto,
    DailySummaryDto,
    DashboardOverviewDto,
    MonthlyStatsDto,
    ParticipationReportDto,
    RecalculateMonthlyStatsResultDto,
    ReportResponseDto,
    TitleReportItemDto,
)
from app.report.application.queries import (
    GetActivityTrendQueryHandler,
    GetBonusPointsReportQueryHandler,
    GetDailySummaryQueryHandler,
    GetDashboardOverviewQueryHandler,
    GetLeaderboardQueryHandler,
    GetMonthlyStatsQueryHandler,
    GetParticipationReportQueryHandler,
    GetPermissionRequestsReportQueryHandler,
    GetTitlesReportQueryHandler,
    GetUserCurrentTitleQueryHandler,
    GetViolationsReportQueryHandler,
)
from app.report.contracts import MemberMonthlySummaryDto
from app.shared.application.response import ApiResponse

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get(
    "/dashboard-overview", response_model=ApiResponse[DashboardOverviewDto]
)
@inject
async def get_dashboard_overview(
    handler: FromDishka[GetDashboardOverviewQueryHandler],
    current_user: CurrentUser,
    month: int = Query(...),
    year: int = Query(...),
):
    overview = await handler.execute(
        current_user, current_user.user_id, month, year
    )
    return ApiResponse.success(data=overview)


@router.get("/daily-summary", response_model=ApiResponse[DailySummaryDto])
@inject
async def get_daily_summary(
    handler: FromDishka[GetDailySummaryQueryHandler],
    current_user: CurrentUser,
    target_date: date = Query(alias="date"),
):
    summary = await handler.execute(current_user, target_date)
    return ApiResponse.success(data=summary)


@router.get("/monthly-stats", response_model=ApiResponse[MonthlyStatsDto])
@inject
async def get_monthly_stats(
    handler: FromDishka[GetMonthlyStatsQueryHandler],
    current_user: CurrentUser,
    month: int = Query(...),
    year: int = Query(...),
):
    stats = await handler.execute(current_user, month, year)
    return ApiResponse.success(data=stats)


@router.get("/participation", response_model=ApiResponse[list[ParticipationReportDto]])
@inject
async def get_participation_report(
    handler: FromDishka[GetParticipationReportQueryHandler],
    current_user: CurrentUser,
    month: int = Query(...),
    year: int = Query(...),
    user_id: int | None = Query(default=None),
):
    stats = await handler.execute(current_user, month, year, user_id)
    return ApiResponse.success(data=stats)


@router.get("/bonus-points", response_model=ApiResponse[ReportResponseDto])
@inject
async def get_bonus_point_report(
    handler: FromDishka[GetBonusPointsReportQueryHandler],
    current_user: CurrentUser,
    month: int | None = Query(default=None),
    year: int | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    keyword: str | None = Query(default=None),
):
    report = await handler.execute(
        current_user,
        month=month,
        year=year,
        start_date=start_date,
        end_date=end_date,
        keyword=keyword,
    )
    return ApiResponse.success(data=report)


@router.get("/violations", response_model=ApiResponse[ReportResponseDto])
@inject
async def get_violation_report(
    handler: FromDishka[GetViolationsReportQueryHandler],
    current_user: CurrentUser,
    month: int | None = Query(default=None),
    year: int | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    keyword: str | None = Query(default=None),
):
    report = await handler.execute(
        current_user,
        month=month,
        year=year,
        start_date=start_date,
        end_date=end_date,
        keyword=keyword,
    )
    return ApiResponse.success(data=report)


@router.get("/permission-requests", response_model=ApiResponse[ReportResponseDto])
@inject
async def get_permission_requests_report(
    handler: FromDishka[GetPermissionRequestsReportQueryHandler],
    current_user: CurrentUser,
    month: int | None = Query(default=None),
    year: int | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    keyword: str | None = Query(default=None),
):
    report = await handler.execute(
        current_user,
        month=month,
        year=year,
        start_date=start_date,
        end_date=end_date,
        keyword=keyword,
    )
    return ApiResponse.success(data=report)


@router.get("/titles", response_model=ApiResponse[list[TitleReportItemDto]])
@inject
async def get_monthly_titles_report(
    handler: FromDishka[GetTitlesReportQueryHandler],
    current_user: CurrentUser,
    month: int = Query(...),
    year: int = Query(...),
):
    report = await handler.execute(current_user, month, year)
    return ApiResponse.success(data=report)


@router.get(
    "/users/{user_id}/current-title",
    response_model=ApiResponse[str | None],
)
@inject
async def get_user_current_title(
    user_id: int,
    handler: FromDishka[GetUserCurrentTitleQueryHandler],
    current_user: CurrentUser,
):
    title = await handler.execute(current_user, user_id)
    return ApiResponse.success(data=title)


@router.get(
    "/leaderboard", response_model=ApiResponse[list[MemberMonthlySummaryDto]]
)
@inject
async def get_leaderboard(
    handler: FromDishka[GetLeaderboardQueryHandler],
    current_user: CurrentUser,
    month: int = Query(...),
    year: int = Query(...),
):
    leaderboard = await handler.execute(current_user, month, year)
    return ApiResponse.success(data=leaderboard)


@router.get(
    "/activity-trend", response_model=ApiResponse[list[ActivityTrendItemDto]]
)
@inject
async def get_activity_trend(
    handler: FromDishka[GetActivityTrendQueryHandler],
    current_user: CurrentUser,
    month: int = Query(...),
    year: int = Query(...),
    mode: Literal["week", "month"] = Query(
        "week", description="Aggregation mode: 'week' or 'month'"
    ),
):
    items = await handler.execute(current_user, month, year, mode)
    return ApiResponse.success(data=items)


@router.post(
    "/recalculate-monthly-stats",
    response_model=ApiResponse[RecalculateMonthlyStatsResultDto],
)
@inject
async def recalculate_monthly_stats(
    handler: FromDishka[RecalculateMonthlyStatsCommandHandler],
    current_user: CurrentUser,
    month: int = Query(..., ge=1, le=12),
    year: int = Query(..., ge=2000, le=2100),
):
    result = await handler.execute(current_user, month, year)
    return ApiResponse.success(
        data=result,
        message=f"Đã thống kê và tính lại danh hiệu tháng {month:02d}/{year}",
    )


__all__ = ["router"]
