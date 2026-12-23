"""GetUnsubmittedHomeworksForUserQueryHandler — SSOT list for one user."""

from __future__ import annotations

from datetime import UTC, datetime

from app.homework.application.dtos import HomeworkResponse
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.value_objects import CompletionStatus


class GetUnsubmittedHomeworksForUserQueryHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
    ) -> None:
        self._homework_repo = homework_repo
        self._submission_repo = submission_repo
        self._assignee_repo = assignee_repo
        self._exercise_repo = exercise_repo

    async def execute(self, user_id: int) -> list[HomeworkResponse]:
        assigned = await self._homework_repo.get_all_assigned_to_user(
            user_id=user_id, deleted=False
        )
        if not assigned:
            return []
        now = datetime.now(UTC)
        hw_ids = [hw.id for hw in assigned if hw.id is not None]
        submissions = (
            await self._submission_repo.get_user_submissions_for_homeworks(
                homework_ids=hw_ids, user_id=user_id
            )
        )
        deadlines = await self._assignee_repo.get_user_deadlines_for_homeworks(
            hw_ids, user_id
        )
        exercises_by_hw = await self._exercise_repo.get_active_by_homework_ids(
            hw_ids
        )
        subs_by_hw: dict[int, list] = {}
        for sub in submissions:
            subs_by_hw.setdefault(sub.homework_id, []).append(sub)
        result: list[HomeworkResponse] = []
        for hw in assigned:
            if hw.id is None:
                continue
            deadline = deadlines.get(hw.id)
            evaluation = hw.evaluate_submissions(
                subs_by_hw.get(hw.id, []),
                required_exercises=exercises_by_hw.get(hw.id, []),
                deadline=deadline,
                reference_time=now,
            )
            if evaluation.completion_status != CompletionStatus.COMPLETED:
                result.append(
                    HomeworkResponse.from_evaluation(
                        hw, evaluation, deadline=deadline
                    )
                )
        return result


__all__ = ["GetUnsubmittedHomeworksForUserQueryHandler"]
