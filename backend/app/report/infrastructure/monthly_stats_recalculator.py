"""SQL implementation for recalculating monthly_user_stats and assigned titles."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.principal import AuthPrincipal
from app.report.application.dtos import (
    RecalculateMonthlyStatsDetailedResultDto,
    RecalculateMonthlyStatsResultDto,
    RecalculateMonthlyStatsUserResultDto,
)
from app.report.application.ports import ReportWritePort
from app.report.domain.title_scoring import (
    TITLE_ACTIVE,
    TITLE_INACTIVE,
    TITLE_NORMAL,
    TITLE_POOR,
    calculate_monthly_title,
    calculate_total_score,
)
from app.report.infrastructure.read_models.common import require_manager


class SqlMonthlyStatsRecalculator(ReportWritePort):
    """Aggregates raw attendance/bonus/violation ledgers and upserts monthly_user_stats."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def recalculate_monthly_stats(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> RecalculateMonthlyStatsResultDto:
        detailed = await self.recalculate_monthly_stats_detailed(
            principal, month, year
        )
        return detailed.summary

    async def recalculate_monthly_stats_detailed(
        self, principal: AuthPrincipal, month: int, year: int
    ) -> RecalculateMonthlyStatsDetailedResultDto:
        require_manager(principal)

        aggregate_sql = text(
            """
            WITH hours AS (
                SELECT
                    mp.user_id,
                    COALESCE(
                        SUM(
                            GREATEST(
                                0.0,
                                EXTRACT(EPOCH FROM (mp.check_out_at - mp.check_in_at))
                            ) / 3600.0
                        ),
                        0.0
                    ) AS total_hours
                FROM meeting_participants mp
                JOIN meetings m ON m.id = mp.meeting_id
                WHERE mp.check_in_at IS NOT NULL
                  AND mp.check_out_at IS NOT NULL
                  AND EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', mp.check_in_at)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', mp.check_in_at)) = :year
                GROUP BY mp.user_id
            ),
            bonus AS (
                SELECT
                    bp.user_id,
                    COALESCE(SUM(bp.points), 0) AS net_bonus_points
                FROM bonus_points bp
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', bp.date)) = :year
                GROUP BY bp.user_id
            ),
            viol_net AS (
                SELECT
                    v.user_id,
                    GREATEST(0, COALESCE(SUM(v.weight_delta), 0)) AS active_violations
                FROM violations v
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :year
                GROUP BY v.user_id
            ),
            viol_charges AS (
                SELECT
                    v.user_id,
                    COUNT(*) FILTER (WHERE v.source_type = 'MEETING_LATE') AS late_count,
                    COUNT(*) FILTER (WHERE v.source_type = 'MEETING_ABSENCE') AS absent_count,
                    COALESCE(
                        SUM(
                            CASE v.source_type
                                WHEN 'MEETING_ABSENCE' THEN 5
                                WHEN 'HOMEWORK_OVERDUE' THEN 3
                                WHEN 'DUTY_OVERDUE' THEN 3
                                WHEN 'MEETING_LATE' THEN 2
                                WHEN 'MEETING_EVAL_OVERDUE' THEN 2
                                ELSE 2
                            END
                        ),
                        0
                    ) AS penalty_points
                FROM violations v
                WHERE EXTRACT(MONTH FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :month
                  AND EXTRACT(YEAR FROM timezone('Asia/Ho_Chi_Minh', v.date)) = :year
                  AND v.entry_type = 'CHARGE'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM violations w
                      WHERE w.entry_type = 'WAIVER'
                        AND w.reference_entry_id = v.id
                  )
                GROUP BY v.user_id
            )
            SELECT
                u.id,
                u.name,
                u.email,
                u.avatar_url,
                u.discord_id,
                u.zalo_bot_id,
                COALESCE(h.total_hours, 0.0) AS total_activity_hours,
                COALESCE(b.net_bonus_points, 0) AS total_bonus_points,
                COALESCE(vc.late_count, 0) AS late_count,
                COALESCE(vc.absent_count, 0) AS absent_count,
                COALESCE(vn.active_violations, 0) AS violation_count,
                COALESCE(vc.penalty_points, 0) AS violation_penalty_points
            FROM users u
            LEFT JOIN hours h ON h.user_id = u.id
            LEFT JOIN bonus b ON b.user_id = u.id
            LEFT JOIN viol_net vn ON vn.user_id = u.id
            LEFT JOIN viol_charges vc ON vc.user_id = u.id
            WHERE u.is_deleted = FALSE AND u.status = 'ACTIVE'
            ORDER BY u.id ASC
            """
        )

        rows = (
            await self._session.execute(
                aggregate_sql, {"month": month, "year": year}
            )
        ).all()

        upsert_sql = text(
            """
            INSERT INTO monthly_user_stats (
                user_id,
                month,
                year,
                total_activity_hours,
                total_bonus_points,
                late_count,
                absent_count,
                violation_count,
                violation_penalty_points,
                assigned_title,
                created_at,
                updated_at
            )
            VALUES (
                :user_id,
                :month,
                :year,
                :total_activity_hours,
                :total_bonus_points,
                :late_count,
                :absent_count,
                :violation_count,
                :violation_penalty_points,
                :assigned_title,
                NOW(),
                NOW()
            )
            ON CONFLICT (user_id, month, year) DO UPDATE SET
                total_activity_hours = EXCLUDED.total_activity_hours,
                total_bonus_points = EXCLUDED.total_bonus_points,
                late_count = EXCLUDED.late_count,
                absent_count = EXCLUDED.absent_count,
                violation_count = EXCLUDED.violation_count,
                violation_penalty_points = EXCLUDED.violation_penalty_points,
                assigned_title = EXCLUDED.assigned_title,
                updated_at = NOW()
            """
        )

        title_counts: dict[str, int] = {
            TITLE_ACTIVE: 0,
            TITLE_NORMAL: 0,
            TITLE_POOR: 0,
            TITLE_INACTIVE: 0,
        }

        upsert_payload: list[dict[str, object]] = []
        user_results: list[RecalculateMonthlyStatsUserResultDto] = []

        for row in rows:
            user_id = int(row[0])
            user_name = str(row[1])
            email = str(row[2]) if row[2] is not None else ""
            avatar_url = str(row[3]) if row[3] is not None else None
            discord_id = str(row[4]) if row[4] is not None else None
            zalo_bot_id = str(row[5]) if row[5] is not None else None
            total_hours = round(float(row[6]), 2)
            total_bonus = int(row[7])
            late_count = int(row[8])
            absent_count = int(row[9])
            violation_count = int(row[10])
            penalty_points = int(row[11])

            title = calculate_monthly_title(
                total_activity_hours=total_hours,
                total_bonus_points=total_bonus,
                late_count=late_count,
                absent_count=absent_count,
                violation_count=violation_count,
                violation_penalty_points=penalty_points,
            )
            total_score = calculate_total_score(total_bonus, penalty_points)
            title_counts[title] = title_counts.get(title, 0) + 1

            upsert_payload.append(
                {
                    "user_id": user_id,
                    "month": month,
                    "year": year,
                    "total_activity_hours": total_hours,
                    "total_bonus_points": total_bonus,
                    "late_count": late_count,
                    "absent_count": absent_count,
                    "violation_count": violation_count,
                    "violation_penalty_points": penalty_points,
                    "assigned_title": title,
                }
            )
            user_results.append(
                RecalculateMonthlyStatsUserResultDto(
                    user_id=user_id,
                    user_name=user_name,
                    email=email,
                    avatar_url=avatar_url,
                    discord_id=discord_id,
                    zalo_bot_id=zalo_bot_id,
                    assigned_title=title,
                    total_activity_hours=total_hours,
                    total_bonus_points=total_bonus,
                    violation_penalty_points=penalty_points,
                    total_score=total_score,
                    violation_count=violation_count,
                )
            )

        if upsert_payload:
            await self._session.execute(upsert_sql, upsert_payload)

        await self._session.commit()

        summary = RecalculateMonthlyStatsResultDto(
            month=month,
            year=year,
            processed_users=len(upsert_payload),
            title_counts=title_counts,
        )
        return RecalculateMonthlyStatsDetailedResultDto(
            summary=summary,
            user_results=user_results,
        )


__all__ = [
    "SqlMonthlyStatsRecalculator",
    "TITLE_ACTIVE",
    "TITLE_INACTIVE",
    "TITLE_NORMAL",
    "TITLE_POOR",
    "calculate_monthly_title",
]
