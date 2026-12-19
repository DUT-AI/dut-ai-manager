"""Monthly activity calendar and trend SQL projections."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from typing import Literal, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import AuthPrincipal
from app.report.application.dtos import ActivityTrendItemDto, MonthlyStatsDto
from app.shared.domain.datetime_types import ensure_utc

from .common import require_manager


class StatsReadModel:
    """Active-day calendar and weekly/monthly activity trends."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_monthly_stats(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> MonthlyStatsDto:
        require_manager(principal)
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
        rows = (await self._session.execute(sql, {"month": month, "year": year})).all()
        return MonthlyStatsDto(
            month=month,
            year=year,
            activity_dates=[cast(date, row[0]) for row in rows],
        )

    async def get_activity_trend(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        mode: Literal["week", "month"],
    ) -> list[ActivityTrendItemDto]:
        require_manager(principal)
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
                        total_hours += (
                            max(0.0, (check_out_at - check_in_at).total_seconds())
                            / 3600.0
                        )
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
                if meeting_date.month == month_number and meeting_date.year == year:
                    check_in_at = ensure_utc(cast(datetime, row[1]))
                    check_out_at = ensure_utc(cast(datetime, row[2]))
                    total_hours += (
                        max(0.0, (check_out_at - check_in_at).total_seconds()) / 3600.0
                    )
            items.append(
                ActivityTrendItemDto(
                    label=label,
                    total_bonus_points=int(total_hours),
                    violation_count=violation_count,
                )
            )
        return items


__all__ = ["StatsReadModel"]
