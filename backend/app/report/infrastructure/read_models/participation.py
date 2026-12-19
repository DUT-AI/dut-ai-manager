"""Meeting participation scoring, streaks and ranking projections."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import AuthPrincipal
from app.report.application.dtos import ParticipationReportDto
from app.shared.domain.datetime_types import ensure_utc
from app.user.contracts import UserSummaryDto

from .common import (
    _VN_TZ,
    require_manager,
    require_self_or_manager,
    user_summary_from_row,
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
        total_hours += max(0.0, (check_out_at - check_in_at).total_seconds()) / 3600.0
        active_weeks.add(check_in_at.isocalendar().week)
        checkin_dates.append(check_in_at.date())
    total_weeks = (
        len(
            {
                (check_in_at + timedelta(days=i)).isocalendar().week
                for check_in_at in [
                    ensure_utc(cast(datetime, row[1])) for row in participant_rows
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
        violation_date = ensure_utc(cast(datetime, row[1])).astimezone(_VN_TZ).date()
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
        1.0 - (late_count / len(participant_rows)) if participant_rows else 1.0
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


class ParticipationReadModel:
    """Attendance hours, streaks and participation scores per member."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_participation_report(
        self,
        principal: AuthPrincipal,
        month: int,
        year: int,
        user_id: int | None = None,
    ) -> list[ParticipationReportDto]:
        if user_id is None:
            require_manager(principal)
        else:
            require_self_or_manager(principal, user_id)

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
            await self._session.execute(text(participant_sql), participant_params)
        ).all()
        violation_rows = (
            await self._session.execute(text(violation_sql), violation_params)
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
            user_summary = user_summary_from_row(user_rows[0]) if user_rows else None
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
            user_summary = user_summary_from_row(row)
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


__all__ = ["ParticipationReadModel"]
