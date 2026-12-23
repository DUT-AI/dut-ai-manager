"""Monthly member summary and leaderboard SQL projections."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import AuthPrincipal
from app.report.contracts import MemberMonthlySummaryDto
from app.shared.domain.exceptions import EntityNotFoundError

from .common import require_manager, require_self_or_manager


class MemberMonthlySummaryReadModel:
    """Monthly point/violation/meeting totals per member and rankings."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_member_monthly_summary(
        self,
        principal: AuthPrincipal,
        user_id: int,
        month: int,
        year: int,
    ) -> MemberMonthlySummaryDto:
        require_self_or_manager(principal, user_id)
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
        require_manager(principal)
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
        rows = (await self._session.execute(sql, {"month": month, "year": year})).all()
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


__all__ = ["MemberMonthlySummaryReadModel"]
