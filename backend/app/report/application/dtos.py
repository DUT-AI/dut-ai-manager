"""Frozen Read DTOs for the pure-CQRS ``report`` module."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.billing.contracts import InvoiceSummaryDto
from app.bonus_point.contracts import BonusLedgerEntryDto
from app.expense.contracts import ExpenseSummaryDto
from app.homework.contracts import HomeworkSummaryDto
from app.meeting.contracts import MeetingSummaryDto
from app.permission_request.contracts import PermissionRequestSummaryDto
from app.report.contracts import MemberMonthlySummaryDto
from app.user.contracts import UserSummaryDto
from app.violation.contracts import ViolationLedgerEntryDto


class _FrozenDto(BaseModel):
    model_config = ConfigDict(frozen=True)


class DailySummaryDto(_FrozenDto):
    date: date
    permission_requests: list[PermissionRequestSummaryDto] = Field(default_factory=list)
    bonus_points: list[BonusLedgerEntryDto] = Field(default_factory=list)
    violations: list[ViolationLedgerEntryDto] = Field(default_factory=list)
    meetings: list[MeetingSummaryDto] = Field(default_factory=list)


class MonthlyStatsDto(_FrozenDto):
    month: int
    year: int
    activity_dates: list[date] = Field(default_factory=list)


class ReportItemDto(_FrozenDto):
    rank: int
    user: UserSummaryDto
    total_points: float = 0
    total_violations: int = 0
    details_count: int
    total_requests: int = 0
    status_breakdown: dict[str, int] = Field(default_factory=dict)


class ReportResponseDto(_FrozenDto):
    items: list[ReportItemDto] = Field(default_factory=list)
    month: int | None = None
    year: int | None = None


class TitleReportItemDto(_FrozenDto):
    user: UserSummaryDto
    title: str | None
    total_points: int
    violation_count: int
    hours: float


class ActivityTrendItemDto(_FrozenDto):
    label: str
    total_bonus_points: int
    violation_count: int


class ParticipationReportDto(_FrozenDto):
    user_id: int
    user: UserSummaryDto | None = None
    total_points: int = 0
    total_bonus_points: int = 0
    violation_count: int = 0
    violation_penalty_points: int = 0
    month: int
    year: int
    total_sessions: int
    total_hours: float
    weekly_frequency: float
    current_streak: int
    longest_streak: int
    on_time_rate: float
    late_count: int
    absent_count: int


class DashboardOverviewDto(_FrozenDto):
    permission_requests: list[PermissionRequestSummaryDto] = Field(default_factory=list)
    bonus_points: list[BonusLedgerEntryDto] = Field(default_factory=list)
    violations: list[ViolationLedgerEntryDto] = Field(default_factory=list)
    unsubmitted_homeworks: list[HomeworkSummaryDto] = Field(default_factory=list)
    meetings: list[MeetingSummaryDto] = Field(default_factory=list)


class RecalculateMonthlyStatsUserResultDto(_FrozenDto):
    user_id: int
    user_name: str
    email: str = ""
    avatar_url: str | None = None
    discord_id: str | None = None
    zalo_bot_id: str | None = None
    assigned_title: str
    total_activity_hours: float
    total_bonus_points: int
    violation_penalty_points: int
    total_score: int
    violation_count: int


class RecalculateMonthlyStatsResultDto(_FrozenDto):
    month: int
    year: int
    processed_users: int
    title_counts: dict[str, int] = Field(default_factory=dict)


class RecalculateMonthlyStatsDetailedResultDto(_FrozenDto):
    summary: RecalculateMonthlyStatsResultDto
    user_results: list[RecalculateMonthlyStatsUserResultDto] = Field(
        default_factory=list
    )


__all__ = [
    "ActivityTrendItemDto",
    "DailySummaryDto",
    "DashboardOverviewDto",
    "ExpenseSummaryDto",
    "InvoiceSummaryDto",
    "MemberMonthlySummaryDto",
    "MonthlyStatsDto",
    "ParticipationReportDto",
    "RecalculateMonthlyStatsDetailedResultDto",
    "RecalculateMonthlyStatsResultDto",
    "RecalculateMonthlyStatsUserResultDto",
    "ReportItemDto",
    "ReportResponseDto",
    "TitleReportItemDto",
]
