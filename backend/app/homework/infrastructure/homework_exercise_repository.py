"""Async SQL repository for official homework exercises."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.domain.exercise import HomeworkExercise
from app.homework.domain.ports import HomeworkExerciseRepositoryPort
from app.homework.infrastructure.model import HomeworkExerciseModel


class HomeworkExerciseRepository(HomeworkExerciseRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_active_by_homework(
        self, homework_id: int
    ) -> list[HomeworkExercise]:
        models = (
            await self.session.scalars(
                select(HomeworkExerciseModel)
                .where(
                    HomeworkExerciseModel.homework_id == homework_id,
                    HomeworkExerciseModel.is_active.is_(True),
                )
                .order_by(
                    HomeworkExerciseModel.order_index.asc(),
                    HomeworkExerciseModel.exercise_id.asc(),
                )
            )
        ).all()
        return [m.to_entity() for m in models]

    async def get_active_by_homework_ids(
        self, homework_ids: list[int]
    ) -> dict[int, list[HomeworkExercise]]:
        if not homework_ids:
            return {}
        models = (
            await self.session.scalars(
                select(HomeworkExerciseModel)
                .where(
                    HomeworkExerciseModel.homework_id.in_(homework_ids),
                    HomeworkExerciseModel.is_active.is_(True),
                )
                .order_by(
                    HomeworkExerciseModel.homework_id.asc(),
                    HomeworkExerciseModel.order_index.asc(),
                    HomeworkExerciseModel.exercise_id.asc(),
                )
            )
        ).all()
        result: dict[int, list[HomeworkExercise]] = {
            hid: [] for hid in homework_ids
        }
        for model in models:
            result.setdefault(model.homework_id, []).append(model.to_entity())
        return result

    async def sync_exercises(
        self, homework_id: int, exercises: list[HomeworkExercise]
    ) -> list[HomeworkExercise]:
        existing_models = (
            await self.session.scalars(
                select(HomeworkExerciseModel).where(
                    HomeworkExerciseModel.homework_id == homework_id
                )
            )
        ).all()
        existing_by_ex_id = {m.exercise_id: m for m in existing_models}
        incoming_ids: set[str] = set()
        for ex in exercises:
            ex_id = str(ex.exercise_id).strip()
            if not ex_id:
                continue
            incoming_ids.add(ex_id)
            if ex_id in existing_by_ex_id:
                model = existing_by_ex_id[ex_id]
                model.title = ex.title
                model.order_index = ex.order_index
                model.is_active = True
            else:
                self.session.add(
                    HomeworkExerciseModel(
                        homework_id=homework_id,
                        exercise_id=ex_id,
                        title=ex.title,
                        order_index=ex.order_index,
                        is_active=True,
                    )
                )
        for ex_id, model in existing_by_ex_id.items():
            if ex_id not in incoming_ids and model.is_active:
                model.is_active = False
        await self.session.flush()
        return await self.get_active_by_homework(homework_id)


__all__ = ["HomeworkExerciseRepository"]
