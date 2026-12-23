"""GetMyHomeworkDetailQueryHandler — personal detail evaluated via SSOT."""

from __future__ import annotations

from datetime import UTC, datetime

from app.homework.application.dtos import (
    HomeworkResponse,
    HomeworkSubmissionDetailResponse,
    MyHomeworkDetailResponse,
    MyHomeworkExerciseStatusDTO,
)
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)


class GetMyHomeworkDetailQueryHandler:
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

    async def execute(
        self, homework_id: int, user_id: int
    ) -> MyHomeworkDetailResponse | None:
        homework = await self._homework_repo.get_by_id(homework_id)
        if homework is None or homework.id is None:
            return None
        user_deadline = await self._assignee_repo.get_user_deadline(
            homework.id, user_id
        )
        if user_deadline is None:
            return None
        active_exercises = await self._exercise_repo.get_active_by_homework(
            homework.id
        )
        submissions = await self._submission_repo.get_submissions_by_user(
            homework.id, user_id
        )
        now = datetime.now(UTC)
        evaluation = homework.evaluate_submissions(
            submissions,
            required_exercises=active_exercises,
            deadline=user_deadline,
            reference_time=now,
        )
        exercise_dtos = [
            MyHomeworkExerciseStatusDTO(
                exercise_id=ex.exercise_id,
                title=ex.title,
                order_index=ex.order_index,
                is_submitted=ex.is_submitted,
                is_passed=ex.is_passed,
                first_passed_at=ex.first_passed_at,
                latest_submitted_at=ex.latest_submitted_at,
                best_score=ex.best_score,
                attempt_count=ex.attempt_count,
                is_late=ex.is_late,
            )
            for ex in evaluation.coding_exercises
        ]
        submission_dtos = [
            HomeworkSubmissionDetailResponse.model_validate(sub)
            for sub in submissions
        ]
        return MyHomeworkDetailResponse(
            homework=HomeworkResponse.from_evaluation(
                homework, evaluation, deadline=user_deadline
            ),
            coding_exercises=exercise_dtos,
            submissions=submission_dtos,
        )


__all__ = ["GetMyHomeworkDetailQueryHandler"]
