"""Pure async SQL analytics projections for the ``report`` module."""

from __future__ import annotations

import calendar
from datetime import UTC, date, datetime, timedelta
from typing import Literal, cast
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.bonus_point.contracts import (
    BonusEntryTypeLiteral,
    BonusLedgerEntryDto,
)
from app.core.config import settings
from app.core.permissions import ReportPermission
from app.core.principal import AuthPrincipal
from app.homework.contracts import HomeworkQueryPort, HomeworkSummaryDto
from app.meeting.contracts import MeetingSummaryDto
from app.permission_request.contracts import (
    PermissionCategoryLiteral,
    PermissionRequestSummaryDto,
    PermissionStatusLiteral,
)
from app.report.application.dtos import (
    ActivityTrendItemDto,
    DailySummaryDto,
    DashboardOverviewDto,
    MonthlyStatsDto,
    ParticipationReportDto,
    ReportItemDto,
    ReportResponseDto,
    TitleReportItemDto,
)
from app.report.application.ports import ReportReadPort
from app.report.contracts import (
    MemberMonthlySummaryDto,
    ReportQueryPort,
)
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
)
from app.user.contracts import UserSummaryDto
from app.violation.contracts import (
    ViolationEntryTypeLiteral,
    ViolationLedgerEntryDto,
)

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _require_manager(principal: AuthPrincipal) -> None:
    if not principal.has_permission(ReportPermission.READ_ALL):
        raise ForbiddenError("Bạn không có quyền xem báo cáo tổng hợp")


def _require_self_or_manager(principal: AuthPrincipal, user_id: int) -> None:
    principal.require_user_resource_access(
        user_id,
        manage_permission=ReportPermission.READ_ALL,
        message="Bạn không có quyền xem dữ liệu của người dùng khác",
    )


def _user_summary_from_row(row) -> UserSummaryDto:
    status = str(row[5])
    is_deleted = bool(row[6])
    return UserSummaryDto(
        id=int(row[0]),
        name=str(row[1]),
        email=str(row[2]),
        avatar_url=str(row[3]) if row[3] is not None else None,
        timezone=str(row[4]),
        is_active=status == "ACTIVE" and not is_deleted,
    )


def _calc_streaks(
    checkin_dates: list[date], violation_dates: set[date]
) -> tuple[int, int]:
    if not checkin_dates:
        return 0, 0
    current = 0
    longest = 0
    for day in checkin_dates:
        if day in violation_dates:
            longest = max(longest, current)
            current = 0
        else:
            current += 1
    longest = max(longest, current)
    return current, longest


def _compute_participation_stats(
    *,
    user_id: int,
    month: int,
    year: int,
    user: UserSummaryDto | None,
    participant_rows: list,
    violation_rows: list,
) -> ParticipationReportDto:
    total_hours = 0.0
    active_weeks: set[int] = set()
    checkin_dates: list[date] = []
    for row in participant_rows:
        check_in_at = ensure_utc(cast(datetime, row[1]))
        check_out_at = ensure_utc(cast(datetime, row[2]))
        total_hours += max(
            0.0, (check_out_at - check_in_at).total_seconds()
        ) / 3600.0
        active_weeks.add(check_in_at.isocalendar().week)
        checkin_dates.append(check_in_at.date())
    total_weeks = (
        len(
            {
                (check_in_at + timedelta(days=i)).isocalendar().week
                for check_in_at in [
                    ensure_utc(cast(datetime, row[1]))
                    for row in participant_rows
                ]
                for i in range(7)
                if (check_in_at + timedelta(days=i)).month == month
            }
        )
        or 4
    )
    weekly_frequency = len(active_weeks) / total_weeks
    unique_checkin_dates = sorted(set(checkin_dates))
    violation_dates: set[date] = set()
    late_count = 0
    absent_count = 0
    for row in violation_rows:
        source_type = str(row[2])
        violation_date = (
            ensure_utc(cast(datetime, row[1])).astimezone(_VN_TZ).date()
        )
        if source_type == "MEETING_LATE":
            late_count += 1
            violation_dates.add(violation_date)
        elif source_type == "MEETING_ABSENCE":
            absent_count += 1
            violation_dates.add(violation_date)
    current_streak, longest_streak = _calc_streaks(
        unique_checkin_dates, violation_dates
    )
    on_time_rate = (
        1.0 - (late_count / len(participant_rows))
        if participant_rows
        else 1.0
    )
    total_bonus_points = int(total_hours)
    violation_count = late_count + absent_count
    total_points = total_bonus_points - (2 * late_count + 5 * absent_count)
    return ParticipationReportDto(
        user_id=user_id,
        user=user,
        total_points=total_points,
        total_bonus_points=total_bonus_points,
        violation_count=violation_count,
        month=month,
        year=year,
        total_sessions=len(participant_rows),
        total_hours=round(total_hours, 2),
        weekly_frequency=round(weekly_frequency, 2),
        current_streak=current_streak,
        longest_streak=longest_streak,
        on_time_rate=round(on_time_rate, 2),
        late_count=late_count,
        absent_count=absent_count,
    )


