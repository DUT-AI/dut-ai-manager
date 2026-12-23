"""Async repository for monthly user statistics (isolated in ``user``)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.user.domain.monthly_stats import MonthlyUserStats
from app.user.infrastructure.model import UserModel
from app.user.infrastructure.monthly_stats_model import MonthlyUserStatsModel


class MonthlyUserStatsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _to_entity(self, model: MonthlyUserStatsModel) -> MonthlyUserStats:
        return model.to_entity()

    async def get_by_user_and_month(
        self, user_id: int, month: int, year: int
    ) -> MonthlyUserStats | None:
        stmt = select(MonthlyUserStatsModel).where(
            MonthlyUserStatsModel.user_id == user_id,
            MonthlyUserStatsModel.month == month,
            MonthlyUserStatsModel.year == year,
        )
        model = await self.session.scalars(stmt)
        found = model.first()
        return self._to_entity(found) if found else None

    async def get_by_month_year(
        self, month: int, year: int
    ) -> list[MonthlyUserStats]:
        stmt = (
            select(MonthlyUserStatsModel)
            .where(
                MonthlyUserStatsModel.month == month,
                MonthlyUserStatsModel.year == year,
            )
            .order_by(MonthlyUserStatsModel.total_bonus_points.desc())
        )
        models = (await self.session.scalars(stmt)).all()
        return [self._to_entity(model) for model in models]

    async def get_current_title(self, user_id: int) -> str | None:
        now = datetime.now(UTC).astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))
        first_day = now.replace(day=1)
        last_month = first_day - timedelta(days=1)
        stats = await self.get_by_user_and_month(
            user_id, last_month.month, last_month.year
        )
        return stats.assigned_title.value if stats and stats.assigned_title else None

    async def save(self, entity: MonthlyUserStats) -> MonthlyUserStats:
        existing = await self.get_by_user_and_month(
            entity.user_id, entity.month, entity.year
        )
        if existing and existing.id:
            model = await self.session.get(MonthlyUserStatsModel, existing.id)
            if model is not None:
                model.total_activity_hours = entity.total_activity_hours
                model.total_bonus_points = entity.total_bonus_points
                model.late_count = entity.late_count
                model.absent_count = entity.absent_count
                model.violation_count = entity.violation_count
                model.assigned_title = (
                    entity.assigned_title.value if entity.assigned_title else None
                )
                self.session.add(model)
                await self.session.flush()
                return model.to_entity()

        model = MonthlyUserStatsModel.from_entity(entity)
        self.session.add(model)
        await self.session.flush()
        return model.to_entity()

    async def get_titles_report(self, month: int, year: int) -> list[dict]:
        stmt = (
            select(
                MonthlyUserStatsModel.user_id,
                MonthlyUserStatsModel.assigned_title,
                MonthlyUserStatsModel.total_bonus_points,
                MonthlyUserStatsModel.violation_count,
                MonthlyUserStatsModel.total_activity_hours,
                UserModel.name,
                UserModel.email,
                UserModel.avatar_url,
            )
            .join(UserModel, UserModel.id == MonthlyUserStatsModel.user_id)
            .where(
                MonthlyUserStatsModel.month == month,
                MonthlyUserStatsModel.year == year,
                UserModel.is_deleted.is_(False),
            )
            .order_by(MonthlyUserStatsModel.total_bonus_points.desc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "user_id": row.user_id,
                "title": row.assigned_title,
                "total_points": row.total_bonus_points,
                "violation_count": row.violation_count,
                "hours": row.total_activity_hours,
                "name": row.name,
                "email": row.email,
                "avatar_url": row.avatar_url,
            }
            for row in rows
        ]
