"""Monthly title assignment report projections."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import AuthPrincipal
from app.report.application.dtos import TitleReportItemDto
from app.report.domain.title_scoring import (
    TITLE_SORT_ORDER,
    calculate_total_score,
)

from .common import (
    _VN_TZ,
    require_manager,
    require_self_or_manager,
    user_summary_from_row,
)


class TitleReadModel:
    """Assigned title report and current title lookups."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_titles_report(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> list[TitleReportItemDto]:
        require_manager(principal)
        sql = text(
            """
            SELECT u.id, u.name, u.email, u.avatar_url, u.timezone, u.status,
                   u.is_deleted, s.assigned_title, s.total_bonus_points,
                   s.violation_count, s.total_activity_hours,
                   s.violation_penalty_points
            FROM monthly_user_stats s
            JOIN users u ON u.id = s.user_id
            WHERE s.month = :month AND s.year = :year
              AND u.is_deleted = FALSE
            ORDER BY s.total_bonus_points DESC
            """
        )
        rows = (await self._session.execute(sql, {"month": month, "year": year})).all()
        items: list[TitleReportItemDto] = []
        for row in rows:
            total_bonus = int(row[8])
            penalty_points = int(row[11])
            net_score = calculate_total_score(total_bonus, penalty_points)
            items.append(
                TitleReportItemDto(
                    user=user_summary_from_row(row),
                    title=str(row[7]) if row[7] is not None else None,
                    total_points=net_score,
                    violation_count=int(row[9]),
                    hours=float(row[10]),
                )
            )
        items.sort(
            key=lambda item: (
                TITLE_SORT_ORDER.get(item.title or "", 99),
                -item.total_points,
                item.user.name.lower(),
            )
        )
        return items

    async def get_user_current_title(
        self, principal: AuthPrincipal, user_id: int
    ) -> str | None:
        require_self_or_manager(principal, user_id)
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


__all__ = ["TitleReadModel"]
