"""Async SQL repository for homework assignees and personal deadlines."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import NamedTuple
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.domain.exercise import HomeworkAssignee
from app.homework.domain.ports import HomeworkAssigneeRepositoryPort
from app.homework.domain.value_objects import DueHomeworkAssignment
from app.homework.infrastructure.model import HomeworkAssigneeModel, HomeworkModel
from app.shared.domain.datetime_types import ensure_utc


class AssigneeUserInfo(NamedTuple):
    user_id: int
    name: str
    avatar_url: str | None
    deadline: datetime


class HomeworkAssigneeRepository(HomeworkAssigneeRepositoryPort):
    """Async repository for ``homework_assignees``."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def sync_assignees(
        self,
        homework_id: int,
        assignee_ids: list[int] | None,
        default_deadline: datetime | None = None,
        force_override: bool = False,
        previous_common_deadline: datetime | None = None,
    ) -> None:
        if assignee_ids is None:
            return
        models = (
            await self.session.scalars(
                select(HomeworkAssigneeModel).where(
                    HomeworkAssigneeModel.homework_id == homework_id
                )
            )
        ).all()
        existing = {m.user_id: m for m in models}
        new_uids = set(assignee_ids)
        for uid, model in existing.items():
            if uid not in new_uids:
                await self.session.delete(model)

        added_uids = [uid for uid in new_uids if uid not in existing]
        clean_dl = self._resolve_clean_deadline(
            homework_id, added_uids, default_deadline, existing
        )
        for uid in new_uids:
            current = existing.get(uid)
            if current is not None:
                if default_deadline is not None:
                    target_dl = ensure_utc(default_deadline)
                    current_dl = ensure_utc(current.deadline)
                    if force_override or target_dl > current_dl:
                        current.deadline = target_dl
            else:
                assert clean_dl is not None
                self.session.add(
                    HomeworkAssigneeModel(
                        homework_id=homework_id,
                        user_id=uid,
                        deadline=clean_dl,
                    )
                )
        await self.session.flush()

    def _resolve_clean_deadline(
        self,
        homework_id: int,
        added_uids: list[int],
        default_deadline: datetime | None,
        existing: dict[int, HomeworkAssigneeModel],
    ) -> datetime | None:
        if not added_uids:
            return None
        if default_deadline is not None:
            return ensure_utc(default_deadline)
        if existing:
            return min(ensure_utc(m.deadline) for m in existing.values())
        from app.shared.domain.exceptions import ValidationDomainError

        raise ValidationDomainError(
            f"Không thể gán học viên vào bài tập {homework_id} khi thiếu deadline"
        )

    async def assign_users(
        self,
        homework_id: int,
        user_ids: set[int] | list[int],
        deadline: datetime,
        force_override: bool = False,
        previous_common_deadline: datetime | None = None,
    ) -> None:
        clean_deadline = ensure_utc(deadline)
        ids = set(user_ids)
        if not ids:
            return
        existing_models = (
            await self.session.scalars(
                select(HomeworkAssigneeModel).where(
                    HomeworkAssigneeModel.homework_id == homework_id,
                    HomeworkAssigneeModel.user_id.in_(ids),
                )
            )
        ).all()
        existing = {m.user_id: m for m in existing_models}
        for uid in ids:
            if uid in existing:
                current = existing[uid]
                current_dl = ensure_utc(current.deadline)
                if force_override or clean_deadline > current_dl:
                    current.deadline = clean_deadline
            else:
                self.session.add(
                    HomeworkAssigneeModel(
                        homework_id=homework_id,
                        user_id=uid,
                        deadline=clean_deadline,
                    )
                )
        await self.session.flush()

    async def replace_assignees(
        self, homework_id: int, assignees: list[HomeworkAssignee]
    ) -> None:
        models = (
            await self.session.scalars(
                select(HomeworkAssigneeModel).where(
                    HomeworkAssigneeModel.homework_id == homework_id
                )
            )
        ).all()
        for model in models:
            await self.session.delete(model)
        for assignee in assignees:
            self.session.add(
                HomeworkAssigneeModel(
                    homework_id=homework_id,
                    user_id=assignee.user_id,
                    deadline=ensure_utc(assignee.deadline),
                )
            )
        await self.session.flush()

    async def get_by_homework(
        self, homework_id: int
    ) -> list[HomeworkAssignee]:
        models = (
            await self.session.scalars(
                select(HomeworkAssigneeModel)
                .where(HomeworkAssigneeModel.homework_id == homework_id)
                .order_by(HomeworkAssigneeModel.id.asc())
            )
        ).all()
        return [m.to_entity() for m in models]

    async def get_assignees_by_homework(
        self, homework_id: int
    ) -> list[HomeworkAssignee]:
        return await self.get_by_homework(homework_id)

    async def get_all_assignees_grouped(self) -> dict[int, list[HomeworkAssignee]]:
        models = (
            await self.session.scalars(
                select(HomeworkAssigneeModel).order_by(HomeworkAssigneeModel.id.asc())
            )
        ).all()
        grouped: dict[int, list[HomeworkAssignee]] = {}
        for model in models:
            grouped.setdefault(model.user_id, []).append(model.to_entity())
        return grouped

    async def get_assignee(
        self, homework_id: int, user_id: int
    ) -> HomeworkAssignee | None:
        model = (
            await self.session.scalars(
                select(HomeworkAssigneeModel).where(
                    HomeworkAssigneeModel.homework_id == homework_id,
                    HomeworkAssigneeModel.user_id == user_id,
                )
            )
        ).first()
        return model.to_entity() if model is not None else None

    async def get_assignees_with_user_info(
        self, homework_id: int
    ) -> list[AssigneeUserInfo]:
        assignees = await self.get_by_homework(homework_id)
        return [
            AssigneeUserInfo(
                user_id=a.user_id,
                name=f"User #{a.user_id}",
                avatar_url=None,
                deadline=ensure_utc(a.deadline),
            )
            for a in assignees
        ]

    async def get_user_deadline(
        self, homework_id: int, user_id: int
    ) -> datetime | None:
        deadline = await self.session.scalar(
            select(HomeworkAssigneeModel.deadline).where(
                HomeworkAssigneeModel.homework_id == homework_id,
                HomeworkAssigneeModel.user_id == user_id,
            )
        )
        return ensure_utc(deadline) if deadline is not None else None

    async def update_deadline(
        self, homework_id: int, user_id: int, new_deadline: datetime
    ) -> bool:
        model = (
            await self.session.scalars(
                select(HomeworkAssigneeModel).where(
                    HomeworkAssigneeModel.homework_id == homework_id,
                    HomeworkAssigneeModel.user_id == user_id,
                )
            )
        ).first()
        if model is None:
            return False
        model.deadline = ensure_utc(new_deadline)
        await self.session.flush()
        return True

    async def get_by_deadline_date(
        self, target_date: date
    ) -> list[DueHomeworkAssignment]:
        target_day = (
            target_date.date() if isinstance(target_date, datetime) else target_date
        )
        vn_tz = ZoneInfo("Asia/Ho_Chi_Minh")
        start_vn = datetime.combine(target_day, datetime.min.time(), tzinfo=vn_tz)
        end_vn = datetime.combine(target_day, datetime.max.time(), tzinfo=vn_tz)
        start_utc = start_vn.astimezone(UTC)
        end_utc = end_vn.astimezone(UTC)
        statement = (
            select(
                HomeworkAssigneeModel.homework_id,
                HomeworkAssigneeModel.user_id,
                HomeworkModel.title,
                HomeworkAssigneeModel.deadline,
                HomeworkModel.requires_coding,
                HomeworkModel.requires_game,
                HomeworkModel.slug,
            )
            .join(HomeworkModel, HomeworkAssigneeModel.homework_id == HomeworkModel.id)
            .where(
                HomeworkAssigneeModel.deadline >= start_utc,
                HomeworkAssigneeModel.deadline <= end_utc,
            )
        )
        rows = (await self.session.execute(statement)).all()
        return [
            DueHomeworkAssignment(
                homework_id=r[0],
                user_id=r[1],
                homework_title=r[2],
                deadline=ensure_utc(r[3]),
                requires_coding=r[4],
                requires_game=r[5],
                slug=r[6] or "",
            )
            for r in rows
        ]

    async def get_assigned_user_ids(self, homework_id: int) -> set[int]:
        rows = await self.session.scalars(
            select(HomeworkAssigneeModel.user_id).where(
                HomeworkAssigneeModel.homework_id == homework_id
            )
        )
        return set(rows.all())

    async def get_assigned_homework_ids(self, user_id: int) -> list[int]:
        rows = await self.session.scalars(
            select(HomeworkAssigneeModel.homework_id)
            .join(HomeworkModel, HomeworkAssigneeModel.homework_id == HomeworkModel.id)
            .where(HomeworkAssigneeModel.user_id == user_id)
        )
        return list(rows.all())

    async def get_user_deadlines_for_homeworks(
        self, homework_ids: list[int], user_id: int
    ) -> dict[int, datetime]:
        if not homework_ids:
            return {}
        statement = (
            select(HomeworkAssigneeModel.homework_id, HomeworkAssigneeModel.deadline)
            .join(HomeworkModel, HomeworkAssigneeModel.homework_id == HomeworkModel.id)
            .where(
                HomeworkAssigneeModel.homework_id.in_(homework_ids),
                HomeworkAssigneeModel.user_id == user_id,
            )
        )
        rows = (await self.session.execute(statement)).all()
        return {r[0]: ensure_utc(r[1]) for r in rows if r[1] is not None}

    async def get_min_deadlines_by_homework_ids(
        self, homework_ids: list[int]
    ) -> dict[int, datetime | None]:
        if not homework_ids:
            return {}
        statement = (
            select(
                HomeworkAssigneeModel.homework_id,
                func.min(HomeworkAssigneeModel.deadline),
            )
            .join(HomeworkModel, HomeworkAssigneeModel.homework_id == HomeworkModel.id)
            .where(
                HomeworkAssigneeModel.homework_id.in_(homework_ids),
            )
            .group_by(HomeworkAssigneeModel.homework_id)
        )
        rows = (await self.session.execute(statement)).all()
        return {r[0]: ensure_utc(r[1]) if r[1] is not None else None for r in rows}

    async def get_distinct_past_deadline_dates(
        self, before_date: date
    ) -> list[date]:
        vn_tz = ZoneInfo("Asia/Ho_Chi_Minh")
        end_vn = datetime.combine(before_date, datetime.max.time(), tzinfo=vn_tz)
        end_utc = end_vn.astimezone(UTC)
        deadlines = (
            await self.session.scalars(
                select(HomeworkAssigneeModel.deadline)
                .join(
                    HomeworkModel,
                    HomeworkAssigneeModel.homework_id == HomeworkModel.id,
                )
                .where(HomeworkAssigneeModel.deadline <= end_utc)
                .distinct()
            )
        ).all()
        distinct_dates: set[date] = set()
        for dl in deadlines:
            if dl is None:
                continue
            aware = dl if dl.tzinfo is not None else dl.replace(tzinfo=UTC)
            distinct_dates.add(aware.astimezone(vn_tz).date())
        return sorted(distinct_dates)


__all__ = ["AssigneeUserInfo", "HomeworkAssigneeRepository"]
