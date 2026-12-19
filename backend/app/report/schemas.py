"""Frozen API schemas re-exported from report Read DTOs."""

from __future__ import annotations

from app.report.application.dtos import (
    ActivityTrendItemDto,
    DailySummaryDto,
    DashboardOverviewDto,
    MonthlyStatsDto,
    ParticipationReportDto,
    ReportResponseDto,
    TitleReportItemDto,
)
from app.report.contracts import MemberMonthlySummaryDto

DailySummaryResponse = DailySummaryDto
DashboardOverviewResponse = DashboardOverviewDto
ReportResponse = ReportResponseDto
TitleReportItem = TitleReportItemDto
ActivityTrendItem = ActivityTrendItemDto
ParticipationStats = ParticipationReportDto

__all__ = [
    "ActivityTrendItem",
    "ActivityTrendItemDto",
    "DailySummaryDto",
    "DailySummaryResponse",
    "DashboardOverviewDto",
    "DashboardOverviewResponse",
    "MemberMonthlySummaryDto",
    "MonthlyStatsDto",
    "ParticipationReportDto",
    "ParticipationStats",
    "ReportResponse",
    "ReportResponseDto",
    "TitleReportItem",
    "TitleReportItemDto",
]