class SqlReportQueryPort(ReportQueryPort, ReportReadPort):
    """Pure async SQL analytics queries with principal-scoped authorization."""

    def __init__(
        self,
        session: AsyncSession,
        homework_query: HomeworkQueryPort,
    ) -> None:
        self._session = session
        self._homework_query = homework_query

    async def get_member_monthly_summary(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int,
        year: int,
    ) -> MemberMonthlySummaryDto:
        _require_self_or_manager(principal, user_id)
        sql = text(
            """
            SELECT
                (SELECT u.name FROM users u
                 WHERE u.id = :user_id AND u.is_deleted = FALSE) AS user_name,
                (SELECT COALESCE(SUM(bp.points), 0) FROM bonus_points bp
                 WHERE bp.user_id = :user_id
                   AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :month
                   AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :year
                ) AS net_bonus_points,
                (SELECT COALESCE(SUM(v.weight_delta), 0) FROM violations v
                 WHERE v.user_id = :user_id
                   AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :month
                   AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :year
                ) AS active_violations,
                (SELECT COUNT(*) FROM meeting_participants mp
                 JOIN meetings m ON m.id = mp.meeting_id
                 WHERE mp.user_id = :user_id
                   AND mp.attendance_status IN ('CHECKED_IN', 'CHECKED_OUT')
                   AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', m.start_time)) = :month
                   AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', m.start_time)) = :year
                ) AS attended_meetings
            """
        )
        row = (
            await self._session.execute(
                sql,
                {"user_id": user_id, "month": month, "year": year},
            )
        ).first()
        if row is None or row[0] is None:
            raise EntityNotFoundError(
                "Không tìm thấy người dùng", details={"user_id": user_id}
            )
        return MemberMonthlySummaryDto(
            user_id=user_id,
            user_name=str(row[0]),
            month=month,
            year=year,
            net_bonus_points=int(row[1]),
            active_violations=int(row[2]),
            attended_meetings=int(row[3]),
        )

    async def get_monthly_leaderboard(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[MemberMonthlySummaryDto]:
        _require_manager(principal)
        sql = text(
            """
            WITH bonus AS (
                SELECT bp.user_id, COALESCE(SUM(bp.points), 0) AS net
                FROM bonus_points bp
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :year
                GROUP BY bp.user_id
            ),
            viol AS (
                SELECT v.user_id, COALESCE(SUM(v.weight_delta), 0) AS active
                FROM violations v
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :year
                GROUP BY v.user_id
            ),
            meet AS (
                SELECT mp.user_id, COUNT(*) AS attended
                FROM meeting_participants mp
                JOIN meetings m ON m.id = mp.meeting_id
                WHERE mp.attendance_status IN ('CHECKED_IN', 'CHECKED_OUT')
                  AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', m.start_time)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', m.start_time)) = :year
                GROUP BY mp.user_id
            )
            SELECT u.id, u.name, COALESCE(b.net, 0), COALESCE(v.active, 0),
                   COALESCE(m.attended, 0)
            FROM users u
            LEFT JOIN bonus b ON b.user_id = u.id
            LEFT JOIN viol v ON v.user_id = u.id
            LEFT JOIN meet m ON m.user_id = u.id
            WHERE u.is_deleted = FALSE AND u.status = 'ACTIVE'
            ORDER BY COALESCE(b.net, 0) DESC,
                     COALESCE(v.active, 0) ASC,
                     COALESCE(m.attended, 0) DESC,
                     u.name ASC
            """
        )
        rows = (
            await self._session.execute(
                sql, {"month": month, "year": year}
            )
        ).all()
        return [
            MemberMonthlySummaryDto(
                user_id=int(row[0]),
                user_name=str(row[1]),
                month=month,
                year=year,
                net_bonus_points=int(row[2]),
                active_violations=int(row[3]),
                attended_meetings=int(row[4]),
            )
            for row in rows
        ]

    async def get_dashboard_overview(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int,
        year: int,
    ) -> DashboardOverviewDto:
        _require_self_or_manager(principal, user_id)
        permission_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT id, created_by, category, status,
                           NULLIF(payload->>'meeting_id', '')::int AS meeting_id,
                           NULLIF(payload->>'old_meeting_id', '')::int AS old_meeting_id,
                           NULLIF(payload->>'homework_id', '')::int AS homework_id,
                           CASE WHEN payload->>'start_time' IS NOT NULL
                                AND payload->>'start_time' <> ''
                           THEN (payload->>'start_time')::timestamptz END AS start_time,
                           note, created_at
                    FROM permission_requests
                    WHERE created_by = :user_id
                      AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', created_at)) = :month
                      AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', created_at)) = :year
                    ORDER BY created_at DESC, id DESC
                    """
                ),
                {"user_id": user_id, "month": month, "year": year},
            )
        ).all()
        permissions = [
            PermissionRequestSummaryDto(
                id=int(row[0]),
                user_id=int(row[1]),
                category=cast(PermissionCategoryLiteral, str(row[2])),
                status=cast(PermissionStatusLiteral, str(row[3])),
                meeting_id=int(row[4]) if row[4] is not None else None,
                old_meeting_id=int(row[5]) if row[5] is not None else None,
                homework_id=int(row[6]) if row[6] is not None else None,
                start_time=cast(datetime, row[7]) if row[7] is not None else None,
                note=str(row[8]),
                created_at=cast(datetime, row[9]),
            )
            for row in permission_rows
        ]

        bonus_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT id, user_id, entry_type, points, type,
                           reference_entry_id, reason, date
                    FROM bonus_points
                    WHERE user_id = :user_id
                      AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', date)) = :month
                      AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', date)) = :year
                    ORDER BY date DESC, id DESC
                    """
                ),
                {"user_id": user_id, "month": month, "year": year},
            )
        ).all()
        bonuses = [
            BonusLedgerEntryDto(
                id=int(row[0]),
                user_id=int(row[1]),
                entry_type=cast(BonusEntryTypeLiteral, str(row[2])),
                points=int(row[3]),
                activity_type=str(row[4]),
                reference_entry_id=int(row[5]) if row[5] is not None else None,
                reason=str(row[6]),
                occurred_at=cast(datetime, row[7]),
            )
            for row in bonus_rows
        ]

        violation_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT id, user_id, entry_type, weight_delta,
                           reference_entry_id, source_type, source_id, reason, date
                    FROM violations
                    WHERE user_id = :user_id
                      AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', date)) = :month
                      AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', date)) = :year
                    ORDER BY date DESC, id DESC
                    """
                ),
                {"user_id": user_id, "month": month, "year": year},
            )
        ).all()
        violations = [
            ViolationLedgerEntryDto(
                id=int(row[0]),
                user_id=int(row[1]),
                entry_type=cast(ViolationEntryTypeLiteral, str(row[2])),
                weight_delta=int(row[3]),
                reference_entry_id=int(row[4]) if row[4] is not None else None,
                source_type=str(row[5]),
                source_id=str(row[6]) if row[6] is not None else None,
                reason=str(row[7]),
                occurred_at=cast(datetime, row[8]),
            )
            for row in violation_rows
        ]

        meeting_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT m.id, m.title, m.start_time, m.end_time,
                           m.require_check_in,
                           (SELECT COUNT(*) FROM meeting_participants mp
                            WHERE mp.meeting_id = m.id
                              AND mp.role = 'TRAINEE'
                              AND mp.has_excused_absence = FALSE) AS occupied
                    FROM meetings m
                    JOIN meeting_participants mp ON mp.meeting_id = m.id
                    WHERE mp.user_id = :user_id
                      AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', m.start_time)) = :month
                      AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', m.start_time)) = :year
                    ORDER BY m.start_time ASC, m.id ASC
                    """
                ),
                {"user_id": user_id, "month": month, "year": year},
            )
        ).all()
        max_seats = settings.MAX_SEATS
        meetings = [
            MeetingSummaryDto(
                id=int(row[0]),
                title=str(row[1]),
                start_time=cast(datetime, row[2]),
                end_time=cast(datetime, row[3]),
                max_seats=max_seats,
                available_seats=max(0, max_seats - int(row[5])),
                require_check_in=bool(row[4]),
            )
            for row in meeting_rows
        ]

        compliance = await self._homework_query.list_unsubmitted_for_actor(
            principal, user_id
        )
        homework_summaries: list[HomeworkSummaryDto] = []
        for item in compliance:
            summary = await self._homework_query.get_homework_for_user(
                item.homework_id, user_id
            )
            if summary is not None:
                homework_summaries.append(summary)

        return DashboardOverviewDto(
            permission_requests=permissions,
            bonus_points=bonuses,
            violations=violations,
            unsubmitted_homeworks=homework_summaries,
            meetings=meetings,
        )

    async def get_daily_summary(
        self, principal: AuthPrincipal, target_date: date
    ) -> DailySummaryDto:
        _require_manager(principal)
        permission_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT id, created_by, category, status,
                           NULLIF(payload->>'meeting_id', '')::int AS meeting_id,
                           NULLIF(payload->>'old_meeting_id', '')::int AS old_meeting_id,
                           NULLIF(payload->>'homework_id', '')::int AS homework_id,
                           CASE WHEN payload->>'start_time' IS NOT NULL
                                AND payload->>'start_time' <> ''
                           THEN (payload->>'start_time')::timestamptz END AS start_time,
                           note, created_at
                    FROM permission_requests
                    WHERE timezone('Asia/Ho_Chi_Minh', created_at)::date = :target_date
                    ORDER BY created_at DESC, id DESC
                    """
                ),
                {"target_date": target_date},
            )
        ).all()
        permissions = [
            PermissionRequestSummaryDto(
                id=int(row[0]),
                user_id=int(row[1]),
                category=cast(PermissionCategoryLiteral, str(row[2])),
                status=cast(PermissionStatusLiteral, str(row[3])),
                meeting_id=int(row[4]) if row[4] is not None else None,
                old_meeting_id=int(row[5]) if row[5] is not None else None,
                homework_id=int(row[6]) if row[6] is not None else None,
                start_time=cast(datetime, row[7]) if row[7] is not None else None,
                note=str(row[8]),
                created_at=cast(datetime, row[9]),
            )
            for row in permission_rows
        ]
        bonus_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT id, user_id, entry_type, points, type,
                           reference_entry_id, reason, date
                    FROM bonus_points
                    WHERE timezone('Asia/Ho_Chi_Minh', date)::date = :target_date
                    ORDER BY date DESC, id DESC
                    """
                ),
                {"target_date": target_date},
            )
        ).all()
        bonuses = [
            BonusLedgerEntryDto(
                id=int(row[0]),
                user_id=int(row[1]),
                entry_type=cast(BonusEntryTypeLiteral, str(row[2])),
                points=int(row[3]),
                activity_type=str(row[4]),
                reference_entry_id=int(row[5]) if row[5] is not None else None,
                reason=str(row[6]),
                occurred_at=cast(datetime, row[7]),
            )
            for row in bonus_rows
        ]
        violation_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT id, user_id, entry_type, weight_delta,
                           reference_entry_id, source_type, source_id, reason, date
                    FROM violations
                    WHERE timezone('Asia/Ho_Chi_Minh', date)::date = :target_date
                    ORDER BY date DESC, id DESC
                    """
                ),
                {"target_date": target_date},
            )
        ).all()
        violations = [
            ViolationLedgerEntryDto(
                id=int(row[0]),
                user_id=int(row[1]),
                entry_type=cast(ViolationEntryTypeLiteral, str(row[2])),
                weight_delta=int(row[3]),
                reference_entry_id=int(row[4]) if row[4] is not None else None,
                source_type=str(row[5]),
                source_id=str(row[6]) if row[6] is not None else None,
                reason=str(row[7]),
                occurred_at=cast(datetime, row[8]),
            )
            for row in violation_rows
        ]
        meeting_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT m.id, m.title, m.start_time, m.end_time,
                           m.require_check_in,
                           (SELECT COUNT(*) FROM meeting_participants mp
                            WHERE mp.meeting_id = m.id
                              AND mp.role = 'TRAINEE'
                              AND mp.has_excused_absence = FALSE) AS occupied
                    FROM meetings m
                    WHERE timezone('Asia/Ho_Chi_Minh', m.start_time)::date = :target_date
                    ORDER BY m.start_time ASC, m.id ASC
                    """
                ),
                {"target_date": target_date},
            )
        ).all()
        max_seats = settings.MAX_SEATS
        meetings = [
            MeetingSummaryDto(
                id=int(row[0]),
                title=str(row[1]),
                start_time=cast(datetime, row[2]),
                end_time=cast(datetime, row[3]),
                max_seats=max_seats,
                available_seats=max(0, max_seats - int(row[5])),
                require_check_in=bool(row[4]),
            )
            for row in meeting_rows
        ]
        return DailySummaryDto(
            date=target_date,
            permission_requests=permissions,
            bonus_points=bonuses,
            violations=violations,
            meetings=meetings,
        )

    async def get_monthly_stats(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> MonthlyStatsDto:
        _require_manager(principal)
        sql = text(
            """
            SELECT DISTINCT day
            FROM (
                SELECT timezone('Asia/Ho_Chi_Minh', m.start_time)::date AS day
                FROM meetings m
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', m.start_time)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', m.start_time)) = :year
                UNION ALL
                SELECT timezone('Asia/Ho_Chi_Minh', pr.created_at)::date AS day
                FROM permission_requests pr
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', pr.created_at)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', pr.created_at)) = :year
                UNION ALL
                SELECT timezone('Asia/Ho_Chi_Minh', v.date)::date AS day
                FROM violations v
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :year
                UNION ALL
                SELECT timezone('Asia/Ho_Chi_Minh', bp.date)::date AS day
                FROM bonus_points bp
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :year
            ) AS activity
            ORDER BY day ASC
            """
        )
        rows = (
            await self._session.execute(
                sql, {"month": month, "year": year}
            )
        ).all()
        return MonthlyStatsDto(
            month=month,
            year=year,
            activity_dates=[cast(date, row[0]) for row in rows],
        )

    async def get_participation_report(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        user_id: int | None = None,
    ) -> list[ParticipationReportDto]:
        if user_id is None:
            _require_manager(principal)
        else:
            _require_self_or_manager(principal, user_id)

        participant_params: dict[str, object] = {"month": month, "year": year}
        participant_sql = """
            SELECT mp.user_id, mp.check_in_at, mp.check_out_at
            FROM meeting_participants mp
            JOIN meetings m ON m.id = mp.meeting_id
            WHERE mp.check_in_at IS NOT NULL
              AND mp.check_out_at IS NOT NULL
              AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', mp.check_in_at)) = :month
              AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', mp.check_in_at)) = :year
        """
        violation_params: dict[str, object] = {"month": month, "year": year}
        violation_sql = """
            SELECT v.user_id, v.date, v.source_type
            FROM violations v
            WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :month
              AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :year
              AND v.entry_type = 'CHARGE'
              AND NOT EXISTS (
                  SELECT 1 FROM violations w
                  WHERE w.entry_type = 'WAIVER'
                    AND w.reference_entry_id = v.id
              )
        """
        if user_id is not None:
            participant_params["user_id"] = user_id
            participant_sql += " AND mp.user_id = :user_id"
            violation_params["user_id"] = user_id
            violation_sql += " AND v.user_id = :user_id"
        participant_rows = (
            await self._session.execute(
                text(participant_sql), participant_params
            )
        ).all()
        violation_rows = (
            await self._session.execute(
                text(violation_sql), violation_params
            )
        ).all()

        participants_by_user: dict[int, list] = {}
        for row in participant_rows:
            participants_by_user.setdefault(int(row[0]), []).append(row)
        violations_by_user: dict[int, list] = {}
        for row in violation_rows:
            violations_by_user.setdefault(int(row[0]), []).append(row)

        if user_id is not None:
            user_rows = (
                await self._session.execute(
                    text(
                        """
                        SELECT id, name, email, avatar_url, timezone, status, is_deleted
                        FROM users
                        WHERE id = :user_id AND is_deleted = FALSE
                        """
                    ),
                    {"user_id": user_id},
                )
            ).all()
            user_summary = (
                _user_summary_from_row(user_rows[0]) if user_rows else None
            )
            return [
                _compute_participation_stats(
                    user_id=user_id,
                    month=month,
                    year=year,
                    user=user_summary,
                    participant_rows=participants_by_user.get(user_id, []),
                    violation_rows=violations_by_user.get(user_id, []),
                )
            ]

        user_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT id, name, email, avatar_url, timezone, status, is_deleted
                    FROM users
                    WHERE is_deleted = FALSE AND status = 'ACTIVE'
                    """
                )
            )
        ).all()
        stats_list: list[ParticipationReportDto] = []
        for row in user_rows:
            uid = int(row[0])
            user_summary = _user_summary_from_row(row)
            stats_list.append(
                _compute_participation_stats(
                    user_id=uid,
                    month=month,
                    year=year,
                    user=user_summary,
                    participant_rows=participants_by_user.get(uid, []),
                    violation_rows=violations_by_user.get(uid, []),
                )
            )
        return sorted(
            stats_list,
            key=lambda item: (
                -item.total_points,
                item.user.name.lower() if item.user is not None else "",
            ),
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
        _require_manager(principal)
        conditions = ["u.is_deleted = FALSE"]
        params: dict[str, object] = {}
        if month is not None:
            conditions.append(
                "EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :month"
            )
            params["month"] = month
        if year is not None:
            conditions.append(
                "EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :year"
            )
            params["year"] = year
        if start_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', bp.date)::date >= :start_date"
            )
            params["start_date"] = start_date
        if end_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', bp.date)::date <= :end_date"
            )
            params["end_date"] = end_date
        if keyword and keyword.strip():
            conditions.append(
                "(u.name ILIKE :kw OR u.email ILIKE :kw)"
            )
            params["kw"] = f"%{keyword.strip()}%"
        sql = text(
            f"""
            SELECT u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                   u.is_deleted, COALESCE(SUM(bp.points), 0), COUNT(bp.id)
            FROM users u
            JOIN bonus_points bp ON bp.user_id = u.id
            WHERE {' AND '.join(conditions)}
            GROUP BY u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                     u.is_deleted
            ORDER BY COALESCE(SUM(bp.points), 0) DESC
            """
        )
        rows = (await self._session.execute(sql, params)).all()
        items: list[ReportItemDto] = []
        for index, row in enumerate(rows):
            items.append(
                ReportItemDto(
                    rank=index + 1,
                    user=_user_summary_from_row(row),
                    total_points=float(row[7]),
                    total_violations=0,
                    details_count=int(row[8]),
                )
            )
        return ReportResponseDto(items=items, month=month, year=year)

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
        _require_manager(principal)
        conditions = ["u.is_deleted = FALSE"]
        params: dict[str, object] = {}
        if month is not None:
            conditions.append(
                "EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :month"
            )
            params["month"] = month
        if year is not None:
            conditions.append(
                "EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :year"
            )
            params["year"] = year
        if start_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', v.date)::date >= :start_date"
            )
            params["start_date"] = start_date
        if end_date is not None:
            conditions.append(
                "timezone('Asia/Ho_Chi_Minh', v.date)::date <= :end_date"
            )
            params["end_date"] = end_date
        if keyword and keyword.strip():
            conditions.append(
                "(u.name ILIKE :kw OR u.email ILIKE :kw)"
            )
            params["kw"] = f"%{keyword.strip()}%"
        sql = text(
            f"""
            SELECT u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                   u.is_deleted, COALESCE(SUM(v.weight_delta), 0), COUNT(v.id)
            FROM users u
            JOIN violations v ON v.user_id = u.id
            WHERE {' AND '.join(conditions)}
            GROUP BY u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                     u.is_deleted
            ORDER BY COALESCE(SUM(v.weight_delta), 0) DESC
            """
        )
        rows = (await self._session.execute(sql, params)).all()
        items: list[ReportItemDto] = []
        for index, row in enumerate(rows):
            items.append(
                ReportItemDto(
                    rank=index + 1,
                    user=_user_summary_from_row(row),
                    total_points=0,
                    total_violations=int(row[7]),
                    details_count=int(row[8]),
                )
            )
        return ReportResponseDto(items=items, month=month, year=year)

    async def get_titles_report(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[TitleReportItemDto]:
        _require_manager(principal)
        sql = text(
            """
            SELECT u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                   u.is_deleted, s.assigned_title, s.total_bonus_points,
                   s.violation_count, s.total_activity_hours
            FROM monthly_user_stats s
            JOIN users u ON u.id = s.user_id
            WHERE s.month = :month AND s.year = :year
              AND u.is_deleted = FALSE
            ORDER BY s.total_bonus_points DESC
            """
        )
        rows = (
            await self._session.execute(
                sql, {"month": month, "year": year}
            )
        ).all()
        items: list[TitleReportItemDto] = []
        for row in rows:
            items.append(
                TitleReportItemDto(
                    user=_user_summary_from_row(row),
                    title=str(row[7]) if row[7] is not None else None,
                    total_points=int(row[8]),
                    violation_count=int(row[9]),
                    hours=float(row[10]),
                )
            )
        title_order = {"Tích cực": 0, "Bình thường": 1, "Hoạt động kém": 2}
        items.sort(key=lambda item: title_order.get(item.title or "", 99))
        return items

    async def get_user_current_title(
        self, principal: AuthPrincipal, user_id: int
    ) -> str | None:
        _require_self_or_manager(principal, user_id)
        now_vn = datetime.now(UTC).astimezone(_VN_TZ)
        first_day = now_vn.replace(day=1)
        last_month = first_day - timedelta(days=1)
        row = (
            await self._session.execute(
                text(
                    """
                    SELECT assigned_title
                    FROM monthly_user_stats
                    WHERE user_id = :user_id
                      AND month = :month
                      AND year = :year
                    """
                ),
                {
                    "user_id": user_id,
                    "month": last_month.month,
                    "year": last_month.year,
                },
            )
        ).first()
        if row is None or row[0] is None:
            return None
        return str(row[0])

    async def get_activity_trend(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        mode: Literal["week", "month"],
    ) -> list[ActivityTrendItemDto]:
        _require_manager(principal)
        last_day = calendar.monthrange(year, month)[1]
        if mode == "week":
            end_date = date(year, month, last_day)
            start_date = end_date - timedelta(weeks=24)
            violation_rows = (
                await self._session.execute(
                    text(
                        """
                        SELECT timezone('Asia/Ho_Chi_Minh', v.date)::date AS v_date,
                               v.source_type
                        FROM violations v
                        WHERE v.entry_type = 'CHARGE'
                          AND NOT EXISTS (
                              SELECT 1 FROM violations w
                              WHERE w.entry_type = 'WAIVER'
                                AND w.reference_entry_id = v.id
                          )
                          AND timezone('Asia/Ho_Chi_Minh', v.date)::date
                              BETWEEN :start_date AND :end_date
                        """
                    ),
                    {"start_date": start_date, "end_date": end_date},
                )
            ).all()
            participant_rows = (
                await self._session.execute(
                    text(
                        """
                        SELECT timezone('Asia/Ho_Chi_Minh', m.start_time)::date AS meeting_date,
                               mp.check_in_at, mp.check_out_at
                        FROM meeting_participants mp
                        JOIN meetings m ON m.id = mp.meeting_id
                        WHERE mp.check_in_at IS NOT NULL
                          AND mp.check_out_at IS NOT NULL
                          AND timezone('Asia/Ho_Chi_Minh', m.start_time)::date
                              BETWEEN :start_date AND :end_date
                        """
                    ),
                    {"start_date": start_date, "end_date": end_date},
                )
            ).all()
            items: list[ActivityTrendItemDto] = []
            current_end = end_date
            for _ in range(24):
                current_start = current_end - timedelta(days=6)
                label = current_start.strftime("%d/%m")
                violation_count = sum(
                    1
                    for row in violation_rows
                    if current_start <= cast(date, row[0]) <= current_end
                    and str(row[1]) in ("MEETING_LATE", "MEETING_ABSENCE")
                )
                total_hours = 0.0
                for row in participant_rows:
                    meeting_date = cast(date, row[0])
                    if current_start <= meeting_date <= current_end:
                        check_in_at = ensure_utc(cast(datetime, row[1]))
                        check_out_at = ensure_utc(cast(datetime, row[2]))
                        total_hours += max(
                            0.0, (check_out_at - check_in_at).total_seconds()
                        ) / 3600.0
                items.append(
                    ActivityTrendItemDto(
                        label=label,
                        total_bonus_points=int(total_hours),
                        violation_count=violation_count,
                    )
                )
                current_end = current_start - timedelta(days=1)
            items.reverse()
            return items

        start_date = date(year, 1, 1)
        end_date = date(year, month, last_day)
        violation_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT timezone('Asia/Ho_Chi_Minh', v.date)::date AS v_date,
                           v.source_type
                    FROM violations v
                    WHERE v.entry_type = 'CHARGE'
                      AND NOT EXISTS (
                          SELECT 1 FROM violations w
                          WHERE w.entry_type = 'WAIVER'
                            AND w.reference_entry_id = v.id
                      )
                      AND timezone('Asia/Ho_Chi_Minh', v.date)::date
                          BETWEEN :start_date AND :end_date
                    """
                ),
                {"start_date": start_date, "end_date": end_date},
            )
        ).all()
        participant_rows = (
            await self._session.execute(
                text(
                    """
                    SELECT timezone('Asia/Ho_Chi_Minh', m.start_time)::date AS meeting_date,
                           mp.check_in_at, mp.check_out_at
                    FROM meeting_participants mp
                    JOIN meetings m ON m.id = mp.meeting_id
                    WHERE mp.check_in_at IS NOT NULL
                      AND mp.check_out_at IS NOT NULL
                      AND timezone('Asia/Ho_Chi_Minh', m.start_time)::date
                          BETWEEN :start_date AND :end_date
                    """
                ),
                {"start_date": start_date, "end_date": end_date},
            )
        ).all()
        items = []
        for month_number in range(1, month + 1):
            label = f"Tháng {month_number}"
            violation_count = sum(
                1
                for row in violation_rows
                if cast(date, row[0]).month == month_number
                and cast(date, row[0]).year == year
                and str(row[1]) in ("MEETING_LATE", "MEETING_ABSENCE")
            )
            total_hours = 0.0
            for row in participant_rows:
                meeting_date = cast(date, row[0])
                if (
                    meeting_date.month == month_number
                    and meeting_date.year == year
                ):
                    check_in_at = ensure_utc(cast(datetime, row[1]))
                    check_out_at = ensure_utc(cast(datetime, row[2]))
                    total_hours += max(
                        0.0, (check_out_at - check_in_at).total_seconds()
                    ) / 3600.0
            items.append(
                ActivityTrendItemDto(
                    label=label,
                    total_bonus_points=int(total_hours),
                    violation_count=violation_count,
                )
            )
        return items


__all__ = ["SqlReportQueryPort"]
