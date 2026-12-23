"""Dashboard overview and daily summary SQL projections."""

from __future__ import annotations

from datetime import date, datetime
from typing import cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.bonus_point.contracts import BonusEntryTypeLiteral, BonusLedgerEntryDto
from app.core.config import settings
from app.core.principal import AuthPrincipal
from app.homework.contracts import HomeworkQueryPort, HomeworkSummaryDto
from app.meeting.contracts import MeetingSummaryDto
from app.permission_request.contracts import (
    PermissionCategoryLiteral,
    PermissionRequestSummaryDto,
    PermissionStatusLiteral,
)
from app.report.application.dtos import DailySummaryDto, DashboardOverviewDto
from app.violation.contracts import (
    ViolationEntryTypeLiteral,
    ViolationLedgerEntryDto,
)

from .common import require_manager, require_self_or_manager


def _permission_request_from_row(row) -> PermissionRequestSummaryDto:
    return PermissionRequestSummaryDto(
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


def _bonus_entry_from_row(row) -> BonusLedgerEntryDto:
    return BonusLedgerEntryDto(
        id=int(row[0]),
        user_id=int(row[1]),
        entry_type=cast(BonusEntryTypeLiteral, str(row[2])),
        points=int(row[3]),
        activity_type=str(row[4]),
        reference_entry_id=int(row[5]) if row[5] is not None else None,
        reason=str(row[6]),
        occurred_at=cast(datetime, row[7]),
    )


def _violation_entry_from_row(row) -> ViolationLedgerEntryDto:
    return ViolationLedgerEntryDto(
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


def _meeting_summary_from_row(row, max_seats: int) -> MeetingSummaryDto:
    return MeetingSummaryDto(
        id=int(row[0]),
        title=str(row[1]),
        start_time=cast(datetime, row[2]),
        end_time=cast(datetime, row[3]),
        max_seats=max_seats,
        available_seats=max(0, max_seats - int(row[5])),
        require_check_in=bool(row[4]),
    )


class DashboardReadModel:
    """Aggregated dashboard and day-level activity projections."""

    def __init__(
        self,
        session: AsyncSession,
        homework_query: HomeworkQueryPort,
    ) -> None:
        self._session = session
        self._homework_query = homework_query

    async def get_dashboard_overview(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int,
        year: int,
    ) -> DashboardOverviewDto:
        require_self_or_manager(principal, user_id)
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
        permissions = [_permission_request_from_row(row) for row in permission_rows]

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
        bonuses = [_bonus_entry_from_row(row) for row in bonus_rows]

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
        violations = [_violation_entry_from_row(row) for row in violation_rows]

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
        meetings = [_meeting_summary_from_row(row, max_seats) for row in meeting_rows]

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
        require_manager(principal)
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
        permissions = [_permission_request_from_row(row) for row in permission_rows]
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
        bonuses = [_bonus_entry_from_row(row) for row in bonus_rows]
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
        violations = [_violation_entry_from_row(row) for row in violation_rows]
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
        meetings = [_meeting_summary_from_row(row, max_seats) for row in meeting_rows]
        return DailySummaryDto(
            date=target_date,
            permission_requests=permissions,
            bonus_points=bonuses,
            violations=violations,
            meetings=meetings,
        )


__all__ = ["DashboardReadModel"]
