"""Report query handlers."""

from app.report.application.queries.get_activity_trend import (
    GetActivityTrendQueryHandler,
)
from app.report.application.queries.get_bonus_points_report import (
    GetBonusPointsReportQueryHandler,
)
from app.report.application.queries.get_daily_summary import (
    GetDailySummaryQueryHandler,
)
from app.report.application.queries.get_dashboard_overview import (
    GetDashboardOverviewQueryHandler,
)
from app.report.application.queries.get_leaderboard import (
    GetLeaderboardQueryHandler,
)
from app.report.application.queries.get_monthly_stats import (
    GetMonthlyStatsQueryHandler,
)
from app.report.application.queries.get_participation_report import (
    GetParticipationReportQueryHandler,
)
from app.report.application.queries.get_permission_requests_report import (
    GetPermissionRequestsReportQueryHandler,
)
from app.report.application.queries.get_titles_report import (
    GetTitlesReportQueryHandler,
)
from app.report.application.queries.get_user_current_title import (
    GetUserCurrentTitleQueryHandler,
)
from app.report.application.queries.get_violations_report import (
    GetViolationsReportQueryHandler,
)

__all__ = [
    "GetActivityTrendQueryHandler",
    "GetBonusPointsReportQueryHandler",
    "GetDailySummaryQueryHandler",
    "GetDashboardOverviewQueryHandler",
    "GetLeaderboardQueryHandler",
    "GetMonthlyStatsQueryHandler",
    "GetParticipationReportQueryHandler",
    "GetPermissionRequestsReportQueryHandler",
    "GetTitlesReportQueryHandler",
    "GetUserCurrentTitleQueryHandler",
    "GetViolationsReportQueryHandler",
]
