"""Atomic PostgreSQL UPSERT adapter for ``UserMonthlyStatsPort``."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.user.contracts import UserMonthlyStatsPort


class SqlUserMonthlyStatsPort(UserMonthlyStatsPort):
    """Adjust monthly counters atomically inside the caller's ``AsyncSession``.

    The UPSERT runs on the same session owned by the caller's ``AsyncUnitOfWork``
    so ledger rows and monthly statistics commit or roll back together.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def adjust_violation_count(
        self, user_id: int, year: int, month: int, delta: int
    ) -> None:
        await self._session.execute(
            text(
                """
                INSERT INTO monthly_user_stats
                    (user_id, month, year, total_activity_hours,
                     total_bonus_points, late_count, absent_count,
                     violation_count, assigned_title, created_at, updated_at,
                     created_by, updated_by)
                VALUES
                    (:user_id, :month, :year, 0.0, 0, 0, 0,
                     GREATEST(0, :delta), NULL, NOW(), NOW(), NULL, NULL)
                ON CONFLICT (user_id, month, year)
                DO UPDATE SET
                    violation_count = GREATEST(
                        0, monthly_user_stats.violation_count + :delta
                    ),
                    updated_at = NOW()
                """
            ),
            {
                "user_id": user_id,
                "month": month,
                "year": year,
                "delta": delta,
            },
        )

    async def adjust_bonus_points(
        self, user_id: int, year: int, month: int, delta: int
    ) -> None:
        await self._session.execute(
            text(
                """
                INSERT INTO monthly_user_stats
                    (user_id, month, year, total_activity_hours,
                     total_bonus_points, late_count, absent_count,
                     violation_count, assigned_title, created_at, updated_at,
                     created_by, updated_by)
                VALUES
                    (:user_id, :month, :year, 0.0, :delta, 0, 0, 0,
                     NULL, NOW(), NOW(), NULL, NULL)
                ON CONFLICT (user_id, month, year)
                DO UPDATE SET
                    total_bonus_points = monthly_user_stats.total_bonus_points
                        + :delta,
                    updated_at = NOW()
                """
            ),
            {
                "user_id": user_id,
                "month": month,
                "year": year,
                "delta": delta,
            },
        )


__all__ = ["SqlUserMonthlyStatsPort"]
