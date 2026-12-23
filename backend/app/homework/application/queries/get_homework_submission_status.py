"""GetHomeworkSubmissionStatusQueryHandler — admin submission matrix via SSOT."""

from __future__ import annotations

from datetime import UTC, datetime

from app.homework.application.dtos import (
    CategorySubmissionStatus,
    ExerciseSummaryDTO,
    HomeworkSubmissionStatusResponse,
    StudentExerciseStatusDTO,
    StudentHomeworkDetailDTO,
    UserSubmissionInfo,
)
from app.homework.domain.ports import (
    HomeworkAssigneeRepositoryPort,
    HomeworkExerciseRepositoryPort,
    HomeworkRepositoryPort,
    HomeworkSubmissionRepositoryPort,
)
from app.homework.domain.submission import HomeworkSubmission
from app.homework.domain.value_objects import CompletionStatus
from app.shared.domain.datetime_types import ensure_utc
from app.user.contracts import UserQueryPort


def _iso_or_none(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


class GetHomeworkSubmissionStatusQueryHandler:
    def __init__(
        self,
        homework_repo: HomeworkRepositoryPort,
        submission_repo: HomeworkSubmissionRepositoryPort,
        assignee_repo: HomeworkAssigneeRepositoryPort,
        exercise_repo: HomeworkExerciseRepositoryPort,
        user_query: UserQueryPort,
    ) -> None:
        self._homework_repo = homework_repo
        self._submission_repo = submission_repo
        self._assignee_repo = assignee_repo
        self._exercise_repo = exercise_repo
        self._user_query = user_query

    async def execute(
        self, homework_id: int
    ) -> HomeworkSubmissionStatusResponse | None:
        homework = await self._homework_repo.get_by_id(homework_id)
        if homework is None or homework.id is None:
            return None
        submissions = await self._submission_repo.get_submissions_by_homework(
            homework.id
        )
        assignees = await self._assignee_repo.get_by_homework(homework.id)
        active_exercises = (
            await self._exercise_repo.get_active_by_homework(homework.id)
            if homework.requires_coding
            else []
        )
        user_ids = [a.user_id for a in assignees]
        users = await self._user_query.get_summaries_by_ids(user_ids)
        subs_by_user: dict[int, list[HomeworkSubmission]] = {}
        for sub in submissions:
            subs_by_user.setdefault(sub.user_id, []).append(sub)

        now = datetime.now(UTC)
        common_deadline = ensure_utc(homework.deadline)
        students: list[StudentHomeworkDetailDTO] = []
        total_completed = 0
        for assignee in assignees:
            user = users.get(assignee.user_id)
            personal_deadline = ensure_utc(assignee.deadline)
            is_extended = personal_deadline > common_deadline
            evaluation = homework.evaluate_submissions(
                subs_by_user.get(assignee.user_id, []),
                required_exercises=active_exercises,
                deadline=personal_deadline,
                reference_time=now,
            )
            if evaluation.completion_status == CompletionStatus.COMPLETED:
                total_completed += 1
            student_exercises = [
                StudentExerciseStatusDTO(
                    exercise_id=ex.exercise_id,
                    exercise_title=ex.title,
                    is_submitted=ex.is_submitted,
                    is_passed=ex.is_passed,
                    score=ex.best_score,
                    attempt_number=ex.attempt_count,
                    submitted_at=_iso_or_none(
                        ex.first_passed_at or ex.latest_submitted_at
                    ),
                    is_late=ex.is_late,
                )
                for ex in evaluation.coding_exercises
            ]
            passed_ts = [
                ex.first_passed_at
                for ex in evaluation.coding_exercises
                if ex.first_passed_at is not None
            ]
            coding_submitted_at = (
                _iso_or_none(max(passed_ts))
                if evaluation.coding_submitted and passed_ts
                else None
            )
            students.append(
                StudentHomeworkDetailDTO(
                    user_id=assignee.user_id,
                    name=user.name if user else None,
                    avatar_url=user.avatar_url if user else None,
                    completion_status=evaluation.completion_status,
                    timeliness_status=evaluation.timeliness_status,
                    completed_at=evaluation.completed_at,
                    deadline=personal_deadline,
                    is_deadline_extended=is_extended,
                    total_coding_required=evaluation.total_coding_required,
                    total_coding_completed=evaluation.total_coding_completed,
                    coding_status=evaluation.coding_status,
                    coding_is_late=evaluation.coding_is_late,
                    coding_submitted_at=coding_submitted_at,
                    coding_exercises=student_exercises,
                    game_is_submitted=evaluation.game_submitted,
                    game_is_late=evaluation.game_is_late,
                    game_submitted_at=_iso_or_none(
                        evaluation.game_first_passed_at
                    ),
                    game_score=evaluation.game_best_score,
                )
            )
        coding_exercises = [
            ExerciseSummaryDTO(
                exercise_id=ex.exercise_id,
                title=ex.title,
                order_index=ex.order_index,
            )
            for ex in active_exercises
        ]
        coding_exercises = self._calculate_exercise_completion_rates(
            coding_exercises, students, len(assignees)
        )
        coding_status, game_status = self._categorize_submissions(students)
        return HomeworkSubmissionStatusResponse(
            homework_deadline=common_deadline,
            coding=coding_status,
            game=game_status,
            total_completed_count=total_completed,
            coding_exercises=coding_exercises,
            students=students,
        )

    @staticmethod
    def _calculate_exercise_completion_rates(
        exercises: list[ExerciseSummaryDTO],
        students: list[StudentHomeworkDetailDTO],
        total_assigned: int,
    ) -> list[ExerciseSummaryDTO]:
        enriched: list[ExerciseSummaryDTO] = []
        for ex in exercises:
            completed_count = sum(
                1
                for s in students
                if any(
                    ce.exercise_id == ex.exercise_id and ce.is_passed
                    for ce in s.coding_exercises
                )
            )
            completion_rate = (
                round((completed_count / total_assigned) * 100, 1)
                if total_assigned > 0
                else 0.0
            )
            enriched.append(
                ExerciseSummaryDTO(
                    exercise_id=ex.exercise_id,
                    title=ex.title,
                    order_index=ex.order_index,
                    completed_count=completed_count,
                    total_assigned=total_assigned,
                    completion_rate=completion_rate,
                )
            )
        return enriched

    @staticmethod
    def _categorize_submissions(
        students: list[StudentHomeworkDetailDTO],
    ) -> tuple[CategorySubmissionStatus, CategorySubmissionStatus]:
        coding_submitted: list[UserSubmissionInfo] = []
        coding_not_submitted: list[UserSubmissionInfo] = []
        game_submitted: list[UserSubmissionInfo] = []
        game_not_submitted: list[UserSubmissionInfo] = []
        for s in students:
            user_info = UserSubmissionInfo(
                user_id=s.user_id,
                name=s.name,
                avatar_url=s.avatar_url,
                is_late=s.coding_is_late if s.coding_status == "COMPLETED" else False,
                submitted_at=s.coding_submitted_at,
                total_coding_required=s.total_coding_required,
                total_coding_completed=s.total_coding_completed,
                coding_status=s.coding_status,
                coding_exercises=s.coding_exercises,
            )
            (
                coding_submitted
                if s.coding_status == "COMPLETED"
                else coding_not_submitted
            ).append(user_info)
            if s.game_is_submitted:
                game_submitted.append(
                    UserSubmissionInfo(
                        user_id=s.user_id,
                        name=s.name,
                        avatar_url=s.avatar_url,
                        is_late=s.game_is_late,
                        submitted_at=s.game_submitted_at,
                    )
                )
            else:
                game_not_submitted.append(
                    UserSubmissionInfo(
                        user_id=s.user_id,
                        name=s.name,
                        avatar_url=s.avatar_url,
                        is_late=False,
                    )
                )
        return (
            CategorySubmissionStatus(
                submitted=coding_submitted, not_submitted=coding_not_submitted
            ),
            CategorySubmissionStatus(
                submitted=game_submitted, not_submitted=game_not_submitted
            ),
        )


__all__ = ["GetHomeworkSubmissionStatusQueryHandler"]
