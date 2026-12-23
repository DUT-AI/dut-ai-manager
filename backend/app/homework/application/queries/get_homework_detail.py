"""GetHomeworkDetailQueryHandler — homework detail with assignees and exercises."""

from __future__ import annotations

from app.homework.application.dtos import ExerciseSummaryDTO, HomeworkResponseDetail
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
)


class GetHomeworkDetailQueryHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
    ) -> None:
        self._homework_repo = homework_repo
        self._assignee_repo = assignee_repo
        self._exercise_repo = exercise_repo

    async def execute(self, homework_id: int) -> HomeworkResponseDetail | None:
        hw = await self._homework_repo.get_by_id(homework_id)
        if hw is None or hw.id is None:
            return None
        assignees = await self._assignee_repo.get_by_homework(homework_id)
        assignee_ids = sorted({a.user_id for a in assignees})
        deadlines = [a.deadline for a in assignees if a.deadline is not None]
        min_deadline = min(deadlines) if deadlines else None
        coding_exercises: list[ExerciseSummaryDTO] = []
        if hw.requires_coding:
            active = await self._exercise_repo.get_active_by_homework(hw.id)
            coding_exercises = [
                ExerciseSummaryDTO(
                    exercise_id=ex.exercise_id,
                    title=ex.title,
                    order_index=ex.order_index,
                )
                for ex in active
            ]
        return HomeworkResponseDetail.from_domain_detail(
            hw,
            assignee_ids=assignee_ids,
            deadline=min_deadline,
            coding_exercises=coding_exercises,
        )


__all__ = ["GetHomeworkDetailQueryHandler"]
