"""Dishka provider for the pure-CQRS ``report`` module (Tier 9)."""

from __future__ import annotations

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.contracts import HomeworkQueryPort
from app.report.application.commands import (
    FinalizePreviousMonthTitlesCommandHandler,
    RecalculateMonthlyStatsCommandHandler,
)
from app.report.application.ports import (
    MonthlyTitleNotificationPort,
    ReportReadPort,
    ReportWritePort,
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
from app.report.contracts import ReportQueryPort
from app.report.infrastructure.monthly_stats_recalculator import (
    SqlMonthlyStatsRecalculator,
)
from app.report.infrastructure.query_port import SqlReportQueryPort
from app.report.infrastructure.title_notification_adapter import (
    MonthlyTitleNotificationAdapter,
)
from app.shared.infrastructure.notification.async_dispatcher import (
    AsyncNotificationDispatcher,
)


class ReportProvider(Provider):
    """Wires report read projections, write ports, notifications, and handlers."""

    @provide(scope=Scope.REQUEST)
    def sql_report_query_port(
        self,
        session: AsyncSession,
        homework_query: HomeworkQueryPort,
    ) -> SqlReportQueryPort:
        return SqlReportQueryPort(session, homework_query)

    @provide(scope=Scope.REQUEST)
    def report_query_port(
        self, port: SqlReportQueryPort
    ) -> ReportQueryPort:
        return port

    @provide(scope=Scope.REQUEST)
    def report_read_port(self, port: SqlReportQueryPort) -> ReportReadPort:
        return port

    @provide(scope=Scope.REQUEST)
    def report_write_port(
        self, session: AsyncSession
    ) -> ReportWritePort:
        return SqlMonthlyStatsRecalculator(session)

    @provide(scope=Scope.REQUEST)
    def monthly_title_notification_port(
        self, dispatcher: AsyncNotificationDispatcher
    ) -> MonthlyTitleNotificationPort:
        return MonthlyTitleNotificationAdapter(dispatcher)

    @provide(scope=Scope.REQUEST)
    def recalculate_monthly_stats_handler(
        self, write_port: ReportWritePort
    ) -> RecalculateMonthlyStatsCommandHandler:
        return RecalculateMonthlyStatsCommandHandler(write_port)

    @provide(scope=Scope.REQUEST)
    def finalize_previous_month_titles_handler(
        self,
        write_port: ReportWritePort,
        notification_port: MonthlyTitleNotificationPort,
    ) -> FinalizePreviousMonthTitlesCommandHandler:
        return FinalizePreviousMonthTitlesCommandHandler(
            write_port=write_port,
            notification_port=notification_port,
        )

    @provide(scope=Scope.REQUEST)
    def get_dashboard_overview_handler(
        self, read_port: ReportReadPort
    ) -> GetDashboardOverviewQueryHandler:
        return GetDashboardOverviewQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_daily_summary_handler(
        self, read_port: ReportReadPort
    ) -> GetDailySummaryQueryHandler:
        return GetDailySummaryQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_monthly_stats_handler(
        self, read_port: ReportReadPort
    ) -> GetMonthlyStatsQueryHandler:
        return GetMonthlyStatsQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_participation_report_handler(
        self, read_port: ReportReadPort
    ) -> GetParticipationReportQueryHandler:
        return GetParticipationReportQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_bonus_points_report_handler(
        self, read_port: ReportReadPort
    ) -> GetBonusPointsReportQueryHandler:
        return GetBonusPointsReportQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_violations_report_handler(
        self, read_port: ReportReadPort
    ) -> GetViolationsReportQueryHandler:
        return GetViolationsReportQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_permission_requests_report_handler(
        self, read_port: ReportReadPort
    ) -> GetPermissionRequestsReportQueryHandler:
        return GetPermissionRequestsReportQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_titles_report_handler(
        self, read_port: ReportReadPort
    ) -> GetTitlesReportQueryHandler:
        return GetTitlesReportQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_user_current_title_handler(
        self, read_port: ReportReadPort
    ) -> GetUserCurrentTitleQueryHandler:
        return GetUserCurrentTitleQueryHandler(read_port)

    @provide(scope=Scope.REQUEST)
    def get_leaderboard_handler(
        self, query_port: ReportQueryPort
    ) -> GetLeaderboardQueryHandler:
        return GetLeaderboardQueryHandler(query_port)

    @provide(scope=Scope.REQUEST)
    def get_activity_trend_handler(
        self, read_port: ReportReadPort
    ) -> GetActivityTrendQueryHandler:
        return GetActivityTrendQueryHandler(read_port)


__all__ = ["ReportProvider"]
